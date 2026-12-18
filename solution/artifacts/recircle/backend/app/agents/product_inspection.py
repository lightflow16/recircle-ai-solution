"""Product Inspection Agent: analyses checklist answers, notes and photo findings; proposes
a condition grade with confidence, flags evidence gaps and conflicts with the customer's account."""
from .base import AgentResult, as_list, invoke

AGENT_ID = "product_inspection"
TITLE = "Product Inspection Agent"

UNUSED_CLAIMS = ("unused", "never used", "never worn", "not worn", "unworn", "brand new", "not opened", "unopened")
WEAR_SIGNS = ("stain", "wear", "worn", "odour", "odor", "perfume", "pilling", "faded", "used", "residue", "scuff", "make-up", "makeup")
DAMAGE_SIGNS = ("broken", "crack", "tear", "torn", "missing", "dent", "chip", "scratch")


def _grade(f: dict) -> str:
    c, ck = f["category"], f["checklist"]
    if c == "apparel":
        if ck.get("damage") == "severe" or ck.get("worn_signs") == "heavy":
            return "D" if ck.get("damage") == "severe" else "C"
        if ck.get("damage") == "repairable":
            return "C"
        if ck.get("hygiene_liner_intact") is False and f["product"]["hygiene_sensitive"]:
            return "D"
        if ck.get("damage") == "minor" or ck.get("worn_signs") == "light" or ck.get("stains") or ck.get("odour") \
                or ck.get("tags_attached") is False:
            return "B"
        return "A"
    if c == "small_electronics":
        if ck.get("physical_damage") == "major" or ck.get("battery_swelling"):
            return "D"
        if ck.get("powers_on") == "no" or ck.get("accessories_complete") is False:
            return "C"
        if ck.get("seal_intact") is True:
            return "A"
        return "B"
    if c == "homeware":
        if ck.get("damage") in ("crack", "broken"):
            return "D"
        if ck.get("damage") == "chip" or ck.get("components_complete") is False:
            return "C"
        if ck.get("unused") is True and ck.get("damage") == "none":
            return "A"
        return "B"
    # personal care: anything opened is unsellable
    if ck.get("seal_intact") is False or ck.get("product_used") or ck.get("contamination_signs"):
        return "D"
    return "A" if ck.get("seal_intact") is True else "B"


def fallback(f: dict) -> dict:
    ck = f["checklist"]
    claim_text = (f["reason_text"] + " " + " ".join(f["declaration_text"])).lower()
    obs = [x.lower() for x in f["findings"]] + [f["notes"].lower()]
    obs_text = " ".join(obs)
    findings = list(dict.fromkeys(f["findings"]))[:6]

    conflicts = []
    if any(k in claim_text for k in UNUSED_CLAIMS):
        hits = [w for w in WEAR_SIGNS if w in obs_text and f"no {w}" not in obs_text and f"no visible {w}" not in obs_text]
        if hits or ck.get("worn_signs") in ("light", "heavy") or ck.get("stains") or ck.get("product_used"):
            conflicts.append("Customer states item unused, but inspection shows signs of use (" + ", ".join(hits or ["checklist"]) + ")")
    if ck.get("damage") == "none" and any(w in obs_text for w in ("broken", "crack", "tear", "torn")):
        conflicts.append("Checklist records no damage, but photo findings show damage")
    if ck.get("tags_attached") is True and "tag missing" in obs_text:
        conflicts.append("Checklist records tags attached, but photo shows tag missing")

    conf = 0.93
    conf -= 0.08 * len(f["missing_evidence"])
    conf -= 0.15 * len(conflicts)
    if not f["photos"]:
        conf -= 0.10
    if ck.get("powers_on") == "not_tested":
        conf -= 0.05
    if f["category"] == "apparel" and ck.get("tags_attached") is False:
        conf -= 0.06
    conf = round(max(0.35, min(0.97, conf)), 2)

    req = None
    if f["missing_evidence"]:
        req = "Please provide: " + "; ".join(f["missing_evidence"]) + "."
    return {"grade": _grade(f), "confidence": conf, "findings": findings or ["No visible defects recorded"],
            "missing_evidence": list(f["missing_evidence"]), "conflicts": conflicts, "evidence_request": req}


def guard(raw: dict, fb: dict) -> dict:
    out = dict(fb)
    if raw.get("grade") in ("A", "B", "C", "D"):
        # the model may only make the grade more conservative, never better than the checklist supports
        out["grade"] = max(fb["grade"], raw["grade"])
    try:
        out["confidence"] = round(min(fb["confidence"] + 0.05, max(0.0, float(raw.get("confidence", fb["confidence"])))), 2)
    except (TypeError, ValueError):
        pass
    out["findings"] = as_list(raw.get("findings")) or fb["findings"]
    out["conflicts"] = list(dict.fromkeys(fb["conflicts"] + as_list(raw.get("conflicts"))))
    out["missing_evidence"] = fb["missing_evidence"]  # owned by the deterministic evidence check
    if fb["evidence_request"] and isinstance(raw.get("evidence_request"), str):
        out["evidence_request"] = raw["evidence_request"]
    return out


def run(f: dict, force_fallback=False) -> AgentResult:
    payload = {"category": f["category"], "product": f["product"]["name"], "subcategory": f["product"]["subcategory"],
               "reason_text": f["reason_text"], "declarations": f["declaration_text"], "checklist": f["checklist"],
               "notes": f["notes"], "photos": [{"label": p["label"], "findings": p["data"].get("findings", [])} for p in f["photos"]],
               "missing_evidence": f["missing_evidence"]}
    out, meta = invoke(AGENT_ID, payload, fallback(f), guard, force_fallback)
    extra = f"; {len(out['conflicts'])} conflict(s)" if out["conflicts"] else ""
    missing = f"; missing {len(out['missing_evidence'])} item(s)" if out["missing_evidence"] else ""
    summary = f"Grade {out['grade']} at {int(out['confidence'] * 100)}% confidence: {', '.join(out['findings'][:2])}{extra}{missing}."
    return AgentResult(out, summary, meta)
