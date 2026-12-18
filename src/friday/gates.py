"""Code-side gate decision for an A8 report. Models never decide a gate."""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass, field
from typing import Any

SECTIONS = [
    ("9.1", "Evaluation summary card"),
    ("9.2", "Executive verdict"),
    ("9.3", "Quality gates"),
    ("9.4", "Scorecard"),
    ("9.5", "Mandatory requirement and content-completeness audit"),
    ("9.6", "Checklist results"),
    ("9.7", "Top strengths"),
    ("9.8", "Gap Register"),
    ("9.9", "Upstream-to-current consistency"),
    ("9.10", "Prioritised remediation plan"),
    ("9.11", "Path to 95+"),
    ("9.12", "Reviewer notes & limitations"),
]
EQ_WEIGHTS = {"EQ1": 15, "EQ2": 15, "EQ3": 10, "EQ4": 15, "EQ5": 10, "EQ6": 15, "EQ7": 10, "EQ8": 10}
PASSING_VERDICTS = {"CUSTOMER-READY", "CUSTOMER-READY — EXEMPLARY"}
GATES = [f"G{i}" for i in range(1, 15)]
REQUIRED_KEYS = ["overall", "verdict", "gates", "g12_sources_read", "due_now_critical_pct", "due_now_essential_pct",
                 "open_critical", "open_high", "material_medium", "eqi", "eq", "upstream_gates", "gaps"]
FINAL_LINE = re.compile(r"Overall:\s*(\d{1,3}(?:\.\d)?)\s*/\s*100\s*[—–-]\s*(.+?)\s*$", re.M)


def norm_verdict(v: str) -> str:
    v = " ".join(str(v).upper().replace("–", "—").split())
    v = re.sub(r"^[^A-Z0-9]+", "", v)
    return re.sub(r"\s*[—-]\s*EXEMPLARY", " — EXEMPLARY", v) if "EXEMPLARY" in v and "NOT" not in v else v


def compute_eqi(eq: dict[str, Any]) -> float:
    return round(sum(w * (float(eq[k]) / 5) for k, w in EQ_WEIGHTS.items()), 1)


@dataclass
class GateResult:
    passed: bool
    failures: list[str] = field(default_factory=list)
    score: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        s = self.score
        return {"passed": self.passed, "failures": self.failures, "overall": s.get("overall"),
                "verdict": s.get("verdict"), "eqi": s.get("eqi_computed", s.get("eqi")), "eq": s.get("eq"),
                "due_now_critical_pct": s.get("due_now_critical_pct"),
                "due_now_essential_pct": s.get("due_now_essential_pct"),
                "open_critical": s.get("open_critical"), "open_high": s.get("open_high"),
                "section_scores": s.get("section_scores"), "score_source": s.get("score_source"),
                "score_drop": s.get("score_drop")}


def extract_score_block(report: str) -> dict[str, Any] | None:
    for chunk in reversed(re.findall(r"```json\s*(\{.*?\})\s*```", report, re.S)):
        try:
            data = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and any(k in data for k in ("overall", "requirements", "parameters", "gaps")):
            return data
    return None


def section_positions(report: str) -> list[tuple[str, int]]:
    found = []
    for num, title in SECTIONS:
        m = re.search(rf"^#+\s*{re.escape(num)}\s+{re.escape(title.split()[0])}", report, re.M)
        found.append((num, m.start() if m else -1))
    return found


def report_without_score_block(report: str) -> str:
    return re.sub(r"```json\s*\{.*?\}\s*```\s*$", "", report.rstrip(), flags=re.S).rstrip() + "\n"


PARAM_WEIGHTS = {"P1": 20, "P2": 20, "P3": 12, "P4": 12, "P5": 7, "P6": 8, "P7": 8, "P8": 7, "P9": 4, "P10": 2}
_CONTENT_GATES = [f"G{i}" for i in range(1, 14)]
LOW_SECTION_RATING = 4  # a section rating below this is low and may be revised


def deliverable_headings(text: str) -> list[str]:
    return [re.sub(r"^#+\s*", "", ln).strip() for ln in text.splitlines() if re.match(r"^#+\s+\S", ln)]


def section_bodies(text: str) -> list[tuple[str, str]]:
    """Each heading owns only the text before the next heading."""
    lines = text.splitlines()
    marks = [(i, re.sub(r"^#+\s*", "", ln).strip()) for i, ln in enumerate(lines) if re.match(r"^#+\s+\S", ln)]
    out = []
    for n, (i, title) in enumerate(marks):
        end = marks[n + 1][0] if n + 1 < len(marks) else len(lines)
        out.append((title, "\n".join(lines[i + 1:end]).strip()))
    return out


def _norm_body(body: str) -> str:
    return re.sub(r"\s+", " ", body).strip()


def version_diff(previous: str | None, current: str) -> dict[str, Any]:
    """Diff the previous deliverable version against the current one, by section."""
    cur = section_bodies(current or "")
    if not previous:
        titles = [title for title, _ in cur]
        return {"has_previous": False, "changed": titles, "unchanged": [], "added": titles, "removed": [],
                "diff": "(first version; no previous deliverable to diff)"}
    prev_map: dict[str, str] = {}
    for title, body in section_bodies(previous):
        prev_map.setdefault(title, body)
    changed, unchanged, added = [], [], []
    seen: set[str] = set()
    for title, body in cur:
        seen.add(title)
        if title not in prev_map:
            added.append(title)
            changed.append(title)
        elif _norm_body(prev_map[title]) != _norm_body(body):
            changed.append(title)
        else:
            unchanged.append(title)
    removed = [title for title in prev_map if title not in seen]
    diff_lines = list(difflib.unified_diff(
        previous.splitlines(), (current or "").splitlines(),
        fromfile="previous", tofile="current", lineterm=""))
    diff_text = "\n".join(diff_lines) or "(no text change)"
    if len(diff_text) > 8000:
        diff_text = diff_text[:8000] + "\n…(diff truncated)"
    return {"has_previous": True, "changed": list(dict.fromkeys(changed)),
            "unchanged": list(dict.fromkeys(unchanged)), "added": list(dict.fromkeys(added)),
            "removed": removed, "diff": diff_text}


def _rating(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 0 or number > 5:
        return None
    return number


def _ratings_by_heading(rows: Any) -> dict[str, float]:
    out: dict[str, float] = {}
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        heading = str(row.get("heading") or row.get("section") or "").strip()
        rating = _rating(row.get("rating"))
        if heading and rating is not None:
            out[heading.lower()] = rating
    return out


def _section_overall(rows: list[dict[str, Any]]) -> float:
    return round(sum(float(row["rating"]) / 5.0 * 100.0 for row in rows) / len(rows), 1)


def _merged_section_scores(data: dict, headings: list[str], revision: dict | None) -> list[dict[str, Any]] | None:
    """Carry forward ratings for sections the diff says did not change. Never invent a missing rating."""
    incoming = _ratings_by_heading(data.get("section_scores"))
    prior = _ratings_by_heading((revision or {}).get("prior_sections"))
    if not incoming and not prior:
        return None
    unchanged = {str(h).lower() for h in (revision or {}).get("unchanged") or []}
    if not headings:
        if prior or not incoming:
            return None
        rows = []
        for row in data.get("section_scores") or []:
            if not isinstance(row, dict):
                return None
            heading = str(row.get("heading") or "").strip()
            rating = _rating(row.get("rating"))
            if not heading or rating is None:
                return None
            rows.append({"heading": heading, "rating": rating, "carried": False})
        return rows or None
    rows = []
    for heading in headings:
        key = heading.lower()
        if key in unchanged and key in prior:
            rows.append({"heading": heading, "rating": prior[key], "carried": True})
        elif key in incoming:
            rows.append({"heading": heading, "rating": incoming[key], "carried": False})
        else:
            return None
    return rows


def heading_allowed(heading: str, allowed: list[str]) -> bool:
    want = re.sub(r"^#+\s*", "", heading).strip().lower()
    if not want:
        return False
    for raw in allowed:
        name = re.sub(r"^#+\s*", "", str(raw)).strip().lower()
        if not name:
            continue
        if want == name:
            return True
        if len(want) >= 8 and len(name) >= 8 and (want in name or name in want):
            return True
    return False


def low_scoring_sections(score: dict | None, gaps: list | None, headings: list[str]) -> list[str]:
    """Sections a remediation may edit: a rating below 4, or a Critical, High, or Medium gap."""
    score = score or {}
    found: list[str] = []
    for row in score.get("section_scores") or []:
        if not isinstance(row, dict):
            continue
        rating = _rating(row.get("rating"))
        if rating is None or rating >= LOW_SECTION_RATING:
            continue
        name = normalize_gap_section(str(row.get("heading") or row.get("section") or ""), headings)
        if name:
            found.append(name)
    for gap in gaps or []:
        if not isinstance(gap, dict):
            continue
        if str(gap.get("severity", "")).lower() not in ("critical", "high", "medium"):
            continue
        name = normalize_gap_section(str(gap.get("section") or ""), headings)
        if name:
            found.append(name)
    return list(dict.fromkeys(found))


def _drop_is_explained(reason: str, changed: list[str]) -> bool:
    text = " ".join(reason.split())
    if len(text) < 20:
        return False
    if not changed:
        return True
    folded = text.lower()
    return any(heading.lower() in folded for heading in changed)


def _question_score_drop(data: dict, revision: dict | None, notes: list[str]) -> None:
    if not revision or revision.get("previous_overall") is None:
        return
    try:
        previous = float(revision["previous_overall"])
    except (TypeError, ValueError):
        return
    if float(data["overall"]) + 0.05 >= previous:
        return
    changed = [str(h) for h in (revision.get("changed") or [])]
    reason = str(data.get("score_drop_reason") or "").strip()
    if not reason and isinstance(data.get("score_drop"), dict):
        reason = str(data["score_drop"].get("reason") or "").strip()
    question = ("Why did the score go down after revision when no section changed?"
                if not changed else "Why did the score go down after revision?")
    data["score_drop"] = {"previous": previous, "current": data["overall"], "changed_sections": changed,
                          "question": question, "reason": reason}
    if not _drop_is_explained(reason, changed):
        where = ", ".join(changed) if changed else "no section changed"
        notes.append(f"score went down after revision ({previous} -> {data['overall']}) after {where}. {question}")


def normalize_gap_section(section: str, headings: list[str]) -> str:
    """A gap target must be a real heading. Parameter ids such as P2 are not sections."""
    if not headings:
        return section
    by_lower = {h.lower(): h for h in headings}
    parts = [p.strip() for p in re.split(r"[,/]| and ", section or "") if p.strip()]
    found: list[str] = []
    for part in parts:
        if re.fullmatch(r"P(?:10|[1-9])", part, re.I):
            continue
        key = part.lower()
        if key in by_lower:
            found.append(by_lower[key])
            continue
        for title, original in by_lower.items():
            if len(key) >= 8 and (key in title or title in key):
                found.append(original)
                break
    ordered = list(dict.fromkeys(found))
    if ordered:
        return " / ".join(ordered)
    if re.search(r"\bP(?:10|[1-9])\b", section or "", re.I):
        for prefer in ("Executive Summary", "Problem Statement"):
            if prefer.lower() in by_lower:
                return by_lower[prefer.lower()]
        for heading in headings:
            if not heading.lower().startswith("d1"):
                return heading
    return section


def _due_now(row: dict) -> bool:
    due = str(row.get("due") or row.get("timing") or "").lower()
    if any(token in due for token in ("later", "not due", "n/a", "upstream")):
        return False
    return "now" in due


def _coverage(rows: list, priority: str) -> float:
    due = [r for r in rows if _due_now(r) and str(r.get("priority", "")).lower() == priority]
    if not due:
        return 100.0
    done = sum(1 for r in due if str(r.get("status", "")).lower() == "complete")
    return round(100.0 * done / len(due), 1)


def _parameter_score(data: dict) -> tuple[float | None, str]:
    rows = data.get("parameters")
    if isinstance(rows, dict):
        ratings = {str(k).upper(): v for k, v in rows.items()}
    elif isinstance(rows, list):
        ratings = {str(r.get("id", "")).upper(): r.get("rating") for r in rows if isinstance(r, dict)}
    else:
        return None, ""
    if set(PARAM_WEIGHTS) - set(ratings):
        return None, ""
    try:
        values = {k: float(ratings[k]) for k in PARAM_WEIGHTS}
    except (TypeError, ValueError):
        return None, "parameter ratings must be numbers from 0 to 5"
    if any(v < 0 or v > 5 for v in values.values()):
        return None, "parameter ratings must be numbers from 0 to 5"
    return round(sum(PARAM_WEIGHTS[k] * (values[k] / 5.0) for k in PARAM_WEIGHTS), 1), ""


def _verdict_for(score: float, content_failed: bool, all_pass: bool, coverage_ok: bool, blocking: bool) -> str:
    if content_failed or score <= 69:
        return "NOT CUSTOMER-READY — GATE FAILURE / INCOMPLETE INPUTS"
    if score >= 95 and all_pass and coverage_ok and not blocking:
        return "CUSTOMER-READY — EXEMPLARY"
    if score >= 90 and all_pass and coverage_ok and not blocking:
        return "CUSTOMER-READY"
    if score >= 80:
        return "NOT CUSTOMER-READY — IMPROVEMENT REQUIRED"
    if score >= 70:
        return "NOT CUSTOMER-READY — SUBSTANTIAL IMPROVEMENT REQUIRED"
    return "NOT CUSTOMER-READY — GATE FAILURE / INCOMPLETE INPUTS"


def rollup(data: dict, headings: list[str] | None = None, revision: dict | None = None) -> list[str]:
    """Replace model-written totals with counts taken from the rows, the ratings, and the gap list."""
    notes: list[str] = []
    reported = float(data.get("overall") or 0)
    gaps = [g for g in data.get("gaps") or [] if isinstance(g, dict)]
    for gap in gaps:
        raw = str(gap.get("section") or "")
        gap["section"] = normalize_gap_section(raw, headings or [])
        if gap["section"] != raw and re.search(r"\bP(?:10|[1-9])\b", raw, re.I):
            gap["parameter_ids"] = raw
    data["gaps"] = gaps
    data["open_critical"] = sum(1 for g in gaps if str(g.get("severity", "")).lower() == "critical")
    data["open_high"] = sum(1 for g in gaps if str(g.get("severity", "")).lower() == "high")
    data["material_medium"] = sum(
        1 for g in gaps if str(g.get("severity", "")).lower() == "medium" and bool(g.get("material")))

    requirements = [r for r in data.get("requirements") or [] if isinstance(r, dict)]
    if requirements:
        data["due_now_critical_pct"] = _coverage(requirements, "critical")
        data["due_now_essential_pct"] = _coverage(requirements, "essential")
        incomplete = any(
            _due_now(r) and str(r.get("priority", "")).lower() in ("critical", "essential")
            and str(r.get("status", "")).lower() != "complete"
            for r in requirements)
        data.setdefault("gates", {})["G8"] = "FAIL" if incomplete else "PASS"

    raw, problem = _parameter_score(data)
    if problem:
        notes.append(problem)
    parameter_raw = raw
    merged = _merged_section_scores(data, headings or [], revision)
    source = "parameters" if raw is not None else ""
    if merged is not None:
        data["section_scores"] = merged
        section_overall = _section_overall(merged)
        data["section_overall"] = section_overall
        if (revision or {}).get("prior_sections") or raw is None:
            raw = section_overall
            source = "section_scores"
    if raw is None:
        raw = reported
        source = "reported"
    elif not source:
        source = "parameters"
    if parameter_raw is not None:
        data["parameter_overall"] = parameter_raw
    data["score_source"] = source
    gates = data.setdefault("gates", {})
    content_failed = any(str(gates.get(g, "")).upper() != "PASS" for g in _CONTENT_GATES)
    coverage_ok = float(data.get("due_now_critical_pct") or 0) >= 100 and float(data.get("due_now_essential_pct") or 0) >= 100
    blocking = bool(data["open_critical"] or data["open_high"] or data["material_medium"])
    eq = data.get("eq") or {}
    try:
        eq_values = [float(eq[k]) for k in EQ_WEIGHTS]
        eqi = compute_eqi(eq)
    except (KeyError, TypeError, ValueError):
        eq_values, eqi = [], 0.0
    eq_ok = bool(eq_values) and all(1 <= v <= 5 for v in eq_values) and min(eq_values) >= 3 and eqi >= 80
    gates["G14"] = "PASS" if (not content_failed and coverage_ok and not blocking and eq_ok and raw >= 90) else "FAIL"
    final = min(raw, 69.0) if content_failed else raw
    data["overall"] = round(float(final), 1)
    if abs(data["overall"] - reported) > 0.05:
        all_pass = all(str(gates.get(g, "")).upper() == "PASS" for g in GATES)
        data["verdict"] = _verdict_for(data["overall"], content_failed, all_pass, coverage_ok, blocking)
        data["_score_adjusted"] = True
    _question_score_drop(data, revision, notes)
    return notes


def stamp_report(report: str, data: dict) -> str:
    """Rewrite the closing score line and the JSON block so they match the computed totals."""
    body = report_without_score_block(report).rstrip()
    matches = list(FINAL_LINE.finditer(body))
    line = f"Overall: {float(data['overall']):.1f} / 100 — {data.get('verdict')}"
    if matches:
        last = matches[-1]
        body = body[: last.start()] + line + body[last.end():]
    else:
        body = body + "\n\n" + line
    keep = list(REQUIRED_KEYS) + [k for k in (
        "requirements", "parameters", "section_scores", "score_drop", "score_drop_reason",
        "score_source", "section_overall", "parameter_overall") if k in data]
    clean = {k: data[k] for k in keep if k in data}
    return body.rstrip() + "\n\n```json\n" + json.dumps(clean, ensure_ascii=False) + "\n```\n"


def evaluate(report: str, deliverable: str, upstream: list[str], pdf_ok: bool | None = None,
             headings: list[str] | None = None, revision: dict | None = None) -> GateResult:
    f: list[str] = []
    data = extract_score_block(report)
    if data is None:
        return GateResult(False, ["JSON score block missing or unparseable"], {})
    f.extend(rollup(data, headings, revision))
    adjusted = bool(data.pop("_score_adjusted", False))
    missing = [k for k in REQUIRED_KEYS if k not in data]
    if missing:
        f.append(f"JSON score block missing fields {missing}")
    try:
        overall = float(data.get("overall"))
    except (TypeError, ValueError):
        overall = -1.0
        f.append("overall score not numeric")
    if overall < 90.0:
        f.append(f"overall {overall} < 90")
    verdict = norm_verdict(data.get("verdict", ""))
    if verdict not in PASSING_VERDICTS:
        f.append(f"verdict '{data.get('verdict')}' is not CUSTOMER-READY")
    if verdict == "CUSTOMER-READY — EXEMPLARY" and overall < 95:
        f.append("EXEMPLARY verdict needs >= 95")
    gates = data.get("gates") or {}
    for g in GATES:
        if str(gates.get(g, "")).upper() != "PASS":
            f.append(f"{g} is {gates.get(g, 'missing')}")
    g12 = data.get("g12_sources_read") or {}
    for k in ("full_case", "d_spec", "current", "upstream"):
        if k == "upstream" and not upstream:
            continue
        if g12.get(k) is not True:
            f.append(f"G12 source not read: {k}")
    uc = str(g12.get("upstream_consistency", "")).upper()
    if "NOT VERIFIED" in uc or (upstream and uc != "VERIFIED"):
        f.append(f"G12 upstream consistency {uc or 'missing'}")
    for k in ("due_now_critical_pct", "due_now_essential_pct"):
        try:
            if float(data.get(k)) < 100.0:
                f.append(f"{k} {data.get(k)} < 100")
        except (TypeError, ValueError):
            f.append(f"{k} missing")
    for k in ("open_critical", "open_high", "material_medium"):
        if data.get(k) != 0:
            f.append(f"{k} = {data.get(k)}")
    gaps = data.get("gaps") or []
    if not isinstance(gaps, list):
        f.append("gaps is not a list")
        gaps = []
    for gap in gaps:
        sev = str(gap.get("severity", "")).lower()
        if sev in ("critical", "high"):
            f.append(f"open {sev} gap {gap.get('id')}")
        if sev == "medium" and gap.get("material"):
            f.append(f"material medium gap {gap.get('id')}")
    eq = data.get("eq") or {}
    if set(EQ_WEIGHTS) - set(eq):
        f.append(f"EQ ratings missing {sorted(set(EQ_WEIGHTS) - set(eq))}")
    else:
        out_of_range = [k for k in EQ_WEIGHTS if not 1 <= float(eq[k]) <= 5]
        if out_of_range:
            f.append(f"EQ ratings must be 1-5: {out_of_range}")
        low = [k for k in EQ_WEIGHTS if float(eq[k]) < 3]
        if low:
            f.append(f"EQ dimension below 3/5: {low}")
        data["eqi_computed"] = compute_eqi(eq)
        if data["eqi_computed"] < 80.0:
            f.append(f"EQI {data['eqi_computed']} < 80")
    try:
        if float(data.get("eqi")) < 80.0:
            f.append(f"reported EQI {data.get('eqi')} < 80")
    except (TypeError, ValueError):
        f.append("eqi missing")
    ug = data.get("upstream_gates") or {}
    for u in upstream:
        if str(ug.get(u, "")).lower() != "verified":
            f.append(f"upstream gate {u} is {ug.get(u, 'missing')}")
    pos = section_positions(report)
    absent = [n for n, p in pos if p < 0]
    if absent:
        f.append(f"report sections missing: {absent}")
    else:
        order = [p for _, p in pos]
        if order != sorted(order):
            f.append("report sections out of order")
    m = FINAL_LINE.findall(report_without_score_block(report))
    if not m:
        f.append("final 'Overall: xx.x / 100 — Verdict' line missing")
    else:
        line_score, line_verdict = m[-1]
        if not adjusted and (abs(float(line_score) - overall) > 0.05 or norm_verdict(line_verdict) != verdict):
            f.append("final line does not match the JSON score block")
    if pdf_ok is False:
        f.append("quality report PDF missing or failed structure checks")
    return GateResult(not f, f, data)
