"""Live step status and the carry-forward between hotspot, D1, D2, D3, and the solution repository.

A link is broken only when its source exists and a field the next stage reads is missing.
The field names are the ones `stages.extract_fields` already maps.
"""
from __future__ import annotations

from typing import Any

from friday import stages

SOLUTION_FILES = {
    "D1": "artifacts/W1_Problem_and_success_snapshot.md",
    "D2": "artifacts/W2_Architecture_options_and_decision.md",
    "D3": "artifacts/W3_Future-state_solution_and_workflow.md",
}

_STEPS = (
    ("input", "Choose input", "Upload a problem-statement PDF, or start the workbook cases."),
    ("start", "Start", "Score the use cases."),
    ("results", "Use cases", "Color-coded tiles, the top three, and the case you confirm."),
    ("D1", "Problem and success", "D1 reads the confirmed case."),
    ("D2", "Options and decision", "D2 reads the problem and use-case context from D1."),
    ("D3", "Future state", "D3 reads D1 and D2. No separate use-case paste."),
)


def _clip(text: str, limit: int = 240) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _item(name: str, text: str) -> dict[str, Any]:
    body = (text or "").strip()
    return {"name": name, "present": bool(body), "preview": _clip(body)}


def pipeline_steps(*, uploaded: bool, scored: bool, locked: bool, frozen: dict[str, bool]) -> list[dict[str, Any]]:
    """One running step: the first step whose output is not in place yet. The rest wait or are completed."""
    done = {
        "input": bool(uploaded or scored or locked),
        "start": bool(scored or locked),
        "results": bool(locked),
        "D1": bool(frozen.get("D1")),
        "D2": bool(frozen.get("D2")),
        "D3": bool(frozen.get("D3")),
    }
    active_set = False
    steps = []
    for sid, title, detail in _STEPS:
        if done[sid]:
            live = "completed"
        elif not active_set:
            live = "running"
            active_set = True
        else:
            live = "waiting"
        steps.append({"id": sid, "title": title, "detail": detail, "live": live, "active": live == "running"})
    return steps


def _link(lid: str, src: str, dest: str, label: str, items: list[dict[str, Any]], source_present: bool,
          optional: set[str] | None = None) -> dict[str, Any]:
    optional = optional or set()
    missing = [item["name"] for item in items if not item["present"] and item["name"] not in optional]
    broken = bool(source_present and missing)
    if source_present and not missing:
        live = "completed"
    else:
        live = "waiting"
    return {
        "id": lid,
        "from": src,
        "to": dest,
        "label": label,
        "live": live,
        "ok": not broken,
        "broken": broken,
        "missing": missing,
        "carries": items,
    }


def carry(*, lock: dict[str, Any] | None, d1: str, d2: str, frozen: dict[str, bool],
          solution_files: list[str], problem: str, prompt_ready: bool, analysis_ready: bool) -> list[dict[str, Any]]:
    fields = stages.extract_fields(d1 or "", d2 or "")
    case_id = str((lock or {}).get("case_id") or "")
    title = str((lock or {}).get("case_title") or (lock or {}).get("title") or "")
    files = set(solution_files or [])
    solution_items = []
    for deliverable, rel in SOLUTION_FILES.items():
        if not frozen.get(deliverable):
            solution_items.append({"name": deliverable, "present": False, "preview": "Not frozen yet"})
        elif rel in files:
            solution_items.append({"name": deliverable, "present": True, "preview": rel})
        else:
            solution_items.append({"name": deliverable, "present": False, "preview": "Frozen, not copied yet"})
    frozen_any = any(frozen.get(deliverable) for deliverable in SOLUTION_FILES)
    copied = [item for item in solution_items if item["present"]]
    if frozen_any and len(copied) == sum(1 for deliverable in SOLUTION_FILES if frozen.get(deliverable)):
        solution_live = "completed"
    else:
        solution_live = "waiting"
    d1_text = bool((d1 or "").strip())
    d2_text = bool((d2 or "").strip())
    prompt_items = [
        _item("problem_statement", problem),
        _item("market_prompt", "context/research/market_prompt.md" if prompt_ready else ""),
        _item("market_analysis", "context/research/market_analysis.md" if analysis_ready else ""),
    ]
    market_source = bool(lock) or bool((problem or "").strip()) or d1_text
    market_missing = [item["name"] for item in prompt_items if item["name"] != "market_analysis" and not item["present"] and item["name"] != "problem_statement"]
    if d1_text and not (problem or "").strip():
        market_missing.append("problem_statement")
    market_broken = bool(market_source and market_missing)
    return [
        _link("hotspot-d1", "hotspot", "D1", "Confirmed case into D1",
              [_item("case_id", case_id), _item("title", title)], bool(lock)),
        _link("d1-d2", "D1", "D2", "Problem and use-case context into D2",
              [_item("problem_statement", fields["problem_statement"]),
               _item("use_case_context", fields["use_case_context"])], d1_text),
        _link("d1-d2-d3", "D1+D2", "D3", "D1 problem and D2 current state into D3",
              [_item("problem_statement", fields["problem_statement"]),
               _item("use_case_context", fields["use_case_context"]),
               _item("current_state", fields["current_state"])], d1_text and d2_text),
        {
            "id": "problem-market",
            "from": "problem",
            "to": "market",
            "label": "Problem statement into the market prompt",
            "live": "completed" if prompt_ready and not market_broken else "waiting",
            "ok": not market_broken,
            "broken": market_broken,
            "missing": market_missing,
            "carries": prompt_items,
        },
        {
            "id": "frozen-solution",
            "from": "D1–D3",
            "to": "solution",
            "label": "Frozen deliverables into the solution repository",
            "live": solution_live,
            "ok": True,
            "broken": False,
            "missing": [item["name"] for item in solution_items if frozen.get(item["name"]) and not item["present"]],
            "carries": solution_items,
        },
    ]


def collaboration(steps: list[dict[str, Any]], tradeoffs: str) -> dict[str, Any]:
    active = next((step for step in steps if step.get("active")), None)
    aid = active["id"] if active else ""
    seats = {"start": "A1a", "results": "A1a", "D1": "A2", "D2": "A4", "D3": "A5"}
    locked = any(step["id"] == "results" and step["live"] == "completed" for step in steps)
    drafted = any(step["id"] == "D3" and step["live"] == "completed" for step in steps)
    engineering = aid in ("D1", "D2", "D3")

    def act(who: str, label: str, view: str, live: str) -> dict[str, str]:
        return {"who": who, "label": label, "view": view, "live": live}

    return {
        "human_owner": "operator",
        "ai_seat": seats.get(aid, ""),
        "active_step": aid,
        "tradeoffs": tradeoffs,
        "actions": [
            act("human", "Choose the input and start", "hotspot",
                "running" if aid in ("input", "start") else "completed"),
            act("human", "Confirm the use case", "hotspot",
                "completed" if locked else ("running" if aid == "results" else "waiting")),
            act("ai", "Draft the active stage", "solution_engineering",
                "completed" if drafted else ("running" if engineering else "waiting")),
            act("human", "Review and freeze", "console",
                "completed" if drafted else ("running" if engineering else "waiting")),
        ],
    }
