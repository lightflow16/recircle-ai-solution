"""Simulated enterprise adapters (WMS, ERP, supplier portal, recycler booking, repair, CRM).
Execution is simulated; references are deterministic per case and route."""
import hashlib


def _ref(prefix: str, case_id: str, salt: str) -> str:
    n = int(hashlib.sha1(f"{case_id}:{salt}".encode()).hexdigest(), 16) % 90000 + 10000
    return f"{prefix}-{n}"


def plan(route: str, case_id: str, location: str) -> list[dict]:
    a = []
    def add(system, action, prefix):
        a.append({"system": system, "action": action, "reference": _ref(prefix, case_id, action), "status": "simulated"})
    if route == "resale":
        add("WMS", f"Transfer to resale stock at {location}", "WMS-TRF")
        add("ERP", "Restock and revalue inventory at graded price", "ERP-ADJ")
        add("E-commerce", "Relist item on marketplace channel", "ECM-LST")
    elif route == "repair":
        add("WMS", "Transfer to repair bench RC-CHN", "WMS-TRF")
        add("Repair", "Open repair work order with quoted parts", "RPR-WO")
        add("ERP", "Reserve repair cost against recovery budget", "ERP-ADJ")
    elif route == "supplier_return":
        add("Supplier portal", "Raise return-to-vendor authorisation", "SUP-RTV")
        add("WMS", "Stage for supplier collection", "WMS-TRF")
        add("ERP", "Post expected supplier credit note", "ERP-CN")
    elif route == "recycle":
        add("Recycler", "Book collection with approved recycling partner", "RCY-BKG")
        add("WMS", "Move to quarantine / recycling cage", "WMS-TRF")
        add("ERP", "Write off inventory with disposal reason", "ERP-WO")
    add("CRM", "Update customer case status", "CRM-UPD")
    return a
