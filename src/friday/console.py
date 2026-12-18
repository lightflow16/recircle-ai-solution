"""AgentOps console: stdlib HTTP server, GET /api/status, POST /api/action. Single local operator."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import statistics
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from friday import human_knowhow, intake, selection, solution_repo, team_inputs
from friday import views as studio
from friday.blackboard import StaleVersion
from friday.machine import CrossCheckFailed, HumanRequired, Machine, MissingInput, SequenceError
from friday.governor import BudgetBlocked, TransitionBlocked
from friday.runtime import Runtime
from friday.util import read_json

_STAGE_W = {"D1": "W1", "D2": "W2", "D3": "W3", "D4": "W4", "D5": "W5"}
_STAGE_D = {value: key for key, value in _STAGE_W.items()}
_BRANCH_W = re.compile(r"/(D[1-5])(?=/|$)")
_NOTE_W = re.compile(r"\bD([1-5])\b")


def _as_w(value: str) -> str:
    return _STAGE_W.get(value, value)


def _branch_w(branch: str) -> str:
    return _BRANCH_W.sub(lambda match: "/" + _STAGE_W[match.group(1)], branch or "")


def _code_record(rec: dict[str, Any]) -> dict[str, Any]:
    out = dict(rec)
    if isinstance(out.get("deliverable"), str):
        out["deliverable"] = _as_w(out["deliverable"])
    if isinstance(out.get("branch"), str):
        out["branch"] = _branch_w(out["branch"])
    if isinstance(out.get("release_note"), str):
        out["release_note"] = _NOTE_W.sub(r"W\1", out["release_note"])
    return out


def _codes_w(records: Any) -> Any:
    if isinstance(records, dict):
        return {key: _code_record(value) if isinstance(value, dict) else value for key, value in records.items()}
    if isinstance(records, list):
        return [_code_record(value) if isinstance(value, dict) else value for value in records]
    return records


def _text_w(value: str) -> str:
    """Show W1–W5 in view copy. Leave a file path token on its real name."""
    parts = re.split(r"(\s+)", value)
    return "".join(part if "/" in part or "\\" in part else _NOTE_W.sub(r"W\1", part) for part in parts)


def _walk_w(value: Any, key: str | None = None) -> Any:
    if key in {"id", "path", "prompt_path", "analysis_path"}:
        return value
    if isinstance(value, str):
        return _text_w(value)
    if isinstance(value, list):
        return [_walk_w(item) for item in value]
    if isinstance(value, dict):
        return {name: _walk_w(item, name) for name, item in value.items()}
    return value


def _present_w(payload: dict[str, Any]) -> dict[str, Any]:
    overview = payload.get("overview") or {}
    if isinstance(overview.get("stage"), str):
        overview["stage"] = _as_w(overview["stage"])
    for key in ("deliverables", "quality_review"):
        block = overview.get(key)
        if isinstance(block, dict):
            overview[key] = {_as_w(name): value for name, value in block.items()}
    for item in (overview.get("quality_review") or {}).values():
        if isinstance(item, dict) and isinstance(item.get("missing_upstream"), list):
            item["missing_upstream"] = [_as_w(name) if isinstance(name, str) else name for name in item["missing_upstream"]]
    if isinstance(overview.get("quality_review"), dict):
        overview["quality_review"] = _walk_w(overview["quality_review"])
    if isinstance(overview.get("deliverables"), dict):
        overview["deliverables"] = _walk_w(overview["deliverables"])
    if "code_changes" in overview:
        overview["code_changes"] = _codes_w(overview.get("code_changes"))
    sdlc = payload.get("sdlc") or {}
    if "changes" in sdlc:
        sdlc["changes"] = _codes_w(sdlc.get("changes"))
    tokens = payload.get("tokens") or {}
    by_deliverable = tokens.get("by_deliverable")
    if isinstance(by_deliverable, dict):
        tokens["by_deliverable"] = {_as_w(name): value for name, value in by_deliverable.items()}
    for row in (payload.get("calls") or {}).get("rows") or []:
        if isinstance(row, dict) and isinstance(row.get("deliverable"), str):
            row["deliverable"] = _as_w(row["deliverable"])
    if isinstance(payload.get("studio"), dict):
        payload["studio"] = _walk_w(payload["studio"])
    return payload


TABS = ["overview", "sdlc", "tokens", "calls", "case_selection", "functional", "api_health"]

# The order operators follow for a code change. Agent turns commit on the branch
# before build and test; the merge still waits for build, test, and review.
SDLC_FLOW = [
    ("branch", "Branch", "Harness", "Open the change from main. One open branch per deliverable."),
    ("checkout", "Checkout", "Harness", "The change is checked out in its own worktree. The harness tree stays on main."),
    ("build", "Build", "Harness", "The checkout builds before anyone accepts it."),
    ("test", "Test", "Harness, then A6d", "Tests run on that checkout. A failure blocks the merge."),
    ("review", "Review", "Harness, then A6e", "A trial merge checks conflicts with origin/main. A real conflict stops for a person."),
    ("checkin", "Check-in", "A6c, then A6f", "The commit stays on the branch. Its subject is the release note and lists the requirement ids."),
    ("merge", "Merge", "Operator", "The operator merges into main. An agent commit on main is refused."),
]
_REVIEW_CLEAR = {"none", "generated-only, regenerated", "resolved by merge resolver"}


def servable(rel: Path) -> bool:
    """Deliverable outputs, plus the interview roster and its raw artifacts."""
    if not rel.parts or any(part in {"..", ""} or part.startswith(".") for part in rel.parts):
        return False
    if rel.name.startswith(".env") or rel.suffix.lower() in {".pem", ".key"}:
        return False
    if rel.parts[0] in {"deliverables", "evidence"}:
        return True
    posix = rel.as_posix()
    if len(rel.parts) == 3 and rel.parts[0] == "context" and rel.parts[1] == "artifacts" and rel.suffix == ".json":
        return True
    if len(rel.parts) == 3 and rel.parts[0] == "context" and rel.parts[1] == "interviews" and rel.suffix == ".md":
        return True
    return posix in {"context/decision_units.csv", "context/stakeholders.json"}


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(round(q * (len(s) - 1))))]


def calls_tab(rt: Runtime) -> dict[str, Any]:
    rows = []
    for rid, r in rt.ledger.calls().items():
        rows.append({k: r.get(k) for k in ("started_at", "agent", "deliverable", "model_requested", "model_returned", "family",
                                            "tokens_in", "tokens_out", "usd", "cost_source", "latency_ms", "tokens_per_s",
                                            "status", "retries", "parent_run_id", "prompt_path", "response_path",
                                            "langfuse_trace_id", "source", "schema_ok")} | {"run_id": rid})
    router_rows = [r for r in rows if r.get("source") == "router"]
    lat = [float(r["latency_ms"]) for r in router_rows if r.get("latency_ms") is not None]
    schema_rows = [r for r in router_rows if r.get("schema_ok") is not None]

    def split(key: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for r in router_rows:
            k = r.get(key) or "?"
            o = out.setdefault(k, {"calls": 0, "usd": 0.0})
            o["calls"] += 1
            o["usd"] = round(o["usd"] + float(r.get("usd") or 0), 6)
        return out

    strip = {"calls": len(router_rows), "usd": round(sum(float(r.get("usd") or 0) for r in rows), 6),
             "latency_median_ms": statistics.median(lat) if lat else None, "latency_p95_ms": _pct(lat, 0.95),
             "schema_failure_rate": round(sum(1 for r in schema_rows if not r["schema_ok"]) / len(schema_rows), 3) if schema_rows else 0.0,
             "retry_rate": round(sum(1 for r in router_rows if (r.get("retries") or 0) > 0) / len(router_rows), 3) if router_rows else 0.0,
             "by_agent": split("agent"), "by_model": split("model_requested"),
             "note": "Calls are not streamed, so time to first token is not measured."}
    return {"rows": sorted(rows, key=lambda r: r.get("started_at") or ""), "summary": strip}


def _sdlc_state(rec: dict[str, Any], step: str) -> str:
    state = rec.get("state")
    if step == "branch":
        return "done" if rec.get("branch") else "waiting"
    if step == "checkout":
        return "done" if rec.get("worktree") else ("active" if rec.get("branch") else "waiting")
    if step == "build":
        if rec.get("build_ok") is True:
            return "done"
        if rec.get("build_ok") is False:
            return "failed"
        return "active" if rec.get("worktree") else "waiting"
    if step == "test":
        if rec.get("test_ok") is True:
            return "done"
        if rec.get("test_ok") is False:
            return "failed"
        return "active" if rec.get("build_ok") else "waiting"
    if step == "review":
        conflicts = rec.get("conflicts")
        if state == "merged" or conflicts in _REVIEW_CLEAR:
            return "done"
        if conflicts and "stopped" in str(conflicts):
            return "blocked"
        return "active" if rec.get("test_ok") else "waiting"
    if step == "checkin":
        return "done" if rec.get("head") else ("active" if rec.get("worktree") and state == "open" else "waiting")
    if step == "merge":
        if state == "merged":
            return "done"
        if state == "rejected":
            return "failed"
        if rec.get("merge_ready"):
            return "active"
        if rec.get("merge_blockers"):
            return "blocked"
        return "waiting"
    return "waiting"


def _current_step(steps: list[dict[str, Any]]) -> str | None:
    for step in steps:
        if step["state"] in ("active", "failed", "blocked"):
            return step["id"]
    for step in steps:
        if step["state"] != "done":
            return step["id"]
    return steps[-1]["id"] if steps else None


def release_note(rec: dict[str, Any]) -> str | None:
    """The subject gitflow writes when it commits the turn. Absent until that commit exists."""
    if not rec.get("head"):
        return None
    reqs = ", ".join(rec.get("reqs") or []) or "no requirement ids"
    return f"{rec.get('agent')} {rec.get('deliverable')} run {rec.get('run_id')} [{reqs}]"


_LIVE = {"done": "completed", "active": "running", "waiting": "waiting", "failed": "failed", "blocked": "blocked"}


def sdlc_change(run8: str, rec: dict[str, Any]) -> dict[str, Any]:
    steps = [{"id": sid, "title": title, "owner": owner, "detail": detail, "state": (st := _sdlc_state(rec, sid)),
              "live": _LIVE.get(st, st)}
             for sid, title, owner, detail in SDLC_FLOW]
    keep = ("run_id", "agent", "deliverable", "branch", "worktree", "head", "state", "build_ok", "test_ok",
            "conflicts", "pushed", "files", "reqs", "started_at", "usd", "merge_ready", "merge_blockers",
            "merged_by", "merged_at", "reason")
    return {k: rec.get(k) for k in keep} | {"run8": run8, "steps": steps, "current": _current_step(steps),
                                            "release_note": release_note(rec)}


def sdlc_seats(rt: Runtime) -> list[dict[str, Any]]:
    seats = [{"id": t.id, "agent": t.meta.get("agent"), "role": t.meta.get("role"), "phase": t.meta.get("phase"),
              "catalogue_id": t.meta.get("catalogue_id"), "human_owner": t.meta.get("human_owner"), "tier": t.meta.get("tier")}
             for t in rt.registry.templates.values() if t.meta.get("track") == "SDLC"]
    seats.sort(key=lambda row: row["agent"] or "")
    seats.append({"id": "operator", "agent": "operator", "role": "Accept the branch and merge it to main",
                  "phase": "human", "catalogue_id": [], "human_owner": "operator", "tier": "human"})
    return seats


def sdlc_view(branches: dict[str, Any], rt: Runtime) -> dict[str, Any]:
    return {
        "steps": [{"id": sid, "title": title, "owner": owner, "detail": detail} for sid, title, owner, detail in SDLC_FLOW],
        "changes": [sdlc_change(run8, rec) for run8, rec in branches.items()],
        "seats": sdlc_seats(rt),
        "note": ("Each code change follows branch, checkout, build, test, review, check-in with release notes, "
                 "and an operator merge. On an agent turn the commit lands on the branch before build and test. "
                 "The merge waits until build, test, and review pass."),
    }


def _alert(action: str, *, kind: str = "note", stage: str = "") -> dict[str, str]:
    return {"kind": kind, "stage": stage, "action": action}


def _gate_alert(deliverable: str, failures: list[str]) -> dict[str, str]:
    stage = _as_w(deliverable)
    if any("JSON score block" in item or "no JSON score block" in item for item in failures):
        return _alert("Re-run the quality review. The last review had no score.", kind="do", stage=stage)
    score = next((item for item in failures if "overall" in item and "< 90" in item), "")
    if score or any("CUSTOMER-READY" in item for item in failures):
        found = re.search(r"overall ([0-9.]+) < 90", score)
        number = found.group(1) if found else "under 90"
        return _alert(f"Revise the draft, then review again. Score {number}; needs 90.", kind="do", stage=stage)
    return _alert("Revise the draft, then run the quality review again.", kind="do", stage=stage)


def status_payload(rt: Runtime, gitflow: Any = None) -> dict[str, Any]:
    m = Machine(rt.cfg, None, os.environ.get("FRIDAY_OPERATOR"), gitflow)
    st = m.status()
    spend = st["spend"]
    total = spend["_total"]
    calls = rt.ledger.calls()
    blocked = any(r.get("status") == "refused_budget" for r in calls.values())
    amber = any(spend[p]["alert"] for p in ("explore", "build", "validate"))
    alerts = []
    for d, info in st["deliverables"].items():
        if info["review"] and not info["review"]["passed"]:
            alerts.append(_gate_alert(d, list(info.get("review_failures") or [])))
        drop = (info["review"] or {}).get("score_drop") if info["review"] else None
        if drop:
            alerts.append(_alert(
                f"Score moved from {drop['previous']} to {drop['current']}. Read the review before freezing.",
                kind="do", stage=_as_w(d)))
    for p in ("explore", "build", "validate"):
        if spend[p]["alert"]:
            alerts.append(_alert(f"{p} budget is over 80%. Check Tokens before another paid run."))
    if any(r.get("finish_reason", "") and "no cost header" in str(r.get("finish_reason")) for r in calls.values()):
        alerts.append(_alert("One call price is estimated."))
    sel = selection.load_selection(rt.cfg)
    if sel and sel["stability"].get("stable") is False:
        alerts.append(_alert("Scoring runs disagreed. The first score stands."))
    if total.get("unattributed"):
        alerts.append(_alert(f"${total['unattributed']:.2f} of spend is outside the recorded calls."))
    if total.get("pending_external"):
        alerts.append(_alert("An external session has no spend import."))
    quality = {}
    for d in ("D1", "D2", "D3", "D4", "D5"):
        vs = m.store.versions(d)
        missing_up = [u for u in rt.cfg.pipeline["upstream"].get(d, []) if not m.frozen(u)]
        quality[d] = {"name": rt.cfg.deliverable(d)["name"], "versions": vs, "index_version": m.store.index(d)["version"],
                      "frozen": m.store.frozen(d), "missing_upstream": missing_up,
                      "author": rt.cfg.deliverable(d)["author"], "author_phase": rt.cfg.deliverable(d)["phase"],
                      "remaining": {p: spend[p]["remaining"] for p in ("explore", "build", "validate")}}
    branches = m.bb.read("branches")["data"]
    for run8, b in branches.items():
        b["merge_ready"], b["merge_blockers"] = False, []
        if gitflow and b.get("state") == "open":
            try:
                b["merge_ready"], b["merge_blockers"] = gitflow.can_merge(run8)
            except Exception as e:  # noqa: BLE001 - a broken branch must not break the status page
                b["merge_blockers"] = [str(e)]
    by_model, by_agent, by_d = {}, {}, {}
    for r in calls.values():
        u = float(r.get("usd") or 0)
        for key, bucket in (("model_requested", by_model), ("agent", by_agent), ("deliverable", by_d)):
            k = r.get(key) or "-"
            bucket[k] = round(bucket.get(k, 0.0) + u, 6)
    doctor = read_json(rt.paths.state / "doctor.json", {}) or {}
    key_info = doctor.get("key_info_status")
    req_map = rt.cfg.req_map
    signoffs = {r.get("req"): r for r in rt.decisions.by_action("signoff")}
    a1b = read_json(rt.paths.context / "artifacts" / "A1b.json", {}) or {}
    return _present_w({
        "tabs": TABS,
        "pill": {"text": f"${total['spent']:.2f} / $45 usable ($5 reserve held)", "spent": total["spent"],
                 "color": "red" if blocked else ("amber" if amber else "green")},
        "overview": {"stage": st["stage"], "elapsed_min": st["elapsed_min"], "clock_marks_min": st["clock_marks_min"],
                     "deliverables": st["deliverables"], "alerts": alerts, "quality_review": quality,
                     "code_changes": branches},
        "sdlc": sdlc_view(branches, rt),
        "tokens": {"envelopes": {p: spend[p] for p in ("explore", "build", "validate", "reserve")},
                   "key_total": doctor.get("key_spend"), "by_model": by_model, "by_agent": by_agent, "by_deliverable": by_d,
                   "mode": total["mode"]},
        "calls": calls_tab(rt),
        "case_selection": {"selection": sel, "lock": st["case_lock"], "d1_enabled": bool(st["case_lock"])},
        "functional": {"workbook": [{"req": r, "check": req_map["checks"].get(r), "signoff": signoffs.get(r)}
                                    for r in sorted(req_map["checks"])],
                       "case_requirements": a1b.get("requirements", [])},
        "api_health": {"models_status": doctor.get("models_status"), "models_available": doctor.get("models_available"),
                       "key_info_status": key_info,
                       "key_info": "Healthy" if key_info == 200 else ("Forbidden (not healthy)" if key_info in (401, 403) else
                                                                      ("unknown" if key_info is None else f"HTTP {key_info}")),
                       "spend_mode": total["mode"], "state_file": rt.paths.state.exists(),
                       "langfuse": doctor.get("langfuse", "off")},
        "studio": studio.build(rt, m),
    })


class ActionError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


def handle_action(rt: Runtime, body: dict[str, Any], operator: str | None,
                  machine_factory: Callable[[], Machine] | None = None, gitflow: Any = None) -> dict[str, Any]:
    action = body.get("action")
    if isinstance(body.get("d"), str):
        body["d"] = _STAGE_D.get(body["d"], body["d"])
    if isinstance(body.get("stage"), str):
        body["stage"] = _STAGE_D.get(body["stage"], body["stage"])
    paid = {"review", "send_to_agents", "draft", "start_selection"}
    if action in paid and not machine_factory:
        raise ActionError(503, "paid actions need a live router: start the console with a key and gate zero")
    m = machine_factory() if (machine_factory and action in paid) else Machine(rt.cfg, None, operator, gitflow)
    m.operator = operator
    needs_operator = {"confirm_case", "freeze", "signoff", "human_edit", "merge", "reject", "override", "save_knowhow", "add_team_input"}
    if action in needs_operator and not operator:
        raise ActionError(400, "FRIDAY_OPERATOR is required for this action")
    try:
        if action == "start_selection":
            if body.get("use_upload"):
                intake.activate(rt.paths)
            else:
                intake.deactivate(rt.paths)
            rescore = bool(body.get("rescore")) or intake.newer_than(rt.paths, selection.load_selection(rt.cfg))
            return {"selection": m.run_selection(rescore=rescore)}
        if action == "publish_solution":
            return {"artifacts": solution_repo.publish_frozen(rt.paths.root, required=True)}
        if action == "signoff":
            rt.decisions.record("signoff", operator, body.get("reason", ""), req=body["req"])
            return {"ok": True}
        if action == "save_knowhow":
            sel = selection.load_selection(rt.cfg)
            ids = [r["case_id"] for r in (sel or {}).get("ranking") or []]
            if not ids:
                raise ActionError(409, "no scores yet: the use case has to be scored before know-how can be saved")
            saved = human_knowhow.save(rt.paths, body.get("entries"), operator, ids)
            rt.decisions.record("domain_knowhow", operator,
                                "human declared background know-how for the use case",
                                entries=saved["entries"])
            return {"knowhow": saved}
        if action == "add_team_input":
            try:
                saved = team_inputs.add(rt.paths, body.get("source"), body.get("text"),
                                        body.get("title"), operator, body.get("stage"))
            except team_inputs.TeamInputError as e:
                raise ActionError(400, str(e)) from e
            rt.decisions.record("team_input", operator,
                                "a stakeholder input was added",
                                source=saved["entries"][-1]["source"],
                                stage=saved["entries"][-1].get("stage", team_inputs.DEFAULT_STAGE),
                                entry_id=saved["entries"][-1]["id"])
            return {"team_inputs": team_inputs.public(saved)}
        if action == "confirm_case":
            return {"lock": m.confirm_case(body["case_id"], body.get("reason", ""))}
        if action == "human_edit":
            return {"version": m.human_edit(body["d"], body["text"], body.get("expected_version"), body.get("note", ""))}
        if action == "freeze":
            return {"frozen": m.freeze(body["d"], body.get("reason", ""), body.get("chosen_option"))}
        if action == "review":
            return {"review": m.review(body["d"])}
        if action == "send_to_agents":
            return {"version": m.send_to_agents(body["d"], body.get("note", ""), body.get("gap_ids"), bool(body.get("confirm_cycle")))}
        if action == "draft":
            return {"version": m.draft(body["d"], body.get("note", ""))}
        if action in ("merge", "reject"):
            if not gitflow:
                raise ActionError(409, "no git on this machine")
            if action == "merge":
                return {"commit": gitflow.merge(body["run8"], operator)}
            gitflow.reject(body["run8"], body.get("reason", ""), operator)
            return {"ok": True}
    except StaleVersion as e:
        raise ActionError(409, str(e))
    except (SequenceError, CrossCheckFailed, MissingInput, HumanRequired, TransitionBlocked, BudgetBlocked,
            selection.SelectionError, intake.IntakeError, solution_repo.SolutionError,
            human_knowhow.KnowhowError) as e:
        raise ActionError(409, str(e))
    raise ActionError(400, f"unknown action {action}")


def serve(rt: Runtime, port: int = 8765, machine_factory: Callable[[], Machine] | None = None,
          gitflow: Any = None, block: bool = True):
    static = rt.paths.root / "console"
    if not (static / "index.html").exists():
        static = Path(__file__).resolve().parents[2] / "console"

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, payload: Any, ctype: str = "application/json") -> None:
            body = payload if isinstance(payload, bytes) else json.dumps(payload, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(body)))
            self.send_header("cache-control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/api/status":
                return self._send(200, status_payload(rt, gitflow))
            if path.startswith("/files/"):
                root = rt.paths.root.resolve()
                target = (root / path[len("/files/"):]).resolve()
                if root in target.parents and target.is_file() and servable(target.relative_to(root)):
                    return self._send(200, target.read_bytes(), mimetypes.guess_type(str(target))[0] or "application/octet-stream")
                return self._send(404, {"error": "not found"})
            if path.startswith("/solution/"):
                sol = solution_repo.solution_dir(rt.paths.root)
                if sol is None:
                    return self._send(404, {"error": "solution repository is not beside this harness"})
                target = (sol / path[len("/solution/"):]).resolve()
                if sol.resolve() not in target.parents and target != sol.resolve():
                    return self._send(404, {"error": "not found"})
                if not target.is_file() or any(part.startswith(".") for part in target.relative_to(sol).parts):
                    return self._send(404, {"error": "not found"})
                if target.name.startswith(".env") or target.suffix.lower() in {".pem", ".key"}:
                    return self._send(404, {"error": "not found"})
                ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                if target.suffix.lower() in {".md", ".txt"}:
                    ctype = "text/plain; charset=utf-8"
                elif target.suffix.lower() in {".html", ".htm"}:
                    ctype = "text/html; charset=utf-8"
                return self._send(200, target.read_bytes(), ctype)
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            f = (static / name).resolve()
            if static.resolve() in f.parents and f.is_file():
                return self._send(200, f.read_bytes(), mimetypes.guess_type(str(f))[0] or "text/plain")
            return self._send(404, {"error": "not found"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            n = int(self.headers.get("content-length") or 0)
            if n > intake.MAX_BYTES:
                return self._send(413, {"error": "upload is larger than 15 MB"})
            raw = self.rfile.read(n) if n else b""
            if path == "/api/upload":
                try:
                    return self._send(200, intake.public(intake.accept_pdf(rt.paths, raw)))
                except intake.IntakeError as e:
                    return self._send(400, {"error": str(e)})
            if path != "/api/action":
                return self._send(404, {"error": "not found"})
            try:
                body = json.loads(raw or b"{}")
                op = os.environ.get("FRIDAY_OPERATOR") or body.get("operator")
                return self._send(200, handle_action(rt, body, op, machine_factory, gitflow))
            except ActionError as e:
                return self._send(e.status, {"error": str(e)})
            except (KeyError, ValueError) as e:
                return self._send(400, {"error": f"bad request: {e}"})

        def log_message(self, *args: Any) -> None:
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    if block:
        print(f"console on http://127.0.0.1:{srv.server_address[1]}/", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return srv
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
