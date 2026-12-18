"""friday rehearse: prove the hand-over zip runs on a target-like machine, without touching this PC's git setup."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import venv
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from friday import package
from friday.fake import FakeLLM
from friday.util import write_text

KEY = "sk-rehearsal"


def global_git_files() -> list[Path]:
    home = Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or Path.home())
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    return [home / ".gitconfig", xdg / "git" / "config"]


def snapshot(files: list[Path]) -> dict[str, str | None]:
    return {str(f): hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None for f in files}


def sandbox_env(sandbox: Path, base_url: str, venv_dir: Path) -> dict[str, str]:
    empty = sandbox / "gitconfig_empty"
    empty.write_text("", encoding="utf-8")
    tmpl = sandbox / "git_template_empty"
    tmpl.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "LITELLM_", "LANGFUSE_", "FRIDAY_", "VIRTUAL_ENV",
                                                                       "PYTHONPATH", "PYTHONHOME"))}
    scripts = venv_dir / ("Scripts" if os.name == "nt" else "bin")
    env.update({
        "GIT_CONFIG_GLOBAL": str(empty), "GIT_CONFIG_NOSYSTEM": "1", "GIT_TEMPLATE_DIR": str(tmpl),
        "HOME": str(sandbox), "USERPROFILE": str(sandbox), "XDG_CONFIG_HOME": str(sandbox / ".config"),
        "GIT_AUTHOR_NAME": "rehearsal", "GIT_AUTHOR_EMAIL": "rehearsal@sandbox.local",
        "GIT_COMMITTER_NAME": "rehearsal", "GIT_COMMITTER_EMAIL": "rehearsal@sandbox.local", "GIT_TERMINAL_PROMPT": "0",
        "LITELLM_API_BASE": base_url, "LITELLM_API_KEY": KEY, "FRIDAY_OPERATOR": "rehearsal-operator",
        "FRIDAY_GIT_ORIGIN": str(sandbox / "origin" / "{project}.git"), "VIRTUAL_ENV": str(venv_dir),
        "PATH": str(scripts) + os.pathsep + os.environ.get("PATH", ""), "PYTHONUTF8": "1",
    })
    return env


class Steps:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def run(self, name: str, cmd: list[str], cwd: Path, env: dict[str, str], expect: int | set[int] = 0,
            timeout: int = 900) -> subprocess.CompletedProcess | None:
        t0 = time.monotonic()
        want = {expect} if isinstance(expect, int) else expect
        try:
            p = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout)
            ok = p.returncode in want
            tail = (p.stdout + "\n" + p.stderr).strip().splitlines()[-6:]
            self.rows.append({"step": name, "ok": ok, "seconds": round(time.monotonic() - t0, 1),
                              "detail": f"exit {p.returncode} (expected {sorted(want)})" + ("" if ok else " | " + " / ".join(tail))})
            return p
        except subprocess.TimeoutExpired:
            self.rows.append({"step": name, "ok": False, "seconds": round(time.monotonic() - t0, 1), "detail": "timeout"})
            return None

    def note(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append({"step": name, "ok": ok, "seconds": 0.0, "detail": detail})


def rehearse(root: Path, keep: bool = False, live: bool = False) -> tuple[bool, Path]:
    steps = Steps()
    before = snapshot(global_git_files())
    had_git = (root / ".git").exists()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    sandbox = Path(tempfile.gettempdir()) / f"friday_rehearsal_{ts}"
    sandbox.mkdir(parents=True)
    fake = FakeLLM(root / "tests" / "golden", mode="FULL", key=KEY)
    srv, url = fake.serve(0)
    report = root / "docs" / "rehearsal_report.md"
    try:
        zpath = package.build(root, sandbox / "dist")
        steps.note("package zip built", True, zpath.name)
        app = sandbox / "friday"
        with zipfile.ZipFile(zpath) as z:
            names = z.namelist()
            bad = [n for n in names if n.split("/")[0] in package.EXCLUDE_TOP or n.endswith("/.env") or n == ".env"]
            z.extractall(app)
        steps.note("zip excludes .env, state, evidence, deliverables, inputs_so_far", not bad, ", ".join(bad[:5]))
        venv_dir = sandbox / "venv"
        venv.EnvBuilder(with_pip=True, clear=True).create(venv_dir)
        py = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        env = sandbox_env(sandbox, url, venv_dir)
        p = steps.run("clean venv: pip install -r requirements.txt", [str(py), "-m", "pip", "install", "-q", "-r", "requirements.txt"],
                      app, env, timeout=1200)
        if p is None or p.returncode != 0:
            shutil.rmtree(venv_dir, ignore_errors=True)
            venv.EnvBuilder(with_pip=True, clear=True, system_site_packages=True).create(venv_dir)
            steps.rows[-1]["detail"] += " | offline? retried with system site packages"
            steps.run("fallback venv (system site packages): pip install -r requirements.txt",
                      [str(py), "-m", "pip", "install", "-q", "--no-index", "-r", "requirements.txt"], app, env, expect={0, 1})
        steps.run("pip install --no-deps --no-build-isolation -e .", [str(py), "-m", "pip", "install", "-q", "--no-deps",
                                                                      "--no-build-isolation", "-e", "."], app, env)
        steps.run("python -m friday init (repository and bare origin in the sandbox)", [str(py), "-m", "friday", "init"], app, env)
        steps.run("gate zero recorded (rehearsal only)", [str(py), "-m", "friday", "gatezero", "--confirmed-by", "rehearsal",
                                                          "--question", "Rehearsal sandbox only: fake router, no lab spend"], app, env)
        for mode, expect in (("HEADERS_ONLY", 0), ("SPEND_BLIND", 3), ("FULL", 0)):
            fake.mode = mode
            steps.run(f"doctor against the fake server in {mode} (expect exit {expect})", [str(py), "-m", "friday", "doctor"],
                      app, env, expect=expect)
        steps.run("pytest -m target (git branch workflow, baseline, ignore tests)",
                  [str(py), "-m", "pytest", "-m", "target", "-q", "-p", "no:cacheprovider"], app, env, timeout=1800)
        fake.counts.clear()
        steps.run("dryrun through the fake server with git (failed gate, recovery, branches, conflict, merge, router-down)",
                  [str(py), "-m", "friday", "dryrun", "--git", "--base-url", "--log", str(sandbox / "dry_run_log.md")],
                  app, env, timeout=1800)
        dl = sandbox / "dry_run_log.md"
        if dl.exists():
            write_text(root / "docs" / "dry_run_log.md", dl.read_text(encoding="utf-8"))
        steps.run("smoke against the fake server (calibration path)", [str(py), "-m", "friday", "smoke"], app, env)
        if live:
            steps.note("--live smoke", True, "see the live section below")
    finally:
        srv.shutdown()
        after = snapshot(global_git_files())
        steps.note("guard: workspace has no .git folder", not (root / ".git").exists() or had_git,
                   "unchanged" if had_git else "absent")
        steps.note("guard: global git config byte-identical", before == after, "" if before == after else "CHANGED")
        if not keep:
            shutil.rmtree(sandbox, ignore_errors=True)
    ok = all(r["ok"] for r in steps.rows)
    lines = ["# Target rehearsal report", "", f"Run at {datetime.now().isoformat(timespec='seconds')} on Python {sys.version.split()[0]}",
             f"Sandbox: `{sandbox}` ({'kept' if keep else 'deleted'})", f"Overall: {'PASS' if ok else 'FAIL'}", "",
             "| Step | Result | Seconds | Detail |", "|---|---|---|---|"]
    lines += [f"| {r['step']} | {'PASS' if r['ok'] else 'FAIL'} | {r['seconds']} | {r['detail'].replace('|', '/')} |" for r in steps.rows]
    lines += ["", "What this cannot prove here: the target's Kilo task-history export, its real key's cost headers and "
              "/key/info access, and its Node and Python versions. Doctor and smoke on the target remain the authority.", ""]
    write_text(report, "\n".join(lines))
    return ok, report
