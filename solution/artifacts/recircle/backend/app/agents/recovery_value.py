"""Recovery Value Agent: compares eligible resale, repair, supplier-return and recycling
economics. Every number comes from the deterministic calculator; the agent explains."""
from .base import AgentResult, invoke

AGENT_ID = "recovery_value"
TITLE = "Recovery Value Agent"


def fallback(valuations: list[dict]) -> dict:
    ranked = sorted([v for v in valuations if v["eligible"]], key=lambda v: v["rank"])
    best = ranked[0]
    expl = f"{best['route'].replace('_', ' ').capitalize()} gives the highest net recovery (INR {best['net_value']:,}: {best['workings']})."
    if len(ranked) > 1:
        nxt = ranked[1]
        expl += f" Next best is {nxt['route'].replace('_', ' ')} at INR {nxt['net_value']:,}, a difference of INR {best['net_value'] - nxt['net_value']:,}."
    blocked = [v["route"].replace("_", " ") for v in valuations if not v["eligible"]]
    if blocked:
        expl += " Not eligible: " + ", ".join(blocked) + "."
    return {"valuations": valuations, "best_route": best["route"], "explanation": expl}


def guard(raw: dict, fb: dict) -> dict:
    out = dict(fb)
    if isinstance(raw.get("explanation"), str) and raw["explanation"].strip():
        out["explanation"] = raw["explanation"].strip()[:700]
    return out


def run(f: dict, valuations: list[dict], force_fallback=False) -> AgentResult:
    payload = {"product": f["product"]["name"], "price": f["product"]["price"], "grade": f["grade"], "valuations": valuations}
    out, meta = invoke(AGENT_ID, payload, fallback(valuations), guard, force_fallback)
    best = next(v for v in valuations if v["route"] == out["best_route"])
    summary = f"Best route {out['best_route'].replace('_', ' ')}: net INR {best['net_value']:,} ({best['workings']})."
    return AgentResult(out, summary, meta)
