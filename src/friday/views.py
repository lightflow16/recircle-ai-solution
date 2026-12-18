"""Payloads for the five console views. Scoring and deliverable text stay where they already live."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from friday import handoff, hotspot, human_knowhow, intake, interviews, market, solution_repo, team_inputs, workforce
from friday.stages import contract
from friday.util import read_json

VIEWS = (
    ("hotspot", "Use case selection"),
    ("solution_engineering", "Product design"),
    ("sdlc_engineering", "Build"),
    ("console", "Agent console"),
    ("solution", "Solution"),
)

IT_SIDE = ("operation", "risk", "compliance", "engineer", "architect", "security", "technology", "cio", "cdo", "developer")
ORG = (
    ("feasibility", "IT feasibility", ("feasib",)),
    ("ownership", "Ownership and budget shifting from COO/CFO to CIO/CDO", ("coo", "cfo", "cio", "cdo", "ownership", "budget")),
    ("power", "Power struggles", ("power struggle",)),
    ("resistance", "Resistance", ("resist",)),
    ("adoption", "Adoption risk", ("adoption",)),
    ("value", "Business value", ("business value", "value")),
)
PROMPTS = (
    ("STAGE-W1-TEMPLATE", "prompts/STAGE_W1_template.md"),
    ("SOL-001", "prompts/A2_d1_author.md"),
    ("STAGE-W1-REVIEW", "prompts/STAGE_W1_review.md"),
    ("SOL-004", "prompts/A3_options.md"),
    ("STAGE-W2-TEMPLATE", "prompts/STAGE_W2_template.md"),
    ("SOL-005", "prompts/A4_decision.md"),
    ("STAGE-W2-REVIEW", "prompts/STAGE_W2_review.md"),
    ("STAGE-W3-TEMPLATE", "prompts/STAGE_W3_template.md"),
    ("SOL-006", "prompts/A5_future_state.md"),
    ("STAGE-W3-REVIEW", "prompts/STAGE_W3_review.md"),
)
# Section list for solution engineering. Engineering intelligence, the decision
# register, and workforce planning stay off these lists; they join the agent
# console later.
SOLUTION_SECTIONS = (
    ("business_discovery", "Business Discovery", "Problem statement and the confirmed case."),
    ("interviews", "Interviews", "Named roster, SDLC reassessment, and the meeting transcripts."),
    ("current_state", "Current-State Analysis", "Business context beside the IT context."),
    ("pain_points", "Pain Point Analysis", "Pain areas mapped in D1."),
    ("root_cause", "Root Cause Analysis", "Causes named from the pain areas."),
    ("requirements", "Business Requirements", "Stakeholders, interests, concerns, and key constraints."),
    ("innovation", "Innovation Studio", "Options drawn from the selected case."),
    ("architecture", "Architecture Studio", "Pros, cons, and the organisational balance."),
    ("future_state", "Future-State Design", "D3 continues from D1 and D2."),
    ("poc", "POC Strategy", "Out of scope until D1–D3 are in place."),
)
# Domain moves that are not the SDLC rail. They stay on solution engineering.
DIFFERENTIATORS = (
    ("evidence", "Evidence before build",
     "The case is scored and confirmed before D1. A generic backlog item does not enter the chain."),
    ("tradeoff", "Business and IT on one surface",
     "Stakeholder sides and the business-versus-IT trade-off stay beside the stage that produces them."),
    ("market", "Market questions leave the pipeline",
     "Who else has the problem, current solutions, market share, and the new value go to an external research harness with this problem statement."),
    ("freeze", "A person freezes the handoff",
     "The next stage reads only what a person accepted. An agent draft is not the handoff."),
)
SDLC_SECTIONS = (
    ("requirements", "Requirements Engineering", "D1 stakeholders, constraints, and success measures."),
    ("architecture", "Architecture & Design", "D2 options, pros and cons, and the chosen option."),
    ("uiux", "UI/UX Design", "Experience of this console and of the built solution."),
    ("development", "Development", "Agent code turns: branch, checkout, build, and test."),
    ("integration", "Integration", "Deliverables and the solution repository stay on one chain."),
    ("quality", "Quality Engineering", "Review on the branch before the operator merge."),
    ("ai", "AI Engineering", "Agent seats for the code turn."),
    ("security", "Security", "Constraints and safeguards travel with the change."),
    ("deployment", "Deployment", "The operator merges the branch into main."),
    ("documentation", "Documentation", "Check-in subject is the release note."),
)


def _named(text: str, title: str) -> str:
    lines = text.splitlines()
    start = None
    level = 0
    want = title.lower()
    for i, line in enumerate(lines):
        match = re.match(r"^(#{1,6})\s+(.*)$", line)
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


def _table(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or set(cells[0]) <= set("-: "):
            continue
        if cells[0].lower() in ("role", "pain point id", "id", "success measure", "criterion"):
            continue
        rows.append(cells)
    return rows


def _bullets(section: str) -> list[str]:
    out = []
    for line in section.splitlines():
        line = line.strip()
        if line.startswith(("-", "*")):
            out.append(line.lstrip("-* ").strip())
    return out


def _side(role: str) -> str:
    low = role.lower()
    return "it" if any(word in low for word in IT_SIDE) else "business"


def _clip(text: str, limit: int = 700) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _stakeholders(d1: str, register: list[dict[str, Any]]) -> list[dict[str, str]]:
    by_role = {str(person.get("role") or "").lower(): person for person in register if isinstance(person, dict)}
    rows = _table(_named(d1, "Stakeholders"))
    people = []
    if rows:
        for cells in rows:
            role = cells[0]
            reg = by_role.get(role.lower()) or {}
            never = reg.get("never_do") or []
            interest = cells[3] if len(cells) > 3 else (cells[1] if len(cells) > 1 else "")
            people.append({"role": role, "interest": interest, "concern": str(never[0]) if never else "", "side": _side(role)})
        return people
    for person in register:
        if not isinstance(person, dict):
            continue
        role = str(person.get("role") or person.get("owner_role") or "")
        never = person.get("never_do") or []
        people.append({
            "role": role,
            "interest": str(person.get("purpose") or ""),
            "concern": str(never[0]) if never else "",
            "side": _side(role),
        })
    return people


def _pains(d1: str) -> list[dict[str, str]]:
    pains = []
    for cells in _table(_named(d1, "Pain")):
        if not cells or not cells[0].upper().startswith("PP-"):
            continue
        pains.append({
            "id": cells[0],
            "need": cells[1] if len(cells) > 1 else "",
            "source": cells[2] if len(cells) > 2 else "",
        })
    return pains


def _options(root: Path) -> list[dict[str, str]]:
    raw = read_json(root / "context" / "artifacts" / "A3.json", {}) or {}
    out = []
    for opt in raw.get("options") or []:
        if not isinstance(opt, dict):
            continue
        out.append({
            "id": str(opt.get("id") or ""),
            "name": str(opt.get("name") or ""),
            "decision_path": str(opt.get("decision_path") or ""),
        })
    return out


def _live(deliverable: str, frozen: dict[str, bool], stage: str) -> str:
    if deliverable == "D4":
        return "out of scope"
    if frozen.get(deliverable):
        return "completed"
    if stage == deliverable:
        return "running"
    return "waiting"


def _chain(frozen: dict[str, bool], stage: str) -> list[dict[str, Any]]:
    return [
        {"id": "D1", "title": "Problem and success", "state": "frozen" if frozen.get("D1") else "open",
         "live": _live("D1", frozen, stage),
         "inputs": "Selected use case, the D1 prompt, and the D1 template.",
         "captures": ["problem statement", "business context", "stakeholders and roles", "primary interests and concerns", "key constraints"]},
        {"id": "D2", "title": "Options and decision", "state": "frozen" if frozen.get("D2") else ("ready" if frozen.get("D1") else "waiting"),
         "live": _live("D2", frozen, stage),
         "inputs": "D1 plus at least two architectural options.",
         "captures": ["pros and cons", "justification of the chosen option", "IT feasibility against organisational dynamics"]},
        {"id": "D3", "title": "Future state", "state": "frozen" if frozen.get("D3") else ("ready" if frozen.get("D1") and frozen.get("D2") else "waiting"),
         "live": _live("D3", frozen, stage),
         "inputs": "D1 and D2 only. No separate use-case paste.",
         "captures": ["updated organisation and task structure", "stakeholder mapping", "how value is realised", "continuity with D1 and D2"]},
        {"id": "D4", "title": "POC", "state": "out of scope", "live": "out of scope",
         "inputs": "Out of scope until D1–D3 templates and prompts are in use.",
         "captures": []},
    ]


def build(rt: Any, machine: Any) -> dict[str, Any]:
    from friday import selection

    root = rt.paths.root
    sel = hotspot.decorate(selection.load_selection(rt.cfg))
    lock = selection.load_lock(rt.cfg)
    d1 = machine.store.text("D1") if machine.store.latest("D1") else ""
    d2 = machine.store.text("D2") if machine.store.latest("D2") else ""
    register = read_json(rt.paths.stakeholders, []) or []
    if not isinstance(register, list):
        register = []
    people = _stakeholders(d1, register)
    team15 = team_inputs.load(rt.paths)
    if not any(p["role"].lower() in {"team 15", "your team"} for p in people):
        people.append({
            "role": "Your team",
            "interest": _clip(team15["know_how"]) or "Business know-how, research, and notes added on this console.",
            "concern": "",
            "side": "business",
        })
    tradeoffs = _named(d2, "Trade-offs") or _named(d2, "Trade offs")
    trade_low = tradeoffs.lower()
    dynamics = [{"id": key, "label": label, "covered": any(token in trade_low for token in tokens)} for key, label, tokens in ORG]
    prompts = [{"id": pid, "path": rel, "present": (root / rel).is_file()} for pid, rel in PROMPTS]
    frozen = {d: bool(machine.frozen(d)) for d in ("D1", "D2", "D3")}
    stage = machine.stage()
    spec = contract()["stages"]
    problem_full = _named(d1, "Problem Statement") or _named(d1, "Problem and context")
    business_full = _named(d1, "Business Context") or _named(d1, "Problem and context")
    constraints = _bullets(_named(d1, "Key Constraints")) or _bullets(_named(d1, "Constraint"))
    case = {"case_id": lock.get("case_id"), "title": lock.get("case_title")} if lock else None
    case_text = ""
    if case and case.get("case_id"):
        case_file = root / "context" / "cases" / f"{case['case_id']}.md"
        if case_file.is_file():
            case_text = case_file.read_text(encoding="utf-8")
    uploaded = intake.public(intake.load(rt.paths))
    steps = handoff.pipeline_steps(uploaded=bool(uploaded.get("uploaded")), scored=bool(sel and sel.get("rows")),
                                   locked=bool(lock), frozen=frozen)
    research = market.packet(case, _clip(problem_full, 4000), _clip(business_full, 4000), constraints)
    prompt_path = market.publish(root, research)
    analysis = market.read_analysis(root)
    snap = solution_repo.snapshot(root)
    links = handoff.carry(lock=lock, d1=d1, d2=d2, frozen=frozen, solution_files=list(snap.get("files") or []),
                          problem=problem_full, prompt_ready=bool(prompt_path), analysis_ready=bool(analysis.get("present")))
    domain_name = (case or {}).get("title") or "No case confirmed"
    a2b = read_json(root / "context" / "artifacts" / "A2b.json", {}) or {}
    if not isinstance(a2b, dict):
        a2b = {}
    a2a = read_json(root / "context" / "artifacts" / "A2a.json", {}) or {}
    return {
        "views": [{"id": vid, "title": title} for vid, title in VIEWS],
        "pipeline": steps,
        "handoffs": links,
        "collaboration": handoff.collaboration(steps, _clip(tradeoffs)),
        "hotspot": {
            "scores": sel,
            "intake": uploaded,
            "lock": {"case_id": lock.get("case_id"), "title": lock.get("case_title")} if lock else None,
            "d1_enabled": bool(lock),
            "legend_note": "Red is Very poor and Weak. Amber is Moderate. Green is Strong and Excellent.",
            "single_case": True,
            "case_text": case_text,
            "collaboration": human_knowhow.collaboration(root, sel, human_knowhow.load(rt.paths)),
            "team_inputs": team_inputs.public(team15),
        },
        "solution_engineering": {
            "case": case,
            "problem": _clip(problem_full),
            "business_context": _clip(business_full),
            "constraints": constraints,
            "stakeholders": people,
            "interviews": interviews.materialise(
                root / "context" / "interviews", a2b, a2a if isinstance(a2a, dict) else {},
                workforce=read_json(root / "context" / "artifacts" / "workforce.json", {}) or None,
                open_questions=(lock.get("open_questions") if isinstance(lock, dict) else None),
                home=root,
            ),
            "workforce": workforce.for_view(read_json(root / "context" / "artifacts" / "workforce.json", {}) or {}),
            "pains": _pains(d1),
            "root_cause": _clip(_named(d1, "Root Cause") or _named(d1, "Root cause")),
            "options": _options(root),
            "sections": [{"id": sid, "name": name, "detail": detail} for sid, name, detail in SOLUTION_SECTIONS],
            "tradeoffs": _clip(tradeoffs),
            "org_dynamics": dynamics,
            "chain": _chain(frozen, stage),
            "prompts": prompts,
            "templates": {d: spec[d]["template_sections"] for d in ("D1", "D2", "D3")},
            "d4": "Out of scope. D1–D3 templates and prompts come first.",
            "domain": {
                "name": domain_name,
                "boundary": "These sit beside the SDLC rail. They are not branch, checkout, build, test, review, check-in, or merge.",
                "differentiators": [{"id": key, "title": title, "text": text} for key, title, text in DIFFERENTIATORS],
            },
            "market": {
                "handoff": research["handoff"],
                "note": research["note"],
                "prompt_path": research["prompt_path"],
                "analysis_path": research["analysis_path"],
                "questions": research["questions"],
                "context": {
                    "case_id": research["context"]["case_id"],
                    "title": research["context"]["title"],
                    "problem_statement": _clip(research["context"]["problem_statement"]),
                    "business_context": _clip(research["context"]["business_context"]),
                },
                "published": bool(prompt_path),
                "analysis": analysis,
            },
        },
        "sdlc_engineering": {
            "sections": [{"id": sid, "name": name, "detail": detail} for sid, name, detail in SDLC_SECTIONS],
            "note": "Build is these sections. Code changes follow branch, checkout, build, test, review, check-in, and merge.",
            "queued_for_console": ["Engineering intelligence", "Decision register", "Workforce planning"],
        },
        "solution": snap,
    }
