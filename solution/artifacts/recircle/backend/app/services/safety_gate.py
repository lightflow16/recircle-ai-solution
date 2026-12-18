"""Deterministic safety gate: versioned rule table. Agents can explain these rules but
cannot unblock a route. The decision endpoint rejects any route in blocked_routes (409)."""
from ..config import POLICY_VERSION

# id: (text, policy reference)
RULES = {
    "SG-GEN-01": "Active recall batch: quarantine; resale and repair blocked (POL-GEN-007)",
    "SG-GEN-02": "Customer dispute open: hold disposition until customer service decision (POL-GEN-008)",
    "SG-APP-01": "Hygiene-sensitive apparel with liner or seal removed: resale and repair blocked; hygiene check (POL-APP-003)",
    "SG-APP-02": "Hygiene-sensitive apparel: hygiene check by product safety before resale (POL-APP-003)",
    "SG-APP-03": "Stains or odour on apparel: cleaning and hygiene check before resale (POL-APP-005)",
    "SG-ELE-01": "Small electronics resale or repair requires a qualified functional and electrical test (POL-ELE-002)",
    "SG-ELE-02": "Battery swelling or major damage: quarantine; resale and repair blocked; authorised e-waste only (POL-ELE-003)",
    "SG-HOM-01": "Cracked or broken glassware or sharp edges: resale and repair blocked; structural check (POL-HOM-002)",
    "SG-HOM-02": "Electrical homeware requires an electrical safety check before resale or repair (POL-HOM-004)",
    "SG-PC-01": "Opened, used or seal-broken personal care: quarantine; resale blocked; qualified hygiene decision (POL-PC-001)",
    "SG-PC-02": "Repair is not applicable to personal care (POL-PC-004)",
    "SG-PC-03": "Skin reaction reported: resale blocked; supplier quality report (POL-PC-003)",
}

ELECTRICAL_HOMEWARE = {"lamp", "kettle"}


def evaluate(f: dict) -> dict:
    c, ck, p = f["category"], f["checklist"], f["product"]
    blocked: set[str] = set()
    checks: list[str] = []
    applied: list[str] = []
    quarantine = False

    def apply(rule, block=(), check=None, quar=False):
        nonlocal quarantine
        applied.append(rule)
        blocked.update(block)
        if check and check not in checks:
            checks.append(check)
        quarantine = quarantine or quar

    if f.get("recall"):
        apply("SG-GEN-01", ("resale", "repair"), "recall_quarantine_check", True)
    if f.get("disputed"):
        apply("SG-GEN-02")
    if c == "apparel":
        if p["hygiene_sensitive"] and ck.get("hygiene_liner_intact") is False:
            apply("SG-APP-01", ("resale", "repair"), "hygiene_inspection", True)
        elif p["hygiene_sensitive"]:
            apply("SG-APP-02", (), "hygiene_inspection")
        if ck.get("stains") or ck.get("odour"):
            apply("SG-APP-03", (), "cleaning_hygiene_check")
    elif c == "small_electronics":
        if ck.get("battery_swelling") is True or ck.get("physical_damage") == "major":
            apply("SG-ELE-02", ("resale", "repair"), "ewaste_quarantine_check", True)
        elif not (f.get("path") == "standard" and ck.get("seal_intact") is True):
            # Sealed items on the standard path are restocked unopened; anything else is tested.
            apply("SG-ELE-01", (), "functional_electrical_test")
    elif c == "homeware":
        if ck.get("damage") in ("crack", "broken") or ck.get("sharp_edges") is True:
            apply("SG-HOM-01", ("resale", "repair"), "structural_check")
        if p["subcategory"] in ELECTRICAL_HOMEWARE and not (f.get("path") == "standard"):
            apply("SG-HOM-02", (), "electrical_safety_check")
    elif c == "personal_care":
        apply("SG-PC-02", ("repair",))
        if ck.get("seal_intact") is False or ck.get("product_used") is True or ck.get("contamination_signs") is True:
            apply("SG-PC-01", ("resale",), "hygiene_inspection", True)
        if f["reason_code"] == "skin_reaction":
            apply("SG-PC-03", ("resale",), "supplier_quality_report")

    order = ["resale", "repair", "supplier_return", "recycle"]
    return {
        "blocked_routes": [r for r in order if r in blocked],
        "required_checks": checks,
        "rules_applied": [{"id": r, "text": RULES[r], "version": POLICY_VERSION} for r in applied],
        "quarantine": quarantine,
    }
