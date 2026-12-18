"""Case repository: read models (contract JSON shapes) and case facts for the workflow."""
from __future__ import annotations

from datetime import datetime, timezone

from .db import q, q1
from .reference import CHECKLISTS, RETURN_WINDOW_DAYS

CUSTOMER_SQL = """
SELECT c.id, c.name, c.email, c.phone, c.city, c.loyalty_tier, c.joined_at,
       COALESCE(o.cnt,0)::int AS orders_count, COALESCE(r.cnt,0)::int AS returns_count,
       COALESCE(o.ltv,0)::int AS lifetime_value, COALESCE(l.units,0)::int AS units
FROM customers c
LEFT JOIN (SELECT customer_id, count(*) cnt, sum(total) ltv FROM orders GROUP BY 1) o ON o.customer_id=c.id
LEFT JOIN (SELECT customer_id, count(*) cnt FROM returns WHERE NOT is_validation GROUP BY 1) r ON r.customer_id=c.id
LEFT JOIN (SELECT o.customer_id, sum(l.qty) units FROM order_lines l JOIN orders o ON o.id=l.order_id GROUP BY 1) l ON l.customer_id=c.id
"""

PRODUCT_SQL = """
SELECT p.sku, p.name, p.category, p.subcategory, p.brand, p.price, p.unit_cost, p.supplier_id, s.name AS supplier_name,
       p.is_premium, p.hygiene_sensitive, p.requires_functional_test, p.has_battery, p.warranty_months, p.description
FROM products p JOIN suppliers s ON s.id=p.supplier_id
"""

SUMMARY_SQL = """
SELECT r.id, r.created_at, r.updated_at, r.status, r.path, r.channel, r.customer_id, c.name AS customer_name,
       r.sku, p.name AS product_name, p.category, p.price, r.store_id, s.name AS store_name,
       r.reason_code, r.reason_text, r.grade, r.confidence, r.proposed_route, r.final_route,
       COALESCE(rf.status,'pending_policy_check') AS refund_status,
       (SELECT count(*) FROM human_tasks t WHERE t.return_id=r.id AND t.status='open')::int AS open_tasks,
       r.case_version, r.disputed, r.scenario_id
FROM returns r JOIN customers c ON c.id=r.customer_id JOIN products p ON p.sku=r.sku
JOIN stores s ON s.id=r.store_id LEFT JOIN refund_cases rf ON rf.return_id=r.id
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


def customer_row(r: dict) -> dict:
    units = r.pop("units", 0) or 0
    r["return_rate"] = round(r["returns_count"] / units, 3) if units else 0.0
    return r


def get_customer(cid: str) -> dict | None:
    r = q1(CUSTOMER_SQL + " WHERE c.id=%s", (cid,))
    return customer_row(r) if r else None


def list_customers(qs: str = "", limit: int = 50) -> list[dict]:
    like = f"%{qs.lower()}%"
    rows = q(CUSTOMER_SQL + " WHERE lower(c.name) LIKE %s OR lower(c.id) LIKE %s OR lower(c.email) LIKE %s OR c.phone LIKE %s ORDER BY c.id LIMIT %s",
             (like, like, like, like, limit))
    return [customer_row(r) for r in rows]


def product_row(r: dict) -> dict:
    r["image"] = f"/api/media/products/{r['sku']}.svg"
    return r


def get_product(sku: str) -> dict | None:
    r = q1(PRODUCT_SQL + " WHERE p.sku=%s", (sku,))
    return product_row(r) if r else None


def list_products(category: str | None = None, qs: str = "", limit: int = 100) -> list[dict]:
    like = f"%{qs.lower()}%"
    rows = q(PRODUCT_SQL + " WHERE (%s::text IS NULL OR p.category=%s) AND (lower(p.name) LIKE %s OR lower(p.sku) LIKE %s OR lower(p.subcategory) LIKE %s) ORDER BY p.sku LIMIT %s",
             (category, category, like, like, like, limit))
    return [product_row(r) for r in rows]


def get_orders(where: str, params: tuple, limit: int = 50) -> list[dict]:
    orders = q(f"""SELECT o.id, o.customer_id, o.store_id, s.name AS store_name, o.channel, o.order_date, o.total, o.payment_method
                   FROM orders o JOIN stores s ON s.id=o.store_id JOIN customers c ON c.id=o.customer_id
                   WHERE {where} ORDER BY o.order_date DESC LIMIT %s""", (*params, limit))
    if not orders:
        return []
    ids = [o["id"] for o in orders]
    lines = q("""SELECT l.id, l.order_id, l.sku, p.name AS product_name, p.category, l.qty, l.unit_price, l.returnable,
                        (SELECT r.id FROM returns r WHERE r.line_id=l.id AND NOT r.is_validation ORDER BY r.created_at DESC LIMIT 1) AS return_id
                 FROM order_lines l JOIN products p ON p.sku=l.sku WHERE l.order_id = ANY(%s) ORDER BY l.id""", (ids,))
    by = {}
    for ln in lines:
        by.setdefault(ln.pop("order_id"), []).append(ln)
    for o in orders:
        o["lines"] = by.get(o["id"], [])
        returned = sum(1 for ln in o["lines"] if ln["return_id"])
        o["status"] = "completed" if returned == 0 else ("returned" if returned == len(o["lines"]) else "partially_returned")
    return orders


def get_order(oid: str) -> dict | None:
    rows = get_orders("o.id=%s", (oid,), 1)
    return rows[0] if rows else None


def get_store(sid: str) -> dict:
    return q1("SELECT id, name, city, region, type FROM stores WHERE id=%s", (sid,))


def list_summaries(where: str = "TRUE", params: tuple = (), limit: int = 100) -> list[dict]:
    return q(SUMMARY_SQL + f" WHERE NOT r.is_validation AND {where} ORDER BY r.created_at DESC LIMIT %s", (*params, limit))


def summary(case_id: str) -> dict | None:
    return q1(SUMMARY_SQL + " WHERE r.id=%s", (case_id,))


def task_rows(where: str, params: tuple, include_validation: bool = False) -> list[dict]:
    return q(f"""SELECT t.id, t.return_id, t.checkpoint, t.role, t.title, t.reason, t.status, t.created_at, t.due_at, t.case_version,
                        p.name AS product_name, p.category, r.path, r.proposed_route, r.grade, r.confidence
                 FROM human_tasks t JOIN returns r ON r.id=t.return_id JOIN products p ON p.sku=r.sku
                 WHERE ({include_validation} OR NOT r.is_validation) AND {where} ORDER BY t.created_at""", params)


def get_case(case_id: str) -> dict | None:
    s = summary(case_id)
    if not s:
        return None
    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    case = dict(s)
    case["customer"] = get_customer(r["customer_id"])
    case["order"] = get_order(r["order_id"])
    case["product"] = get_product(r["sku"])
    case["store"] = get_store(r["store_id"])
    case["order_id"], case["line_id"] = r["order_id"], r["line_id"]
    case["notes"], case["checklist"], case["declarations"] = r["notes"], r["checklist"], r["declarations"]
    case["evidence"] = q("SELECT id, kind, label, url, data, version, created_by, created_at FROM evidence WHERE return_id=%s ORDER BY created_at, id", (case_id,))
    case["evidence_complete"], case["missing_evidence"] = r["evidence_complete"], r["missing_evidence"]
    case["router"] = r["router"]
    case["safety"] = r["safety"]
    case["valuations"] = q("""SELECT route, eligible, blocked_reason, gross_value, repair_cost, handling_cost, logistics_cost, supplier_credit,
                                     net_value, carbon_saved_kg, workings, rank FROM route_valuations WHERE return_id=%s
                              ORDER BY rank NULLS LAST, route""", (case_id,))
    case["recommendation"] = r["recommendation"]
    case["agent_runs"] = q("""SELECT id, agent, step, title, summary, output, mode, model, tokens_in, tokens_out, latency_ms, cost_usd, started_at, case_version
                              FROM agent_runs WHERE return_id=%s AND case_version=%s ORDER BY step, started_at""", (case_id, r["case_version"]))
    case["tasks"] = task_rows("t.return_id=%s", (case_id,), True)
    case["approvals"] = q("""SELECT id, task_id, checkpoint, role, approver, decision, route, grade, reason, ai_proposed_route, overrode_ai,
                                    case_version, valid, test_result, created_at FROM approvals WHERE return_id=%s ORDER BY created_at""", (case_id,))
    case["refund"] = q1("SELECT id, amount, status, policy_ref, decided_by, note FROM refund_cases WHERE return_id=%s", (case_id,)) or {
        "id": None, "amount": 0, "status": "pending_policy_check", "policy_ref": "POL-REF-001", "decided_by": "refund_policy", "note": "Not yet evaluated"}
    case["messages"] = q("SELECT id, audience, channel, subject, body, status, created_at FROM messages WHERE return_id=%s ORDER BY created_at", (case_id,))
    case["execution"] = r["execution"]
    case["audit"] = q("SELECT id, ts, actor, actor_type, event, detail FROM audit_events WHERE return_id=%s ORDER BY id", (case_id,))
    return case


# ------------------------------------------------------------------ facts for agents

def missing_evidence(category: str, product: dict, checklist: dict, photos: list) -> list[str]:
    missing = [f"Checklist: {i['label']}" for i in CHECKLISTS[category] if i["required"] and checklist.get(i["id"]) in (None, "")]
    if category == "apparel" and product["hygiene_sensitive"] and checklist.get("hygiene_liner_intact") is None:
        missing.append("Checklist: Hygiene liner / seal intact (swimwear, innerwear)")
    if not photos:
        missing.append("Product photo (front view)")
    return missing


def build_facts(case_id: str) -> dict:
    r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
    product = get_product(r["sku"])
    order = q1("SELECT * FROM orders WHERE id=%s", (r["order_id"],))
    line = q1("SELECT * FROM order_lines WHERE id=%s", (r["line_id"],))
    photos = q("SELECT * FROM evidence WHERE return_id=%s AND kind='photo' ORDER BY created_at", (case_id,))
    tests = q("SELECT * FROM evidence WHERE return_id=%s AND kind='test_result' ORDER BY created_at", (case_id,))
    findings = [x for p in photos for x in p["data"].get("findings", [])]
    days = max(0, (r["created_at"] - order["order_date"]).days)
    category = product["category"]
    recall = q1("SELECT id, batch, reason FROM recalls WHERE sku=%s AND active", (r["sku"],))
    return {
        "case_id": case_id, "category": category, "channel": r["channel"], "product": product,
        "supplier": q1("SELECT * FROM suppliers WHERE id=%s", (product["supplier_id"],)),
        "customer": get_customer(r["customer_id"]), "order": order, "line": line, "store": get_store(r["store_id"]),
        "reason_code": r["reason_code"], "reason_text": r["reason_text"], "notes": r["notes"] or "",
        "checklist": r["checklist"] or {}, "declarations": r["declarations"] or {},
        "declaration_text": [k.replace("_", " ") for k, v in (r["declarations"] or {}).items() if v is True],
        "photos": photos, "tests": tests, "findings": findings, "disputed": r["disputed"], "recall": recall,
        "days_since_purchase": days, "window_days": RETURN_WINDOW_DAYS[category],
        "missing_evidence": missing_evidence(category, product, r["checklist"] or {}, photos),
        "case_version": r["case_version"], "is_seed": r["is_seed"],
    }
