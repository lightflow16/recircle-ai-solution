"""Deterministic pre-review cross-checks and arithmetic. A failure keeps the draft editable at $0."""
from __future__ import annotations

import re
from typing import Any, Iterable

from friday.schemas import A3Out, errors_for

D5_SECTION = "Where AI helped and where human judgement changed the outcome"
AGENT_ID = re.compile(r"\bAG-\d+\b")
PP_ID = re.compile(r"\bPP-\d+\b")
DECISION_ID = re.compile(r"\bDEC-[0-9T]+-\d+\b")
RUN_REF = re.compile(r"\bRUN-([0-9a-f]{8})\b")
PLACEHOLDER_WORDS = re.compile(r"\b(TBD|TODO|lorem ipsum)\b", re.I)
HUMAN_CHANGE_KINDS = {"override", "human_edit", "case_override", "option_change", "rejected_output", "declined_gap"}


# ---- arithmetic ---------------------------------------------------------------
def fte(volume_per_month: float, handle_minutes: float, productive_hours_per_month: float) -> float:
    return round(volume_per_month * handle_minutes / 60.0 / productive_hours_per_month, 2)


def opex(inputs: dict[str, float], fte_value: float) -> dict[str, float]:
    parts = {
        "people": round(fte_value * float(inputs.get("fte_cost_per_month", 0)), 2),
        "infrastructure": float(inputs.get("infra_per_month", 0)),
        "tokens": float(inputs.get("tokens_per_month_usd", 0)),
        "retries": float(inputs.get("retry_fees_per_month", 0)),
        "penalties": float(inputs.get("penalties_per_month", 0)),
        "notifications": float(inputs.get("notifications_per_month", 0)),
    }
    parts["total_per_month"] = round(sum(parts.values()), 2)
    return parts


def numbers_block(a2c: dict[str, Any]) -> dict[str, Any]:
    f = a2c["fte_inputs"]
    value = fte(f["volume_per_month"], f["handle_minutes"], f["productive_hours_per_month"])
    return {"fte": value, "fte_formula": "volume_per_month x handle_minutes / 60 / productive_hours_per_month",
            "fte_basis": f.get("basis") or "single handle_minutes applied to every event; not a weighted pain-point average",
            "opex_basis": (a2c.get("opex_inputs") or {}).get("basis") or "no rate basis supplied; money figures are not decision-grade",
            "fte_inputs": f, "opex": opex(a2c["opex_inputs"], value), "tag": "ASSUMPTION (inputs proposed by A2c)"}


def option_matrix(scores: dict[str, dict[str, int]], weights: dict[str, int]) -> list[dict[str, Any]]:
    rows = []
    for opt, s in scores.items():
        missing = [k for k in weights if k not in s]
        if missing:
            raise ValueError(f"{opt} missing scores for {missing}")
        rows.append({"option": opt, "weighted": round(sum(w * s[k] / 5 for k, w in weights.items()), 2),
                     **{k: s[k] for k in weights}})
    return sorted(rows, key=lambda r: -r["weighted"])


def matrix_markdown(rows: list[dict[str, Any]], weights: dict[str, int]) -> str:
    head = "| Option | " + " | ".join(f"{k} ({w}%)" for k, w in weights.items()) + " | Weighted /100 |"
    sep = "|---|" + "---|" * len(weights) + "---|"
    body = ["| " + r["option"] + " | " + " | ".join(str(r[k]) for k in weights) + f" | {r['weighted']} |"
            for r in rows]
    return "\n".join(["### Weighted decision matrix (computed by code)", "", head, sep, *body, ""])


# ---- shared checks ------------------------------------------------------------
def no_placeholders(text: str) -> list[str]:
    hits = sorted({m.group(0) for m in PLACEHOLDER_WORDS.finditer(text)})
    return [f"placeholder text present: {hits}"] if hits else []


def fact_assumption_tags(text: str) -> list[str]:
    out = []
    if "FACT" not in text:
        out.append("no FACT tags: facts must be distinguished from assumptions")
    if "ASSUMPTION" not in text:
        out.append("no ASSUMPTION tags: assumptions must be labelled")
    return out


def open_questions(text: str, lock: dict[str, Any], require_open_only: bool = False) -> list[str]:
    out = []
    for q in lock.get("open_questions", []) or []:
        if require_open_only and q.get("status") != "open":
            continue
        if q["id"] not in text:
            out.append(f"open question {q['id']} not carried")
        elif q.get("owner_role") and q["owner_role"].lower() not in text.lower():
            out.append(f"open question {q['id']} listed without its owner {q['owner_role']}")
    if lock.get("open_questions") and "ASSUMPTION" not in text:
        out.append("working assumptions of open questions are not labelled ASSUMPTION")
    return out


def _is_kpi_table(head: list[str]) -> bool:
    low = [c.lower() for c in head]
    if any("kpi" in c for c in low):
        return True
    has_method = any("method" in c for c in low)
    has_status = any("source" in c or "status" in c for c in low)
    has_name = any(w in c for c in low for w in ("success", "measure", "metric", "indicator"))
    return has_method and has_status and has_name


def kpis_have_method(text: str) -> list[str]:
    tables = [t for t in _tables(text) if _is_kpi_table(t[0])]
    if not tables:
        return ["no KPI table found"]
    head = [c.lower() for c in tables[0][0]]
    out = []
    if not any("method" in c for c in head):
        out.append("KPI table has no measurement method column")
    if not any("source" in c or "status" in c for c in head):
        out.append("KPI table has no source status column")
    else:
        idx = next(i for i, c in enumerate(head) if "source" in c or "status" in c)
        for row in tables[0][1:]:
            if idx < len(row) and not re.search(r"measured|assumed|unknown", row[idx], re.I):
                out.append(f"KPI '{row[0]}' source status must be measured, assumed or unknown")
    return out


def pain_points_linked(text: str, interviews: dict[str, Any] | None) -> list[str]:
    known = set()
    for iv in (interviews or {}).get("interviews", []):
        known |= {p["id"] for p in iv.get("pain_points", [])}
    out = []
    lines = [ln for ln in text.splitlines() if re.search(r"pain", ln, re.I) or PP_ID.search(ln)]
    pp_lines = [ln for ln in lines if PP_ID.search(ln)]
    if not pp_lines:
        out.append("no pain point cites an interview (PP-) or case fact")
    for ln in pp_lines:
        for pid in PP_ID.findall(ln):
            if pid not in known and "FACT" not in ln:
                out.append(f"{pid} links to no interview or case fact")
    return out


def stakeholder_agents(text: str, register: list[dict[str, Any]], lock: dict[str, Any]) -> list[str]:
    agents = {r["id"]: r for r in register if r.get("type") == "agent"}
    out = []
    for aid in sorted(set(AGENT_ID.findall(text))):
        r = agents.get(aid)
        if not r:
            out.append(f"agent {aid} is named but missing from the stakeholder register")
        elif not r.get("owner_role") or not r.get("tier"):
            out.append(f"agent {aid} has no owner or tier in the register")
    boundary = (lock.get("ai_boundary") or "").lower()
    keeps_ai_out = any(w in boundary for w in ("human", "not", "never", "no automatic", "must not"))
    if keeps_ai_out:
        for aid, r in agents.items():
            if r.get("tier") == "execute-with-approval" and re.search(r"final|decision|approve", r.get("purpose", ""), re.I):
                out.append(f"agent {aid} holds execute-with-approval on the final decision, which the AI boundary forbids")
    return out


def d3_approvals_match(text: str, register: list[dict[str, Any]]) -> list[str]:
    out = []
    for r in register:
        if r.get("type") != "agent":
            continue
        if r["id"] not in text:
            out.append(f"agent {r['id']} has no swimlane in D3")
    if not re.search(r"approv", text, re.I):
        out.append("D3 shows no approval step")
    for r in register:
        if r.get("type") == "agent" and r.get("tier") in ("draft", "recommend", "execute-with-approval"):
            near = [ln for ln in text.splitlines() if r["id"] in ln]
            if near and not any(re.search(r"approv|review|check|confirm|sign", ln, re.I) for ln in near):
                out.append(f"agent {r['id']} ({r['tier']}) output is never checked or approved by a person in D3")
    return out


def options_shape(a3: dict[str, Any]) -> list[str]:
    return errors_for(A3Out, a3)


def why_ai(a3: dict[str, Any]) -> list[str]:
    out = []
    for o in a3.get("options", []):
        w = o.get("why_ai") or {}
        for k in ("non_ai_alternative", "differentiator", "feasibility"):
            if not str(w.get(k, "")).strip():
                out.append(f"{o.get('id')} why-AI test missing {k}")
    return out


def d5_checks(text: str, evidence_rows: list[dict[str, Any]], decision_ids: Iterable[str],
              run_ids: Iterable[str]) -> list[str]:
    out = []
    m = re.search(rf"^#+\s*{re.escape(D5_SECTION)}\s*$", text, re.M | re.I)
    if not m:
        return [f"D5 is missing the section '{D5_SECTION}'"]
    nxt = re.search(r"^#{1,3}\s", text[m.end():], re.M)
    section = text[m.end(): m.end() + (nxt.start() if nxt else len(text))]
    dec = set(decision_ids)
    runs = {r[:8] for r in run_ids}
    for d in DECISION_ID.findall(section):
        if d not in dec:
            out.append(f"D5 cites decision {d}, which is not in the decision log")
    for r in RUN_REF.findall(section):
        if r not in runs:
            out.append(f"D5 cites run RUN-{r}, which is not in the ledger")
    cited = DECISION_ID.findall(section) + RUN_REF.findall(section)
    human_rows = [e for e in evidence_rows if e.get("kind") in HUMAN_CHANGE_KINDS]
    says_none = re.search(r"no human (override|edit)|none occurred|did not change", section, re.I)
    if human_rows and not cited:
        out.append("D5 human-judgement section cites no ledger or decision id")
    if not human_rows and not says_none:
        out.append("evidence shows no human override or edit, and D5 does not say so plainly")
    if not re.search(r"\bestimated\b", text, re.I) or not re.search(r"\bmeasured\b", text, re.I):
        out.append("D5 must keep estimated and measured value apart and label both")
    return out


def _tables(text: str) -> list[list[list[str]]]:
    tables, cur = [], []
    for ln in text.splitlines():
        if ln.strip().startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return tables


def workforce_cap(text: str, report: dict[str, Any] | None) -> list[str]:
    """The computed section has to state the same cap the catalogue check produced."""
    if not report:
        return []
    marker = "## Workforce RACI and coverage (computed by code)"
    if marker not in text:
        return ["D1 is missing the computed workforce section"]
    section = text.split(marker, 1)[1]
    cap = "Coverage cap: enough." if report.get("enough") else "Coverage cap: not enough."
    move = "KPI improvement: demonstrated." if report.get("measurable_move") else "KPI improvement: not demonstrated."
    out = []
    if cap not in section:
        out.append(f"D1 workforce section does not state {cap}")
    if move not in section:
        out.append(f"D1 workforce section does not state {move}")
    return out


def pre_review(d: str, text: str, ctx: dict[str, Any]) -> list[str]:
    """ctx: lock, register, interviews, numbers, a3, evidence_rows, decision_ids, run_ids."""
    lock = ctx.get("lock") or {}
    reg = ctx.get("register") or []
    out = no_placeholders(text)
    if d in ("D1", "D2", "D3"):
        from friday.stages import line_review
        out += line_review(d, text)
    if d == "D1":
        out += fact_assumption_tags(text)
        out += open_questions(text, lock)
        out += kpis_have_method(text)
        out += pain_points_linked(text, ctx.get("interviews"))
        out += stakeholder_agents(text, reg, lock)
        out += workforce_cap(text, ctx.get("workforce"))
        nums = ctx.get("numbers")
        if nums and str(nums["fte"]) not in text:
            out.append(f"D1 does not quote the computed FTE {nums['fte']}")
    elif d == "D2":
        if ctx.get("a3"):
            out += options_shape(ctx["a3"]) + why_ai(ctx["a3"])
        out += stakeholder_agents(text, reg, lock)
        if "computed by code" not in text:
            out.append("D2 has no code-computed weighted matrix")
    elif d == "D3":
        out += stakeholder_agents(text, reg, lock)
        out += d3_approvals_match(text, reg)
    elif d == "D5":
        out += open_questions(text, lock, require_open_only=True)
        out += d5_checks(text, ctx.get("evidence_rows") or [], ctx.get("decision_ids") or [], ctx.get("run_ids") or [])
    return out
