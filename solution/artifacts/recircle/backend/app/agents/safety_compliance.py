"""Safety & Compliance Agent: retrieves the product-specific rules applied by the
deterministic safety gate and explains them. It cannot unblock a route or certify safety."""
from .base import AgentResult, invoke

AGENT_ID = "safety_compliance"
TITLE = "Safety & Compliance Agent"

CHECK_LABELS = {
    "functional_electrical_test": "functional and electrical test",
    "hygiene_inspection": "hygiene inspection",
    "cleaning_hygiene_check": "cleaning and hygiene check",
    "electrical_safety_check": "electrical safety check",
    "structural_check": "structural check",
    "recall_quarantine_check": "recall quarantine check",
    "ewaste_quarantine_check": "e-waste quarantine check",
    "supplier_quality_report": "supplier quality report",
}


def fallback(f: dict, gate: dict) -> dict:
    out = dict(gate)
    if gate["rules_applied"]:
        out["explanation"] = "Rules applied: " + "; ".join(r["text"] for r in gate["rules_applied"]) + "."
    else:
        out["explanation"] = "No category safety restriction applies; standard handling."
    return out


def guard(raw: dict, fb: dict) -> dict:
    out = dict(fb)  # blocked routes, checks, rules and quarantine are owned by the safety gate
    if isinstance(raw.get("explanation"), str) and raw["explanation"].strip():
        out["explanation"] = raw["explanation"].strip()[:600]
    return out


def run(f: dict, gate: dict, policies: list[dict], force_fallback=False) -> AgentResult:
    payload = {"category": f["category"], "product": f["product"]["name"], "subcategory": f["product"]["subcategory"],
               "checklist": f["checklist"], "safety_gate": gate,
               "retrieved_policies": [{"id": p["id"], "text": p["text"]} for p in policies]}
    out, meta = invoke(AGENT_ID, payload, fallback(f, gate), guard, force_fallback)
    out["policy_refs"] = [p["id"] for p in policies]
    parts = []
    if out["blocked_routes"]:
        parts.append("Blocked: " + ", ".join(r.replace("_", " ") for r in out["blocked_routes"]))
    if out["required_checks"]:
        parts.append("Required: " + ", ".join(CHECK_LABELS.get(c, c) for c in out["required_checks"]))
    if out["quarantine"]:
        parts.append("Quarantine")
    summary = (". ".join(parts) or "No blocking rule; no mandatory physical check") + \
        f" ({', '.join(r['id'] for r in out['rules_applied']) or 'no rules triggered'})."
    return AgentResult(out, summary, meta)
