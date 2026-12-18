"""Recovery economics calculator (deterministic). Agents explain these numbers; they never
compute them. Mirrors the D2 apparel example:
    repair then resale  3,000 x 85% - 350 - 250 = 1,950
    supplier return     1,400 x 95% - 80       = 1,250
    textile recycling   160 - 60               = 100
"""
RESALE_PCT = {"A": 0.85, "B": 0.60, "C": 0.30, "D": 0.0}
POST_REPAIR_PCT = 0.85
HANDLING = {"apparel": 250, "small_electronics": 300, "homeware": 300, "personal_care": 150}
RECYCLE = {  # (material value, logistics)
    "apparel": (160, 60), "small_electronics": (220, 90), "homeware": (90, 70), "personal_care": (0, 60),
}
CARBON_KG = {  # kg CO2e avoided vs new production, by route
    "apparel": {"resale": 8.5, "repair": 7.9, "supplier_return": 6.0, "recycle": 1.2},
    "small_electronics": {"resale": 22.0, "repair": 19.5, "supplier_return": 15.0, "recycle": 3.1},
    "homeware": {"resale": 5.4, "repair": 4.8, "supplier_return": 3.9, "recycle": 0.8},
    "personal_care": {"resale": 0.9, "repair": 0.0, "supplier_return": 0.6, "recycle": 0.2},
}
ROUTES = ["resale", "repair", "supplier_return", "recycle"]


def fmt(n: int) -> str:
    return f"{n:,}"


def repair_cost(f: dict) -> int:
    text = " ".join(f["findings"]).lower() + " " + f["notes"].lower()
    for key, cost in (("zip", 350), ("button", 120), ("seam", 200), ("stitch", 200), ("shade", 300),
                      ("switch", 280), ("component", 300), ("part", 300), ("lid", 250), ("strap", 220)):
        if key in text:
            return cost
    return {"apparel": 300, "small_electronics": 650, "homeware": 300, "personal_care": 0}[f["category"]]


def is_repairable(f: dict, grade: str) -> bool:
    ck = f["checklist"]
    if f["category"] == "personal_care":
        return False
    return grade == "C" or ck.get("damage") in ("repairable", "minor", "chip") or ck.get("components_complete") is False \
        or ck.get("powers_on") == "no" or f["reason_code"] in ("defective", "missing_parts")


def supplier_accepts(f: dict, grade: str) -> tuple[bool, str | None]:
    s, ck = f["supplier"], f["checklist"]
    if f["days_since_purchase"] > s["rtv_days"]:
        return False, f"Outside supplier RTV window ({s['rtv_days']} days)"
    supplier_fault = f["reason_code"] in ("defective", "damaged_in_transit", "missing_parts", "wrong_item", "quality_issue", "skin_reaction")
    if supplier_fault and s["accepts_defects"]:
        return True, None
    unused = grade == "A" or ck.get("seal_intact") is True or ck.get("unused") is True
    if unused:
        return True, None
    if s["accepts_opened"] and grade in ("A", "B"):
        return True, None
    return False, f"{s['name']} does not accept used or opened items without a supplier fault"


def calculate(f: dict, grade: str, blocked: list[str]) -> list[dict]:
    p, c = f["product"], f["category"]
    price, cost = p["price"], p["unit_cost"]
    handling = HANDLING[c]
    out = []

    def row(route, eligible, reason, gross=0, rep=0, hand=0, logi=0, credit=0, net=0, workings=""):
        out.append({"route": route, "eligible": eligible and route not in blocked,
                    "blocked_reason": ("Blocked by safety gate" if route in blocked else reason) if (route in blocked or not eligible) else None,
                    "gross_value": int(gross), "repair_cost": int(rep), "handling_cost": int(hand), "logistics_cost": int(logi),
                    "supplier_credit": int(credit), "net_value": int(net),
                    "carbon_saved_kg": CARBON_KG[c][route], "workings": workings, "rank": None})

    # resale (as-is, at current grade)
    pct = RESALE_PCT.get(grade, 0)
    gross = round(price * pct)
    row("resale", pct > 0, "Grade D is not resaleable", gross, 0, handling, 0, 0, gross - handling,
        f"{fmt(price)} × {int(pct * 100)}% − {fmt(handling)} = {fmt(gross - handling)}")

    # repair then resale
    if is_repairable(f, grade):
        rc = repair_cost(f)
        gross = round(price * POST_REPAIR_PCT)
        net = gross - rc - handling
        row("repair", True, None, gross, rc, handling, 0, 0, net,
            f"{fmt(price)} × {int(POST_REPAIR_PCT * 100)}% − {fmt(rc)} − {fmt(handling)} = {fmt(net)}")
    else:
        row("repair", False, "No repairable defect" if c != "personal_care" else "Repair not applicable to personal care",
            workings="Not applicable")

    # supplier return
    ok, why = supplier_accepts(f, grade)
    s = f["supplier"]
    credit = round(cost * s["credit_pct"])
    logi = s["logistics_cost"]
    row("supplier_return", ok, why, 0, 0, 0, logi, credit, credit - logi,
        f"{fmt(cost)} × {int(round(s['credit_pct'] * 100))}% − {fmt(logi)} = {fmt(credit - logi)}")

    # recycle
    mat, logi = RECYCLE[c]
    row("recycle", True, None, mat, 0, 0, logi, 0, mat - logi, f"{fmt(mat)} − {fmt(logi)} = {fmt(mat - logi)}")

    ranked = sorted([r for r in out if r["eligible"]], key=lambda r: -r["net_value"])
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return out


def baseline_route(valuations: list[dict], grade: str) -> dict | None:
    """Speed-first store baseline: resell A/B as-is if allowed, otherwise recycle."""
    by = {v["route"]: v for v in valuations}
    if grade in ("A", "B") and by.get("resale", {}).get("eligible"):
        return by["resale"]
    return by.get("recycle")
