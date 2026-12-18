"""Stage contract for D1, D2, and D3: templates, mapped fields, and line-by-line checks.

The template step has a code baseline (`materialise_template`) and a prompt.
The input prompt is the existing author template, shaped the same way for D2 as for D1.
The review prompt states the checks. Code runs the checks. A draft is not complete until they pass.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from friday.util import read_yaml

ROOT = Path(__file__).resolve().parents[2]
TAG = re.compile(r"\b(FACT|DERIVED|ASSUMPTION|HYPOTHESIS|RECOMMENDATION)\b", re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
SMALL_MODEL = re.compile(r"gemma|qwen|phi|e4b|\b4b\b", re.I)


class StageError(ValueError):
    pass


@lru_cache(maxsize=1)
def contract() -> dict[str, Any]:
    return read_yaml(ROOT / "config" / "stage_contract.yaml")


@lru_cache(maxsize=1)
def output_checks() -> dict[str, Any]:
    return read_yaml(ROOT / "config" / "output_checks.yaml")


@lru_cache(maxsize=1)
def autonomy() -> dict[str, Any]:
    return read_yaml(ROOT / "config" / "autonomy.yaml")


def schedule_text(stage: str | None = None) -> str:
    sch = contract()["schedule"]
    lines = [
        f"Session date: {sch['session_date']}",
        f"Window: {sch['window']}",
        f"Active hours: {sch['active_hours']}",
        f"Run budget: {sch['run_minutes']} minutes",
    ]
    marks = sch["marks_minutes"]
    if stage:
        lines.append(f"This stage ({stage}) mark: {marks[stage]} minutes. Stay inside it.")
    else:
        lines.append("Stage marks (minutes): " + ", ".join(f"{k} {v}" for k, v in marks.items()))
    return "\n".join(lines)


def materialise_template(stage: str, case_title: str) -> str:
    """Code baseline for the template step. D2 copies D1's shape: answer first, then sections, then open questions."""
    spec = contract()["stages"][stage]
    lines = [f"# {stage} {spec['title']} ({case_title})", "", schedule_text(stage), ""]
    if stage == "D2":
        lines += ["Baseline: the D1 template. Same rhythm. Current state is the section D3 will read.", ""]
    for section in spec["template_sections"]:
        lines += [f"## {section}", ""]
    return "\n".join(lines).rstrip() + "\n"


def section(text: str, pattern: str) -> str:
    rx = re.compile(pattern, re.I)
    lines = text.splitlines()
    start: int | None = None
    level = 0
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if not m:
            continue
        if start is None and rx.search(m.group(2)):
            start = i
            level = len(m.group(1))
            continue
        if start is not None and len(m.group(1)) <= level:
            return "\n".join(lines[start:i]).strip()
    if start is None:
        return ""
    return "\n".join(lines[start:]).strip()


def extract_fields(d1_text: str, d2_text: str | None = None) -> dict[str, str]:
    problem = section(d1_text, r"problem")
    context = section(d1_text, r"context|use case") or problem
    current = section(d2_text, r"current state") if d2_text else ""
    return {"problem_statement": problem, "use_case_context": context, "current_state": current}


def d3_prompt_inputs(d1_text: str, d2_text: str, d_spec: str, human_note: str) -> dict[str, str]:
    """D3 receives D1's problem and use-case context, and D2's current state. No case slice and no case lock."""
    fields = extract_fields(d1_text, d2_text)
    missing = [name for name in ("problem_statement", "use_case_context", "current_state") if not fields[name].strip()]
    if missing:
        raise StageError("D3 is missing mapped fields: " + ", ".join(missing))
    forbidden = set(contract()["stages"]["D3"]["forbidden_inputs"])
    ctx = {
        "schedule": schedule_text("D3"),
        "d_spec": d_spec,
        "d1_problem": fields["problem_statement"],
        "d1_use_case": fields["use_case_context"],
        "d2_current_state": fields["current_state"],
        "human_note": human_note or "(none)",
    }
    overlap = forbidden & set(ctx)
    if overlap:
        raise StageError(f"D3 context must not carry {sorted(overlap)}")
    return ctx


def _normalize(line: str) -> str:
    text = TAG.sub("", line)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text.strip(" -:;")


def _content_lines(text: str) -> list[tuple[int, str]]:
    out = []
    in_fence = False
    for i, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line or HEADING.match(line) or re.fullmatch(r"\|?[\s|:-]+\|?", line):
            continue
        out.append((i, line))
    return out


def line_review(stage: str, text: str) -> list[str]:
    """Required points and repeated lines. V3 concision is not a character cap or a heading allow-list."""
    spec = output_checks()["stages"][stage]
    failures: list[str] = []
    blob = text.lower()
    for point in spec["required_points"]:
        if point.lower() not in blob:
            failures.append(f"missed: required point {point!r} does not appear")
    seen: dict[str, int] = {}
    for i, line in _content_lines(text):
        key = _normalize(line)
        if not key:
            continue
        if key in seen:
            failures.append(f"loop: line {i} repeats line {seen[key]}")
        else:
            seen[key] = i
    return failures


def diagnose(text: str, model_id: str = "", tokens_in: int | None = None, tokens_out: int | None = None) -> dict[str, Any]:
    """Separate a repetition loop (prompt or pipeline) from a short draft on a small model."""
    repeats = []
    seen: dict[str, int] = {}
    for i, line in _content_lines(text):
        key = _normalize(line)
        if key and key in seen:
            repeats.append({"line": i, "first": seen[key], "text": line[:120]})
        elif key:
            seen[key] = i
    small = bool(SMALL_MODEL.search(model_id or ""))
    short = len(text.split()) < 80
    if repeats:
        cause = "prompt_or_pipeline"
        reason = "The same line appears more than once. That is a prompt or pipeline constraint, not model size."
    elif small and short:
        cause = "model_capability"
        reason = "The draft is under 80 words on a 4B-class model, with no repeated line. Record token counts before switching models."
    else:
        cause = None
        reason = "No repeat loop and no short-draft signal."
    return {"cause": cause, "reason": reason, "repeats": repeats, "model": model_id,
            "tokens_in": tokens_in, "tokens_out": tokens_out}


def check_stage_pack(template_ids: set[str]) -> None:
    for stage, spec in contract()["stages"].items():
        for key in ("template_prompt", "input_prompt", "review_prompt"):
            pid = spec[key]
            if pid not in template_ids:
                raise StageError(f"{stage} {key} {pid} is not in the registry")
        if spec.get("separate_use_case_input"):
            raise StageError(f"{stage} must not take a separate use-case input")
