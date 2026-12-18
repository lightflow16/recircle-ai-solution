"""Named roster and meeting transcripts for synthetic interviews.

A2b still returns every interview in context/artifacts/A2b.json. This assigns
a stable name to each seat, writes one transcript per meeting, and keeps a
published roster. SDLC reassesses gaps internally before any further business
time is booked. Business follow-ups stay brief, and a person already heard is
not called back.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from friday.util import write_text

_SAFE = re.compile(r"[^A-Za-z0-9_-]+")
FOLLOW_UP_CAP = 2
RULE = (
    "SDLC meets internally before anyone else is asked for time. "
    "Business stakeholders, including a few IT people from their organisation, "
    "keep the first-round conversations already recorded. "
    "After that, at most two brief follow-ups are booked, and only for a gap "
    "the internal meeting cannot close. A person already interviewed is not called back."
)

# Standing delivery seats. The same people chair every case.
_SDLC = (
    {"id": "H01", "name": "Priya Raman", "role": "Product Owner"},
    {"id": "H02", "name": "Daniel Okonkwo", "role": "Engineering Manager"},
    {"id": "H03", "name": "Lena Ortiz", "role": "Solution Architect"},
    {"id": "H04", "name": "Hannah Berg", "role": "Quality & Governance Lead"},
)
_CASE_NAMES = (
    "Amira Hassan",
    "Jonah Ellison",
    "Sofia Nguyen",
    "Marcus Adeyemi",
    "Elena Vasquez",
    "Thomas Keller",
    "Nora Ibrahim",
    "Chris Patel",
    "Leila Mensah",
    "Owen Briggs",
    "Mina Cho",
    "Farah Qureshi",
)
_IT_CUES = ("operation", "platform", "system", "infrastructure", "application", "data", "technolog", "engineer", "architect", "security", "developer")
_HELD_IT = (
    ("CIT-1", "Customer platform owner"),
    ("CIT-2", "Customer data owner"),
)
_INTERNAL_GAPS = {"engineering"}
_GAP_SIDE = {
    "ownership": "business",
    "process": "business",
    "execution": "business",
    "authority": "business",
    "expertise": "business",
    "data": "customer_it",
    "source_data": "customer_it",
    "risk": "business",
    "compliance": "business",
    "exceptions": "business",
    "acceptance": "business",
    "users": "business",
    "engineering": "sdlc",
}
_GAP_CUES = {
    "ownership": ("decision", "sponsor", "owner"),
    "process": ("process", "merchant", "operation"),
    "execution": ("support", "frontline", "staff"),
    "authority": ("decision", "approv"),
    "expertise": ("expert", "domain", "specialist"),
    "data": ("data", "operation", "platform", "system"),
    "source_data": ("data", "operation", "platform", "system"),
    "risk": ("risk", "compliance"),
    "compliance": ("compliance", "regulat", "risk"),
    "exceptions": ("support", "escalat"),
    "acceptance": ("decision", "sponsor", "owner"),
    "users": ("customer", "user", "merchant"),
}
_SIDE_LABEL = {"sdlc": "SDLC", "business": "Business", "customer_it": "Business IT"}
_RAW = (
    ("context/artifacts/A1b.json", "A1b requirements"),
    ("context/artifacts/A2a.json", "A2a personas"),
    ("context/artifacts/A2b.json", "A2b interviews"),
    ("context/artifacts/A2c.json", "A2c journeys and KPIs"),
    ("context/artifacts/workforce.json", "Workforce and coverage"),
    ("context/artifacts/numbers.json", "Computed numbers"),
    ("context/decision_units.csv", "Decision-unit table"),
    ("context/stakeholders.json", "Stakeholder register"),
    ("context/interviews/roster.md", "Published roster"),
    ("context/interviews/index.md", "Meeting index"),
    ("context/interviews/transcripts.md", "Transcripts pulled together"),
)

# Business-side interview panel from the V3 evaluation instructions (Section 1
# and the Section 8 adversarial second look). These exact stakeholder_role
# names supplement the case roles in the interview list and in journey
# mapping. The Independent Senior Consulting-Quality Reviewer is the A8
# reviewer, never an interviewee: its quotes would be cited as business
# evidence, so it is excluded here and in the A2b prompt.
PANEL_ROLES = (
    "sceptical customer executive",
    "industry/domain expert",
    "industry / domain expert",
    "risk & compliance officer",
    "accountable implementation leader",
    "steering committee members",
    "steering committee",
    "cxo",
)
REVIEWER_ROLE = "independent senior consulting-quality reviewer"
# Operational seats picked first, as before the panel existed.
OPERATIONAL_WANTS = ("customer", "frontline", "decision", "risk")


def is_reviewer_role(role: str) -> bool:
    return REVIEWER_ROLE in str(role or "").lower()


def is_panel_role(role: str) -> bool:
    low = str(role or "").lower()
    return any(panel in low for panel in PANEL_ROLES)


def pick_interviewees(personas: list[dict[str, Any]], chosen: Any = None) -> list[str]:
    """Operational interviewees plus the V3 business-side panel.

    An explicit operator selection (`chosen`) wins unchanged. The reviewer
    persona is never picked, even if a register row names it.
    """
    if chosen:
        return list(chosen)
    pool = [
        p for p in personas or []
        if isinstance(p, dict) and p.get("persona_id") and not is_reviewer_role(p.get("stakeholder_role", ""))
    ]
    picked: list[str] = []
    for want in OPERATIONAL_WANTS:
        for p in pool:
            if want in str(p["stakeholder_role"]).lower() and p["persona_id"] not in picked:
                picked.append(p["persona_id"])
                break
    for p in pool:
        if len(picked) >= 4:
            break
        if p["persona_id"] not in picked:
            picked.append(p["persona_id"])
    for p in pool:
        if is_panel_role(p.get("stakeholder_role", "")) and p["persona_id"] not in picked:
            picked.append(p["persona_id"])
    return picked


def _safe_id(persona_id: str) -> str:
    cleaned = _SAFE.sub("", str(persona_id or "")).strip("-_")
    return cleaned or "interview"


def _roles(personas: dict[str, Any] | None) -> dict[str, str]:
    out = {}
    for row in (personas or {}).get("personas") or []:
        if isinstance(row, dict) and row.get("persona_id"):
            out[str(row["persona_id"])] = str(row.get("stakeholder_role") or row["persona_id"])
    return out


def _customer_it(role: str) -> bool:
    low = role.lower()
    return any(cue in low for cue in _IT_CUES)


def _case_people(personas: dict[str, Any] | None) -> list[dict[str, Any]]:
    rows = sorted(
        [row for row in (personas or {}).get("personas") or []
         if isinstance(row, dict) and row.get("persona_id") and not is_reviewer_role(row.get("stakeholder_role", ""))],
        key=lambda row: str(row["persona_id"]),
    )
    people = []
    used: set[str] = set()
    for i, row in enumerate(rows):
        name = _CASE_NAMES[i % len(_CASE_NAMES)]
        if name in used:
            name = f"{name} ({row['persona_id']})"
        used.add(name)
        role = str(row.get("stakeholder_role") or row["persona_id"])
        people.append({
            "id": str(row["persona_id"]),
            "name": name,
            "role": role,
            "side": "customer_it" if _customer_it(role) else "business",
            "side_label": _SIDE_LABEL["customer_it" if _customer_it(role) else "business"],
            "held": False,
        })
    if not people:
        return []
    it_count = sum(1 for person in people if person["side"] == "customer_it")
    extra = len(people)
    for pid, role in _HELD_IT:
        if it_count >= 2:
            break
        name = _CASE_NAMES[extra % len(_CASE_NAMES)]
        if name in used:
            name = f"{name} ({pid})"
        used.add(name)
        people.append({
            "id": pid,
            "name": name,
            "role": role,
            "side": "customer_it",
            "side_label": _SIDE_LABEL["customer_it"],
            "held": True,
        })
        it_count += 1
        extra += 1
    return people


def _sdlc_people() -> list[dict[str, Any]]:
    return [{
        "id": row["id"], "name": row["name"], "role": row["role"],
        "side": "sdlc", "side_label": "SDLC", "held": False,
    } for row in _SDLC]


def _by_id(people: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {person["id"]: person for person in people}


def _interviewer(person: dict[str, Any]) -> dict[str, Any]:
    seat = _SDLC[2] if person["side"] == "customer_it" else _SDLC[0]
    return {"id": seat["id"], "name": seat["name"], "role": seat["role"], "side": "sdlc", "side_label": "SDLC", "held": False}


def records(a2b: dict[str, Any] | None, personas: dict[str, Any] | None) -> list[dict[str, Any]]:
    named = _by_id(_case_people(personas))
    roles = _roles(personas)
    logs = []
    for row in (a2b or {}).get("interviews") or []:
        if not isinstance(row, dict):
            continue
        persona_id = str(row.get("persona_id") or "")
        if not persona_id or is_reviewer_role(roles.get(persona_id, "")):
            continue
        person = named.get(persona_id) or {
            "id": persona_id,
            "name": persona_id,
            "role": roles.get(persona_id, persona_id),
            "side": "business",
            "side_label": "Business",
            "held": False,
        }
        pains = []
        for pain in row.get("pain_points") or []:
            if not isinstance(pain, dict):
                continue
            pains.append({
                "id": str(pain.get("id") or ""),
                "text": str(pain.get("text") or ""),
                "frequency_per_month": pain.get("frequency_per_month"),
                "time_cost_min": pain.get("time_cost_min"),
                "tag": str(pain.get("tag") or "ASSUMPTION"),
            })
        logs.append({
            "id": persona_id,
            "name": person["name"],
            "role": person["role"],
            "side": person["side"],
            "path": f"context/interviews/{_safe_id(persona_id)}.md",
            "journey": [str(step) for step in row.get("journey_steps") or []],
            "quotes": [str(q) for q in row.get("quotes") or []],
            "pains": pains,
            "reject_if": str(row.get("reject_if") or ""),
            "validation_questions": [str(q) for q in row.get("validation_questions") or []],
        })
    return logs


def _pain_line(pain: dict[str, Any]) -> str:
    text = pain["text"]
    if pain["frequency_per_month"] is not None or pain["time_cost_min"] is not None:
        text += f" ({pain['frequency_per_month']} times a month, {pain['time_cost_min']} minutes, {pain['tag']})"
    return text


def _conversation_lines(person: dict[str, Any], log: dict[str, Any], interviewer: dict[str, Any]) -> list[dict[str, str]]:
    lines = []
    quotes = list(log["quotes"])
    steps = log["journey"] or ["the work they do today"]
    qi = 0
    for step in steps:
        lines.append({"speaker": interviewer["name"], "text": f"Walk me through this step: {step}"})
        if qi < len(quotes):
            lines.append({"speaker": person["name"], "text": quotes[qi]})
            qi += 1
    while qi < len(quotes):
        lines.append({"speaker": interviewer["name"], "text": "What else should we hear before we leave?"})
        lines.append({"speaker": person["name"], "text": quotes[qi]})
        qi += 1
    for pain in log["pains"]:
        lines.append({"speaker": interviewer["name"], "text": f"Where does the time go on {pain['id']}?"})
        lines.append({"speaker": person["name"], "text": _pain_line(pain)})
    if log["reject_if"]:
        lines.append({"speaker": interviewer["name"], "text": "What would make you reject this?"})
        lines.append({"speaker": person["name"], "text": log["reject_if"]})
    for question in log["validation_questions"]:
        lines.append({
            "speaker": interviewer["name"],
            "text": f"Still open, and not a reason to book another meeting yet: {question}",
        })
    return lines


def _question(row: Any) -> str:
    if isinstance(row, str):
        return row.strip()
    if isinstance(row, dict):
        return str(row.get("gap") or row.get("question") or row.get("topic") or "").strip()
    return ""


def _match(gap: str, people: list[dict[str, Any]], interviewed: set[str]) -> dict[str, Any] | None:
    side = _GAP_SIDE.get(gap, "business")
    if side == "sdlc":
        return None
    cues = _GAP_CUES.get(gap, ())
    best = None
    best_score = 0
    for person in people:
        if person["side"] == "sdlc" or person["id"] in interviewed:
            continue
        if person.get("held") and gap not in {"data", "source_data"}:
            continue
        score = 0
        role = person["role"].lower()
        if person["side"] == side:
            score += 2
        if any(cue in role for cue in cues):
            score += 3
        if score > best_score or (score == best_score and score > 0 and best and best.get("held") and not person.get("held")):
            best = person
            best_score = score
    return best if best_score > 0 else None


def _plan(people: list[dict[str, Any]], logs: list[dict[str, Any]], workforce: dict[str, Any] | None) -> tuple[list[tuple[dict[str, Any], str]], list[str]]:
    interviewed = {log["id"] for log in logs}
    notes = []
    if not workforce:
        notes.append("The coverage cap is not attached yet, so no follow-up is booked.")
        return [], notes
    discovery = {
        str(row.get("id")): str(row.get("question") or row.get("id"))
        for row in workforce.get("discovery") or []
        if isinstance(row, dict) and row.get("id")
    }
    wanted: list[tuple[dict[str, Any], str]] = []
    for gap in workforce.get("gaps") or []:
        if not isinstance(gap, str):
            continue
        question = discovery.get(gap, gap)
        if gap in _INTERNAL_GAPS:
            notes.append(f"{question} stays with SDLC.")
            continue
        person = _match(gap, people, interviewed)
        if person is None:
            notes.append(f"{question} is not a new meeting. It goes back in writing, or the case already covers it.")
            continue
        wanted.append((person, question))
    ungrounded = [str(name) for name in (workforce.get("ungrounded") or []) if name]
    if ungrounded:
        question = (
            "Where does the measured baseline come from for " + ", ".join(ungrounded)
            + "? The synthetic decision-unit table is not that baseline."
        )
        person = _match("source_data", people, interviewed)
        if person is None:
            notes.append("Source-data gaps stay on the internal list: " + ", ".join(ungrounded) + ".")
        else:
            wanted.append((person, question))
    grouped: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    kept: list[tuple[dict[str, Any], str]] = []
    for person, question in wanted:
        if person["id"] not in grouped:
            if len(order) >= FOLLOW_UP_CAP:
                notes.append(f"Not booked. The follow-up cap is {FOLLOW_UP_CAP}. {person['name']}: {question}")
                continue
            grouped[person["id"]] = {"person": person, "questions": []}
            order.append(person["id"])
        if question not in grouped[person["id"]]["questions"]:
            grouped[person["id"]]["questions"].append(question)
    for pid in order:
        item = grouped[pid]
        for question in item["questions"]:
            kept.append((item["person"], question))
    return kept, notes


def _follow_meetings(booked: list[tuple[dict[str, Any], str]]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for person, question in booked:
        if person["id"] not in grouped:
            grouped[person["id"]] = {"person": person, "questions": []}
            order.append(person["id"])
        grouped[person["id"]]["questions"].append(question)
    meetings = []
    for i, pid in enumerate(order, start=1):
        person = grouped[pid]["person"]
        questions = grouped[pid]["questions"]
        host = _interviewer(person)
        ask = " ".join(questions)
        meetings.append({
            "id": f"F-{i}",
            "kind": "follow_up",
            "title": f"Brief follow-up — {person['name']}, {person['role']}",
            "duration": "15 min",
            "status": "scheduled",
            "path": f"context/interviews/F-{i}.md",
            "reason": f"One short return, only for what the internal reassessment could not close. {ask}",
            "attendees": [host, person],
            "lines": [
                {"speaker": host["name"], "text": f"This is fifteen minutes. We will only cover: {ask} We will not reopen the first conversation."},
                {"speaker": person["name"], "text": "(scheduled — not yet held)"},
            ],
        })
    return meetings


def _heard(logs: list[dict[str, Any]], people: list[dict[str, Any]]) -> str:
    named = _by_id(people)
    parts = []
    for log in logs:
        person = named.get(log["id"])
        if person:
            parts.append(f"{person['name']} ({person['role']})")
        else:
            parts.append(log["id"])
    return ", ".join(parts) if parts else "nobody yet"


def _internal(logs: list[dict[str, Any]], people: list[dict[str, Any]], notes: list[str],
              followups: list[dict[str, Any]], workforce: dict[str, Any] | None,
              open_questions: list[Any] | None) -> dict[str, Any]:
    seats = _sdlc_people()
    units = (workforce or {}).get("decision_units") or {}
    rows = units.get("rows", 0) if isinstance(units, dict) else 0
    gaps = [str(gap) for gap in ((workforce or {}).get("gaps") or [])]
    held = [f"{person['name']}, {person['role']}" for person in people if person.get("held")]
    script = [
        f"We are here to reassess what we already have before we ask anyone else for time. {RULE}",
        f"First-round conversations already recorded: {_heard(logs, people)}.",
    ]
    if not workforce:
        script.append("The coverage cap is not attached yet. Pending gaps and source-data gaps are reassessed when that report is on disk, and no follow-up is booked until then.")
    else:
        script.append("Pending discovery gaps: " + (", ".join(gaps) if gaps else "none on the coverage cap") + ".")
        script.append(f"Source data: the decision-unit table has {rows} synthetic rows. That table is not a measured baseline.")
        script.extend(notes)
    if held:
        script.append("Business IT seats held off the calendar: " + "; ".join(held) + ".")
    pending = [text for text in (_question(row) for row in open_questions or []) if text]
    if pending:
        script.append("Still open on the case lock: " + "; ".join(pending[:8]) + ".")
    if followups:
        booked = ", ".join(f"{meeting['attendees'][1]['name']} ({meeting['duration']})" for meeting in followups)
        script.append(f"Brief follow-ups booked, and no others: {booked}.")
    elif workforce:
        script.append("No further business meetings. Open points go back in writing to the person who already spoke.")
    lines = [{"speaker": seats[i % len(seats)]["name"], "text": text} for i, text in enumerate(script)]
    return {
        "id": "M-0",
        "kind": "internal",
        "title": "SDLC reassessment",
        "duration": "30 min",
        "status": "recorded",
        "path": "context/interviews/M-0.md",
        "reason": "Internal only. Business stakeholders are not in the room.",
        "attendees": seats,
        "lines": lines,
    }


def _first_meeting(log: dict[str, Any], people: list[dict[str, Any]]) -> dict[str, Any]:
    person = _by_id(people).get(log["id"]) or {
        "id": log["id"], "name": log["name"], "role": log["role"], "side": log["side"],
        "side_label": _SIDE_LABEL.get(log["side"], log["side"]), "held": False,
    }
    host = _interviewer(person)
    return {
        "id": log["id"],
        "kind": "conversation",
        "title": f"Interview {log['id']} — {person['name']}, {person['role']}",
        "duration": "45 min",
        "status": "recorded",
        "path": log["path"],
        "reason": "First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.",
        "attendees": [host, person],
        "lines": _conversation_lines(person, log, host),
    }


def _call_label(person: dict[str, Any], meetings: list[dict[str, Any]]) -> str:
    if person["side"] == "sdlc":
        return "Internal reassessment"
    kinds = [meeting["kind"] for meeting in meetings if any(seat["name"] == person["name"] and seat["side"] != "sdlc" for seat in meeting["attendees"])]
    if "follow_up" in kinds:
        return "Brief follow-up, 15 min"
    if "conversation" in kinds:
        return "First conversation"
    if person.get("held"):
        return "Held — not called"
    return "Not called"


def _meeting_md(label: str, meeting: dict[str, Any]) -> str:
    lines = [
        f"# {meeting['title']}",
        "",
        label or "SYNTHETIC – HYPOTHESES ONLY",
        "",
        "Names on this roster are stable identifiers for the case.",
        "",
        f"Duration: {meeting['duration']}. Status: {meeting['status']}.",
        "",
        meeting["reason"],
        "",
        "## Attendees",
        "",
    ]
    lines += [f"- {seat['name']} — {seat['role']} ({seat['side_label']})" for seat in meeting["attendees"]]
    lines += ["", "## Transcript", ""]
    for turn in meeting["lines"]:
        lines.append(f"**{turn['speaker']}:** {turn['text']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _roster_md(label: str, roster: list[dict[str, Any]], rule: str) -> str:
    lines = ["# Interview roster", "", label or "SYNTHETIC – HYPOTHESES ONLY", "", rule, "",
             "| Name | Role | Side | Call |", "|---|---|---|---|"]
    for person in roster:
        lines.append(f"| {person['name']} | {person['role']} | {person['side_label']} | {person['call']} |")
    return "\n".join(lines).rstrip() + "\n"


def _artifacts(home: Path | None, meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    seen = set()
    for rel, title in _RAW:
        seen.add(rel)
        rows.append({"path": rel, "title": title, "present": bool(home and (home / rel).is_file())})
    for meeting in meetings:
        rel = meeting["path"]
        if rel in seen:
            continue
        seen.add(rel)
        rows.append({"path": rel, "title": meeting["title"], "present": True})
    return rows


def materialise(folder: Path, a2b: dict[str, Any] | None, personas: dict[str, Any] | None, *,
                workforce: dict[str, Any] | None = None, open_questions: list[Any] | None = None,
                home: Path | None = None) -> dict[str, Any]:
    """Write the roster and one transcript per meeting. Returns the console payload."""
    label = str((a2b or {}).get("label") or "SYNTHETIC – HYPOTHESES ONLY")
    case_people = _case_people(personas)
    logs = records(a2b, personas)
    booked, notes = _plan(case_people, logs, workforce if workforce else None)
    followups = _follow_meetings(booked)
    meetings = [
        _internal(logs, case_people, notes, followups, workforce if workforce else None, open_questions),
        *[_first_meeting(log, case_people) for log in logs],
        *followups,
    ]
    roster = []
    for person in [*_sdlc_people(), *case_people]:
        roster.append({**person, "call": _call_label(person, meetings)})
    folder.mkdir(parents=True, exist_ok=True)
    bodies = []
    for meeting in meetings:
        body = _meeting_md(label, meeting)
        write_text(folder / Path(meeting["path"]).name, body)
        bodies.append(body)
    write_text(folder / "roster.md", _roster_md(label, roster, RULE))
    index = ["# Interview logs", "", label, "", RULE, "", "## Roster", ""]
    index += [f"- {person['name']} — {person['role']} ({person['side_label']}): {person['call']}" for person in roster]
    index += ["", "## Meetings", ""]
    index += [f"- [{meeting['id']} {meeting['title']}]({Path(meeting['path']).name})" for meeting in meetings]
    for log in logs:
        index.append(f"- [{log['id']} {log['role']}]({Path(log['path']).name})")
    write_text(folder / "index.md", "\n".join(index).rstrip() + "\n")
    write_text(folder / "transcripts.md", "\n\n".join(bodies).rstrip() + "\n")
    public_meetings = []
    for meeting in meetings:
        public_meetings.append({
            "id": meeting["id"],
            "kind": meeting["kind"],
            "title": meeting["title"],
            "duration": meeting["duration"],
            "status": meeting["status"],
            "path": meeting["path"],
            "reason": meeting["reason"],
            "attendees": [
                {"name": seat["name"], "role": seat["role"], "side": seat["side"], "side_label": seat["side_label"]}
                for seat in meeting["attendees"]
            ],
            "lines": meeting["lines"],
        })
    return {
        "label": label,
        "rule": RULE,
        "follow_up_cap": FOLLOW_UP_CAP,
        "roster": [
            {"id": person["id"], "name": person["name"], "role": person["role"], "side": person["side"],
             "side_label": person["side_label"], "call": person["call"]}
            for person in roster
        ],
        "meetings": public_meetings,
        "logs": logs,
        "artifacts": _artifacts(home, meetings),
    }
