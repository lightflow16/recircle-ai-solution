"""Static reference data: reason taxonomy, intake checklists and policy clauses (synthetic, v2.3)."""

CATEGORIES = ["apparel", "small_electronics", "homeware", "personal_care"]
ALL = CATEGORIES

REASONS = [
    {"code": "size_mismatch", "label": "Size or fit mismatch", "categories": ["apparel"]},
    {"code": "colour_mismatch", "label": "Colour differs from expectation", "categories": ["apparel", "homeware"]},
    {"code": "change_of_mind", "label": "Change of mind", "categories": ALL},
    {"code": "wrong_item", "label": "Wrong item or model received", "categories": ALL},
    {"code": "defective", "label": "Defective or not working", "categories": ALL},
    {"code": "damaged_in_transit", "label": "Damaged on arrival", "categories": ALL},
    {"code": "missing_parts", "label": "Missing parts or accessories", "categories": ["small_electronics", "homeware", "apparel"]},
    {"code": "not_as_described", "label": "Not as described", "categories": ALL},
    {"code": "quality_issue", "label": "Quality below expectation", "categories": ALL},
    {"code": "skin_reaction", "label": "Skin reaction or irritation", "categories": ["personal_care"]},
]
REASON_CODES = {r["code"] for r in REASONS}

CHECKLISTS = {
    "apparel": [
        {"id": "tags_attached", "label": "Original tags attached", "required": True, "kind": "bool"},
        {"id": "worn_signs", "label": "Signs of wear", "required": True, "kind": "select", "options": ["none", "light", "heavy"]},
        {"id": "stains", "label": "Stains present", "required": True, "kind": "bool"},
        {"id": "odour", "label": "Odour present (perfume, smoke, sweat)", "required": False, "kind": "bool"},
        {"id": "damage", "label": "Physical damage", "required": True, "kind": "select", "options": ["none", "minor", "repairable", "severe"]},
        {"id": "hygiene_liner_intact", "label": "Hygiene liner / seal intact (swimwear, innerwear)", "required": False, "kind": "bool"},
        {"id": "original_packaging", "label": "Original packaging", "required": False, "kind": "bool"},
    ],
    "small_electronics": [
        {"id": "seal_intact", "label": "Factory seal intact", "required": True, "kind": "bool"},
        {"id": "powers_on", "label": "Powers on at counter", "required": True, "kind": "select", "options": ["not_tested", "yes", "no"]},
        {"id": "physical_damage", "label": "Physical damage", "required": True, "kind": "select", "options": ["none", "minor", "major"]},
        {"id": "accessories_complete", "label": "All accessories present", "required": True, "kind": "bool"},
        {"id": "serial_matches", "label": "Serial number matches sale record", "required": True, "kind": "bool"},
        {"id": "battery_swelling", "label": "Battery swelling or heat damage", "required": False, "kind": "bool"},
    ],
    "homeware": [
        {"id": "unused", "label": "Item unused", "required": True, "kind": "bool"},
        {"id": "packaging_intact", "label": "Packaging intact", "required": False, "kind": "bool"},
        {"id": "damage", "label": "Damage", "required": True, "kind": "select", "options": ["none", "chip", "crack", "broken"]},
        {"id": "components_complete", "label": "All components present", "required": True, "kind": "bool"},
        {"id": "sharp_edges", "label": "Sharp edges exposed", "required": False, "kind": "bool"},
        {"id": "stains", "label": "Stains or residue", "required": False, "kind": "bool"},
    ],
    "personal_care": [
        {"id": "seal_intact", "label": "Tamper seal intact", "required": True, "kind": "bool"},
        {"id": "product_used", "label": "Product used", "required": True, "kind": "bool"},
        {"id": "batch_code_visible", "label": "Batch code visible", "required": True, "kind": "bool"},
        {"id": "expiry_ok", "label": "Within expiry", "required": False, "kind": "bool"},
        {"id": "packaging_damaged", "label": "Outer packaging damaged", "required": False, "kind": "bool"},
        {"id": "contamination_signs", "label": "Signs of contamination", "required": False, "kind": "bool"},
    ],
}

RETURN_WINDOW_DAYS = {"apparel": 30, "small_electronics": 15, "homeware": 30, "personal_care": 14}

# (id, category, title, text). Version v2.3, synthetic and illustrative.
POLICIES = [
    ("POL-GEN-001", "general", "Single case record", "Every return from a store or e-commerce channel is registered as one case linking the return ID, order, SKU, customer, channel and evidence. Decisions are recorded against the case version."),
    ("POL-GEN-002", "general", "Mandatory intake evidence", "A return cannot be dispositioned until mandatory evidence is present: required checklist items for the category and at least one product photo. Missing evidence places the case in awaiting evidence; no disposition is guessed."),
    ("POL-GEN-003", "general", "AI recommendations are advisory", "AI agents may analyse evidence and propose a recovery route, but they cannot certify product safety, approve exceptions or change refund entitlement. Accountable staff approve final disposition where a checkpoint applies."),
    ("POL-GEN-004", "general", "Unknown policy hold", "Where no approved policy covers a product, reason or condition, the case is placed on hold for returns operations. A disposition must not be inferred."),
    ("POL-GEN-005", "general", "Disposition approval thresholds", "Agentic and specialist path cases require returns operations or merchandising approval of the final route. Any item with a selling price above INR 5,000, and any disposal of an item with positive recovery value, requires approval."),
    ("POL-GEN-006", "general", "Delegated authority DA-01", "Standard path cases with complete evidence, condition confidence of at least 0.80, no mandatory safety checks and a resale route may be auto-approved under delegated authority rule DA-01. The rule is audited weekly."),
    ("POL-GEN-007", "general", "Product recalls", "Items from an active recall batch are quarantined, blocked from resale and repair and returned to the supplier or disposed of through an approved channel."),
    ("POL-GEN-008", "general", "Disputed assessments", "Where the customer disputes the condition assessment or the refund outcome, the case is escalated to customer service on the specialist path. The disposition waits for the dispute decision."),
    ("POL-GEN-009", "general", "Audit trail", "Every agent output, human decision and system action is written to the append-only audit log with actor, timestamp and case version. New evidence invalidates open approvals."),
    ("POL-REF-001", "general", "Refund entitlement", "Refund entitlement is determined by the refund policy service from order data and the category return window only. It is independent of the recovery route and cannot be changed by an AI agent."),
    ("POL-REF-002", "general", "Return windows", "Return windows from the order date: apparel 30 days, small electronics 15 days, homeware 30 days, personal care 14 days. Returns outside the window are referred to customer service."),
    ("POL-REF-003", "general", "Refund timing", "Eligible refunds are issued to the original payment method once the item is received and the case is closed. UPI and wallet refunds within 2 working days, card within 5 to 7 working days."),
    ("POL-APP-001", "apparel", "Standard apparel returns", "Unused apparel returned for size or colour mismatch, or change of mind, with original tags attached and no signs of wear, follows the standard path and can be restocked for resale as grade A."),
    ("POL-APP-002", "apparel", "Missing tags", "Apparel returned without original tags cannot be presumed unused. It follows the agentic path for condition assessment and is graded B at best unless a trained assessor confirms otherwise."),
    ("POL-APP-003", "apparel", "Hygiene-sensitive apparel", "Swimwear and innerwear may only be resold when the hygiene liner or seal is intact. Where the liner or seal has been removed, the item is blocked from resale and repair and is sent to textile recycling or supplier return, after a hygiene check by product safety."),
    ("POL-APP-004", "apparel", "Repairable apparel defects", "Premium apparel with a repairable defect such as a broken zipper, loose button or open seam is assessed for repair then resale. Repair is approved where the net recovery value exceeds supplier return and a qualified post-repair quality check is completed."),
    ("POL-APP-005", "apparel", "Stains and odour", "Apparel with stains or odour (perfume, smoke, sweat) requires a cleaning and hygiene check before any resale. Suspected contamination is escalated to product safety."),
    ("POL-APP-006", "apparel", "Textile recycling", "Apparel that cannot be resold, repaired or returned to the supplier is sent to an approved textile recycling partner. Disposal of an item with positive recovery value requires approval."),
    ("POL-ELE-001", "small_electronics", "Sealed electronics", "Small electronics returned with the factory seal intact and the serial number matching the sale record follow the standard path and can be restocked."),
    ("POL-ELE-002", "small_electronics", "Functional and electrical testing", "Opened small electronics may only be resold or repaired after a functional and electrical safety test performed by a qualified product safety specialist. AI cannot certify an electronic item as safe."),
    ("POL-ELE-003", "small_electronics", "Battery damage", "Items with battery swelling, heat damage or major physical damage are quarantined, blocked from resale and repair and sent to an authorised e-waste recycler or supplier return."),
    ("POL-ELE-004", "small_electronics", "Warranty and supplier returns", "Defective electronics within the supplier return-to-vendor window are returned to the supplier for credit where the supplier accepts the defect. Warranty claims follow the supplier terms."),
    ("POL-ELE-005", "small_electronics", "Data and accessories", "Smart devices must be reset and data wiped before resale. Missing chargers or cables reduce the grade and must be recorded."),
    ("POL-HOM-001", "homeware", "Unused homeware", "Unused homeware in intact packaging returned for colour or change of mind follows the standard path and is restocked for resale."),
    ("POL-HOM-002", "homeware", "Glassware and ceramics", "Glassware or ceramics with a chip, crack or exposed sharp edge must not be resold or repaired. They are sent to safe recycling after a structural check."),
    ("POL-HOM-003", "homeware", "Missing components", "Homeware with a missing component is assessed for repair with a replacement part, or supplier return where the part was missing at delivery. The higher net recovery route is proposed for approval."),
    ("POL-HOM-004", "homeware", "Electrical homeware", "Lamps, kettles and other electrical homeware require an electrical safety check by product safety before resale or repair."),
    ("POL-PC-001", "personal_care", "Opened personal care", "Personal care items with an opened or broken tamper seal, or any sign of use, are blocked from resale. They are held for a qualified hygiene decision and then returned to the supplier where accepted or sent to approved safe disposal or recycling."),
    ("POL-PC-002", "personal_care", "Sealed personal care", "Sealed, unused personal care items within expiry and with a visible batch code follow the standard path and can be restocked."),
    ("POL-PC-003", "personal_care", "Skin reactions", "Returns citing a skin reaction are recorded as a product quality signal and reported to the supplier. The item is never resold."),
    ("POL-PC-004", "personal_care", "Repair not applicable", "Repair is not an applicable recovery route for personal care items. Electric toothbrush heads are treated as hygiene items."),
]
