"""A1a scoring arithmetic, stability flag, and the human case confirmation that writes the case lock."""
from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from friday.config import Config
from friday.ledger import DecisionLog
from friday.schemas import A1aOut, CaseLock
from friday.util import now_iso, read_json, read_yaml, write_json, write_yaml


class SelectionError(ValueError):
    pass


def weighted(scores: dict[str, int], weights: dict[str, int]) -> float:
    return round(sum(w * scores[k] / 5 for k, w in weights.items()), 2)


def validate_scores(out: dict[str, Any], weights: dict[str, int], case_ids: list[str]) -> A1aOut:
    try:
        parsed = A1aOut.model_validate(out)
    except ValidationError as e:
        raise SelectionError(str(e)) from e
    if sum(weights.values()) != 100:
        raise SelectionError("selection weights must sum to exactly 100")
    got = {c.case_id for c in parsed.cases}
    missing = [c for c in case_ids if c not in got]
    if missing:
        raise SelectionError(f"cases without a score: {missing}")
    for c in parsed.cases:
        lack = [k for k in weights if k not in c.scores]
        if lack:
            raise SelectionError(f"{c.case_id} missing criteria {lack}")
    return parsed


def rank(parsed: A1aOut, weights: dict[str, int]) -> list[dict[str, Any]]:
    rows = [{"case_id": c.case_id, "total": weighted(c.scores, weights), "scores": c.scores,
             "feasibility": c.feasibility, "rationale": c.rationale, "risks": c.risks,
             "prototype_vs_mock": c.prototype_vs_mock} for c in parsed.cases]
    return sorted(rows, key=lambda r: (-r["total"], r["case_id"]))


def stability(first: A1aOut, second: A1aOut | None, delta: int) -> dict[str, Any]:
    if second is None:
        return {"stable": None, "reasons": ["second family not run"]}
    reasons = []
    if first.recommended_case_id != second.recommended_case_id:
        reasons.append(f"recommendations differ: {first.recommended_case_id} vs {second.recommended_case_id}")
    b = {c.case_id: c.scores for c in second.cases}
    for c in first.cases:
        for k, v in c.scores.items():
            if c.case_id in b and k in b[c.case_id] and abs(v - b[c.case_id][k]) >= delta:
                reasons.append(f"{c.case_id}.{k}: {v} vs {b[c.case_id][k]}")
    return {"stable": not reasons, "reasons": reasons}


def save_selection(cfg: Config, first: dict[str, Any], second: dict[str, Any] | None, run_ids: list[str],
                   case_titles: dict[str, str]) -> dict[str, Any]:
    weights = cfg.pipeline["selection_weights"]
    ids = list(case_titles)
    p1 = validate_scores(first, weights, ids)
    p2 = validate_scores(second, weights, ids) if second else None
    ranking = rank(p1, weights)
    for r in ranking:
        r["title"] = case_titles.get(r["case_id"], r["case_id"])
    sel = {"at": now_iso(), "weights": weights, "ranking": ranking, "recommended": p1.recommended_case_id,
           "stability": stability(p1, p2, int(cfg.pipeline["stability_delta"])), "run_ids": run_ids,
           "second_ranking": rank(p2, weights) if p2 else None,
           "lock_facts": {c.case_id: c.lock_facts.model_dump() for c in p1.cases}}
    write_json(cfg.paths.state / "selection.json", sel)
    return sel


def load_selection(cfg: Config) -> dict[str, Any] | None:
    return read_json(cfg.paths.state / "selection.json", None)


def confirm(cfg: Config, decisions: DecisionLog, case_id: str, operator: str, reason: str = "",
            facts_override: dict[str, Any] | None = None) -> dict[str, Any]:
    if not operator:
        raise SelectionError("FRIDAY_OPERATOR is required to confirm a case")
    sel = load_selection(cfg)
    if not sel:
        raise SelectionError("no A1a scores yet: run selection first")
    ids = [r["case_id"] for r in sel["ranking"]]
    if case_id not in ids:
        raise SelectionError(f"unknown case {case_id}; choose one of {ids}")
    top = sel["ranking"][0]["case_id"]
    override = case_id != top
    if override and not reason.strip():
        raise SelectionError("choosing a case other than the top-ranked one needs a typed reason")
    facts = dict(sel["lock_facts"][case_id])
    facts.update(facts_override or {})
    title = next(r["title"] for r in sel["ranking"] if r["case_id"] == case_id)
    lock = {"case_id": case_id, "case_title": title, "confirmed_by": operator, "confirmed_at": now_iso(),
            "override": override, "override_reason": reason or None, **facts}
    try:
        CaseLock.model_validate(lock)
    except ValidationError as e:
        raise SelectionError(f"case lock refused: {e}") from e
    write_yaml(cfg.paths.case_locks, lock)
    decisions.record("case_override" if override else "case_confirm", operator, reason,
                     case_id=case_id, top_ranked=top, stable=sel["stability"].get("stable"))
    return lock


def load_lock(cfg: Config) -> dict[str, Any] | None:
    p = cfg.paths.case_locks
    return read_yaml(p) if p.exists() else None
