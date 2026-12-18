"""python -m friday: every command of the harness. Live calls need gate zero, a key, and a known spend mode."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from friday.runtime import GateZeroMissing, Runtime, check_gate_zero, key_present
from friday.util import now_iso, write_yaml

AUTHORING_MARKER = ".friday_authoring"


def _out(obj: Any) -> None:
    print(obj if isinstance(obj, str) else json.dumps(obj, indent=1, default=str))


def _operator() -> str | None:
    return os.environ.get("FRIDAY_OPERATOR") or None


def _authoring(rt: Runtime) -> bool:
    return (rt.paths.root / AUTHORING_MARKER).exists()


def _gitflow(rt: Runtime):
    if _authoring(rt) or not (rt.paths.root / ".git").exists() or not shutil.which("git"):
        return None
    from friday.gitflow import GitFlow
    return GitFlow(rt.paths, rt.cfg.git, operator=_operator())


def _machine(rt: Runtime, live: bool, local_estimate: bool = False):
    from friday.machine import Machine
    router = rt.router(local_estimate=local_estimate) if live else None
    return Machine(rt.cfg, router, operator=_operator(), gitflow=_gitflow(rt))


def _envelopes(rt: Runtime) -> str:
    s = rt.gov.summary()
    lines = [f"{'envelope':<10}{'cap':>8}{'spent':>10}{'remaining':>11}"]
    for p in ("explore", "build", "validate", "reserve"):
        e = s[p]
        lines.append(f"{p:<10}{e['cap']:>8.2f}{e['spent']:>10.4f}{e['remaining']:>11.4f}" + ("" if e["spendable"] else "  (never spent)"))
    t = s["_total"]
    lines.append(f"total spent ${t['spent']:.4f} of ${t['usable']:.0f} usable (${t['reserve_held']:.0f} reserve held); "
                 f"unattributed ${t['unattributed']:.4f}; spend mode {t['mode'] or 'unknown (run doctor)'}")
    if t["pending_external"]:
        lines.append("pending spend imports: " + ", ".join(sorted({p["source"] for p in t["pending_external"]})))
    return "\n".join(lines)


# ---- commands -------------------------------------------------------------------------------
def cmd_init(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import workbook
    created = workbook.init_layout(rt.paths)
    _out({"created": created})
    if _authoring(rt):
        _out("authoring PC: git setup skipped (this PC's git is never used; run init on the target)")
        return 0
    if not shutil.which("git"):
        _out("git is not on PATH: repository not created")
        return 1
    from friday.gitflow import GitFlow
    _out(GitFlow(rt.paths, rt.cfg.git, operator=_operator()).init())
    return 0


def cmd_gatezero(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.schemas import GoNoGo
    rec = {"confirmed_by": a.confirmed_by, "confirmed_at": a.confirmed_at or now_iso(), "question": a.question, "answer": "go"}
    GoNoGo.model_validate(rec)
    write_yaml(rt.paths.go_nogo, rec)
    rt.decisions.record("gate_zero", _operator() or a.confirmed_by, a.question, confirmed_by=a.confirmed_by)
    _out(f"gate zero recorded in {rt.paths.go_nogo.relative_to(rt.paths.root)}")
    return 0


def cmd_doctor(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.doctor import run_doctor
    code, rep = run_doctor(rt, probe_call=not a.no_probe, authoring=_authoring(rt))
    _out(rep)
    _out(f"spend mode: {rep['spend_mode']} (exit {code})")
    return code


def cmd_smoke(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.doctor import run_smoke
    _out(run_smoke(rt))
    return 0


def cmd_spend(rt: Runtime, a: argparse.Namespace) -> int:
    if a.spend_cmd is None:
        _out(_envelopes(rt))
        return 0
    if a.spend_cmd == "sync":
        from friday.router import http_client
        key = os.environ.get("LITELLM_API_KEY")
        if not key:
            _out("no LITELLM_API_KEY: nothing to sync")
            return 2
        r = http_client(rt.cfg, api_key=key).get("/key/info", timeout=15)
        if r.status_code != 200:
            _out(f"/key/info returned {r.status_code}: use spend import for external sessions (HEADERS_ONLY)")
            return 1
        info = r.json().get("info", r.json())
        _out(rt.gov.sync_key_info(float(info.get("spend") or 0.0)) or "baseline recorded")
        _out(_envelopes(rt))
        return 0
    if a.spend_cmd == "import":
        _out(rt.gov.import_external(a.source, a.cents, a.none, a.note or "", a.deliverable))
        return 0
    return 1


def cmd_run(rt: Runtime, a: argparse.Namespace) -> int:
    if a.harness_only:
        _out(_envelopes(rt))
        from friday.machine import Machine
        _out(f"stage: {Machine(rt.cfg).stage()}  (harness only: no model calls)")
        return 0
    check_gate_zero(rt.paths)
    m = _machine(rt, live=True, local_estimate=a.spend_mode == "local-estimate")
    stage = m.stage()
    if stage == "selection" or a.rescore:
        sel = m.run_selection(rescore=a.rescore)
        _print_selection(sel)
        _out("confirm with: python -m friday resume --approve   (or --override \"reason\" --case CASE_ID)")
        return 0
    if stage == "case_selection":
        _print_selection(__import__("friday.selection", fromlist=["x"]).load_selection(rt.cfg))
        _out("waiting for a person: python -m friday resume --approve | --override \"reason\" --case CASE_ID")
        return 0
    if stage in ("D1", "D2", "D3", "D5"):
        return _advance_written(m, stage)
    if stage == "D4":
        return _advance_d4(m)
    if stage == "pack":
        from friday.pack import build_pack
        _out(build_pack(m))
        return 0
    _out(f"stage {stage}: nothing to do")
    return 0


def _print_selection(sel: dict[str, Any] | None) -> None:
    if not sel:
        _out("no A1a scores yet")
        return
    for i, r in enumerate(sel["ranking"], 1):
        print(f"{i}. {r['case_id']:<12} {r['total']:>6.1f}  {r['title']}  [{r['feasibility']}]")
    st = sel["stability"]
    print(f"stability: {st['stable']}  {'; '.join(st['reasons'][:4])}")


def _advance_written(m, d: str) -> int:
    ver = m.store.latest(d)
    rev = m.latest_review(d)
    if ver is None:
        _out({"drafted": m.draft(d)})
        rev = m.review(d)
    elif rev is None:
        rev = m.review(d)
    _out({"deliverable": d, "passed": rev["passed"], "score": rev["summary"], "failures": rev["failures"][:8],
          "pdf": rev.get("pdf_path")})
    if rev["passed"]:
        _out(f"freeze with: python -m friday freeze {d} --reason \"...\"" + (" [--option OPT-x]" if d == "D2" else ""))
    else:
        _out(f"send gaps with: python -m friday send {d} --note \"...\" [--gaps GAP-1,GAP-2]  or edit with: python -m friday edit {d} --file F")
    return 0


def _advance_d4(m) -> int:
    if not m.store.latest("D4"):
        res = m.build_d4()
        _out(res)
        if res.get("waiting_for_merge"):
            _out(f"merge with: python -m friday branch merge --run {res['run_id'][:8]}  (or the console button), then run again")
            return 0
        if not res.get("complete"):
            return 0
        _out({"evidence": m.prove_d4()})
    _out("accept with: python -m friday freeze D4 --reason \"...\"")
    return 0


def cmd_resume(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import selection
    if a.retry_run:
        row = rt.ledger.calls().get(a.retry_run) or next((r for k, r in rt.ledger.calls().items() if k.startswith(a.retry_run)), None)
        if not row:
            _out(f"unknown run {a.retry_run}")
            return 1
        rt.decisions.record("retry_run", _operator(), "person chose to repeat a run", run_id=row["run_id"], agent=row.get("agent"))
        _out(f"retry recorded for {row['agent']} ({row['run_id'][:8]}); advancing the machine")
        return cmd_run(rt, argparse.Namespace(harness_only=False, spend_mode=a.spend_mode, rescore=False))
    m = _machine(rt, live=False)
    stage = m.stage()
    if stage == "case_selection":
        sel = selection.load_selection(rt.cfg)
        case = a.case or sel["ranking"][0]["case_id"]
        _out({"lock": m.confirm_case(case, a.override or "")})
        return 0
    if stage in ("D1", "D2", "D3", "D4", "D5"):
        reason = a.override or ("approved via resume" if a.approve else "")
        _out({"frozen": m.freeze(stage, reason, a.option)})
        return 0
    _out(f"stage {stage}: nothing waiting for a person")
    return 0


def cmd_status(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.machine import Machine
    st = Machine(rt.cfg, operator=_operator()).status()
    print(f"stage: {st['stage']}   elapsed: {st['elapsed_min']} min   marks: {st['clock_marks_min']}")
    if st["case_lock"]:
        print(f"case: {st['case_lock']['case_id']} {st['case_lock']['case_title']}")
    for d, x in st["deliverables"].items():
        r = x["review"]
        score = f"score {r['overall']} EQI {r['eqi']} {r['verdict']}" if r else "no review"
        print(f"{d} {x['name']:<38} v{x['latest_version'] or '-'} frozen={x['frozen']}  {score}  open gaps={len(x['open_gaps'])}")
    print(_envelopes(rt))
    return 0


def cmd_reset(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.machine import Machine
    _out(f"archived to {Machine(rt.cfg, operator=_operator()).reset_to_selection(a.rescore)}")
    return 0


def cmd_baseline(rt: Runtime, a: argparse.Namespace) -> int:
    gf = _gitflow(rt)
    if not gf:
        _out("no repository here (authoring PC or init not run): baseline tags are made on the target")
        return 1
    _out(gf.tag_baseline())
    return 0


def cmd_prompt(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import workbook
    if not a.id and not a.run:
        _out(rt.registry.index())
        return 0
    print(workbook.prompt_show(rt.registry, rt.ledger, rt.paths, template_id=a.id, run_id=a.run, render=a.render))
    return 0


def cmd_save(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import workbook
    _out(workbook.save_output(rt.cfg, rt.ledger, a.run, Path(a.file)))
    return 0


def cmd_log(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import workbook
    rid = workbook.log_import(rt.cfg, rt.ledger, a.tool, Path(a.prompt_file), Path(a.response_file) if a.response_file else None,
                              parent=a.parent, deliverable=a.deliverable, governor=rt.gov)
    _out(f"imported as run {rid}")
    if a.tool in workbook.SPEND_TOOLS:
        _out(f"record its cost: python -m friday spend import --cents N --source {a.tool}   (or --none)")
    return 0


def cmd_req(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import workbook
    _out(f"wrote {workbook.req_export(rt.cfg)}")
    return 0


def cmd_dryrun(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import dryrun
    use_git = a.git and not _authoring(rt)
    if a.git and not use_git:
        _out("authoring PC: --git ignored here (use `python -m friday rehearse` for the git segment)")
    log_path = Path(a.log) if a.log else rt.paths.docs / "dry_run_log.md"
    res = dryrun.run(rt.paths.root, base_url=os.environ.get("LITELLM_API_BASE") if a.base_url else None,
                     use_git=use_git, log_path=log_path, keep=a.keep)
    _out({"ok": res["ok"], "steps": len(res["rows"]), "log": str(log_path)})
    return 0 if res["ok"] else 1


def cmd_branch(rt: Runtime, a: argparse.Namespace) -> int:
    gf = _gitflow(rt)
    if not gf:
        _out("no repository here: branch commands run on the target after `python -m friday init`")
        return 1
    if a.branch_cmd == "status":
        _out(gf.branches())
    elif a.branch_cmd == "start":
        from friday.util import new_run_id
        rec = gf.start(a.agent, a.deliverable, new_run_id())
        _out(rec)
        _out(f"open this folder in Kilo and write only there: {rec['worktree']}")
    elif a.branch_cmd == "merge":
        if not _operator():
            _out("FRIDAY_OPERATOR is required to merge")
            return 1
        _out(gf.merge(a.run[:8], _operator()))
    elif a.branch_cmd == "reject":
        gf.reject(a.run[:8], a.reason, _operator() or "operator")
        _out("rejected")
    return 0


def cmd_package(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import package
    _out(f"wrote {package.build(rt.paths.root, Path(a.out) if a.out else None)}")
    return 0


def cmd_rehearse(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import rehearse
    if a.live:
        if not key_present():
            _out("--live refused: LITELLM_API_KEY is not set")
            return 2
        check_gate_zero(rt.paths)
    ok, report = rehearse.rehearse(rt.paths.root, keep=a.keep)
    if a.live:
        from friday.doctor import run_smoke
        _out({"live_smoke": run_smoke(rt)})
    _out(f"rehearsal {'PASS' if ok else 'FAIL'}: {report}")
    return 0 if ok else 1


def cmd_console(rt: Runtime, a: argparse.Namespace) -> int:
    from friday import console
    factory = None
    if key_present() and rt.paths.go_nogo.exists():
        factory = lambda: _machine(rt, live=True)  # noqa: E731
    console.serve(rt, a.port, machine_factory=factory, gitflow=_gitflow(rt))
    return 0


def cmd_eval(rt: Runtime, a: argparse.Namespace) -> int:
    from friday.schemas import SCHEMAS, errors_for
    golden = rt.paths.root / "tests" / "golden"
    if not a.live:
        bad = {}
        for name, model in SCHEMAS.items():
            p = golden / f"{name}.json"
            if p.exists():
                errs = errors_for(model, json.loads(p.read_text(encoding="utf-8")))
                if errs:
                    bad[name] = errs[:3]
        _out({"golden_schema_failures": bad or "none"})
        return 1 if bad else 0
    if not key_present():
        _out("eval --live refused: LITELLM_API_KEY is not set")
        return 2
    check_gate_zero(rt.paths)
    from friday import cases
    from friday.machine import CRITERIA
    from friday.schemas import checker
    fx = rt.paths.root / "tests" / "fixtures" / "dry_case"
    tmp = rt.paths.state / "tmp" / "eval_context"
    idx = cases.extract(fx / "workbook.html", tmp)
    w = rt.cfg.pipeline["selection_weights"]
    ctx = {"criteria": "\n".join(f"- {k} ({w[k]}%): {CRITERIA.get(k, k)}" for k in w),
           "selection_brief": (fx / "selection_brief.txt").read_text(encoding="utf-8"),
           "cases_block": "\n\n".join(f"=== case_id: {c['case_id']} ===\n" + cases.case_text(tmp, c["case_id"]) for c in idx["cases"])}
    res = rt.router().call("A1a", ctx, deliverable=None, phase="explore", max_out=int(rt.cfg.pipeline["output_caps"]["a1a"]),
                           schema=checker("A1a"), expect_json=True, ceiling_usd=0.30, operator=_operator())
    _out({"agent": "A1a", "run_id": res.run_id, "usd": res.usd, "schema_ok": True})
    return 0


def cmd_review(rt: Runtime, a: argparse.Namespace) -> int:
    rec = _machine(rt, live=True).review(a.d)
    _out({"passed": rec["passed"], "summary": rec["summary"], "failures": rec["failures"], "pdf": rec.get("pdf_path")})
    return 0


def cmd_freeze(rt: Runtime, a: argparse.Namespace) -> int:
    _out(_machine(rt, live=False).freeze(a.d, a.reason, a.option))
    return 0


def cmd_send(rt: Runtime, a: argparse.Namespace) -> int:
    gaps = [g.strip() for g in a.gaps.split(",")] if a.gaps else None
    _out(_machine(rt, live=True).send_to_agents(a.d, a.note, gaps, a.confirm_cycle))
    return 0


def cmd_edit(rt: Runtime, a: argparse.Namespace) -> int:
    text = Path(a.file).read_text(encoding="utf-8")
    _out(_machine(rt, live=False).human_edit(a.d, text, a.expected_version, a.note or "human edit"))
    return 0


# ---- parser -----------------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m friday", description="Use-case selection, then one build, with a hard token budget.")
    sub = p.add_subparsers(dest="cmd", required=True)
    D = ["D1", "D2", "D3", "D4", "D5"]

    sub.add_parser("init", help="create the layout; on the target also the repository, bare origin and hook").set_defaults(fn=cmd_init)
    g = sub.add_parser("gatezero", help="record the organiser go/no-go (needed before any live call)")
    g.add_argument("--confirmed-by", required=True)
    g.add_argument("--question", required=True, help="the exact question the organiser answered")
    g.add_argument("--confirmed-at")
    g.set_defaults(fn=cmd_gatezero)
    d = sub.add_parser("doctor", help="probe key, /models, /key/info, tools, families; set the spend mode")
    d.add_argument("--no-probe", action="store_true", help="skip the 4-token probe call")
    d.set_defaults(fn=cmd_doctor)
    sub.add_parser("smoke", help="calibrate the safety factor per model (no-op without a key)").set_defaults(fn=cmd_smoke)

    s = sub.add_parser("spend", help="print the four envelopes; sync /key/info; import external spend")
    ss = s.add_subparsers(dest="spend_cmd")
    ss.add_parser("sync")
    si = ss.add_parser("import")
    grp = si.add_mutually_exclusive_group(required=True)
    grp.add_argument("--cents", type=int)
    grp.add_argument("--none", action="store_true")
    si.add_argument("--source", required=True, choices=["kilo", "codex-cli"])
    si.add_argument("--note")
    si.add_argument("--deliverable", choices=D)
    s.set_defaults(fn=cmd_spend)

    r = sub.add_parser("run", help="advance the machine one step (needs gate zero)")
    r.add_argument("--harness-only", action="store_true", help="no model calls: print envelopes and stage")
    r.add_argument("--spend-mode", choices=["local-estimate"], help="typed by a person when doctor reports SPEND_BLIND")
    r.add_argument("--rescore", action="store_true", help="spend Explore on A1a again")
    r.set_defaults(fn=cmd_run)
    rs = sub.add_parser("resume", help="answer the human gate the machine is waiting on")
    gr = rs.add_mutually_exclusive_group(required=True)
    gr.add_argument("--approve", action="store_true")
    gr.add_argument("--override", metavar="REASON")
    gr.add_argument("--retry-run", metavar="RUN_ID")
    rs.add_argument("--case")
    rs.add_argument("--option")
    rs.add_argument("--spend-mode", choices=["local-estimate"])
    rs.set_defaults(fn=cmd_resume)
    sub.add_parser("status", help="stage, scores, open gaps, elapsed minutes, cents remaining").set_defaults(fn=cmd_status)
    rr = sub.add_parser("reset", help="archive the run and pick a case again")
    rr.add_argument("--to", choices=["selection"], required=True)
    rr.add_argument("--rescore", action="store_true")
    rr.set_defaults(fn=cmd_reset)
    b = sub.add_parser("baseline", help="tag prompts-baseline-vN (target only)")
    b.add_argument("action", choices=["tag"])
    b.set_defaults(fn=cmd_baseline)

    pr = sub.add_parser("prompt", help="list prompts, show one, render it for Kilo, or show a run's exact prompt")
    pr.add_argument("action", choices=["show"])
    pr.add_argument("id", nargs="?")
    pr.add_argument("--render", action="store_true")
    pr.add_argument("--run")
    pr.set_defaults(fn=cmd_prompt)
    sv = sub.add_parser("save", help="save a manual output against a run")
    sv.add_argument("--run", required=True)
    sv.add_argument("--file", required=True)
    sv.set_defaults(fn=cmd_save)
    lg = sub.add_parser("log", help="import a verbatim prompt/response from another tool")
    lg.add_argument("action", choices=["import"])
    lg.add_argument("--tool", required=True, choices=["kilo", "codex-cli", "gemini-cli", "anythingllm", "dyad", "ai-genie", "other"])
    lg.add_argument("--prompt-file", required=True)
    lg.add_argument("--response-file")
    lg.add_argument("--parent")
    lg.add_argument("--deliverable", choices=D)
    lg.set_defaults(fn=cmd_log)
    rq = sub.add_parser("req", help="export the requirements workbook copy with status columns")
    rq.add_argument("action", choices=["export"])
    rq.set_defaults(fn=cmd_req)
    dr = sub.add_parser("dryrun", help="full pipeline on the synthetic seventh case, fake router, $0")
    dr.add_argument("--git", action="store_true")
    dr.add_argument("--base-url", action="store_true", help="talk to LITELLM_API_BASE over HTTP (the rehearsal's fake server)")
    dr.add_argument("--log")
    dr.add_argument("--keep", action="store_true")
    dr.set_defaults(fn=cmd_dryrun)

    br = sub.add_parser("branch", help="agent code branches (target only)")
    bs = br.add_subparsers(dest="branch_cmd", required=True)
    b1 = bs.add_parser("start")
    b1.add_argument("--agent", required=True)
    b1.add_argument("--deliverable", default="D4", choices=D)
    bs.add_parser("status")
    b3 = bs.add_parser("merge")
    b3.add_argument("--run", required=True)
    b4 = bs.add_parser("reject")
    b4.add_argument("--run", required=True)
    b4.add_argument("--reason", required=True)
    br.set_defaults(fn=cmd_branch)

    pk = sub.add_parser("package", help="build dist/friday_harness_<date>.zip for the target")
    pk.add_argument("--out")
    pk.set_defaults(fn=cmd_package)
    rh = sub.add_parser("rehearse", help="install the zip in a temp sandbox and run the target sequence against a fake LiteLLM")
    rh.add_argument("--keep", action="store_true")
    rh.add_argument("--live", action="store_true", help="add one real smoke call (needs a key and gate zero)")
    rh.set_defaults(fn=cmd_rehearse)
    co = sub.add_parser("console", help="serve the AgentOps console on localhost")
    co.add_argument("--port", type=int, default=8765)
    co.set_defaults(fn=cmd_console)
    ev = sub.add_parser("eval", help="check golden fixtures against schemas; --live runs one capped call")
    ev.add_argument("--live", action="store_true")
    ev.set_defaults(fn=cmd_eval)

    for name, fn, help_ in (("review", cmd_review, "run the A8 quality review (Validate)"),
                            ("freeze", cmd_freeze, "accept and freeze (D4: accept the evidence)")):
        x = sub.add_parser(name, help=help_)
        x.add_argument("d", choices=D)
        if name == "freeze":
            x.add_argument("--reason", required=True)
            x.add_argument("--option")
        x.set_defaults(fn=fn)
    se = sub.add_parser("send", help="send to agents: author redraft before review, A9 on named gaps after")
    se.add_argument("d", choices=D)
    se.add_argument("--note", default="")
    se.add_argument("--gaps")
    se.add_argument("--confirm-cycle", action="store_true")
    se.set_defaults(fn=cmd_send)
    ed = sub.add_parser("edit", help="save a human edit ($0)")
    ed.add_argument("d", choices=D)
    ed.add_argument("--file", required=True)
    ed.add_argument("--note")
    ed.add_argument("--expected-version", type=int)
    ed.set_defaults(fn=cmd_edit)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] == ["spend", "release"]:
        print("error: there is no spend release. The $5 reserve is never spent and cannot be released.", file=sys.stderr)
        return 2
    args = build_parser().parse_args(argv)
    try:
        rt = Runtime.load()
        return int(args.fn(rt, args) or 0)
    except GateZeroMissing as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    except (RuntimeError, ValueError, KeyError, FileNotFoundError) as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
