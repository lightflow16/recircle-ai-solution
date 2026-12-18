"""Recovery Routing Agent: prepares and coordinates the approved route through the
simulated enterprise adapters. It only acts on an approved route."""
from ..services import adapters
from .base import AgentResult, invoke

AGENT_ID = "recovery_routing"
TITLE = "Recovery Routing Agent"


def guard(raw: dict, fb: dict) -> dict:
    out = dict(fb)  # route and actions come from the approval and the adapter allowlist
    if isinstance(raw.get("handoff_note"), str):
        out["handoff_note"] = raw["handoff_note"][:400]
    return out


def run(case_id: str, route: str, location: str, f: dict, force_fallback=False) -> AgentResult:
    actions = adapters.plan(route, case_id, location)
    fb = {"route": route, "actions": actions,
          "handoff_note": f"Approved route {route.replace('_', ' ')} to {location}; {len(actions)} system actions queued (simulated)."}
    out, meta = invoke(AGENT_ID, {"route": route, "location": location, "product": f["product"]["name"], "actions": actions},
                       fb, guard, force_fallback)
    summary = f"Executed {route.replace('_', ' ')}: " + ", ".join(a["reference"] for a in out["actions"]) + " (simulated)."
    return AgentResult(out, summary, meta)
