"""Orchestrated returns workflow (D3). One generator drives both the SSE stream and the
non-streaming /assess endpoint, so both paths execute identical logic.

Step order: 1 customer_order, 2 router, 3 product_inspection, 4 safety_compliance,
5 recovery_value (skipped on specialist path with quarantine), 6 orchestrator,
then on DA-01 auto-approval 7 recovery_routing and 8 customer_experience.
"""
from __future__ import annotations

import time
from datetime import timedelta

from . import llm
from .agents import (customer_experience, customer_order, orchestrator, product_inspection, recovery_routing,
                     recovery_value, safety_compliance)
from .cases import build_facts, get_case, now, task_rows
from .config import SSE_STEP_DELAY
from .db import J, execute, next_id, q, q1
from .rag import search
from .services import audit, refund_policy, router, safety_gate, valuation

TITLES = {"router": "Product / Return Router", "safety_gate": "Safety Gate"}
TASK_TITLES = {
    "HC-CONDITION": "Validate condition grade", "HC-SAFETY": "Perform mandatory safety check",
    "HC-DISPOSITION": "Approve final disposition", "HC-DISPUTE": "Resolve customer dispute",
}
SLA_HOURS = {"HC-CONDITION": 8, "HC-SAFETY": 24, "HC-DISPOSITION": 12, "HC-DISPUTE": 24}


class WorkflowError(Exception):
    pass


# ------------------------------------------------------------------ persistence helpers

def save_run(case_id, version, agent, step, title, summary, output, meta) -> dict:
    run = {"id": next_id("AR"), "agent": agent, "step": step, "title": title, "summary": summary, "output": output,
           "mode": meta.mode if meta else "deterministic", "model": meta.model if meta else None,
           "tokens_in": meta.tokens_in if meta else 0, "tokens_out": meta.tokens_out if meta else 0,
           "latency_ms": meta.latency_ms if meta else 0, "cost_usd": meta.cost_usd if meta else 0.0,
           "started_at": now(), "case_version": version}
    execute("""INSERT INTO agent_runs(id, return_id, case_version, agent, step, title, summary, output, mode, model, tokens_in, tokens_out, latency_ms, cost_usd, started_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (run["id"], case_id, version, agent, step, title, summary, J(output), run["mode"], run["model"], run["tokens_in"],
             run["tokens_out"], run["latency_ms"], run["cost_usd"], run["started_at"]))
    detail = {"run_id": run["id"], "step": step, "summary": summary, "mode": run["mode"], "case_version": version}
    if meta and meta.error:
        detail["llm_error"] = meta.error
    audit.log(case_id, agent, "agent" if agent not in ("router",) else "system", "agent_run", detail)
    return run


def upsert_refund(case_id: str, f: dict) -> dict:
    ref = refund_policy.evaluate(f["category"], f["line"]["unit_price"], f["line"]["qty"], f["days_since_purchase"], f["disputed"])
    existing = q1("SELECT * FROM refund_cases WHERE return_id=%s", (case_id,))
    if existing and existing["status"] == "issued":
        return existing
    if existing:
        execute("UPDATE refund_cases SET amount=%s, status=%s, policy_ref=%s, decided_by=%s, note=%s WHERE return_id=%s",
                (ref["amount"], ref["status"], ref["policy_ref"], ref["decided_by"], ref["note"], case_id))
        rid = existing["id"]
    else:
        rid = next_id("RF")
        execute("INSERT INTO refund_cases(id, return_id, amount, status, policy_ref, decided_by, note) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (rid, case_id, ref["amount"], ref["status"], ref["policy_ref"], ref["decided_by"], ref["note"]))
    if not existing or existing["status"] != ref["status"]:
        audit.log(case_id, "refund_policy", "system", "refund_evaluated", {**ref})
    return {"id": rid, **ref}


def save_message(case_id: str, msg: dict, audience="customer", status="sent") -> None:
    execute("INSERT INTO messages(id, return_id, audience, channel, subject, body, status) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (next_id("MSG"), case_id, audience, msg["channel"], msg["subject"], msg["body"], status))
    audit.log(case_id, "customer_experience", "agent", "message_" + status, {"subject": msg["subject"], "channel": msg["channel"]})


def set_status(case_id: str, status: str, **fields) -> None:
    cols = ", ".join(f"{k}=%s" for k in fields)
    execute(f"UPDATE returns SET status=%s, updated_at=now(){', ' + cols if cols else ''} WHERE id=%s",
            (status, *[J(v) if isinstance(v, (dict, list)) else v for v in fields.values()], case_id))
    audit.log(case_id, "orchestrator", "system", "status_changed", {"status": status})


def create_task(case_id: str, version: int, cp: dict) -> dict:
    tid = next_id("TSK")
    execute("""INSERT INTO human_tasks(id, return_id, case_version, checkpoint, role, title, reason, status, due_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,'open',%s)""",
            (tid, case_id, version, cp["checkpoint"], cp["role"], TASK_TITLES[cp["checkpoint"]], cp["reason"],
             now() + timedelta(hours=SLA_HOURS[cp["checkpoint"]])))
    audit.log(case_id, "orchestrator", "agent", "checkpoint_created", {"task_id": tid, **cp})
    return task_rows("t.id=%s", (tid,), True)[0]


# ------------------------------------------------------------------ main workflow

def run(case_id: str, *, delay: float | None = None, force_fallback: bool = False):
    """Generator of SSE event dicts. Pauses between steps only in fallback mode."""
    if delay is None:
        delay = SSE_STEP_DELAY if (force_fallback or llm.mode() == "fallback") else 0.0

    def pause():
        if delay:
            time.sleep(delay)

    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    if not r:
        raise WorkflowError("Case not found")
    if r["status"] in ("completed", "executing"):
        raise WorkflowError(f"Case is {r['status']}; add evidence or dispute to reopen")
    version = r["case_version"]
    yield {"type": "start", "case_id": case_id, "case_version": version}

    # Re-run hygiene: supersede open tasks and current-version runs.
    superseded = q("DELETE FROM human_tasks WHERE return_id=%s AND status='open' RETURNING id", (case_id,))
    if superseded:
        audit.log(case_id, "orchestrator", "system", "tasks_superseded", {"task_ids": [t["id"] for t in superseded]})
    execute("DELETE FROM agent_runs WHERE return_id=%s AND case_version=%s", (case_id, version))
    execute("DELETE FROM route_valuations WHERE return_id=%s", (case_id,))
    set_status(case_id, "evaluating")
    audit.log(case_id, "orchestrator", "agent", "workflow_started", {"case_version": version, "mode": "fallback" if force_fallback else llm.mode()})

    f = build_facts(case_id)
    f["refund"] = upsert_refund(case_id, f)

    # 1 Customer & Order
    yield {"type": "agent_start", "agent": "customer_order", "title": customer_order.TITLE, "step": 1}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    res = customer_order.run(f, force_fallback)
    yield {"type": "agent_done", "agent": "customer_order", "run": save_run(case_id, version, "customer_order", 1, customer_order.TITLE, res.summary, res.output, res.meta)}
    pause()

    # 2 Router (deterministic)
    yield {"type": "agent_start", "agent": "router", "title": TITLES["router"], "step": 2}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    rt = router.route(f)
    f["path"], f["router"] = rt["path"], rt
    rt_out = {"path": rt["path"], "rule_id": rt["rule_id"], "reasons": rt["reasons"]}
    rt_summary = f"{rt['path'].capitalize()} path ({rt['rule_id']}): {rt['reasons'][-1]}."
    execute("UPDATE returns SET path=%s, router=%s WHERE id=%s", (rt["path"], J(rt_out), case_id))
    yield {"type": "agent_done", "agent": "router", "run": save_run(case_id, version, "router", 2, TITLES["router"], rt_summary, rt_out, None)}
    pause()

    # 3 Product inspection
    yield {"type": "agent_start", "agent": "product_inspection", "title": product_inspection.TITLE, "step": 3}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    res = product_inspection.run(f, force_fallback)
    insp = res.output
    f["grade"] = insp["grade"]
    execute("UPDATE returns SET grade=%s, confidence=%s, evidence_complete=%s, missing_evidence=%s WHERE id=%s",
            (insp["grade"], insp["confidence"], not insp["missing_evidence"], J(insp["missing_evidence"]), case_id))
    yield {"type": "agent_done", "agent": "product_inspection", "run": save_run(case_id, version, "product_inspection", 3, product_inspection.TITLE, res.summary, insp, res.meta)}
    pause()

    # 4 Safety & compliance (deterministic gate + explaining agent with policy retrieval)
    yield {"type": "agent_start", "agent": "safety_compliance", "title": safety_compliance.TITLE, "step": 4}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    gate = safety_gate.evaluate(f)
    for t in f["tests"]:  # a failed specialist test stays binding on re-runs
        if t["data"].get("passed") is False:
            gate["blocked_routes"] = sorted(set(gate["blocked_routes"]) | {"resale", "repair"}, key=valuation.ROUTES.index)
            gate["rules_applied"].append({"id": "SG-TEST-01", "text": "Specialist test failed: resale and repair blocked", "version": "v2.3"})
    audit.log(case_id, "safety_gate", "system", "safety_gate_evaluated", gate)
    policies = search(f"{f['category'].replace('_', ' ')} {f['product']['subcategory']} {f['reason_code'].replace('_', ' ')} "
                      + " ".join(r["text"] for r in gate["rules_applied"]), f["category"], 3)
    res = safety_compliance.run(f, gate, policies, force_fallback)
    safety = res.output
    execute("UPDATE returns SET safety=%s WHERE id=%s", (J(safety), case_id))
    yield {"type": "agent_done", "agent": "safety_compliance", "run": save_run(case_id, version, "safety_compliance", 4, safety_compliance.TITLE, res.summary, safety, res.meta)}
    pause()

    # 5 Recovery value (deterministic calculator + explaining agent)
    valuations = valuation.calculate(f, insp["grade"], safety["blocked_routes"])
    skip_value = f["path"] == "specialist" and safety["quarantine"]
    if not insp["missing_evidence"] and f["router"]["rule_id"] != "RR-04":
        for v in valuations:
            execute("""INSERT INTO route_valuations(return_id, case_version, route, eligible, blocked_reason, gross_value, repair_cost, handling_cost,
                       logistics_cost, supplier_credit, net_value, carbon_saved_kg, workings, rank) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (case_id, version, v["route"], v["eligible"], v["blocked_reason"], v["gross_value"], v["repair_cost"], v["handling_cost"],
                     v["logistics_cost"], v["supplier_credit"], v["net_value"], v["carbon_saved_kg"], v["workings"], v["rank"]))
        if not skip_value:
            yield {"type": "agent_start", "agent": "recovery_value", "title": recovery_value.TITLE, "step": 5}
            time.sleep(delay * 0.6)  # let the UI show the agent as working
            res = recovery_value.run(f, valuations, force_fallback)
            yield {"type": "agent_done", "agent": "recovery_value", "run": save_run(case_id, version, "recovery_value", 5, recovery_value.TITLE, res.summary, res.output, res.meta)}
            pause()
        else:
            audit.log(case_id, "orchestrator", "system", "recovery_value_skipped", {"reason": "specialist path with quarantine; calculator only"})

    # 6 Orchestrator
    yield {"type": "agent_start", "agent": "orchestrator", "title": orchestrator.TITLE, "step": 6}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    res = orchestrator.run(f, insp, safety, valuations, force_fallback)
    orc = res.output
    rec = orc["recommendation"]
    execute("UPDATE returns SET recommendation=%s, proposed_route=%s WHERE id=%s", (J(rec) if rec else None, rec["route"] if rec else None, case_id))
    yield {"type": "agent_done", "agent": "orchestrator", "run": save_run(case_id, version, "orchestrator", 6, orchestrator.TITLE, res.summary, orc, res.meta)}

    for cp in orc["checkpoints_detail"]:
        yield {"type": "checkpoint", "task": create_task(case_id, version, cp)}

    status = orc["next_status"]
    if status == "awaiting_evidence":
        set_status(case_id, "awaiting_evidence")
        yield {"type": "status", "status": "awaiting_evidence"}
        pause()
        yield {"type": "agent_start", "agent": "customer_experience", "title": customer_experience.TITLE, "step": 8}
        time.sleep(delay * 0.6)  # let the UI show the agent as working
        res = customer_experience.run("evidence_request", f, f["refund"], insp["evidence_request"], force_fallback=force_fallback)
        save_message(case_id, res.output["message"])
        yield {"type": "agent_done", "agent": "customer_experience", "run": save_run(case_id, version, "customer_experience", 8, customer_experience.TITLE, res.summary, res.output, res.meta)}
    elif status == "approved":
        aid = next_id("APR")
        execute("""INSERT INTO approvals(id, return_id, task_id, checkpoint, role, approver, decision, route, grade, reason, ai_proposed_route, overrode_ai, case_version)
                   VALUES (%s,%s,NULL,'HC-DISPOSITION','returns_operations','Delegated authority rule DA-01','approve',%s,%s,%s,%s,false,%s)""",
                (aid, case_id, rec["route"], insp["grade"], "Standard path, complete evidence, confidence >= 0.80, no mandatory checks (POL-GEN-006)", rec["route"], version))
        audit.log(case_id, "Delegated authority rule DA-01", "system", "auto_approved", {"approval_id": aid, "route": rec["route"]})
        set_status(case_id, "approved")
        yield {"type": "status", "status": "approved"}
        pause()
        yield from finalize(case_id, rec["route"], f=f, delay=delay, force_fallback=force_fallback)
    else:
        set_status(case_id, status)
        yield {"type": "status", "status": status}
    yield {"type": "complete", "case": get_case(case_id)}


def finalize(case_id: str, route: str, *, f: dict | None = None, delay: float = 0.0, force_fallback: bool = False):
    """Execute the approved route (simulated) and notify the customer. Yields SSE-style events."""
    f = f or build_facts(case_id)
    if "refund" not in f:
        f["refund"] = upsert_refund(case_id, f)
    version = f["case_version"]
    r = q1("SELECT recommendation FROM returns WHERE id=%s", (case_id,))
    loc = orchestrator.location(route, f)
    set_status(case_id, "executing", final_route=route)
    yield {"type": "status", "status": "executing"}

    yield {"type": "agent_start", "agent": "recovery_routing", "title": recovery_routing.TITLE, "step": 7}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    res = recovery_routing.run(case_id, route, loc, f, force_fallback)
    for a in res.output["actions"]:
        audit.log(case_id, a["system"], "system", "action_simulated", a)
    execute("UPDATE returns SET execution=%s WHERE id=%s", (J({"route": route, "actions": res.output["actions"]}), case_id))
    yield {"type": "agent_done", "agent": "recovery_routing", "run": save_run(case_id, version, "recovery_routing", 7, recovery_routing.TITLE, res.summary, res.output, res.meta)}
    if delay:
        time.sleep(delay)

    refund = q1("SELECT * FROM refund_cases WHERE return_id=%s", (case_id,))
    if refund and refund["status"] == "eligible":
        execute("UPDATE refund_cases SET status='issued', note=note || ' Issued on case closure.' WHERE return_id=%s", (case_id,))
        audit.log(case_id, "refund_policy", "system", "refund_issued", {"amount": refund["amount"], "policy_ref": "POL-REF-003"})
        refund = q1("SELECT * FROM refund_cases WHERE return_id=%s", (case_id,))
    yield {"type": "agent_start", "agent": "customer_experience", "title": customer_experience.TITLE, "step": 8}
    time.sleep(delay * 0.6)  # let the UI show the agent as working
    res = customer_experience.run("completion", f, refund, route=route, force_fallback=force_fallback)
    save_message(case_id, res.output["message"])
    yield {"type": "agent_done", "agent": "customer_experience", "run": save_run(case_id, version, "customer_experience", 8, customer_experience.TITLE, res.summary, res.output, res.meta)}
    set_status(case_id, "completed", decided_at=now())
    yield {"type": "status", "status": "completed"}


def drain(gen) -> list[dict]:
    return list(gen)
