"""Human domain knowhow at the Hotspot: the Human + AI collaboration ask.

From the Adaptive Human + AI Workforce Catalogue (Problem selection stage):
H01 Product Owner is accountable, A02/A04/A05 are responsible for the AI
scoring, and H05 Domain SME / H06 Business Process Owner are consulted.
H05 activates on "Specialized domain knowledge" — so before a person confirms
a case, the Hotspot asks what background domain knowhow the human brings.

The AI scores are never rewritten by this. Human knowhow is stored beside
them and shown as its own view: a human+AI ordering (knowhow first, then the
AI total) that is labelled as the human's declared input, not a new score.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from friday import workforce
from friday.paths import Paths
from friday.util import now_iso, read_json, write_json

LEVELS = (
    ("deep", "Deep expertise", 2),
    ("working", "Working knowledge", 1),
    ("none", "No background", 0),
)
LEVEL_LABEL = {key: label for key, label, _rank in LEVELS}
LEVEL_RANK = {key: rank for key, _label, rank in LEVELS}
MAX_NOTE = 240


class KnowhowError(ValueError):
    pass


def _path(paths: Paths) -> Path:
    return paths.state / "human_knowhow.json"


def load(paths: Paths) -> dict[str, Any]:
    data = read_json(_path(paths), None) or {}
    entries = data.get("entries") if isinstance(data, dict) else None
    return {"at": data.get("at"), "operator": data.get("operator"),
            "entries": entries if isinstance(entries, dict) else {}}


def save(paths: Paths, entries: Any, operator: str | None, valid_case_ids: list[str]) -> dict[str, Any]:
    if not isinstance(entries, dict) or not entries:
        raise KnowhowError("declare domain knowhow for at least one case")
    clean: dict[str, dict[str, str]] = {}
    for case_id, row in entries.items():
        if case_id not in valid_case_ids:
            raise KnowhowError(f"unknown case {case_id}; choose one of {valid_case_ids}")
        if not isinstance(row, dict) or row.get("level") not in LEVEL_LABEL:
            raise KnowhowError(f"{case_id}: level must be one of {sorted(LEVEL_LABEL)}")
        clean[case_id] = {"level": row["level"], "note": str(row.get("note") or "").strip()[:MAX_NOTE]}
    data = {"at": now_iso(), "operator": operator or "", "entries": clean}
    write_json(_path(paths), data)
    return data


def _domain_label(case_id: str) -> str:
    slug = case_id.removeprefix("case-").replace("-", " ").strip()
    return slug[:1].upper() + slug[1:] if slug else case_id


def _seats(root: Path) -> dict[str, Any]:
    """Problem-selection RACI from the workforce catalogue, with a fallback."""
    fallback = {
        "stage": "Problem selection",
        "accountable": {"id": "H01", "role": "Product Owner", "kind": "human"},
        "responsible": [
            {"id": "A02", "role": "Business Analyst", "kind": "ai"},
            {"id": "A04", "role": "Innovation Consultant", "kind": "ai"},
            {"id": "A05", "role": "Solution Architect", "kind": "ai"},
        ],
        "consulted": [
            {"id": "H05", "role": "Domain SME", "kind": "human",
             "activation": "Specialized domain knowledge"},
            {"id": "H06", "role": "Business Process Owner", "kind": "human",
             "activation": "Material process change"},
        ],
        "output": "Approved use case",
        "source": "Adaptive_Human_AI_Workforce_Catalogue_v2.xlsx",
    }
    try:
        cat = workforce.load(root / "config" / "workforce_catalogue.yaml")
    except Exception:  # noqa: BLE001 - the ask must still render without the catalogue file
        return fallback
    stage = next((s for s in cat["stages"] if s["stage"] == "Problem selection"), None)
    if stage is None:
        return fallback
    humans = {h["id"]: h for h in cat["humans"]}
    ai = {a["id"]: a for a in cat["ai"]}

    def seat(sid: str) -> dict[str, Any]:
        row = humans.get(sid) or ai.get(sid) or {}
        return {"id": sid, "role": row.get("role") or sid,
                "kind": "human" if sid in humans else "ai",
                "activation": row.get("activation") or row.get("lifecycle") or ""}

    return {
        "stage": "Problem selection",
        "accountable": seat(stage["accountable"]),
        "responsible": [seat(s) for s in stage["responsible"]],
        "consulted": [seat(s) for s in stage["consult"]],
        "output": stage.get("output") or fallback["output"],
        "source": cat.get("source") or fallback["source"],
    }


def _team_note(level: str | None, rank: int) -> str:
    if level == "deep":
        return ("Team-ready: deep human knowhow behind a high-priority AI case."
                if rank <= 3 else
                "Knowhow-led: deep human expertise where the AI ranks this lower — a human may confirm it with a typed override reason.")
    if level == "working":
        return "Supported: working knowledge on the team to challenge and ground the AI view."
    if level == "none":
        return "Declared no background: the AI view stands, with no human domain check behind it."
    return "Not declared yet: AI-only view so far — no human domain knowhow behind this case."


def collaboration(root: Path, decorated: dict[str, Any] | None, stored: dict[str, Any]) -> dict[str, Any]:
    """Hotspot payload: the ask, the declared knowhow, and the human+AI view."""
    entries = stored.get("entries") or {}
    rows = []
    for row in (decorated or {}).get("rows") or []:
        entry = entries.get(row["case_id"]) or {}
        level = entry.get("level") if entry.get("level") in LEVEL_LABEL else None
        rows.append({
            "case_id": row["case_id"],
            "title": row.get("title") or row["case_id"],
            "domain": _domain_label(row["case_id"]),
            "ai_rank": row.get("rank"),
            "ai_total": row.get("total"),
            "knowhow": {"level": level, "label": LEVEL_LABEL.get(level, "Not declared"),
                        "note": entry.get("note") or ""},
            "team_note": _team_note(level, int(row.get("rank") or 99)),
        })
    combined = sorted(rows, key=lambda r: (-LEVEL_RANK.get(r["knowhow"]["level"], -1),
                                           -(r["ai_total"] or 0), r["case_id"]))
    for i, row in enumerate(combined, start=1):
        row["combined_rank"] = i
    declared = [r for r in rows if r["knowhow"]["level"]]
    return {
        "ask": ("What background domain knowhow do you bring to each case? "
                "You are H05 Domain SME here — the AI has scored the cases, your knowhow says "
                "where the team can actually judge, ground and defend one."),
        "levels": [{"id": key, "label": label} for key, label, _r in LEVELS],
        "seats": _seats(root),
        "entries": entries,
        "declared": len(declared),
        "rows": rows,
        "combined": combined,
        "combined_note": ("Human+AI view: ordered by declared knowhow first, then the AI total. "
                          "It is your declared input beside the AI scores — the AI scores themselves are unchanged, "
                          "and confirming a case other than the AI's top rank still needs a typed reason."),
        "saved_at": stored.get("at"),
        "saved_by": stored.get("operator") or "",
    }
