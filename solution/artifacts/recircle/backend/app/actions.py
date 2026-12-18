"""Case commands: intake, evidence, dispute and human decisions (with approval binding)."""
from __future__ import annotations

from . import workflow
from .cases import build_facts, get_case, now
from .db import J, execute, next_id, q, q1
from .services import audit, valuation


class ActionError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _evidence(case_id, kind, label, data, version, created_by, url=None):
    eid = next_id("EV")
    execute("INSERT INTO evidence(id, return_id, kind, label, url, data, version, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (eid, case_id, kind, label, url, J(data or {}), version, created_by))
    return eid


def create_return(body: dict, *, is_seed=False, is_validation=False, scenario_id=None, created_by="store_associate", created_at=None) -> str:
    order = q1("SELECT * FROM orders WHERE id=%s", (body["order_id"],))
    if not order:
        raise ActionError(404, f"Order {body['order_id']} not found")
    line = q1("SELECT * FROM order_lines WHERE id=%s AND order_id=%s", (body["line_id"], body["order_id"]))
    if not line:
        raise ActionError(404, f"Line {body['line_id']} not found on order {body['order_id']}")
    n = q1("SELECT nextval('return_seq') AS n")["n"]
    case_id = f"RC-2026-{n:06d}"
    channel = body.get("channel") or order["channel"]
    store_id = body.get("store_id") or order["store_id"]
    ts = created_at or now()
    execute("""INSERT INTO returns(id, created_at, updated_at, status, channel, customer_id, order_id, line_id, sku, store_id, reason_code, reason_text,
               notes, checklist, declarations, scenario_id, is_seed, is_validation, disputed)
               VALUES (%s,%s,%s,'registered',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (case_id, ts, ts, channel, order["customer_id"], order["id"], line["id"], line["sku"], store_id, body["reason_code"],
             body.get("reason_text", ""), body.get("notes", ""), J(body.get("checklist") or {}), J(body.get("declarations") or {}),
             scenario_id, is_seed, is_validation, bool((body.get("declarations") or {}).get("disputed"))))
    if body.get("checklist"):
        _evidence(case_id, "checklist", "Intake checklist", body["checklist"], 1, created_by)
    if body.get("notes"):
        _evidence(case_id, "note", "Associate notes", {"text": body["notes"]}, 1, created_by)
    for p in body.get("photos") or []:
        _evidence(case_id, "photo", p.get("label", "Photo"), {"findings": p.get("findings") or []}, 1, created_by, p.get("url"))
    if body.get("declarations"):
        _evidence(case_id, "declaration", "Customer declarations", body["declarations"], 1, "customer")
    audit.log(case_id, created_by, "human", "case_registered", {"order_id": order["id"], "line_id": line["id"], "reason_code": body["reason_code"], "channel": channel})
    return case_id


def add_photo(case_id: str, label: str, url: str, findings: list[str], created_by="store_associate") -> dict:
    r = q1("SELECT case_version FROM returns WHERE id=%s", (case_id,))
    if not r:
        raise ActionError(404, "Case not found")
    version = _bump_version(case_id, f"Photo added: {label}")
    eid = _evidence(case_id, "photo", label, {"findings": findings}, version, created_by, url)
    return q1("SELECT id, kind, label, url, data, version, created_by, created_at FROM evidence WHERE id=%s", (eid,))


def _bump_version(case_id: str, why: str) -> int:
    """New evidence: case_version +1, open approvals/tasks invalidated, status back to registered."""
    r = q1("UPDATE returns SET case_version=case_version+1, status='registered', updated_at=now() WHERE id=%s RETURNING case_version", (case_id,))
    version = r["case_version"]
    inval = q("UPDATE approvals SET valid=false WHERE return_id=%s AND valid AND case_version < %s RETURNING id", (case_id, version))
    tasks = q("DELETE FROM human_tasks WHERE return_id=%s AND status='open' RETURNING id", (case_id,))
    audit.log(case_id, "orchestrator", "system", "evidence_added", {"reason": why, "case_version": version,
              "approvals_invalidated": [a["id"] for a in inval], "tasks_invalidated": [t["id"] for t in tasks]})
    return version


def add_evidence(case_id: str, body: dict, created_by="store_associate") -> None:
    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    if not r:
        raise ActionError(404, "Case not found")
    if r["status"] in ("completed", "executing"):
        raise ActionError(409, f"Case is {r['status']}; evidence can no longer change the disposition")
    version = _bump_version(case_id, f"{body['kind']}: {body.get('label', '')}")
    data = body.get("data") or {}
    _evidence(case_id, body["kind"], body.get("label", body["kind"]), data, version, created_by, body.get("url"))
    if body["kind"] == "checklist":
        execute("UPDATE returns SET checklist = checklist || %s WHERE id=%s", (J(data), case_id))
    elif body["kind"] == "note":
        execute("UPDATE returns SET notes = trim(notes || ' ' || %s) WHERE id=%s", (data.get("text", ""), case_id))
    elif body["kind"] == "declaration":
        execute("UPDATE returns SET declarations = declarations || %s WHERE id=%s", (J(data), case_id))


def dispute(case_id: str, reason: str, actor="customer") -> None:
    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    if not r:
        raise ActionError(404, "Case not found")
    router = {"path": "specialist", "rule_id": "RR-01", "reasons": ["Customer dispute -> specialist path (customer service)", reason]}
    execute("UPDATE returns SET disputed=true, path='specialist', router=%s, updated_at=now() WHERE id=%s", (J(router), case_id))
    _evidence(case_id, "declaration", "Customer dispute", {"disputed": True, "reason": reason}, r["case_version"], actor)
    audit.log(case_id, actor, "human", "dispute_raised", {"reason": reason})
    f = build_facts(case_id)
    workflow.upsert_refund(case_id, f)
    if not q1("SELECT 1 AS x FROM human_tasks WHERE return_id=%s AND checkpoint='HC-DISPUTE' AND status='open'", (case_id,)):
        workflow.create_task(case_id, r["case_version"], {"checkpoint": "HC-DISPUTE", "role": "customer_service",
                                                         "reason": f"Customer dispute: {reason}"})
    workflow.set_status(case_id, "awaiting_approval")


def decide(task_id: str, body: dict, *, force_fallback=False, approved_at=None) -> str:
    t = q1("SELECT * FROM human_tasks WHERE id=%s", (task_id,))
    if not t:
        raise ActionError(404, "Task not found")
    if t["status"] != "open":
        raise ActionError(409, "Task already decided")
    case_id = t["return_id"]
    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    if t["case_version"] != r["case_version"]:
        raise ActionError(409, "Task is bound to an older case version; re-run the assessment")
    decision = body["decision"]
    route = body.get("route")
    safety = r["safety"] or {"blocked_routes": [], "required_checks": [], "rules_applied": [], "quarantine": False}
    if route and route in safety["blocked_routes"]:
        audit.log(case_id, body.get("approver", "unknown"), "human", "blocked_route_rejected", {"route": route, "task_id": task_id})
        raise ActionError(409, f"Route '{route}' is blocked by the safety gate ({', '.join(x['id'] for x in safety['rules_applied'])}) and cannot be approved")

    test = body.get("test_result")
    if test is not None:
        _evidence(case_id, "test_result", f"{t['checkpoint']} test result", test, r["case_version"], body.get("approver", "specialist"))
        audit.log(case_id, body.get("approver", "specialist"), "human", "test_recorded", test)
        if test.get("passed") is False:
            # A failed specialist test blocks resale and repair; re-rank the remaining routes.
            safety["blocked_routes"] = sorted(set(safety["blocked_routes"]) | {"resale", "repair"}, key=valuation.ROUTES.index)
            safety["rules_applied"].append({"id": "SG-TEST-01", "text": "Specialist test failed: resale and repair blocked", "version": "v2.3"})
            execute("UPDATE returns SET safety=%s WHERE id=%s", (J(safety), case_id))
            execute("UPDATE route_valuations SET eligible=false, blocked_reason='Blocked: specialist test failed', rank=NULL WHERE return_id=%s AND route IN ('resale','repair')", (case_id,))
            remaining = q("SELECT route, net_value FROM route_valuations WHERE return_id=%s AND eligible ORDER BY net_value DESC", (case_id,))
            for i, v in enumerate(remaining, 1):
                execute("UPDATE route_valuations SET rank=%s WHERE return_id=%s AND route=%s", (i, case_id, v["route"]))
            if r["proposed_route"] in ("resale", "repair"):
                new = remaining[0]["route"] if remaining else "recycle"
                rec = dict(r["recommendation"] or {})
                rec.update({"route": new, "rationale": f"Specialist test failed; next best eligible route is {new.replace('_', ' ')}.",
                            "location": workflow.orchestrator.location(new, build_facts(case_id))})
                execute("UPDATE returns SET proposed_route=%s, recommendation=%s WHERE id=%s", (new, J(rec), case_id))
                audit.log(case_id, "orchestrator", "agent", "recommendation_revised", {"from": r["proposed_route"], "to": new})
                r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
                if route in ("resale", "repair"):
                    raise ActionError(409, f"Route '{route}' is blocked after the failed test")

    if body.get("grade") and decision in ("approve", "amend"):
        execute("UPDATE returns SET grade=%s WHERE id=%s", (body["grade"], case_id))
    proposed = r["proposed_route"]
    overrode = decision == "reject" or bool(route and route != proposed) or bool(body.get("grade") and body["grade"] != r["grade"])
    aid = next_id("APR")
    execute("""INSERT INTO approvals(id, return_id, task_id, checkpoint, role, approver, decision, route, grade, reason, ai_proposed_route, overrode_ai,
               case_version, test_result, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (aid, case_id, task_id, t["checkpoint"], body.get("role") or t["role"], body.get("approver", "unknown"), decision, route,
             body.get("grade"), body.get("reason", ""), proposed, overrode, r["case_version"], J(test) if test is not None else None, approved_at or now()))
    execute("UPDATE human_tasks SET status='done' WHERE id=%s", (task_id,))
    audit.log(case_id, body.get("approver", "unknown"), "human", "decision_recorded",
              {"approval_id": aid, "task_id": task_id, "checkpoint": t["checkpoint"], "decision": decision, "route": route,
               "ai_proposed_route": proposed, "overrode_ai": overrode, "case_version": r["case_version"]})

    if t["checkpoint"] == "HC-DISPUTE" and decision != "reject":
        execute("UPDATE returns SET disputed=false WHERE id=%s", (case_id,))
        workflow.upsert_refund(case_id, build_facts(case_id))
        execute("UPDATE returns SET disputed=true WHERE id=%s", (case_id,))  # keep the dispute flag for reporting
        execute("UPDATE refund_cases SET note = note || ' Dispute resolved by customer service.' WHERE return_id=%s", (case_id,))

    if decision == "reject":
        workflow.set_status(case_id, "on_hold")
        return case_id

    open_left = q1("SELECT count(*)::int AS n FROM human_tasks WHERE return_id=%s AND status='open'", (case_id,))["n"]
    if open_left == 0:
        rejected = q1("SELECT count(*)::int AS n FROM approvals WHERE return_id=%s AND valid AND case_version=%s AND decision='reject'",
                      (case_id, r["case_version"]))["n"]
        if rejected:
            return case_id
        chosen = q1("""SELECT route FROM approvals WHERE return_id=%s AND valid AND case_version=%s AND route IS NOT NULL
                       ORDER BY created_at DESC LIMIT 1""", (case_id, r["case_version"]))
        r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
        final = (chosen or {}).get("route") or r["proposed_route"]
        if not final:
            workflow.set_status(case_id, "on_hold")
            return case_id
        if final in (r["safety"] or {}).get("blocked_routes", []):
            raise ActionError(409, f"Route '{final}' is blocked by the safety gate")
        workflow.set_status(case_id, "approved")
        workflow.drain(workflow.finalize(case_id, final, force_fallback=force_fallback))
    else:
        workflow.set_status(case_id, "awaiting_approval")
    return case_id


def case_or_404(case_id: str) -> dict:
    c = get_case(case_id)
    if not c:
        raise ActionError(404, "Case not found")
    return c
