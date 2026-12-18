"""Deterministic refund policy service. Refund depends only on order data and the return
window (POL-REF-001/002). No agent may set, change or withhold it."""
from ..reference import RETURN_WINDOW_DAYS


def evaluate(category: str, unit_price: int, qty: int, days_since_purchase: int, disputed: bool) -> dict:
    window = RETURN_WINDOW_DAYS[category]
    amount = unit_price * qty
    if disputed:
        return {"amount": amount, "status": "referred_to_customer_service", "policy_ref": "POL-GEN-008",
                "decided_by": "refund_policy", "note": "Dispute open: refund decision with customer service."}
    if days_since_purchase <= window:
        return {"amount": amount, "status": "eligible", "policy_ref": "POL-REF-002",
                "decided_by": "refund_policy", "note": f"Within {window}-day {category.replace('_', ' ')} window (day {days_since_purchase})."}
    return {"amount": amount, "status": "referred_to_customer_service", "policy_ref": "POL-REF-002",
            "decided_by": "refund_policy", "note": f"Outside {window}-day window (day {days_since_purchase}); referred to customer service."}
