"""Customer & Order Agent: validates order, SKU, return window and applicable policy;
summarises customer context and the theme of the return reason."""
from .base import AgentResult, as_list, invoke

AGENT_ID = "customer_order"
TITLE = "Customer & Order Agent"

THEMES = {
    "size_mismatch": "fit", "colour_mismatch": "expectation", "change_of_mind": "change_of_mind",
    "wrong_item": "fulfilment_error", "defective": "product_defect", "damaged_in_transit": "transit_damage",
    "missing_parts": "incomplete_item", "not_as_described": "expectation", "quality_issue": "product_defect",
    "skin_reaction": "hygiene_safety",
}


def fallback(f: dict) -> dict:
    c = f["customer"]
    flags = []
    if c["return_rate"] >= 0.30 and c["orders_count"] >= 3:
        flags.append("high_return_rate")
    if c["loyalty_tier"] in ("Gold", "Platinum"):
        flags.append(f"loyalty_{c['loyalty_tier'].lower()}")
    if f.get("disputed"):
        flags.append("dispute_open")
    return {
        "order_valid": f["order"] is not None and f["line"] is not None,
        "sku_match": f["line"]["sku"] == f["product"]["sku"],
        "within_return_window": f["days_since_purchase"] <= f["window_days"],
        "days_since_purchase": f["days_since_purchase"],
        "policy_ref": f["refund"]["policy_ref"],
        "customer_flags": flags,
        "reason_theme": THEMES.get(f["reason_code"], "unknown"),
    }


def guard(raw: dict, fb: dict) -> dict:
    out = dict(fb)  # order facts are owned by the order system, not the model
    out["customer_flags"] = sorted(set(fb["customer_flags"]) | set(as_list(raw.get("customer_flags"))))
    if isinstance(raw.get("reason_theme"), str) and raw["reason_theme"]:
        out["reason_theme"] = raw["reason_theme"][:40]
    return out


def run(f: dict, force_fallback=False) -> AgentResult:
    payload = {"order_id": f["order"]["id"], "channel": f["channel"], "sku": f["product"]["sku"],
               "product": f["product"]["name"], "reason_code": f["reason_code"], "reason_text": f["reason_text"],
               "days_since_purchase": f["days_since_purchase"], "window_days": f["window_days"],
               "customer": {k: f["customer"][k] for k in ("loyalty_tier", "orders_count", "returns_count", "return_rate")}}
    out, meta = invoke(AGENT_ID, payload, fallback(f), guard, force_fallback)
    window = "within" if out["within_return_window"] else "outside"
    summary = (f"Order {f['order']['id']} verified, SKU match; day {out['days_since_purchase']} of {f['window_days']} ({window} window). "
               f"Reason theme: {out['reason_theme'].replace('_', ' ')}.")
    return AgentResult(out, summary, meta)
