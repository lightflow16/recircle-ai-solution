"""Seven prepared demo cases (D2 matched apparel set + one per other category).
Each points to a real seeded order line that has not been returned yet."""
from .db import meta_get, q1

# key -> definition. `product_key` resolves to a seeded SKU via app_meta.scenario_skus.
SCENARIOS = [
    {
        "id": "SCN-APP-STD", "product_key": "jeans_standard", "title": "Apparel: size mismatch, tags on",
        "description": "Unworn slim-fit jeans returned in store for a size exchange; tags verified. Standard path, auto-approved under DA-01.",
        "category": "apparel", "expected_path": "standard", "expected_route": "resale",
        "reason_code": "size_mismatch", "reason_text": "Waist too tight, need one size up. Never worn.",
        "checklist": {"tags_attached": True, "worn_signs": "none", "stains": False, "odour": False, "damage": "none", "original_packaging": True},
        "notes": "Tags and barcode intact. Folded as sold.", "declarations": {"item_unused": True},
        "photos": [("front", "Front view", ["No visible wear", "Clean fabric"]), ("tag", "Swing tag", ["Original tags attached"])],
    },
    {
        "id": "SCN-APP-RPR", "product_key": "jacket_repair", "title": "Apparel: premium jacket, broken zipper",
        "description": "Premium quilted jacket with a broken zipper pull. Agentic path compares repair, supplier return and recycling (D2 economics).",
        "category": "apparel", "expected_path": "agentic", "expected_route": "repair",
        "reason_code": "defective", "reason_text": "Zipper pull snapped after two days.",
        "checklist": {"tags_attached": True, "worn_signs": "none", "stains": False, "odour": False, "damage": "repairable", "original_packaging": False},
        "notes": "Zipper pull broken at slider; fabric and lining clean.", "declarations": {},
        "photos": [("front", "Front view", ["No stains", "Lining clean"]), ("zipper", "Zipper close-up", ["Zipper pull broken at slider"])],
    },
    {
        "id": "SCN-APP-HYG", "product_key": "swim_hygiene", "title": "Apparel: swimwear, hygiene liner removed",
        "description": "Swimsuit returned with the hygiene liner removed. Specialist path; resale blocked by the safety gate (POL-APP-003).",
        "category": "apparel", "expected_path": "specialist", "expected_route": "recycle",
        "reason_code": "change_of_mind", "reason_text": "Did not like the fit.",
        "checklist": {"tags_attached": True, "worn_signs": "none", "stains": False, "odour": False, "damage": "none", "hygiene_liner_intact": False},
        "notes": "Hygiene liner missing from gusset.", "declarations": {},
        "photos": [("front", "Front view", ["No visible damage"]), ("liner", "Gusset close-up", ["Hygiene liner removed"])],
    },
    {
        "id": "SCN-APP-DSP", "product_key": "dress_dispute", "title": "Apparel: disputed wear",
        "description": "Party dress the customer declares unused; inspection finds perfume odour and hem wear. Customer disputes. Specialist path with HC-DISPUTE.",
        "category": "apparel", "expected_path": "specialist", "expected_route": "resale",
        "reason_code": "not_as_described", "reason_text": "Colour looked different online. Never worn.",
        "checklist": {"tags_attached": False, "worn_signs": "light", "stains": False, "odour": True, "damage": "none"},
        "notes": "Tags removed. Perfume odour, light wear on hem. Customer insists item is unworn.", "declarations": {"item_unused": True, "disputed": True},
        "photos": [("wear", "Hem close-up", ["Light wear on hem"]), ("odour", "Fabric check", ["Perfume odour noted"])],
    },
    {
        "id": "SCN-ELE-FT", "product_key": "earbuds_test", "title": "Electronics: opened earbuds, functional test",
        "description": "Wireless earbuds returned opened as change of mind. Resale only after a qualified functional and electrical test (HC-SAFETY).",
        "category": "small_electronics", "expected_path": "agentic", "expected_route": "resale",
        "reason_code": "change_of_mind", "reason_text": "Found a different model I prefer.",
        "checklist": {"seal_intact": False, "powers_on": "not_tested", "physical_damage": "none", "accessories_complete": True, "serial_matches": True, "battery_swelling": False},
        "notes": "Box opened, all accessories present. Not tested at counter.", "declarations": {},
        "photos": [("box", "Box contents", ["Box opened, contents present", "No visible damage"])],
    },
    {
        "id": "SCN-PC-OPN", "product_key": "serum_opened", "title": "Personal care: opened face serum",
        "description": "Vitamin C serum returned with the tamper seal broken. Resale blocked; qualified hygiene decision; recycle or safe disposal.",
        "category": "personal_care", "expected_path": "specialist", "expected_route": "recycle",
        "reason_code": "change_of_mind", "reason_text": "Did not suit my skin routine.",
        "checklist": {"seal_intact": False, "product_used": True, "batch_code_visible": True, "expiry_ok": True, "contamination_signs": False},
        "notes": "Seal broken, approx. 20% used.", "declarations": {},
        "photos": [("seal", "Cap and seal", ["Tamper seal broken", "Product partly used"])],
    },
    {
        "id": "SCN-HOM-MSP", "product_key": "lamp_missing", "title": "Homeware: floor lamp, missing part",
        "description": "Floor lamp returned because the shade bracket was missing on delivery. Agentic path compares repair with a replacement part and supplier return.",
        "category": "homeware", "expected_path": "agentic", "expected_route": "repair",
        "reason_code": "missing_parts", "reason_text": "Shade bracket missing in the box.",
        "checklist": {"unused": True, "packaging_intact": True, "damage": "none", "components_complete": False, "sharp_edges": False},
        "notes": "Shade bracket component missing; lamp otherwise unused.", "declarations": {},
        "photos": [("front", "Front view", ["Unused, no scratches"]), ("missing", "Shade mount", ["Shade bracket component missing"])],
    },
]


def resolve(s: dict) -> dict:
    skus = meta_get("scenario_skus", {})
    lines = meta_get("scenario_lines", {})
    sku = skus.get(s["product_key"])
    line = None
    for lid in lines.get(s["id"], []):
        row = q1("""SELECT l.id, l.order_id FROM order_lines l
                    WHERE l.id=%s AND NOT EXISTS (SELECT 1 FROM returns r WHERE r.line_id=l.id AND NOT r.is_validation)""", (lid,))
        if row:
            line = row
            break
    if not line and lines.get(s["id"]):  # all reserved lines used: reuse the first (demo convenience)
        line = q1("SELECT id, order_id FROM order_lines WHERE id=%s", (lines[s["id"]][0],))
    return {
        "id": s["id"], "title": s["title"], "description": s["description"], "category": s["category"],
        "expected_path": s["expected_path"], "expected_route": s["expected_route"],
        "order_id": line["order_id"] if line else None, "line_id": line["id"] if line else None, "sku": sku,
        "reason_code": s["reason_code"], "reason_text": s["reason_text"], "checklist": s["checklist"], "notes": s["notes"],
        "declarations": s["declarations"],
        "photos": [{"label": label, "url": f"/api/media/evidence/syn-{sku}-{variant}.svg", "findings": findings}
                   for variant, label, findings in s["photos"]],
    }


def all_resolved() -> list[dict]:
    return [resolve(s) for s in SCENARIOS]


def to_return_body(sc: dict) -> dict:
    order = q1("SELECT channel, store_id FROM orders WHERE id=%s", (sc["order_id"],))
    return {"order_id": sc["order_id"], "line_id": sc["line_id"], "channel": order["channel"], "store_id": order["store_id"],
            "reason_code": sc["reason_code"], "reason_text": sc["reason_text"], "checklist": sc["checklist"], "notes": sc["notes"],
            "photos": sc["photos"], "declarations": sc["declarations"]}
