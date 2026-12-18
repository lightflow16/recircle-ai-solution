"""Scoring guardrails. Append a sentence in config/scoring_guardrails.yaml.

Code checks the ids in CODE_GUARDED. A new id is an instruction until a later
change checks it. The rendered list is sent to the maker and to the reviewer.
"""
from __future__ import annotations

from typing import Any

# Ids the gate already checks. The yaml must keep each one.
CODE_GUARDED = frozenset({
    "maker_reviewer",
    "diff_before_review",
    "low_sections_only",
    "carry_unchanged",
    "compute_overall",
    "question_drop",
})

# Maker, reviewer, and remediator for a scored deliverable.
QUALITY_GATE_AGENTS = frozenset({"A2", "A4", "A5", "A7", "A8", "A9"})


class GuardrailError(ValueError):
    pass


def validate_guardrails(doc: dict[str, Any] | None) -> list[dict[str, str]]:
    rows = (doc or {}).get("guardrails") if isinstance(doc, dict) else None
    if not isinstance(rows, list) or not rows:
        raise GuardrailError("config/scoring_guardrails.yaml needs a guardrails list")
    cleaned: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise GuardrailError("each scoring guardrail needs an id and a one-sentence instruction")
        ident = str(row.get("id") or "").strip()
        text = " ".join(str(row.get("text") or "").split())
        if not ident or not text:
            raise GuardrailError("each scoring guardrail needs an id and a one-sentence instruction")
        if ident in seen:
            raise GuardrailError(f"duplicate scoring guardrail {ident}")
        seen.add(ident)
        cleaned.append({"id": ident, "text": text})
    missing = sorted(CODE_GUARDED - seen)
    if missing:
        raise GuardrailError(f"scoring guardrails removed a code check: {missing}")
    return cleaned


def render(rows: list[dict[str, str]]) -> str:
    lines = [
        "Scoring guardrails. These hold a score steady across a revision.",
        "Append the next one in config/scoring_guardrails.yaml. One item, one sentence.",
    ]
    lines.extend(f"{i}. {row['text']}" for i, row in enumerate(rows, 1))
    return "\n".join(lines) + "\n"


def same_model(seats: dict[str, Any], left: str, right: str) -> bool:
    """True when two seats would score and review on the same model or family."""
    a, b = seats[left], seats[right]
    return a.family == b.family or a.model == b.model
