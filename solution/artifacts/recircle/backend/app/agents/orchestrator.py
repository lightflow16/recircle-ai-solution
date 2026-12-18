"""Returns Orchestrator Agent: combines specialist outputs into one recommendation, decides
which human checkpoints apply and the next case status. It proposes; people decide.

Checkpoints (contract):
  HC-CONDITION   confidence < 0.80 or evidence conflict           -> returns_assessor
  HC-SAFETY      any mandatory physical / functional / hygiene check -> product_safety
  HC-DISPOSITION non-standard path, disposal of positive-value item, price > INR 5,000 -> merchandising / returns_operations
  HC-DISPUTE     customer dispute                                  -> customer_service
Delegated authority DA-01: standard path, complete evidence, confidence >= 0.80, no required checks, route resale.
"""
from .base import AgentResult, invoke

AGENT_ID = "orchestrator"
TITLE = "Returns Orchestrator Agent"
ROLE = {"HC-CONDITION": "returns_assessor", "HC-SAFETY": "product_safety", "HC-DISPUTE": "customer_service"}


def location(route: str, f: dict) -> str:
    if route == "resale":
        return "E-commerce fulfilment (ECOM)" if f["channel"] == "ecommerce" else f"{f['store']['name']} resale stock"
    if route == "repair":
        return "Central returns centre RC-CHN, repair bench"
    if route == "supplier_return":
        return f"{f['supplier']['name']} (RTV)"
    return "Approved recycling partner via RC-CHN"


def checkpoints(f: dict, route: str | None, insp: dict, safety: dict, valuations: list[dict]) -> list[dict]:
    cps = []
    if f.get("disputed"):
        cps.append({"checkpoint": "HC-DISPUTE", "reason": "Customer disputes the assessment or refund outcome"})
    if safety["required_checks"]:
        cps.append({"checkpoint": "HC-SAFETY", "reason": "Mandatory check: " + ", ".join(c.replace("_", " ") for c in safety["required_checks"])})
    if insp["confidence"] < 0.80 or insp["conflicts"]:
        why = f"Condition confidence {insp['confidence']:.2f}" if insp["confidence"] < 0.80 else ""
        if insp["conflicts"]:
            why = (why + "; " if why else "") + insp["conflicts"][0]
        cps.append({"checkpoint": "HC-CONDITION", "reason": why})
    disp = []
    if f["path"] != "standard":
        disp.append(f"{f['path']} path final route")
    if route == "recycle" and any(v["eligible"] and v["route"] != "recycle" and v["net_value"] > 0 for v in valuations):
        disp.append("disposal of an item with positive recovery value")
    if f["product"]["price"] > 5000:
        disp.append(f"value INR {f['product']['price']:,} above 5,000")
    if disp:
        role = "merchandising" if route in ("resale", "repair") else "returns_operations"
        cps.append({"checkpoint": "HC-DISPOSITION", "reason": "Approve " + "; ".join(disp), "role": role})
    for c in cps:
        c.setdefault("role", ROLE.get(c["checkpoint"], "returns_operations"))
    return cps


def fallback(f: dict, insp: dict, safety: dict, valuations: list[dict]) -> dict:
    if f["router"]["rule_id"] == "RR-04":
        return {"recommendation": None, "checkpoints": [{"checkpoint": "HC-DISPOSITION", "role": "returns_operations",
                "reason": "No approved policy covers this return; hold for returns operations (POL-GEN-004)"}], "next_status": "on_hold"}
    if insp["missing_evidence"]:
        return {"recommendation": None, "checkpoints": [], "next_status": "awaiting_evidence"}
    eligible = sorted([v for v in valuations if v["eligible"]], key=lambda v: v["rank"])
    best = eligible[0]
    margin = (best["net_value"] - eligible[1]["net_value"]) if len(eligible) > 1 else best["net_value"]
    conf = round(min(0.95, insp["confidence"] * (0.9 if margin < 300 else 1.0)), 2)
    rationale = f"{best['route'].replace('_', ' ').capitalize()} is the highest-value eligible route (net INR {best['net_value']:,})"
    if safety["blocked_routes"]:
        rationale += "; " + ", ".join(r.replace("_", " ") for r in safety["blocked_routes"]) + " blocked by safety gate"
    rationale += f"; grade {insp['grade']} at {insp['confidence']:.2f} confidence."
    rec = {"route": best["route"], "location": location(best["route"], f), "rationale": rationale, "confidence": conf}
    cps = checkpoints(f, best["route"], insp, safety, valuations)
    auto = (not cps and f["path"] == "standard" and best["route"] == "resale" and insp["confidence"] >= 0.80
            and not safety["required_checks"] and not insp["missing_evidence"])
    return {"recommendation": rec, "checkpoints": cps, "next_status": "approved" if auto else "awaiting_approval",
            "auto_approved": auto, "delegated_authority": "DA-01" if auto else None}


def make_guard(f, insp, safety, valuations):
    def guard(raw: dict, fb: dict) -> dict:
        if not fb["recommendation"]:
            return fb
        out = {**fb, "recommendation": dict(fb["recommendation"])}
        rec = raw.get("recommendation") or {}
        eligible = {v["route"] for v in valuations if v["eligible"]}
        # The model may propose another eligible route on non-standard paths; never a blocked one.
        if f["path"] != "standard" and rec.get("route") in eligible and rec["route"] != fb["recommendation"]["route"]:
            out["recommendation"]["route"] = rec["route"]
            out["recommendation"]["location"] = location(rec["route"], f)
            out["checkpoints"] = checkpoints(f, rec["route"], insp, safety, valuations)
            out["next_status"], out["auto_approved"], out["delegated_authority"] = "awaiting_approval", False, None
        if isinstance(rec.get("rationale"), str) and rec["rationale"].strip():
            out["recommendation"]["rationale"] = rec["rationale"].strip()[:600]
        try:
            out["recommendation"]["confidence"] = round(min(fb["recommendation"]["confidence"], float(rec.get("confidence"))), 2)
        except (TypeError, ValueError):
            pass
        return out
    return guard


def run(f: dict, insp: dict, safety: dict, valuations: list[dict], force_fallback=False) -> AgentResult:
    fb = fallback(f, insp, safety, valuations)
    payload = {"path": f["path"], "router": f["router"], "inspection": insp, "safety": {k: safety[k] for k in ("blocked_routes", "required_checks", "quarantine")},
               "valuations": [{k: v[k] for k in ("route", "eligible", "net_value", "workings", "rank")} for v in valuations],
               "price": f["product"]["price"], "disputed": f.get("disputed", False)}
    out, meta = invoke(AGENT_ID, payload, fb, make_guard(f, insp, safety, valuations), force_fallback)
    out["checkpoints_detail"] = out["checkpoints"]
    out["checkpoints"] = [c["checkpoint"] for c in out["checkpoints_detail"]]
    rec = out["recommendation"]
    if out["next_status"] == "awaiting_evidence":
        summary = "Paused: mandatory evidence missing; evidence request prepared. No disposition proposed."
    elif out["next_status"] == "on_hold":
        summary = "On hold: no approved policy; referred to returns operations."
    elif out.get("auto_approved"):
        summary = f"Proposes {rec['route']} at {rec['location']}; auto-approved under delegated authority DA-01."
    else:
        summary = f"Proposes {rec['route'].replace('_', ' ')} ({int(rec['confidence'] * 100)}%); checkpoints: {', '.join(out['checkpoints'])}."
    return AgentResult(out, summary, meta)
