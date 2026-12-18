"""Hotspot bands for use-case scores.

Red is Very poor and Weak. Amber is Moderate. Green is Strong and Excellent.
A 1–5 criterion uses that scale directly. A weighted total uses the same
five bands across 0–100 (20 points each).
"""
from __future__ import annotations

from typing import Any

# Locked labels. Do not rename these in the UI.
BANDS = (
    (1, "Very poor", "red"),
    (2, "Weak", "red"),
    (3, "Moderate", "amber"),
    (4, "Strong", "green"),
    (5, "Excellent", "green"),
)

LABELS = {
    "demonstrability": "Demonstrability",
    "business_value": "Business value",
    "decision_clarity": "Decision clarity",
    "agentic_fit": "Agentic fit",
    "safeguards": "Safeguards",
    "synthetic_data_feasibility": "Synthetic data",
    "case_specific_evidence": "Case evidence",
}


def criterion_band(score: int) -> dict[str, Any]:
    found = next((row for row in BANDS if row[0] == int(score)), None)
    if found is None:
        raise ValueError(f"criterion score {score} is outside 1–5")
    _n, label, color = found
    return {"score": int(score), "label": label, "color": color, "percent": int(score) * 20}


def overall_band(total: float) -> dict[str, Any]:
    pct = round(float(total), 2)
    if pct >= 90:
        label, color = "Excellent", "green"
    elif pct >= 80:
        label, color = "Strong", "green"
    elif pct >= 60:
        label, color = "Moderate", "amber"
    elif pct >= 40:
        label, color = "Weak", "red"
    else:
        label, color = "Very poor", "red"
    return {"percent": pct, "label": label, "color": color}


def legend() -> list[dict[str, Any]]:
    return [
        {"color": "red", "labels": ["Very poor", "Weak"], "meaning": "1–2 on a criterion, or under 60 overall"},
        {"color": "amber", "labels": ["Moderate"], "meaning": "3 on a criterion, or 60–79 overall"},
        {"color": "green", "labels": ["Strong", "Excellent"], "meaning": "4–5 on a criterion, or 80 and above overall"},
    ]


# D1–D5 readiness is an estimate from the criteria that gate each deliverable.
# It is not deliverable completion: only the confirmed case enters D1.
READINESS_KEYS = {
    "D1": ("decision_clarity", "case_specific_evidence"),
    "D2": ("agentic_fit", "decision_clarity"),
    "D3": ("agentic_fit", "demonstrability"),
    "D4": ("demonstrability", "synthetic_data_feasibility"),
    "D5": ("safeguards", "business_value"),
}


def _readiness(scores: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for deliverable, keys in READINESS_KEYS.items():
        present = [int(scores[k]) for k in keys if k in scores]
        if not present:
            out.append({"id": deliverable, "level": "unknown", "label": "No score"})
            continue
        mean = sum(present) / len(present)
        level, label = ("full", "Full") if mean >= 4 else (("reduced", "Reduced") if mean >= 3 else ("not_yet", "Not yet"))
        out.append({"id": deliverable, "level": level, "label": label})
    return out


def decorate(selection: dict[str, Any] | None) -> dict[str, Any] | None:
    """Add percentage and color bands. Does not change the stored scores."""
    if not selection:
        return None
    weights = selection.get("weights") or {}
    facts = selection.get("lock_facts") or {}
    rows = []
    for i, row in enumerate(selection.get("ranking") or [], start=1):
        scores = row.get("scores") or {}
        criteria = []
        for key, weight in weights.items():
            if key not in scores:
                continue
            band = criterion_band(int(scores[key]))
            criteria.append({"id": key, "label": LABELS.get(key, key.replace("_", " ")), "weight": weight, **band})
        raw_facts = facts.get(row["case_id"]) or {}
        assumptions = [q.get("working_assumption") for q in raw_facts.get("open_questions") or [] if q.get("working_assumption")]
        business = next((c for c in criteria if c["id"] == "business_value"), None)
        demonstrability = next((c for c in criteria if c["id"] == "demonstrability"), None)
        overall = overall_band(row.get("total") or 0)
        rows.append({
            "rank": i,
            "case_id": row["case_id"],
            "title": row.get("title") or row["case_id"],
            "total": row.get("total"),
            "overall": overall,
            "priority": "high" if overall["color"] == "green" else "later",
            "feasibility": row.get("feasibility"),
            "rationale": row.get("rationale") or "",
            "risks": list(row.get("risks") or []),
            "prototype_vs_mock": row.get("prototype_vs_mock") or "",
            "business_value": business,
            "criteria": criteria,
            # Opportunity landscape: business value against six-hour feasibility.
            # Feasibility is the demonstrability criterion — can the team
            # demonstrate it end to end, with synthetic data, in the constraint.
            "landscape": {
                "x": demonstrability["score"] if demonstrability else None,
                "y": business["score"] if business else None,
                "x_label": "Six-hour feasibility",
                "y_label": "Business value",
            },
            "readiness": _readiness(scores),
            "constraints": list(raw_facts.get("hard_constraints") or []),
            "assumptions": assumptions,
        })
    return {
        "at": selection.get("at"),
        "recommended": selection.get("recommended"),
        "stability": selection.get("stability"),
        "criteria": [{"id": k, "label": LABELS.get(k, k.replace("_", " ")), "weight": w} for k, w in weights.items()],
        "legend": legend(),
        "rows": rows,
    }
