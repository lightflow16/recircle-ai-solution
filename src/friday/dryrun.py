"""REQ-046 dry run: the whole pipeline on a synthetic seventh case, on a fake router, at $0."""
from __future__ import annotations

import shutil
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import yaml

from friday import workbook
from friday.config import Config
from friday.families import Resolver
from friday.fake import FakeLLM
from friday.governor import FULL, Governor
from friday.ledger import Ledger
from friday.machine import Machine
from friday.pack import build_pack
from friday.paths import Paths
from friday.registry import Registry
from friday.router import Router, RouterError, http_client
from friday.util import now_iso, write_text, write_yaml

DRY_OPERATOR = "dryrun-operator"


def make_home(src_root: Path, home: Path) -> Paths:
    for d in ("config", "prompts", "tests/golden", "tests/fixtures/dry_case"):
        shutil.copytree(src_root / d, home / d, dirs_exist_ok=True)
    for f in (".gitignore", ".gitattributes"):
        if (src_root / f).exists():
            shutil.copyfile(src_root / f, home / f)
    pipe = yaml.safe_load((home / "config" / "pipeline.yaml").read_text(encoding="utf-8"))
    pipe["inputs"] = {"workbook_html": "tests/fixtures/dry_case/workbook.html",
                      "v3_instructions": "tests/fixtures/dry_case/v3_stub.md",
                      "selection_brief": "tests/fixtures/dry_case/selection_brief.txt",
                      "accelerator_xlsx": "tests/fixtures/dry_case/none.xlsx"}
    write_yaml(home / "config" / "pipeline.yaml", pipe)
    paths = Paths(home)
    workbook.init_layout(paths)
    write_yaml(paths.go_nogo, {"confirmed_by": "dry run (synthetic)", "confirmed_at": now_iso(),
                               "question": "Dry run only: no organiser confirmation is implied", "answer": "go"})
    return paths


class Log:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def step(self, name: str, fn: Callable[[], Any], expect_fail: type[BaseException] | tuple | None = None) -> Any:
        t0 = time.monotonic()
        try:
            out = fn()
            ok = expect_fail is None
            note = "" if ok else "expected a failure but the step passed"
        except Exception as e:  # noqa: BLE001 - the log records every outcome
            out = e
            ok = expect_fail is not None and isinstance(e, expect_fail)
            note = f"{type(e).__name__}: {e}"[:300] + ("" if ok else "\n" + traceback.format_exc(limit=3))
        self.rows.append({"step": name, "ok": ok, "seconds": round(time.monotonic() - t0, 2), "note": note})
        if not ok:
            raise RuntimeError(f"dry run step failed: {name}: {note}")
        return out

    def markdown(self, title: str, extra: list[str]) -> str:
        lines = [f"# {title}", "", f"Run at {datetime.now().isoformat(timespec='seconds')}", "",
                 "| Step | Result | Seconds | Note |", "|---|---|---|---|"]
        lines += [f"| {r['step']} | {'PASS' if r['ok'] else 'FAIL'} | {r['seconds']} | {r['note'].splitlines()[0] if r['note'] else ''} |"
                  for r in self.rows]
        return "\n".join(lines + [""] + extra) + "\n"


def run(src_root: Path, *, base_url: str | None = None, fake: FakeLLM | None = None, use_git: bool = False,
        git_env: dict[str, str] | None = None, home: Path | None = None, keep: bool = False,
        log_path: Path | None = None) -> dict[str, Any]:
    tmp_home = home or Path(tempfile.mkdtemp(prefix="friday_dryrun_"))
    paths = make_home(src_root, tmp_home)
    cfg = Config.load(paths)
    fake = fake or FakeLLM(paths.root / "tests" / "golden")
    ledger = Ledger(paths.ledger)
    gov = Governor(cfg, ledger)
    gov.set_mode(FULL)
    reg = Registry(paths.prompts)
    seats = Resolver(cfg).resolve()
    client = http_client(cfg, transport=None if base_url else fake.transport(), base_url=base_url or "http://fake.local",
                         api_key="sk-rehearsal")
    router = Router(cfg, ledger, gov, reg, client, seats, backoff=[0, 0])
    gf = None
    if use_git:
        from friday.gitflow import GitFlow
        gcfg = dict(cfg.git)
        gcfg["origin_path"] = str(tmp_home.parent / f"{tmp_home.name}_origin.git")
        gf = GitFlow(paths, gcfg, operator=DRY_OPERATOR, env=git_env, project=tmp_home.name)
    m = Machine(cfg, router, operator=DRY_OPERATOR, gitflow=gf)
    log = Log()
    extra: list[str] = []
    try:
        if gf:
            log.step("git init with bare origin and pre-commit hook", gf.init)
        log.step("A1a scores every case (two families)", m.run_selection)
        log.step("person confirms the case", lambda: m.confirm_case("case-dry"))
        log.step("D1 drafted (A1b, A1c, A2a, A2b, A2c, A2)", lambda: m.draft("D1"))
        log.step("D1 quality review passes", lambda: _expect_pass(m.review("D1")))
        log.step("D1 frozen with report PDF", lambda: m.freeze("D1", "passing review accepted"))
        log.step("D2 drafted (A3, A4, matrix computed by code)", lambda: m.draft("D2"))
        log.step("D2 review fails once (deliberate)", lambda: _expect_fail(m.review("D2")))
        log.step("D2 freeze refused on the failing report", lambda: m.freeze("D2", "try"), expect_fail=Exception)
        log.step("A9 remediates the named gap", lambda: m.send_to_agents("D2", "fix GAP-1 only", gap_ids=["GAP-1"]))
        log.step("D2 re-review passes", lambda: _expect_pass(m.review("D2")))
        log.step("D2 frozen with a non-top option (human override)",
                 lambda: m.freeze("D2", "team prefers the lower-risk start", chosen_option="OPT-A"))
        live_client = router.client
        if base_url:
            router.client = http_client(cfg, base_url="http://127.0.0.1:9", api_key="sk-rehearsal")
        else:
            fake.down = True
        log.step("router down: D3 author call fails", lambda: m.draft("D3"), expect_fail=RouterError)
        log.step("fallback: prompt show --render, run by hand, log import, spend import, save",
                 lambda: _fallback(m, cfg, ledger, gov, reg, paths))
        fake.down = False
        router.client = live_client
        log.step("person edits D3 ($0, human edit)", lambda: m.human_edit("D3", m.store.text("D3") + "\nReviewed by the operator.\n",
                                                                     note="clarified approval"))
        log.step("D3 review passes", lambda: _expect_pass(m.review("D3")))
        log.step("D3 frozen", lambda: m.freeze("D3", "passing review accepted"))
        if gf:
            for i in range(6):
                res = log.step(f"D4 build step {i + 1}", m.build_d4)
                if res.get("waiting_for_merge"):
                    run8 = res["run_id"][:8]
                    log.step(f"operator merges {res['waiting_for_merge']}", lambda r=run8: gf.merge(r, DRY_OPERATOR))
                if res.get("complete"):
                    break
            log.step("agent branch with a real conflict, one resolver call, operator merge",
                     lambda: _conflict_segment(gf, m, paths))
        else:
            log.step("D4 build (A6a, synthetic pack, A6c turns; no git on this machine: direct mode)", m.build_d4)
            extra.append("Git segment skipped here: this machine runs the dry run without git. `friday rehearse` runs it with git.")
        log.step("D4 proof (POC tests, A6d, A6e, A6f)", m.prove_d4)
        log.step("D4 evidence accepted (no score)", lambda: m.freeze("D4", "POC ran; evidence note present"))
        log.step("D5 drafted with the AI-versus-human evidence table", lambda: m.draft("D5"))
        log.step("D5 review passes", lambda: _expect_pass(m.review("D5")))
        log.step("D5 frozen", lambda: m.freeze("D5", "passing review accepted"))
        res = log.step("A10 pack, privacy scan and manifest", lambda: build_pack(m))
        extra.append(f"Manifest complete: {res['manifest']['complete']}; missing: {res['manifest']['missing'] or 'none'}")
        calls = f"over HTTP to {base_url}" if base_url else f"{len(fake.calls)} in-process"
        extra.append(f"Router calls: {len(ledger.calls())} ledger rows ({calls}); ledger spend (fake cents): "
                     f"{sum(gov.summary()[p]['spent'] for p in ('explore', 'build', 'validate')):.4f} USD")
        extra.append(f"Final stage: {m.stage()}")
        ok = all(r["ok"] for r in log.rows) and m.stage() == "done"
        return {"ok": ok, "rows": log.rows, "home": str(tmp_home), "manifest": res["manifest"]}
    finally:
        if log_path:
            write_text(log_path, log.markdown("Dry run log (synthetic seventh case, fake router, $0)", extra))
        if not keep and home is None:
            shutil.rmtree(tmp_home, ignore_errors=True)
            if gf:
                shutil.rmtree(tmp_home.parent / f"{tmp_home.name}_origin.git", ignore_errors=True)


def _expect_pass(rec: dict[str, Any]) -> dict[str, Any]:
    if not rec["passed"]:
        raise AssertionError(f"review failed: {rec['failures'][:5]}")
    return rec


def _expect_fail(rec: dict[str, Any]) -> dict[str, Any]:
    if rec["passed"]:
        raise AssertionError("review was expected to fail")
    return rec


def _fallback(m: Machine, cfg: Config, ledger: Ledger, gov: Governor, reg: Registry, paths: Paths) -> None:
    rendered = workbook.prompt_show(reg, ledger, paths, template_id="SOL-006", render=True)
    pfile = paths.state / "tmp" / "manual_prompt.md"
    rfile = paths.state / "tmp" / "manual_response.md"
    write_text(pfile, rendered)
    write_text(rfile, (paths.root / "tests" / "golden" / "A5.md").read_text(encoding="utf-8"))
    rid = workbook.log_import(cfg, ledger, "kilo", pfile, rfile, deliverable="D3", governor=gov)
    gov.import_external("kilo", None, True, note="router down; manual Kilo run had no billable spend", deliverable="D3")
    workbook.save_output(cfg, ledger, rid, rfile)


def _conflict_segment(gf, m: Machine, paths: Paths) -> None:
    from friday.util import new_run_id
    rid = new_run_id()
    rec = gf.start("A6c", "D4", rid)
    run8 = rid[:8]
    app = Path(rec["worktree"]) / "poc" / "app.py"
    lines = app.read_text(encoding="utf-8").splitlines()
    lines[0] = "# R-101 R-102 R-103 (branch: ranking explanation added)"
    gf.apply(run8, [{"path": "poc/app.py", "content": "\n".join(lines) + "\n"}])
    gf.commit(run8, ["R-101"])
    gf.build_test(run8, 300)
    gf.push(run8)
    main_app = paths.poc / "app.py"
    ml = main_app.read_text(encoding="utf-8").splitlines()
    ml[0] = "# R-101 R-102 R-103 (main: operator hotfix)"
    write_text(main_app, "\n".join(ml) + "\n")
    gf.git("-c", f"user.name={DRY_OPERATOR}", "-c", "user.email=op@friday.local", "commit", "-am", "operator hotfix on main",
           cwd=paths.root)
    gf.git("push", "origin", "main", cwd=paths.root)
    outcome = gf.conflict_check(run8, m.merge_resolver, 300)
    if outcome != "resolved by merge resolver":
        raise AssertionError(f"expected a resolved conflict, got {outcome}")
    gf.merge(run8, DRY_OPERATOR)
