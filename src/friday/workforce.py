"""Roster, RACI, and the D1 coverage cap from the workforce catalogue.

Core SDLC and solution-engineering roles stay on every case. Conditional roles
turn on when the case text matches a selection cue. Business roles come from the
confirmed case. The retail sample in the workbook is not copied onto a case.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from friday.util import read_yaml

TITLE = "Workforce RACI and coverage (computed by code)"
PHASE_TEAM = {
    "Initiation": "solution_engineering",
    "Solution Engineering": "solution_engineering",
    "SDLC": "sdlc",
    "Validation and closure": "sdlc",
}
DECISION_WORDS = ("decision owner", "sponsor", "approver", "budget owner")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


class CatalogueError(ValueError):
    pass


def load(path: Path) -> dict[str, Any]:
    cat = read_yaml(path)
    humans = {h["id"] for h in cat["humans"]}
    ai = {a["id"] for a in cat["ai"]}
    if cat["independence_reviewer"] not in humans:
        raise CatalogueError("independence reviewer is not in the human catalogue")
    stages = {s["stage"] for s in cat["stages"]}
    missing = [name for name in cat["discovery_stages"] if name not in stages]
    if missing:
        raise CatalogueError(f"discovery stages missing from the RACI: {missing}")
    for stage in cat["stages"]:
        if stage["accountable"] not in humans:
            raise CatalogueError(f"{stage['stage']} accountable {stage['accountable']} is not a human role")
        if len(stage["responsible"]) < 1:
            raise CatalogueError(f"{stage['stage']} has no responsible role")
        unknown = [i for i in stage["responsible"] + stage["consult"] if i not in humans and i not in ai]
        if unknown:
            raise CatalogueError(f"{stage['stage']} cites unknown ids {unknown}")
    return cat


def selection_text(case: str, lock: dict[str, Any]) -> str:
    """Case, constraints, and open questions. Conditional roles match this text."""
    return (case + "\n" + json.dumps(lock, default=str)).lower()


def fact_text(case: str, lock: dict[str, Any]) -> str:
    """Stated case material. Open questions are assumptions, not facts."""
    stated = {k: v for k, v in lock.items() if k != "open_questions"}
    return (case + "\n" + json.dumps(stated, default=str)).lower()


def assumption_text(lock: dict[str, Any]) -> str:
    return json.dumps(lock.get("open_questions") or [], default=str).lower()


def _hit(cues: list[str], text: str) -> str | None:
    for cue in cues:
        if cue.lower() in text:
            return cue.lower()
    return None


def _teams(cat: dict[str, Any], human_id: str, rules: list[dict[str, Any]]) -> list[str]:
    teams = []
    for stage in cat["stages"]:
        if stage["accountable"] == human_id:
            team = PHASE_TEAM[stage["phase"]]
            if team not in teams:
                teams.append(team)
    for rule in rules:
        if human_id in rule["humans"] and rule["team"] not in teams:
            teams.append(rule["team"])
    return teams or ["solution_engineering"]


def activate(cat: dict[str, Any], text: str) -> dict[str, Any]:
    """Core roles, plus conditional humans and AI personas the case text turns on."""
    by_h = {h["id"]: h for h in cat["humans"]}
    by_a = {a["id"]: a for a in cat["ai"]}
    fired = [rule for rule in cat["selection_rules"] if _hit(rule["cues"], text)]
    human_ids = [h["id"] for h in cat["humans"] if h["selection"] == "core"]
    for rule in fired:
        for hid in rule["humans"]:
            if hid not in human_ids:
                human_ids.append(hid)
    ai_ids: list[str] = []
    for stage in cat["stages"]:
        if stage["stage"] not in cat["discovery_stages"]:
            continue
        for aid in stage["responsible"]:
            if aid not in ai_ids:
                ai_ids.append(aid)
    for rule in fired:
        for aid in rule["ai"]:
            if aid not in ai_ids:
                ai_ids.append(aid)
    ai_ids = ai_ids[: int(cat["ai_cap"])]
    humans = []
    for hid in human_ids:
        row = by_h[hid]
        humans.append({
            "id": hid,
            "role": row["role"],
            "kind": "human",
            "teams": _teams(cat, hid, fired),
            "selection": row["selection"],
            "responsibility": row["responsibility"],
        })
    ai = []
    for aid in ai_ids:
        row = by_a[aid]
        teams = []
        for stage in cat["stages"]:
            if aid in stage["responsible"]:
                team = PHASE_TEAM[stage["phase"]]
                if team not in teams:
                    teams.append(team)
        ai.append({
            "id": aid,
            "role": row["role"],
            "kind": "ai",
            "teams": teams or ["solution_engineering"],
            "selection": "activated",
            "responsibility": row["responsibility"],
        })
    return {"humans": humans, "ai": ai, "rules_fired": [r["id"] for r in fired]}


def merge_humans(register: list[dict[str, Any]], active: dict[str, Any], facts: str) -> list[dict[str, Any]]:
    """Add catalogue humans the case register does not already name."""
    rows = [dict(r) for r in register if isinstance(r, dict)]
    names = [str(r.get("role") or "").lower() for r in rows]
    ids = {str(r.get("id")) for r in rows}
    for person in active["humans"]:
        if person["id"] in ids:
            continue
        role = person["role"].lower()
        if any(role in name or name in role for name in names if name):
            continue
        rows.append({
            "id": person["id"],
            "type": "human",
            "role": person["role"],
            "tag": "FACT" if role in facts else "ASSUMPTION",
            "source": "workforce_catalogue",
            "team": person["teams"],
            "selection": person["selection"],
            "responsibility": person["responsibility"],
        })
        ids.add(person["id"])
        names.append(role)
    return rows


def _values(obj: Any) -> str:
    if isinstance(obj, dict):
        return " ".join(_values(v) for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_values(v) for v in obj)
    return "" if obj is None else str(obj)


def _stage_rows(cat: dict[str, Any], active_ids: set[str]) -> list[dict[str, Any]]:
    rows = []
    for stage in cat["stages"]:
        consulted = [i for i in stage["consult"] if i in active_ids]
        pending = [i for i in stage["consult"] if i not in active_ids]
        rows.append({
            "activity": f"{stage['phase']}: {stage['stage']}",
            "phase": stage["phase"],
            "accountable": stage["accountable"],
            "responsible": list(stage["responsible"]),
            "consulted": consulted,
            "informed": [],
            "pending_consult": pending,
            "valid": bool(stage["accountable"]) and len(stage["responsible"]) >= 1,
        })
    return rows


def _business_rows(case_humans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for person in case_humans:
        role = str(person.get("role") or person["id"])
        low = role.lower()
        decides = any(word in low for word in DECISION_WORDS)
        rows.append({
            "activity": f"Case role: {role}",
            "phase": "business",
            "accountable": person["id"] if decides else "H01",
            "responsible": ["A02"],
            "consulted": ["H01"] if decides else [person["id"]],
            "informed": [],
            "pending_consult": [],
            "valid": True,
        })
    return rows


def _discovery(cat: dict[str, Any], facts: str, interviews: str, assumptions: str) -> list[dict[str, str]]:
    rows = []
    for item in cat["discovery"]:
        cue = _hit(item["cues"], facts)
        status = "case"
        if cue is None:
            cue = _hit(item["cues"], interviews)
            status = "interview"
        if cue is None:
            cue = _hit(item["cues"], assumptions)
            status = "assumption"
        if cue is None:
            status = "gap"
            cue = "none"
        rows.append({"id": item["id"], "question": item["question"], "status": status, "evidence": cue})
    return rows


# Governance actors from the V3 interview panel. Their journeys are decision
# journeys, not the customer journey a KPI improvement is measured on: a
# "Sceptical customer executive" lane must not satisfy the customer check.
GOVERNANCE_ACTORS = ("sceptical", "steering committee", "cxo", "independent senior", "consulting-quality reviewer")


def _customer_journey(journeys: list[dict[str, Any]]) -> bool:
    for row in journeys or []:
        actor = str(row.get("actor") or "").lower()
        if any(word in actor for word in GOVERNANCE_ACTORS):
            continue
        if any(word in actor for word in ("customer", "end user", "user")) and row.get("current") and row.get("future"):
            return True
    return False


def _grounded(kpi: dict[str, Any], facts: str) -> bool:
    if kpi.get("source_status") != "measured":
        return True
    nums = NUMBER.findall(str(kpi.get("baseline") or ""))
    return bool(nums) and all(n in facts for n in nums)


def _move(kpi: dict[str, Any], facts: str, journey: bool) -> bool:
    if not journey or kpi.get("source_status") not in ("measured", "assumed"):
        return False
    if not kpi.get("method") or not _grounded(kpi, facts):
        return False
    base = NUMBER.findall(str(kpi.get("baseline") or ""))
    target = NUMBER.findall(str(kpi.get("target") or ""))
    return bool(base and target and base[0] != target[0])


def decision_units(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"present": False, "rows": 0}
    lines = path.read_text(encoding="utf-8").splitlines()
    return {"present": True, "rows": max(0, len(lines) - 1)}


def assess(cat: dict[str, Any], active: dict[str, Any], *, case: str, lock: dict[str, Any],
           register: list[dict[str, Any]], interviews: dict[str, Any] | None,
           journeys: list[dict[str, Any]] | None, kpis: list[dict[str, Any]] | None,
           units: dict[str, Any]) -> dict[str, Any]:
    facts = fact_text(case, lock)
    talk = _values(interviews).lower()
    if any((row.get("current") or row.get("future")) for row in journeys or []):
        talk += " journey"
    assumptions = assumption_text(lock)
    active_ids = {h["id"] for h in active["humans"]}
    case_humans = [r for r in register if r.get("type") == "human" and r.get("source") != "workforce_catalogue"]
    raci = _stage_rows(cat, active_ids) + _business_rows(case_humans)
    discovery = _discovery(cat, facts, talk, assumptions)
    gaps = [row["id"] for row in discovery if row["status"] == "gap"]
    kpi_rows = []
    journey = _customer_journey(journeys or [])
    for kpi in kpis or []:
        kpi_rows.append({
            "name": kpi.get("name") or "",
            "baseline": str(kpi.get("baseline") or ""),
            "target": str(kpi.get("target") or ""),
            "source_status": kpi.get("source_status") or "",
            "grounded": _grounded(kpi, facts),
            "moves": _move(kpi, facts, journey),
        })
    ungrounded = [row["name"] for row in kpi_rows if not row["grounded"]]
    roles = []
    for person in active["humans"]:
        roles.append({**person, "tag": "FACT" if person["role"].lower() in facts else "ASSUMPTION"})
    roles.extend(active["ai"])
    for person in case_humans:
        roles.append({
            "id": person["id"],
            "role": person.get("role") or person["id"],
            "kind": "human",
            "teams": ["business"],
            "selection": "case",
            "responsibility": person.get("purpose") or "Named on the confirmed case",
            "tag": person.get("tag") or "ASSUMPTION",
        })
    interviewed = [row.get("persona_id") for row in (interviews or {}).get("interviews") or [] if row.get("persona_id")]
    enough = bool(raci) and all(row["valid"] for row in raci) and not gaps and not ungrounded
    return {
        "source": cat.get("source"),
        "human_target": cat["human_target"],
        "ai_cap": cat["ai_cap"],
        "interview_cap": cat["interview_cap"],
        "roles": roles,
        "raci": raci,
        "raci_ok": all(row["valid"] for row in raci),
        "discovery": discovery,
        "gaps": gaps,
        "enough": enough,
        "kpis": kpi_rows,
        "customer_journey": journey,
        "measurable_move": any(row["moves"] for row in kpi_rows),
        "ungrounded": ungrounded,
        "decision_units": units,
        "interviewed": interviewed,
        "rules_fired": active["rules_fired"],
        "independence_reviewer": cat["independence_reviewer"],
    }


def _names(ids: list[str], roles: list[dict[str, Any]]) -> str:
    by = {r["id"]: r["role"] for r in roles}
    return ", ".join(f"{i} {by[i]}" if i in by else i for i in ids) or "—"


def section(report: dict[str, Any]) -> str:
    cap = "enough" if report["enough"] else "not enough"
    move = "demonstrated" if report["measurable_move"] else "not demonstrated"
    units = report.get("decision_units") or {}
    rows = report["roles"]
    lines = [
        f"## {TITLE}",
        "",
        f"Coverage cap: {cap}.",
        "",
        f"KPI improvement: {move}.",
        "",
        f"Interviews: {len(report.get('interviewed') or [])} of cap {report['interview_cap']}. "
        "Catalogue seats stay on the RACI. Case personas fill the interviews.",
        "",
        f"Decision-unit table: {units.get('rows', 0)} synthetic rows. "
        "A measured KPI baseline has to be a figure the case stated. This table is not that baseline.",
        "",
        f"Independent review: {report['independence_reviewer']} is the accountable reviewer and is not the producer.",
        "",
        "| Role | Teams | Selection |",
        "|---|---|---|",
    ]
    for role in rows:
        lines.append(f"| {role['id']} {role['role']} | {', '.join(role['teams'])} | {role['selection']} |")
    lines += ["", "| Activity | Accountable | Responsible | Consulted |", "|---|---|---|---|"]
    for row in report["raci"]:
        lines.append(
            f"| {row['activity']} | {row['accountable']} | {_names(row['responsible'], rows)} | "
            f"{_names(row['consulted'], rows)} |"
        )
    lines += ["", "| Discovery question | Status | Evidence |", "|---|---|---|"]
    for row in report["discovery"]:
        lines.append(f"| {row['question']} | {row['status']} | {row['evidence']} |")
    if report["gaps"]:
        lines += ["", "Open discovery gaps: " + ", ".join(report["gaps"]) + "."]
    if report["ungrounded"]:
        lines += ["", "Measured KPIs with no case figure: " + ", ".join(report["ungrounded"]) + "."]
    return "\n".join(lines) + "\n"


def attach(text: str, block: str) -> str:
    pattern = re.compile(rf"\n## {re.escape(TITLE)}.*?(?=\n## |\Z)", re.S)
    body = pattern.sub("", text).rstrip()
    return body + "\n\n" + block


def for_view(report: dict[str, Any] | None) -> dict[str, Any] | None:
    if not report or not report.get("roles"):
        return None
    return {
        "enough": bool(report.get("enough")),
        "measurable_move": bool(report.get("measurable_move")),
        "interview_cap": report.get("interview_cap"),
        "interviewed": len(report.get("interviewed") or []),
        "gaps": report.get("gaps") or [],
        "decision_units": (report.get("decision_units") or {}).get("rows", 0),
        "roles": [
            {"id": r["id"], "role": r["role"], "kind": r["kind"], "teams": r["teams"], "selection": r["selection"]}
            for r in report["roles"]
        ],
        "raci": [
            {
                "activity": row["activity"],
                "accountable": row["accountable"],
                "responsible": row["responsible"],
                "consulted": row["consulted"],
            }
            for row in report.get("raci") or []
        ],
        "discovery": [
            {"question": row["question"], "status": row["status"], "evidence": row["evidence"]}
            for row in report.get("discovery") or []
        ],
    }
