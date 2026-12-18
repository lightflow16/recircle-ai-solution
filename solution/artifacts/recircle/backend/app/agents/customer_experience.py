"""Customer Experience Agent: drafts authorised customer communications (evidence requests,
progress updates, completion with refund status). It reports the refund status set by the
refund policy service and never promises anything beyond it."""
from .base import AgentResult, as_list, invoke

AGENT_ID = "customer_experience"
TITLE = "Customer Experience Agent"

REFUND_LINES = {
    "eligible": "Your refund of INR {amount:,} is approved under our returns policy and will be issued to your original payment method once your return is closed.",
    "issued": "Your refund of INR {amount:,} has been issued to your original payment method. UPI and wallet refunds usually arrive within 2 working days; cards within 5 to 7 working days.",
    "referred_to_customer_service": "A member of our customer service team will contact you about your refund.",
    "pending_policy_check": "We are confirming your refund under our returns policy.",
}


def fallback(kind: str, f: dict, refund: dict, evidence_request: str | None, route: str | None) -> dict:
    first = f["customer"]["name"].split()[0]
    product = f["product"]["name"]
    refund_line = REFUND_LINES[refund["status"]].format(amount=refund["amount"])
    if kind == "evidence_request":
        subject = f"Action needed: more details for your {product} return"
        body = f"Hello {first},\n\nThank you for your return. To complete our assessment we need a little more information. {evidence_request or ''}\n\nYou can reply to this message or upload photos in your order page.\n\nReCircle Returns Team"
        channel, cited = "email", ["missing_evidence"]
    elif kind == "status_update":
        subject = f"Your {product} return is being reviewed"
        body = f"Hello {first},\n\nWe have received your {product}. A specialist is reviewing it before we confirm the next step. {refund_line}\n\nReCircle Returns Team"
        channel, cited = "sms", ["case_status", "refund_policy"]
    else:
        subject = f"Your {product} return is complete"
        body = f"Hello {first},\n\nYour return has been processed. {refund_line}\n\nThank you for helping us give products a second life.\n\nReCircle Returns Team"
        channel, cited = "email", ["approval", "refund_policy", f"route:{route}"]
    return {"message": {"subject": subject, "body": body, "channel": channel}, "evidence_cited": cited}


def guard(raw: dict, fb: dict) -> dict:
    out = {"message": dict(fb["message"]), "evidence_cited": fb["evidence_cited"]}
    msg = raw.get("message") or {}
    if isinstance(msg.get("subject"), str) and isinstance(msg.get("body"), str) and msg["body"].strip():
        out["message"]["subject"] = msg["subject"][:120]
        out["message"]["body"] = msg["body"][:1500]
    out["evidence_cited"] = list(dict.fromkeys(fb["evidence_cited"] + as_list(raw.get("evidence_cited"))))
    return out


def run(kind: str, f: dict, refund: dict, evidence_request: str | None = None, route: str | None = None, force_fallback=False) -> AgentResult:
    fb = fallback(kind, f, refund, evidence_request, route)
    payload = {"message_type": kind, "customer_first_name": f["customer"]["name"].split()[0], "product": f["product"]["name"],
               "refund": {"status": refund["status"], "amount": refund["amount"]}, "evidence_request": evidence_request,
               "route": route, "rule": "Do not promise refunds, timelines or outcomes beyond the refund status given."}
    out, meta = invoke(AGENT_ID, payload, fb, guard, force_fallback)
    summary = f"Drafted {out['message']['channel']} to customer: \"{out['message']['subject']}\"."
    return AgentResult(out, summary, meta)
