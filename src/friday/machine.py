"""A0, the orchestrator: strict one-gate-at-a-time sequence. Code decides gates, arithmetic and spend."""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

from friday import cases, checks, gates, guardrails, intake, pdf, poc_runner, selection, solution_repo, stages
from friday.blackboard import Blackboard, DeliverableStore
from friday.config import Config
from friday.governor import BudgetBlocked, Governor
from friday.paths import stage_file
from friday.ledger import DecisionLog, Ledger
from friday.router import Router, SchemaFailure
from friday.schemas import CaseLock, OpenQuestion, checker
from friday.synth import generate as synth_gen
from friday.synth import validate as synth_val
from friday import interviews, workforce
from friday.util import new_run_id, now_iso, read_json, read_yaml, today, write_json, write_text, write_yaml

AUTHOR = {"D1": "A2", "D2": "A4", "D3": "A5", "D4": "A6f", "D5": "A7"}
SCORED = ("D1", "D2", "D3", "D5")
PRE_FROZEN = {"A3": "D1", "A4": "D1", "A5": "D2", "A6a": "D3", "A6b": "D3", "A6c": "D3", "A6d": "D3",
              "A6e": "D3", "A6f": "D3", "A10": "D5"}
CRITERIA = {
    "demonstrability": "Can a 4-hour team show it end to end on synthetic data?",
    "business_value": "Size of the business outcome the case states.",
    "decision_clarity": "Is the N-of-M decision and its capacity limit explicit?",
    "agentic_fit": "Does an agent genuinely help, beyond a form or a rule?",
    "safeguards": "Can AI be kept out of the final decision with clear human approval?",
    "synthetic_data_feasibility": "Can believable synthetic data and documents be generated for it?",
    "case_specific_evidence": "Does the case give figures and constraints to evidence a solution?",
}
INJECTION_PHRASES = re.compile(r"ignore (all |any )?(previous|prior|above) instructions|disregard (the )?(system|previous)|"
                               r"you are now|reveal (your )?(system )?prompt|act as", re.I)
HUMAN_KINDS = {"case_confirm": "case_confirm", "case_override": "case_override", "human_edit": "human_edit",
               "override": "override", "option_override": "option_change", "reject_output": "rejected_output",
               "branch_reject": "rejected_output", "decline_gap": "declined_gap"}


class SequenceError(RuntimeError):
    pass


class CrossCheckFailed(RuntimeError):
    def __init__(self, problems: list[str]):
        super().__init__("pre-review cross-check failed: " + "; ".join(problems))
        self.problems = problems


class MissingInput(RuntimeError):
    pass


class HumanRequired(RuntimeError):
    pass


def scan_note(note: str) -> list[str]:
    return sorted({m.group(0) for m in INJECTION_PHRASES.finditer(note or "")})


def _find_heading(lines: list[str], want: str) -> int | None:
    heads = []
    for i, ln in enumerate(lines):
        m = re.match(r"^(#+)\s+(.*?)\s*$", ln)
        if m:
            heads.append((i, m.group(2).strip().lower()))
    for i, title in heads:
        if title == want:
            return i
    for i, title in sorted(heads, key=lambda x: -len(x[1])):
        if len(title) >= 8 and (want.startswith(title + "/") or want.startswith(title + " ") or want.startswith(title + ":")):
            return i
    for part in (p.strip() for p in re.split(r"[/|]", want)):
        if len(part) < 8:
            continue
        for i, title in heads:
            if part == title or part in title:
                return i
    return None


def _strip_heading_echo(heading: str, new_text: str) -> str:
    """Drop a heading the model repeated as the first or last line of the section body."""
    title = re.sub(r"^#+\s*", "", heading).strip().lower()
    lines = new_text.strip().splitlines()

    def echo(line: str) -> bool:
        bare = re.sub(r"^#+\s*", "", line).strip().lower()
        return bool(title) and bare == title

    if lines and echo(lines[0]):
        lines = lines[1:]
    if lines and echo(lines[-1]):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def apply_section_edits(text: str, edits: list[dict[str, Any]], allowed: list[str] | None = None) -> str:
    lines = text.splitlines()
    grouped: dict[int, list[str]] = {}
    order: list[int] = []
    for e in edits:
        heading = str(e.get("heading", ""))
        want = re.sub(r"^#+\s*", "", heading).strip().lower()
        idx = _find_heading(lines, want)
        if idx is None:
            raise ValueError(f"A9 edited a section that does not exist: {e.get('heading')!r}")
        actual = re.sub(r"^#+\s*", "", lines[idx]).strip()
        if allowed is not None and not gates.heading_allowed(actual, allowed):
            raise ValueError(f"A9 edited a section that was not low-scoring: {e.get('heading')}")
        body = _strip_heading_echo(heading, str(e.get("new_text", "")))
        if not body:
            continue
        if idx not in grouped:
            order.append(idx)
            grouped[idx] = []
        grouped[idx].append(body)
    for idx in sorted(order, reverse=True):
        level = len(re.match(r"^(#+)", lines[idx]).group(1))
        end = next((j for j in range(idx + 1, len(lines))
                    if re.match(r"^(#+)\s", lines[j]) and len(re.match(r"^(#+)", lines[j]).group(1)) <= level), len(lines))
        existing = "\n".join(lines[idx + 1:end]).strip()
        pieces = [p for p in grouped[idx] if p.strip() != existing.strip()]
        if not pieces:
            continue
        old_rows = len(re.findall(r"(?m)^\|", existing))
        new_rows = len(re.findall(r"(?m)^\|", pieces[0])) if len(pieces) == 1 else 0
        keeps_table = not old_rows or new_rows >= old_rows
        rewritten = len(pieces) == 1 and keeps_table and (
            len(pieces[0]) >= 400 or (existing[:40] and existing[:40] in pieces[0]))
        if rewritten:
            body = pieces[0]
        else:
            body = existing
            for p in pieces:
                if re.search(r"(?m)^#+\s+\S", p):
                    continue
                if p not in body:
                    body = (body + "\n\n" + p).strip()
        lines = lines[: idx + 1] + ["", body, ""] + lines[end:]
    out = "\n".join(lines).rstrip() + "\n"
    if out.strip() == text.strip():
        raise ValueError("A9 returned no substantive edit: every section was unchanged or only repeated its heading")
    return out


def summarise(text: str, cap: int = 6000) -> str:
    """Locked summary for authoring calls: headings plus lines carrying numbers, decisions, ids or tiers."""
    keep = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#") or re.search(r"\d|decision|choose|chosen|preferred|AG-|R-\d|BN-|CAP-|OPT-|OQ-|tier|ASSUMPTION",
                                         s, re.I):
            keep.append(s)
    out = "\n".join(keep)
    return out[:cap]


class Machine:
    def __init__(self, cfg: Config, router: Router | None = None, operator: str | None = None,
                 gitflow: Any = None):
        self.cfg = cfg
        self.paths = cfg.paths
        self.router = router
        self.operator = operator
        self.ledger = router.ledger if router else Ledger(self.paths.ledger)
        self.decisions = DecisionLog(self.paths.decisions)
        self.gov = router.gov if router else Governor(cfg, self.ledger)
        self.store = DeliverableStore(self.paths, cfg.pipeline["deliverables"])
        self.bb = Blackboard(self.paths)
        self.gitflow = gitflow
        self.upstream: dict[str, list[str]] = cfg.pipeline["upstream"]
        self.caps = cfg.pipeline["output_caps"]

    # ---- state ---------------------------------------------------------------
    def state(self) -> dict[str, Any]:
        return self.bb.read("run")["data"]

    def _set(self, **kv: Any) -> None:
        def fn(d: dict[str, Any]) -> dict[str, Any]:
            d.update(kv)
            d.setdefault("started_at", now_iso())
            return d
        self.bb.update("run", fn)

    def _artifact(self, name: str) -> Any:
        return read_json(self.paths.context / "artifacts" / f"{name}.json")

    def _save_artifact(self, name: str, data: Any, run_id: str | None = None) -> None:
        write_json(self.paths.context / "artifacts" / f"{name}.json", data)
        st = self.state().get("artifacts", {})
        st[name] = {"run_id": run_id, "at": now_iso()}
        self._set(artifacts=st)

    def lock(self) -> dict[str, Any]:
        lock = selection.load_lock(self.cfg)
        if not lock:
            raise SequenceError("no case lock: a person must confirm one case before D1 starts")
        return lock

    def lock_text(self) -> str:
        return yaml.safe_dump(self.lock(), sort_keys=False, allow_unicode=True)

    def case_slice(self) -> str:
        return cases.case_text(self.paths.context, self.lock()["case_id"])

    def register(self) -> list[dict[str, Any]]:
        return read_json(self.paths.stakeholders, []) or []

    def frozen(self, d: str) -> bool:
        if d == "D4":
            return self.d4_accepted()
        return bool(self.store.frozen(d))

    def d4_accepted(self) -> bool:
        return bool(self.state().get("d4_accepted"))

    def require(self, agent: str) -> None:
        if agent != "A1a":
            self.lock()
        if agent == "A7" and not self.d4_accepted():
            raise SequenceError("A7 refuses to start: D4 evidence is not accepted")
        need = PRE_FROZEN.get(agent)
        if need and not self.frozen(need):
            raise SequenceError(f"{agent} refuses to start: {need} is not frozen")
        d = self._deliverable_of(agent)
        if d:
            order = ["D1", "D2", "D3", "D4", "D5"]
            for prev in order[: order.index(d)]:
                if not self.frozen(prev):
                    raise SequenceError(f"{agent} refuses to start: {prev} is not frozen")

    @staticmethod
    def _deliverable_of(agent: str) -> str | None:
        return {"A1b": "D1", "A2a": "D1", "A2b": "D1", "A2c": "D1", "A2": "D1", "A3": "D2", "A4": "D2", "A5": "D3",
                "A6a": "D4", "A6b": "D4", "A6c": "D4", "A6d": "D4", "A6e": "D4", "A6f": "D4", "A7": "D5"}.get(agent)

    def stage(self) -> str:
        if not self.paths.go_nogo.exists():
            return "gate_zero"
        if not selection.load_selection(self.cfg):
            return "selection"
        if not selection.load_lock(self.cfg):
            return "case_selection"
        for d in ("D1", "D2", "D3", "D4", "D5"):
            if not self.frozen(d):
                return d
        return "pack" if not (self.paths.deliverables / "Quality_Status_Summary.md").exists() else "done"

    def _call(self, agent: str, ctx: dict[str, str], *, deliverable: str | None, phase: str, max_out: int,
              json_out: bool = False, **kw: Any):
        if not self.router:
            raise RuntimeError("no router configured (live calls need gate zero and a key)")
        schema = None
        if json_out:
            try:
                schema = checker(agent)
            except KeyError:
                schema = None
        return self.router.call(agent, ctx, deliverable=deliverable, phase=phase, max_out=max_out,
                                operator=self.operator, schema=schema, expect_json=json_out, **kw)

    def _require_other_model(self, maker: str, reviewer: str) -> None:
        if self.router and guardrails.same_model(self.router.seats, maker, reviewer):
            made = self.router.seats[maker]
            checked = self.router.seats[reviewer]
            raise SequenceError(
                f"{reviewer} is on {checked.model} ({checked.family}), the same model family as {maker} "
                f"({made.model}). Quality review uses a different model.")

    # ---- selection -------------------------------------------------------------
    def run_selection(self, rescore: bool = False) -> dict[str, Any]:
        existing = selection.load_selection(self.cfg)
        if existing and not rescore:
            return existing
        uploaded = intake.titles(self.paths)
        if uploaded:
            titles = uploaded
        else:
            idx = cases.extract(self.cfg.input_path("workbook_html"), self.paths.context)
            titles = {c["case_id"]: c["title"] for c in idx["cases"]}
        block = "\n\n".join(f"=== case_id: {cid} ===\n" + cases.case_text(self.paths.context, cid) for cid in titles)
        w = self.cfg.pipeline["selection_weights"]
        criteria = "\n".join(f"- {k} ({w[k]}%): {CRITERIA.get(k, k)}" for k in w)
        brief_p = self.cfg.input_path("selection_brief")
        brief = brief_p.read_text(encoding="utf-8", errors="replace") if brief_p.exists() else "(none supplied)"
        ctx = {"criteria": criteria, "selection_brief": brief, "cases_block": block}
        cap = int(self.caps.get("a1a", 3000))
        r1 = self._call("A1a", ctx, deliverable=None, phase="explore", max_out=cap, json_out=True)
        second, ids = None, [r1.run_id]
        limit = self.cfg.budget["a1a_second_family_max_explore_cents"] / 100.0
        if self.router and "A1a_second" in self.router.seats and self.gov.spent("explore") < limit:
            r2 = self._call("A1a", ctx, deliverable=None, phase="explore", max_out=cap, json_out=True,
                            role="A1a_second")
            second = r2.data
            ids.append(r2.run_id)
        sel = selection.save_selection(self.cfg, r1.data, second, ids, titles)
        self._set(stage="case_selection")
        return sel

    def confirm_case(self, case_id: str, reason: str = "") -> dict[str, Any]:
        lock = selection.confirm(self.cfg, self.decisions, case_id, self.operator or "", reason)
        self._set(stage="D1", case_id=case_id)
        return lock

    # ---- D1 ----------------------------------------------------------------------
    def _merge_open_questions(self, extra: list[dict[str, Any]]) -> None:
        lock = self.lock()
        have = {q["id"] for q in lock.get("open_questions", [])}
        for q in extra:
            OpenQuestion.model_validate(q)
            if q["id"] not in have:
                lock.setdefault("open_questions", []).append(q)
        CaseLock.model_validate(lock)
        write_yaml(self.paths.case_locks, lock)

    def _pick_interviewees(self, personas: list[dict[str, Any]]) -> list[str]:
        # Operational seats plus the V3 business-side interview panel
        # (friday.interviews.PANEL_ROLES). The Independent Senior
        # Consulting-Quality Reviewer is never an interviewee.
        return interviews.pick_interviewees(personas, self.state().get("interviewees"))

    def d1_inputs(self) -> dict[str, Any]:
        self.require("A1b")
        lt = self.lock_text()
        a1b = self._artifact("A1b")
        if a1b is None:
            r = self._call("A1b", {"case_slice": self.case_slice(), "case_lock": lt}, deliverable="D1",
                           phase="explore", max_out=self.caps["draft"], json_out=True)
            a1b = r.data
            self._save_artifact("A1b", a1b, r.run_id)
            write_json(self.paths.stakeholders, a1b["stakeholders"])
            self._merge_open_questions(a1b.get("open_questions", []))
            lt = self.lock_text()
        if not (self.paths.context / "decision_units.csv").exists():
            synth_gen.decision_units(self.lock(), a1b, self.paths.context / "decision_units.csv")
        self._attach_catalogue()
        reg = json.dumps(self.register(), indent=1)
        a2a = self._artifact("A2a")
        if a2a is None:
            r = self._call("A2a", {"case_lock": lt, "stakeholders": reg}, deliverable="D1", phase="explore",
                           max_out=self.caps["explore"], json_out=True)
            a2a = r.data
            self._save_artifact("A2a", a2a, r.run_id)
        a2b = self._artifact("A2b")
        if a2b is None:
            who = self._pick_interviewees(a2a["personas"])
            r = self._call("A2b", {"case_lock": lt, "personas": json.dumps(a2a, indent=1), "interviewees": ", ".join(who)},
                           deliverable="D1", phase="explore", max_out=self.caps["explore"], json_out=True)
            a2b = r.data
            self._save_artifact("A2b", a2b, r.run_id)
        interviews.materialise(self.paths.context / "interviews", a2b, a2a, home=self.paths.root)
        a2c = self._artifact("A2c")
        if a2c is None:
            r = self._call("A2c", {"case_lock": lt, "stakeholders": reg, "interviews": json.dumps(a2b, indent=1)},
                           deliverable="D1", phase="explore", max_out=self.caps["explore"], json_out=True)
            a2c = r.data
            self._save_artifact("A2c", a2c, r.run_id)
        numbers = checks.numbers_block(a2c)
        self._save_artifact("numbers", numbers)
        report = self._workforce(a2b, a2c)
        lock = self.lock() or {}
        interviews.materialise(
            self.paths.context / "interviews", a2b, a2a, workforce=report, home=self.paths.root,
            open_questions=lock.get("open_questions") if isinstance(lock, dict) else None)
        return {"a1b": a1b, "a2a": a2a, "a2b": a2b, "a2c": a2c, "numbers": numbers, "workforce": report}

    def _attach_catalogue(self) -> None:
        cat = workforce.load(self.paths.config / "workforce_catalogue.yaml")
        case = self.case_slice()
        lock = self.lock()
        active = workforce.activate(cat, workforce.selection_text(case, lock))
        merged = workforce.merge_humans(self.register(), active, workforce.fact_text(case, lock))
        write_json(self.paths.stakeholders, merged)

    def _workforce(self, interviews: dict[str, Any] | None, journeys: dict[str, Any] | None) -> dict[str, Any]:
        cat = workforce.load(self.paths.config / "workforce_catalogue.yaml")
        case = self.case_slice()
        lock = self.lock()
        active = workforce.activate(cat, workforce.selection_text(case, lock))
        merged = workforce.merge_humans(self.register(), active, workforce.fact_text(case, lock))
        write_json(self.paths.stakeholders, merged)
        report = workforce.assess(
            cat, active, case=case, lock=lock, register=merged, interviews=interviews,
            journeys=(journeys or {}).get("journeys"), kpis=(journeys or {}).get("kpis"),
            units=workforce.decision_units(self.paths.context / "decision_units.csv"))
        self._save_artifact("workforce", report)
        return report

    def _draft(self, d: str, note: str = "", phase: str | None = None) -> dict[str, Any]:
        author = AUTHOR[d]
        self.require(author)
        dcfg = self.cfg.deliverable(d)
        phase = phase or dcfg["phase"]
        spec = cases.d_spec(self.paths.context, d) if (self.paths.context / "d_specs" / f"{stage_file(d)}.md").exists() else ""
        note = note or "(none)"
        if d == "D1":
            inp = self.d1_inputs()
            baseline = json.dumps({"baseline": inp["a1b"], "personas": inp["a2a"], "interviews": inp["a2b"],
                                   "journeys": inp["a2c"], "workforce": inp["workforce"]}, indent=1)
            ctx = {"case_slice": self.case_slice(), "case_lock": self.lock_text(), "d_spec": spec,
                   "baseline": baseline, "numbers": json.dumps(inp["numbers"], indent=1), "human_note": note,
                   "schedule": stages.schedule_text("D1")}
            r = self._call("A2", ctx, deliverable="D1", phase=phase, max_out=self.caps["draft"])
            text = workforce.attach(r.text, workforce.section(inp["workforce"]))
        elif d == "D2":
            a3 = self._artifact("A3")
            if a3 is None:
                self.require("A3")
                r3 = self._call("A3", {"case_lock": self.lock_text(), "upstream_summary": self.upstream_summary("D2"),
                                       "stakeholders": json.dumps(self.register(), indent=1)},
                                deliverable="D2", phase="build", max_out=self.caps["draft"], json_out=True)
                a3 = r3.data
                self._save_artifact("A3", a3, r3.run_id)
            d1_path = self.store.canonical_path("D1")
            if not d1_path.exists():
                raise MissingInput("D2 needs the frozen D1 file so its problem and use-case context can be mapped")
            mapped = stages.extract_fields(d1_path.read_text(encoding="utf-8"))
            if not mapped["problem_statement"] or not mapped["use_case_context"]:
                raise MissingInput("frozen D1 has no problem or use-case context section to map into D2")
            w = self.cfg.pipeline["option_weights"]
            ctx = {"case_lock": self.lock_text(), "upstream_summary": self.upstream_summary("D2"),
                   "options": json.dumps(a3, indent=1), "criteria": ", ".join(f"{k} ({v}%)" for k, v in w.items()),
                   "d_spec": spec, "human_note": note, "schedule": stages.schedule_text("D2"),
                   "d1_problem": mapped["problem_statement"], "d1_use_case": mapped["use_case_context"]}
            r = self._call("A4", ctx, deliverable="D2", phase=phase, max_out=self.caps["draft"])
            text = self._append_matrix(r.text, a3)
        elif d == "D3":
            d1_path = self.store.canonical_path("D1")
            d2_path = self.store.canonical_path("D2")
            if not d1_path.exists() or not d2_path.exists():
                raise MissingInput("D3 needs frozen D1 and D2. It does not take a separate use-case input.")
            try:
                ctx = stages.d3_prompt_inputs(d1_path.read_text(encoding="utf-8"), d2_path.read_text(encoding="utf-8"),
                                              spec, note)
            except stages.StageError as exc:
                raise MissingInput(str(exc)) from exc
            r = self._call("A5", ctx, deliverable="D3", phase=phase, max_out=self.caps["draft"])
            text = r.text
        elif d == "D5":
            table = self.evidence_table()
            d4 = self.store.text("D4")
            ctx = {"case_lock": self.lock_text(), "upstream_summary": self.upstream_summary("D5"),
                   "d4_evidence": d4, "evidence_table": json.dumps(table, indent=1), "d_spec": spec, "human_note": note}
            r = self._call("A7", ctx, deliverable="D5", phase=phase, max_out=self.caps["draft"])
            text = r.text
        else:
            raise SequenceError(f"{d} is not drafted by a single author call")
        return self.store.save(d, text, disposition="agent draft", run_id=r.run_id,
                               parent_version=(self.store.latest(d) or {}).get("version"))

    def draft(self, d: str, note: str = "") -> dict[str, Any]:
        if d == "D4":
            raise SequenceError("D4 is built with build_d4()")
        if any(v.get("reviews") for v in self.store.versions(d)):
            raise SequenceError(f"{d} already has a review; revise only the low-scoring sections")
        return self._draft(d, note)

    def _append_matrix(self, text: str, a3: dict[str, Any]) -> str:
        from friday.router import extract_json
        w = self.cfg.pipeline["option_weights"]
        try:
            block = extract_json(text)
            scores = block["option_scores"]
            rows = checks.option_matrix(scores, w)
        except Exception as e:
            raise SchemaFailure(f"A4 option_scores block unusable: {e}", "")
        self._save_artifact("A4_scores", {"scores": scores, "recommended": block.get("recommended"), "matrix": rows})
        numbers = self._artifact("numbers") or {}
        opex = numbers.get("opex")
        extra = checks.matrix_markdown(rows, w)
        if opex:
            extra += "\nBaseline OpEx per month (computed by code from D1 inputs, ASSUMPTION): " \
                     f"{opex.get('total_per_month')}\n"
        body = re.sub(r"```json\s*\{.*?\"option_scores\".*?\}\s*```", "", text, flags=re.S).rstrip()
        return body + "\n\n" + extra

    # ---- context bundles ---------------------------------------------------------------
    def upstream_summary(self, d: str) -> str:
        parts = []
        for u in self.upstream.get(d, []):
            p = self.paths.context / "summaries" / f"{stage_file(u)}.md"
            if not p.exists():
                raise MissingInput(f"locked summary of {u} missing: {u} must be frozen first")
            parts.append(f"## {u} (frozen, locked summary)\n{p.read_text(encoding='utf-8')}")
        if d == "D5" and self.d4_accepted():
            p = self.paths.context / "summaries" / "W4.md"
            if p.exists():
                parts.append("## D4 (accepted evidence, summary)\n" + p.read_text(encoding="utf-8"))
        return "\n\n".join(parts) or "(no upstream deliverables)"

    def review_bundle(self, d: str, current: str) -> dict[str, str]:
        missing = []
        v3 = self.cfg.input_path("v3_instructions")
        if not v3.exists():
            missing.append(str(v3.relative_to(self.paths.root)))
        upstream_full, records = [], []
        for u in self.upstream.get(d, []):
            fz = self.store.frozen(u)
            path = self.store.canonical_path(u)
            if not fz or not path.exists():
                missing.append(f"{u} frozen file {path.name}")
                continue
            upstream_full.append(f"===== {u}: {self.cfg.deliverable(u)['name']} (frozen v{fz['version']}, full text) =====\n"
                                 + path.read_text(encoding="utf-8"))
            records.append({"deliverable": u, "gate": "Verified", "score": fz.get("score"), "verdict": fz.get("verdict"),
                            "report_pdf": fz.get("pdf"), "frozen_at": fz.get("at")})
        if d == "D5":
            d4p = self.store.canonical_path("D4")
            if self.d4_accepted() and d4p.exists():
                upstream_full.append("===== D4 evidence note (context only, not scored) =====\n" + d4p.read_text(encoding="utf-8"))
        spec_p = self.paths.context / "d_specs" / f"{stage_file(d)}.md"
        if not spec_p.exists():
            missing.append(f"D specification {d}")
        try:
            case = self.case_slice()
        except FileNotFoundError:
            missing.append("case slice")
            case = ""
        if missing:
            raise MissingInput("review not sent; missing inputs: " + ", ".join(missing))
        headings = "\n".join(f"- {h}" for h in gates.deliverable_headings(current)) or "(none)"
        baseline = self._artifact("A1b") if d == "D1" else None
        numbers = self._artifact("numbers") if d == "D1" else None
        provenance = {"requirement_baseline": baseline, "numbers_computed_by_code": numbers}
        return {"v3_instructions": v3.read_text(encoding="utf-8"), "case_slice": case,
                "d_spec": spec_p.read_text(encoding="utf-8"), "deliverable_name": self.cfg.deliverable(d)["name"],
                "current_text": current, "upstream_full": "\n\n".join(upstream_full) or "(none: D1 is reviewed alone)",
                "prior_gate_records": json.dumps(records, indent=1) if records else "(none)",
                "headings": headings,
                "review_provenance": json.dumps(provenance, indent=1) if baseline or numbers else "(none)"}

    def cross_check(self, d: str, text: str) -> list[str]:
        ctx: dict[str, Any] = {"lock": selection.load_lock(self.cfg) or {}, "register": self.register(),
                               "interviews": self._artifact("A2b"), "numbers": self._artifact("numbers"),
                               "a3": self._artifact("A3"), "workforce": self._artifact("workforce") if d == "D1" else None}
        if d == "D5":
            ctx["evidence_rows"] = self.evidence_table()
            ctx["decision_ids"] = [r["decision_id"] for r in self.decisions.rows()]
            ctx["run_ids"] = list(self.ledger.calls())
        return checks.pre_review(d, text, ctx)

    def _review_revision(self, d: str, version: int, text: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """Diff against the last reviewed version, or the previous version when nothing has been reviewed."""
        earlier = [v for v in self.store.versions(d) if v["version"] < version]
        reviewed = [v for v in earlier if v.get("reviews")]
        base = reviewed[-1] if reviewed else (earlier[-1] if earlier else None)
        previous = self.store.text(d, base["version"]) if base else None
        diff = gates.version_diff(previous, text)
        prior = base["reviews"][-1] if base and base.get("reviews") else None
        summary = (prior or {}).get("summary") or {}
        revision = {
            "unchanged": diff["unchanged"],
            "changed": diff["changed"],
            "prior_sections": summary.get("section_scores") or [],
            "previous_overall": summary.get("overall") if prior else None,
        }
        return diff, revision

    # ---- review, freeze, remediation -------------------------------------------------------
    def review(self, d: str) -> dict[str, Any]:
        if d not in SCORED:
            raise SequenceError("D4 has no A8 review; accept its evidence instead")
        for u in self.upstream.get(d, []):
            if not self.frozen(u):
                raise SequenceError(f"review of {d} blocked: upstream {u} is not frozen")
        ver = self.store.latest(d)
        if not ver:
            raise SequenceError(f"{d} has no draft to review")
        text = self.store.text(d)
        problems = self.cross_check(d, text)
        if problems:
            raise CrossCheckFailed(problems)
        diff, revision = self._review_revision(d, ver["version"], text)
        bundle = self.review_bundle(d, text)
        bundle["version_diff"] = diff["diff"]
        bundle["changed_sections"] = "\n".join(f"- {h}" for h in diff["changed"]) or "(none)"
        bundle["unchanged_sections"] = "\n".join(f"- {h}" for h in diff["unchanged"]) or "(none)"
        self._require_other_model(AUTHOR[d], "A8")
        r = self._call("A8", bundle, deliverable=d, phase="validate", max_out=self.caps["a8_report"])
        report = r.text
        heads = gates.deliverable_headings(text)
        block = gates.extract_score_block(report)
        if block is not None:
            gates.rollup(block, heads, revision)
            block.pop("_score_adjusted", False)
            report = gates.stamp_report(report, block)
        ev = self.paths.evidence / r.run_id
        write_text(ev / "quality_report.md", report)
        write_text(ev / "version_diff.md", diff["diff"])
        upstream = self.upstream.get(d, [])
        pre = gates.evaluate(report, d, upstream, None, heads, revision)
        pdf_path, pdf_problems = None, ["no JSON score block"]
        if pre.score.get("overall") is not None and pre.score.get("verdict"):
            dc = self.cfg.deliverable(d)
            try:
                pdf_path = pdf.render(report, ev, d, dc["slug"], dc["name"], today(), pre.score)
                pdf_problems = pdf.verify(pdf_path, report, dc["name"], pre.score)
            except Exception as e:  # rendering problems block freeze, never crash the review record
                pdf_problems = [f"PDF render failed: {e}"]
        result = gates.evaluate(report, d, upstream, not pdf_problems, heads, revision)
        if result.score.get("score_drop"):
            drop = result.score["score_drop"]
            self.decisions.record("score_drop", self.operator, drop["question"], d=d, version=ver["version"],
                                  previous=drop["previous"], current=drop["current"], reason_given=drop.get("reason") or "",
                                  changed_sections=drop.get("changed_sections") or [])
        rec = {"run_id": r.run_id, "at": now_iso(), "operator": self.operator, "passed": result.passed,
               "failures": result.failures + [f"PDF: {p}" for p in pdf_problems if pdf_problems],
               "summary": result.summary(), "gaps": result.score.get("gaps", []),
               "version_diff": {k: diff[k] for k in ("has_previous", "changed", "unchanged", "added", "removed")},
               "report_path": (ev / "quality_report.md").relative_to(self.paths.root).as_posix(),
               "pdf_path": pdf_path.relative_to(self.paths.root).as_posix() if pdf_path else None,
               "pdf_ok": not pdf_problems, "version": ver["version"]}
        self.store.attach_review(d, ver["version"], rec)
        self.decisions.record("review", self.operator, d=d, version=ver["version"], passed=result.passed,
                              run_id=r.run_id)
        return rec

    def latest_review(self, d: str) -> dict[str, Any] | None:
        ver = self.store.latest(d)
        return (ver.get("reviews") or [None])[-1] if ver else None

    def freeze(self, d: str, reason: str, chosen_option: str | None = None) -> dict[str, Any]:
        if not self.operator:
            raise HumanRequired("FRIDAY_OPERATOR is required to freeze")
        if not reason.strip():
            raise HumanRequired("freeze needs a typed reason")
        self.gov.check_transition()
        if d == "D4":
            return self.accept_d4(reason)
        ver = self.store.latest(d)
        rev = self.latest_review(d)
        if not ver or not rev:
            raise SequenceError(f"{d}: no review on the latest version; run quality review first")
        if not rev["passed"] or not rev.get("pdf_ok"):
            raise SequenceError(f"{d}: freeze refused, latest review failed: {rev['failures'][:4]}")
        src_pdf = self.paths.root / rev["pdf_path"]
        dst_pdf = self.paths.deliverables / src_pdf.name
        shutil.copy2(src_pdf, dst_pdf)
        extra = {"score": rev["summary"]["overall"], "verdict": rev["summary"]["verdict"],
                 "review_run": rev["run_id"], "pdf": dst_pdf.relative_to(self.paths.root).as_posix(),
                 "reason": reason}
        if d == "D1":
            report = self._artifact("workforce") or {}
            extra["coverage_enough"] = bool(report.get("enough"))
            extra["kpi_move"] = bool(report.get("measurable_move"))
            extra["coverage_gaps"] = report.get("gaps") or []
        if d == "D2":
            scores = self._artifact("A4_scores") or {}
            top = (scores.get("matrix") or [{}])[0].get("option")
            chosen = chosen_option or top
            extra["chosen_option"] = chosen
            if top and chosen != top:
                self.decisions.record("option_override", self.operator, reason, d="D2", top_option=top, chosen=chosen)
        info = self.store.freeze(d, ver["version"], self.operator, extra)
        write_text(self.paths.context / "summaries" / f"{stage_file(d)}.md", summarise(self.store.canonical_path(d).read_text(encoding="utf-8")))
        self.decisions.record("freeze", self.operator, reason, d=d, version=ver["version"], score=extra["score"])
        if d in ("D1", "D2", "D3"):
            info["solution_artifacts"] = solution_repo.publish_frozen(self.paths.root)
        return info

    def send_to_agents(self, d: str, note: str, gap_ids: list[str] | None = None, confirm_cycle: bool = False) -> dict[str, Any]:
        flags = scan_note(note)
        if flags:
            self.decisions.record("note_flagged", self.operator, "instruction-override phrases in note", d=d, phrases=flags)
        versions = self.store.versions(d)
        reviewed = any(v.get("reviews") for v in versions)
        if not reviewed:
            return self._draft(d, note)
        cycles = sum(1 for v in versions if v["disposition"] == "A9 remediation")
        if cycles >= 1 and not confirm_cycle:
            raise HumanRequired("a further remediation cycle needs a confirmed click (charged to Validate)")
        rev = self.latest_review(d) or next(v["reviews"][-1] for v in reversed(versions) if v.get("reviews"))
        gaps = rev.get("gaps") or []
        chosen = [g for g in gaps if (gap_ids is None and str(g.get("severity", "")).lower() in ("critical", "high", "medium"))
                  or (gap_ids is not None and g.get("id") in gap_ids)]
        for g in gaps:
            if g not in chosen and str(g.get("severity", "")).lower() in ("critical", "high", "medium"):
                self.decisions.record("decline_gap", self.operator, "person did not send this gap", d=d, gap=g.get("id"))
        if not chosen:
            raise HumanRequired("no gaps selected for remediation")
        text = self.store.text(d)
        heads = gates.deliverable_headings(text)
        summary = rev.get("summary") or {}
        low = gates.low_scoring_sections(summary, rev.get("gaps") or gaps, heads)
        allowed: list[str] = []
        for g in chosen:
            name = gates.normalize_gap_section(str(g.get("section") or ""), heads)
            if name and gates.heading_allowed(name, low):
                allowed.append(name)
            else:
                raise HumanRequired(f"{g.get('id')} is not in a low-scoring section; the rest of the deliverable stays as it is")
        allowed = list(dict.fromkeys(allowed))
        if not allowed:
            raise HumanRequired("no low-scoring section to revise; the deliverable is not rewritten")
        self._require_other_model(AUTHOR[d], "A9")
        self._require_other_model("A8", "A9")
        headings = "\n".join(f"- {h}" for h in heads)
        ctx = {"current_text": text, "full_case": self.case_slice(), "gap_list": json.dumps(chosen, indent=1),
               "human_note": note or "(none)", "headings": headings or "(none)",
               "low_sections": "\n".join(f"- {h}" for h in allowed)}
        r = self._call("A9", ctx, deliverable=d, phase="validate", max_out=self.caps["a9"], json_out=True)
        new = apply_section_edits(text, r.data["section_edits"], allowed)
        return self.store.save(d, new, disposition="A9 remediation", run_id=r.run_id,
                               parent_version=self.store.latest(d)["version"],
                               note="gaps " + ", ".join(g.get("id", "?") for g in chosen))

    def human_edit(self, d: str, text: str, expected_index_version: int | None = None, note: str = "") -> dict[str, Any]:
        if not self.operator:
            raise HumanRequired("FRIDAY_OPERATOR is required for a human edit")
        if self.frozen(d):
            raise SequenceError(f"{d} is frozen")
        parent = (self.store.latest(d) or {}).get("version")
        entry = self.store.save(d, text, disposition="human edit", parent_version=parent,
                                expected_index_version=expected_index_version, note=note)
        self.decisions.record("human_edit", self.operator, note or "human edit", d=d, version=entry["version"])
        return entry

    # ---- D4 --------------------------------------------------------------------------------
    def design_d4(self) -> dict[str, Any]:
        self.require("A6a")
        a6a = self._artifact("A6a")
        if a6a is None:
            r = self._call("A6a", {"case_lock": self.lock_text(), "upstream_summary": self.upstream_summary("D3") +
                                   "\n\n" + summarise(self.store.canonical_path("D3").read_text(encoding="utf-8"))},
                           deliverable="D4", phase="build", max_out=self.caps["draft"], json_out=True)
            a6a = r.data
            self._save_artifact("A6a", a6a, r.run_id)
        stage = self.poc_stage()
        stage.mkdir(parents=True, exist_ok=True)
        bf = stage / "friday_build.yaml"
        if not bf.exists() and not (self.paths.poc / "friday_build.yaml").exists():
            write_text(bf, yaml.safe_dump({"build": a6a["build"].get("build", []), "test": a6a["build"].get("test", [])},
                                          sort_keys=False))
        return a6a

    def synth_d4(self) -> dict[str, Any]:
        self.require("A6b")
        done = self._artifact("synth")
        if done:
            return done
        a6a = self.design_d4()
        spec = synth_gen.build_spec(a6a)
        out = self.poc_stage() / "data" / "synthetic"

        def validate(inputs: dict[str, str]) -> dict[str, Any]:
            r = self._call("A6b", inputs, deliverable="D4", phase="build", max_out=self.caps["explore"], json_out=True)
            return r.data

        res = synth_val.run(spec, out, validate)
        res["embeddings"] = self.embeddings_decision()
        self._save_artifact("synth", {k: v for k, v in res.items() if k != "spec"} | {"seed": res["spec"]["seed"]})
        return res

    def embeddings_decision(self) -> dict[str, Any]:
        d2 = self.store.canonical_path("D2")
        retrieval = d2.exists() and re.search(r"\bretrieval|\bRAG\b|vector", d2.read_text(encoding="utf-8"), re.I)
        remaining = self.gov.remaining("build")
        floor = self.cfg.budget["embeddings_min_build_remaining_cents"] / 100.0
        if not retrieval:
            dec = {"status": "skipped", "why": "D2 did not select retrieval"}
        elif remaining < floor:
            dec = {"status": "skipped", "why": f"Build remaining ${remaining:.2f} < ${floor:.2f}"}
        else:
            dec = {"status": "allowed", "why": f"retrieval selected and ${remaining:.2f} remains in Build"}
        self.decisions.record("embeddings", self.operator, dec["why"], status=dec["status"])
        return dec

    def code_turn(self, task: str, reqs: list[str]) -> dict[str, Any]:
        self.require("A6c")
        a6a = self.design_d4()
        allowed = self.cfg.git.get("allowed_paths", {}).get("A6c", ["poc/"])
        existing = []
        for p in sorted(self.paths.poc.rglob("*")):
            if p.is_file() and "data" not in p.relative_to(self.paths.poc).parts[:1] and p.stat().st_size < 20000:
                existing.append(f"--- {p.relative_to(self.paths.root).as_posix()} ---\n" + p.read_text(encoding="utf-8", errors="replace")[:3000])
        ctx = {"task": task + (" (" + ", ".join(reqs) + ")" if reqs else ""), "design": json.dumps(a6a["design"], indent=1),
               "allowed_paths": ", ".join(allowed), "existing_files": "\n".join(existing)[:20000] or "(none)"}
        b = self.cfg.budget
        try:
            r = self._call("A6c", ctx, deliverable="D4", phase="build", max_out=self.caps["a6c"], json_out=True,
                           timeout=float(self.cfg.pipeline["timeouts_s"]["a6c"]),
                           ceiling_usd=b["a6c_call_ceiling_cents"] / 100.0, margin_usd=b["a6c_build_margin_cents"] / 100.0)
        except BudgetBlocked as e:
            self.decisions.record("a6c_build_ceiling", self.operator, str(e),
                                  choices=["stop and take D4 forward with evidence so far", "drop scope and finish smaller"])
            raise
        files = r.data["files"]
        for f in files:
            norm = f["path"].replace("\\", "/").lstrip("./")
            if ".." in norm.split("/") or not any(norm.startswith(a) for a in allowed):
                self.decisions.record("reject_output", None, f"A6c wrote outside allowed paths: {f['path']}", run_id=r.run_id)
                raise SequenceError(f"A6c turn failed: write outside allowed paths ({f['path']})")
        if self.gitflow:
            return self.gitflow.turn(agent="A6c", deliverable="D4", run_id=r.run_id, files=files, reqs=reqs,
                                     resolver=self.merge_resolver,
                                     timeout_s=float(self.cfg.git.get("test_timeout_s", 300)))
        for f in files:
            write_text(self.paths.root / f["path"].replace("\\", "/").lstrip("./"), f["content"])
        return {"run_id": r.run_id, "files": [f["path"] for f in files], "mode": "direct (no git on this machine)"}

    def poc_stage(self) -> Path:
        return self.paths.state / "tmp" / "poc_stage" if self.gitflow else self.paths.poc

    def merge_resolver(self, hunks: str, messages: str) -> list[dict[str, Any]]:
        r = self._call("merge_resolver", {"hunks": hunks, "messages": messages}, deliverable="D4", phase="build",
                       max_out=self.caps["a6c"], json_out=True,
                       ceiling_usd=self.cfg.budget["merge_resolver_ceiling_cents"] / 100.0)
        return r.data["files"]

    def _open_d4_branch(self) -> dict[str, Any] | None:
        if not self.gitflow:
            return None
        opened = self.gitflow.open_for("D4")
        return opened[0] if opened else None

    def build_d4(self, max_turns: int | None = None) -> dict[str, Any]:
        """Advance D4 build by as much as possible. With git, stops after each turn for the operator merge."""
        a6a = self.design_d4()
        self.synth_d4()
        if self.gitflow:
            ob = self._open_d4_branch()
            if ob:
                return {"waiting_for_merge": ob["branch"], "run_id": ob["run_id"]}
            if not self.state().get("poc_data_committed"):
                stage = self.poc_stage()
                files = [{"path": "poc/" + p.relative_to(stage).as_posix(), "copy_from": str(p)}
                         for p in sorted(stage.rglob("*")) if p.is_file()]
                rec = self.gitflow.turn(agent="A6b", deliverable="D4", run_id=new_run_id(), files=files,
                                        reqs=["REQ-048"], checks=False)
                self._set(poc_data_committed=True)
                return {"waiting_for_merge": rec["branch"], "run_id": rec["run_id"]}
        comps = a6a["design"].get("components", []) or [{"name": "POC", "reqs": [r["id"] for r in a6a["requirements"]]}]
        done = list(self.state().get("a6c_done", []))
        turns = []
        for i, c in enumerate(comps[: max_turns or len(comps)]):
            if i in done:
                continue
            try:
                turns.append(self.code_turn(f"Implement {c.get('name')}: {c.get('responsibility', '')}", c.get("reqs", [])))
            except BudgetBlocked:
                return {"turns": turns, "stopped": "Build ceiling reached; choose stop or drop scope"}
            done.append(i)
            self._set(a6c_done=done)
            if self.gitflow:
                return {"waiting_for_merge": turns[-1]["branch"], "run_id": turns[-1]["run_id"], "turns": turns}
        return {"turns": turns, "complete": True}

    def prove_d4(self) -> dict[str, Any]:
        self.require("A6d")
        a6a = self.design_d4()
        rid = new_run_id()
        report_path = self.paths.evidence / f"poc_{rid[:8]}" / "test_report.json"
        res = poc_runner.build_and_test(self.paths.poc, float(self.cfg.pipeline["timeouts_s"]["poc_subprocess"]), report_path)
        self._save_artifact("poc_test", {"report": report_path.relative_to(self.paths.root).as_posix(),
                                         "build_ok": res["build_ok"], "test_ok": res["test_ok"]})
        rep = json.dumps(res, indent=1)[:12000]
        r6d = self._call("A6d", {"test_report": rep, "hypotheses": json.dumps(a6a["hypotheses"], indent=1)},
                         deliverable="D4", phase="validate", max_out=self.caps["draft"])
        files = []
        for p in sorted(self.paths.poc.rglob("*")):
            if p.is_file() and p.suffix in (".py", ".js", ".ts", ".tsx", ".json", ".yaml", ".md", ".html") and \
                    "synthetic" not in p.parts and p.stat().st_size < 20000:
                files.append(f"--- {p.relative_to(self.paths.root).as_posix()} ---\n" + p.read_text(encoding="utf-8", errors="replace")[:3000])
        manifest = read_json(self.paths.poc / "data" / "synthetic" / "manifest.json", {}) or {}
        r6e = self._call("A6e", {"diff_summary": f"{len(files)} POC files", "files": "\n".join(files)[:20000],
                                 "planted_docs": json.dumps(manifest.get("planted", []))},
                         deliverable="D4", phase="validate", max_out=self.caps["draft"], json_out=True)
        self._save_artifact("A6e", r6e.data, r6e.run_id)
        r6f = self._call("A6f", {"design": json.dumps(a6a["design"], indent=1), "test_report": r6d.text,
                                 "findings": json.dumps(r6e.data, indent=1)},
                         deliverable="D4", phase="validate", max_out=self.caps["draft"])
        note = r6f.text.rstrip() + "\n\n## Test and evaluation write-up\n\n" + r6d.text.strip() + "\n"
        return self.store.save("D4", note, disposition="agent draft", run_id=r6f.run_id)

    def accept_d4(self, reason: str) -> dict[str, Any]:
        t = self._artifact("poc_test")
        if not t or not (self.paths.root / t["report"]).exists():
            raise SequenceError("D4 accept refused: the POC has not run")
        ver = self.store.latest("D4")
        if not ver:
            raise SequenceError("D4 accept refused: no evidence note")
        open_d4 = [b for b in self.bb.read("branches")["data"].values()
                   if b.get("deliverable") == "D4" and b.get("state") == "open"]
        if open_d4:
            raise SequenceError(f"D4 accept refused: code branch {open_d4[0]['branch']} is not merged or rejected")
        earlier = [v for v in self.store.versions("D4") if v["version"] < ver["version"]]
        previous = self.store.text("D4", earlier[-1]["version"]) if earlier else None
        diff = gates.version_diff(previous, self.store.text("D4"))
        info = self.store.freeze("D4", ver["version"], self.operator or "", {
            "reason": reason, "test_ok": t["test_ok"], "scored": False,
            "version_diff": {k: diff[k] for k in ("has_previous", "changed", "unchanged", "added", "removed")}})
        write_text(self.paths.context / "summaries" / "W4.md", summarise(self.store.canonical_path("D4").read_text(encoding="utf-8")))
        self._set(d4_accepted=True)
        self.decisions.record("accept_d4", self.operator, reason, version=ver["version"], test_ok=t["test_ok"])
        return info

    # ---- D5 evidence -----------------------------------------------------------------------
    def evidence_table(self) -> list[dict[str, Any]]:
        rows = []
        for dec in self.decisions.rows():
            kind = HUMAN_KINDS.get(dec.get("action"))
            if kind:
                rows.append({"id": dec["decision_id"], "kind": kind, "deliverable": dec.get("d"),
                             "what": dec.get("reason") or dec.get("action"), "operator": dec.get("operator")})
        for rid, run in self.ledger.calls().items():
            if run.get("status") == "ok" and run.get("source") == "router" and run.get("agent") not in ("smoke", "repair"):
                rows.append({"id": f"RUN-{rid[:8]}", "kind": "ai_assist", "deliverable": run.get("deliverable"),
                             "what": f"{run.get('agent')} output used ({run.get('model_returned') or run.get('model_requested')})"})
        write_json(self.paths.evidence / "d5_evidence_table.json", rows)
        return rows

    # ---- reset and status ---------------------------------------------------------------
    def reset_to_selection(self, rescore: bool = False) -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        arch = self.paths.state / "archive" / ts
        arch.mkdir(parents=True, exist_ok=True)
        moves = [self.paths.case_locks, self.paths.stakeholders, self.paths.context / "artifacts",
                 self.paths.context / "summaries", self.paths.context / "decision_units.csv",
                 self.paths.deliverables / "versions", self.paths.state / "blackboard", self.paths.poc]
        moves += [p for p in self.paths.deliverables.glob("*.md")] + [p for p in self.paths.deliverables.glob("*.pdf")]
        if rescore:
            moves.append(self.paths.state / "selection.json")
        for p in moves:
            if p.exists():
                dst = arch / p.relative_to(self.paths.root)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(dst))
        self.paths.poc.mkdir(exist_ok=True)
        (self.paths.deliverables / "versions").mkdir(parents=True, exist_ok=True)
        intake.deactivate(self.paths)
        self.decisions.record("reset", self.operator, "reset to selection", archive=arch.relative_to(self.paths.root).as_posix(),
                              rescore=rescore)
        return arch

    def status(self) -> dict[str, Any]:
        st = self.state()
        clock = self.cfg.budget.get("clock", {})
        started = st.get("started_at")
        elapsed = None
        if started:
            elapsed = round((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds() / 60, 1)
        ds = {}
        for d in ("D1", "D2", "D3", "D4", "D5"):
            ver = self.store.latest(d)
            rev = self.latest_review(d) if d in SCORED else None
            ds[d] = {"name": self.cfg.deliverable(d)["name"], "versions": len(self.store.versions(d)),
                     "frozen": self.frozen(d), "latest_version": ver["version"] if ver else None,
                     "review": rev["summary"] if rev else None, "review_failures": rev["failures"] if rev else [],
                     "open_gaps": [g for g in (rev or {}).get("gaps", []) if str(g.get("severity", "")).lower() in
                                   ("critical", "high", "medium")]}
        return {"stage": self.stage(), "elapsed_min": elapsed, "clock_marks_min": clock, "deliverables": ds,
                "spend": self.gov.summary(), "case_lock": selection.load_lock(self.cfg)}
