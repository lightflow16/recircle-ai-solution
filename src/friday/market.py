"""Market-analysis handoff for the selected problem.

The four questions and the problem context are written for an external research
harness. This module does not search, scrape, or call a model. It reads the
analysis file that harness writes back.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

QUESTIONS = (
    ("who_else", "Who else has the problem",
     "Who else has this problem? Name the organisations, roles, or industries that share it. Use only the problem statement and context in this prompt."),
    ("solutions", "Current market solutions",
     "What are the current market solutions for this problem? Name what a buyer would compare, and what each one does."),
    ("share", "Market share and context",
     "What is the market share, and what context sits around it? If a figure is not supported by the context in this prompt, say it is unknown."),
    ("value", "The new value this solution brings",
     "What new value does this solution bring that those current solutions do not?"),
)

PROMPT_REL = "context/research/market_prompt.md"
ANALYSIS_REL = "context/research/market_analysis.md"
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def packet(case: dict[str, Any] | None, problem: str, business: str, constraints: list[str]) -> dict[str, Any]:
    case = case or {}
    context = {
        "case_id": str(case.get("case_id") or ""),
        "title": str(case.get("title") or ""),
        "problem_statement": (problem or "").strip(),
        "business_context": (business or "").strip(),
        "constraints": [c for c in constraints if c],
    }
    prompt = render_prompt(context)
    return {
        "handoff": "external",
        "note": "Pass this prompt and context to an external research harness. This pipeline does not run that research.",
        "prompt_path": PROMPT_REL,
        "analysis_path": ANALYSIS_REL,
        "questions": [{"id": qid, "title": title, "ask": ask} for qid, title, ask in QUESTIONS],
        "context": context,
        "prompt": prompt,
    }


def render_prompt(context: dict[str, Any]) -> str:
    title = context.get("title") or "(no case confirmed)"
    case_id = context.get("case_id") or "(none)"
    problem = context.get("problem_statement") or "(The problem statement is not drafted yet. Use the case title only, and do not invent the statement.)"
    business = context.get("business_context") or "(Business context is not drafted yet.)"
    constraints = context.get("constraints") or []
    constraint_lines = "\n".join(f"- {item}" for item in constraints) or "- (none captured yet)"
    questions = "\n\n".join(f"### {title}\n\n{ask}" for _qid, title, ask in QUESTIONS)
    headings = "\n".join(f"## {title}" for _qid, title, _ask in QUESTIONS)
    return f"""# Market analysis prompt

Hand this file to an external research harness. This pipeline does not run that research.

## Case

{case_id} · {title}

## Problem statement

{problem}

## Business context

{business}

## Constraints

{constraint_lines}

## Questions

{questions}

## How to answer

Write markdown only. Use these headings, in this order:

{headings}

Save that file as {ANALYSIS_REL}. Leave a figure unknown when this prompt does not support it.
"""


def publish(root: Path, body: dict[str, Any]) -> str | None:
    """Write the prompt when a case or a problem statement exists. Return the relative path."""
    context = body.get("context") or {}
    if not (context.get("title") or context.get("problem_statement")):
        return None
    path = root / PROMPT_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    text = body.get("prompt") or ""
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")
    return PROMPT_REL


def _section(text: str, title: str) -> str:
    lines = text.splitlines()
    start = None
    level = 0
    want = title.lower()
    for i, line in enumerate(lines):
        match = HEADING.match(line.strip())
        if not match:
            continue
        heading = match.group(2).strip().lower()
        if start is None and heading.startswith(want):
            start = i
            level = len(match.group(1))
            continue
        if start is not None and len(match.group(1)) <= level:
            return "\n".join(lines[start + 1:i]).strip()
    if start is None:
        return ""
    return "\n".join(lines[start + 1:]).strip()


def read_analysis(root: Path) -> dict[str, Any]:
    path = root / ANALYSIS_REL
    if not path.is_file():
        sections = [{"id": qid, "title": title, "text": ""} for qid, title, _ask in QUESTIONS]
        return {"present": False, "path": ANALYSIS_REL, "sections": sections}
    text = path.read_text(encoding="utf-8")
    sections = [{"id": qid, "title": title, "text": _section(text, title)} for qid, title, _ask in QUESTIONS]
    return {"present": any(row["text"].strip() for row in sections), "path": ANALYSIS_REL, "sections": sections}
