"""Product / return router (D2 hybrid, deterministic priority rules).

Precedence: disputes and safety/restriction first -> specialist; unknown policy -> hold;
missing mandatory evidence -> awaiting evidence; standard only with verified eligibility;
agentic where ambiguity or value warrants it. Each outcome cites a rule id.
"""
from ..reference import REASON_CODES

RULES = {
    "RR-01": "Customer dispute -> specialist path (customer service)",
    "RR-02": "Active recall batch -> specialist path (quarantine)",
    "RR-03": "Hygiene or safety restriction -> specialist path",
    "RR-04": "Unknown reason or policy -> hold for returns operations",
    "RR-05": "Mandatory evidence missing -> agentic path, awaiting evidence",
    "RR-10": "Apparel size/colour mismatch or change of mind, tags verified, unworn -> standard",
    "RR-11": "Sealed electronics, wrong model or change of mind, serial verified -> standard",
    "RR-12": "Unused homeware, intact packaging, colour or change of mind -> standard",
    "RR-13": "Sealed, unused personal care -> standard",
    "RR-20": "Defect or repairable damage -> agentic (repair / supplier economics)",
    "RR-21": "Missing tags or component -> agentic (condition and value assessment)",
    "RR-22": "Opened electronics -> agentic (functional test and value comparison)",
    "RR-23": "Premium item or price above INR 5,000 -> agentic",
    "RR-99": "No standard eligibility verified -> agentic",
}

STANDARD_REASONS = {
    "apparel": {"size_mismatch", "colour_mismatch", "change_of_mind"},
    "small_electronics": {"wrong_item", "change_of_mind"},
    "homeware": {"colour_mismatch", "change_of_mind", "wrong_item"},
    "personal_care": {"change_of_mind", "wrong_item"},
}


def _out(path, rule_id, *reasons):
    return {"path": path, "rule_id": rule_id, "reasons": [RULES[rule_id], *[r for r in reasons if r]], "hold": rule_id == "RR-04"}


def hygiene_restricted(f: dict) -> str | None:
    c, ck = f["category"], f["checklist"]
    if c == "apparel" and f["product"]["hygiene_sensitive"] and ck.get("hygiene_liner_intact") is False:
        return "Hygiene liner removed on hygiene-sensitive apparel"
    if c == "personal_care" and (ck.get("seal_intact") is False or ck.get("product_used") is True or ck.get("contamination_signs") is True):
        return "Personal care item opened, used or seal broken"
    if c == "personal_care" and f["reason_code"] == "skin_reaction":
        return "Skin reaction reported"
    if c == "small_electronics" and (ck.get("battery_swelling") is True or ck.get("physical_damage") == "major"):
        return "Battery swelling or major damage on electronics"
    if c == "homeware" and (ck.get("damage") in ("crack", "broken") or ck.get("sharp_edges") is True):
        return "Structural damage or sharp edges"
    return None


def route(f: dict) -> dict:
    c, ck, p = f["category"], f["checklist"], f["product"]
    if f.get("disputed"):
        return _out("specialist", "RR-01", "Customer disputes the assessment")
    if f.get("recall"):
        return _out("specialist", "RR-02", f"Recall {f['recall']['id']} batch {f['recall']['batch']}")
    restriction = hygiene_restricted(f)
    if restriction:
        return _out("specialist", "RR-03", restriction)
    if f["reason_code"] not in REASON_CODES:
        return _out("specialist", "RR-04", f"Reason code '{f['reason_code']}' has no approved policy")
    if f["missing_evidence"]:
        return _out("agentic", "RR-05", "Missing: " + ", ".join(f["missing_evidence"]))

    rc = f["reason_code"]
    premium = p["is_premium"] or p["price"] > 5000
    if rc in STANDARD_REASONS[c] and not premium:
        if c == "apparel" and ck.get("tags_attached") is True and ck.get("worn_signs") == "none" \
                and not ck.get("stains") and not ck.get("odour") and ck.get("damage") == "none" \
                and not (p["hygiene_sensitive"]):
            return _out("standard", "RR-10", "Tags verified, no wear, no damage")
        if c == "small_electronics" and ck.get("seal_intact") is True and ck.get("serial_matches") is True:
            return _out("standard", "RR-11", "Factory seal intact, serial matches")
        if c == "homeware" and ck.get("unused") is True and ck.get("damage") == "none" and ck.get("components_complete") is True:
            return _out("standard", "RR-12", "Unused, undamaged, complete")
        if c == "personal_care" and ck.get("seal_intact") is True and ck.get("product_used") is False:
            return _out("standard", "RR-13", "Seal intact, unused")

    if c == "small_electronics" and ck.get("seal_intact") is False:
        return _out("agentic", "RR-22", "Opened device needs functional test before any resale or repair")
    if rc in ("defective", "damaged_in_transit", "quality_issue") or ck.get("damage") in ("minor", "repairable", "chip") \
            or ck.get("physical_damage") == "minor":
        return _out("agentic", "RR-20", "Premium item" if premium else None)
    if rc == "missing_parts" or ck.get("tags_attached") is False or ck.get("components_complete") is False \
            or ck.get("accessories_complete") is False:
        return _out("agentic", "RR-21")
    if premium:
        return _out("agentic", "RR-23", f"Price INR {p['price']:,}")
    return _out("agentic", "RR-99")
