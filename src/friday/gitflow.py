"""Branch per agent code turn on local Windows git. Runs on the target machine (or the rehearsal sandbox) only."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from friday import poc_runner
from friday.blackboard import Blackboard
from friday.paths import Paths
from friday.util import now_iso, write_text

HOOK = """#!/bin/sh
# friday: only the operator merge action commits to main
branch=$(git rev-parse --abbrev-ref HEAD)
if [ "$branch" = "main" ] && [ -n "$FRIDAY_AGENT" ]; then
  echo "friday: agent commits on main are refused ($FRIDAY_AGENT)" >&2
  exit 1
fi
exit 0
"""
GITATTRIBUTES = "* text=auto eol=lf\n*.pdf binary\n*.png binary\n*.xlsx binary\n*.zip binary\n"
CODE_PATHS = ["poc", "tests", "docs", "src"]
# The order a building agent turn follows. Merge stays last and is the operator's.
SEQUENCE = ("branch", "checkout", "build", "test", "review", "checkin", "merge")


class GitError(RuntimeError):
    pass


class MergeBlocked(RuntimeError):
    pass


@dataclass
class Git:
    env: dict[str, str] | None = None

    def __call__(self, *args: str, cwd: Path, check: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        exe = shutil.which("git")
        if not exe:
            raise GitError("git is not on PATH")
        env = dict(self.env if self.env is not None else os.environ)
        env.update(extra_env or {})
        p = subprocess.run([exe, *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        if check and p.returncode != 0:
            raise GitError(f"git {' '.join(args)} failed ({p.returncode}): {p.stderr.strip() or p.stdout.strip()}")
        return p


class GitFlow:
    def __init__(self, paths: Paths, git_cfg: dict[str, Any], operator: str | None = None,
                 env: dict[str, str] | None = None, project: str | None = None):
        self.paths = paths
        self.cfg = git_cfg
        self.operator = operator or os.environ.get("FRIDAY_OPERATOR") or "operator"
        self.git = Git(env)
        self.project = project or paths.root.name
        self.bb = Blackboard(paths)
        self.main = git_cfg.get("main_branch", "main")

    # ---- setup ---------------------------------------------------------------------
    @property
    def origin_path(self) -> Path:
        raw = os.environ.get("FRIDAY_GIT_ORIGIN") or str(self.cfg.get("origin_path", "C:\\friday_git\\{project}.git"))
        return Path(raw.format(project=self.project))

    def has_repo(self) -> bool:
        return (self.paths.root / ".git").exists()

    def init(self) -> dict[str, Any]:
        root = self.paths.root
        out: dict[str, Any] = {}
        if not self.has_repo():
            self.git("init", "-b", self.main, cwd=root)
            out["repo"] = "created"
        for k, v in (("core.longpaths", "true"), ("core.autocrlf", "false"), ("core.filemode", "false")):
            self.git("config", k, v, cwd=root)
        ga = root / ".gitattributes"
        if not ga.exists():
            write_text(ga, GITATTRIBUTES)
        self.install_hook()
        head = self.git("rev-parse", "--verify", "HEAD", cwd=root, check=False)
        if head.returncode != 0:
            self.git("add", "-A", cwd=root)
            self.git("-c", f"user.name={self.operator}", "-c", f"user.email={self.operator}@friday.local",
                     "commit", "-m", f"harness import (operator {self.operator})", cwd=root)
            out["initial_commit"] = True
        origin = self.origin_path
        if not origin.exists():
            origin.parent.mkdir(parents=True, exist_ok=True)
            self.git("init", "--bare", "-b", self.main, str(origin), cwd=root)
            out["origin"] = str(origin)
        remotes = self.git("remote", cwd=root).stdout.split()
        if "origin" not in remotes:
            self.git("remote", "add", "origin", str(origin), cwd=root)
        self.git("push", "-u", "origin", self.main, cwd=root)
        return out

    def install_hook(self) -> Path:
        hook = self.paths.root / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(HOOK, encoding="utf-8", newline="\n")
        try:
            os.chmod(hook, 0o755)
        except OSError:
            pass
        return hook

    def tag_baseline(self) -> str:
        tags = self.git("tag", "--list", "prompts-baseline-v*", cwd=self.paths.root).stdout.split()
        n = max([int(t.rsplit("v", 1)[1]) for t in tags if t.rsplit("v", 1)[1].isdigit()] or [0]) + 1
        name = f"prompts-baseline-v{n}"
        self.git("-c", f"user.name={self.operator}", "-c", f"user.email={self.operator}@friday.local",
                 "tag", "-a", name, "-m", f"prompt goldens passed ({self.operator})", cwd=self.paths.root)
        return name

    # ---- branch state --------------------------------------------------------------------
    def branches(self) -> dict[str, Any]:
        return self.bb.read("branches")["data"]

    def _put(self, run8: str, rec: dict[str, Any]) -> None:
        self.bb.update("branches", lambda d: {**d, run8: rec})

    def open_for(self, deliverable: str) -> list[dict[str, Any]]:
        return [b for b in self.branches().values() if b["deliverable"] == deliverable and b["state"] == "open"]

    # ---- one turn ---------------------------------------------------------------------------
    def start(self, agent: str, deliverable: str, run_id: str) -> dict[str, Any]:
        root = self.paths.root
        if self.open_for(deliverable):
            raise GitError(f"an agent branch for {deliverable} is still open; merge or reject it first")
        cur = self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=root).stdout.strip()
        if cur != self.main:
            raise GitError(f"the harness tree must be on {self.main}, found {cur}")
        dirty = self.git("status", "--porcelain", "--", *CODE_PATHS, cwd=root).stdout.strip()
        if dirty:
            raise GitError(f"main has uncommitted code changes: {dirty.splitlines()[:3]}")
        self.git("fetch", "origin", cwd=root)
        self.git("merge", "--ff-only", f"origin/{self.main}", cwd=root, check=False)
        run8 = run_id[:8]
        branch = f"agent/{agent}/{deliverable}/{run8}"
        wt = root / self.cfg.get("worktree_dir", "state/wt") / run8
        self.git("worktree", "add", "-b", branch, str(wt), self.main, cwd=root)
        base = self.git("rev-parse", "HEAD", cwd=wt).stdout.strip()
        rec = {"run_id": run_id, "agent": agent, "deliverable": deliverable, "branch": branch, "worktree": str(wt),
               "base": base, "head": None, "state": "open", "build_ok": None, "test_ok": None, "conflicts": None,
               "pushed": False, "files": [], "reqs": [], "resolver_calls": 0, "started_at": now_iso(), "usd": 0.0,
               "sequence": list(SEQUENCE)}
        self._put(run8, rec)
        return rec

    def allowed(self, agent: str) -> list[str]:
        return self.cfg.get("allowed_paths", {}).get(agent, ["poc/"])

    def apply(self, run8: str, files: list[dict[str, Any]]) -> list[str]:
        rec = self.branches()[run8]
        wt = Path(rec["worktree"])
        allowed = self.allowed(rec["agent"])
        written = []
        for f in files:
            rel = f["path"].replace("\\", "/").lstrip("./")
            if ".." in rel.split("/") or not any(rel.startswith(a) for a in allowed):
                rec["state_detail"] = f"write outside allowed paths: {rel}"
                self._put(run8, rec)
                raise GitError(f"turn failed: {rec['agent']} may only write under {allowed}, not {rel}")
            if f.get("copy_from"):
                (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f["copy_from"], wt / rel)
            else:
                write_text(wt / rel, f["content"])
            written.append(rel)
        rec["files"] = sorted(set(rec["files"]) | set(written))
        self._put(run8, rec)
        return written

    def commit(self, run8: str, reqs: list[str], message: str = "") -> str:
        rec = self.branches()[run8]
        wt = Path(rec["worktree"])
        present = [a.rstrip("/") for a in self.allowed(rec["agent"]) if (wt / a.rstrip("/")).exists()]
        if present:
            self.git("add", "-A", "--", *present, cwd=wt)
        msg = message or f"{rec['agent']} {rec['deliverable']} run {rec['run_id']} [{', '.join(reqs) or 'no R-ids'}]"
        self.git("-c", f"user.name=friday-{rec['agent']}", "-c", "user.email=agent@friday.local",
                 "commit", "--allow-empty", "-m", msg, cwd=wt, extra_env={"FRIDAY_AGENT": rec["agent"]})
        rec["head"] = self.git("rev-parse", "HEAD", cwd=wt).stdout.strip()
        rec["reqs"] = sorted(set(rec["reqs"]) | set(reqs))
        self._put(run8, rec)
        return rec["head"]

    def build_test(self, run8: str, timeout_s: float) -> dict[str, Any]:
        rec = self.branches()[run8]
        wt = Path(rec["worktree"])
        report = self.paths.evidence / rec["run_id"] / "test_report.json"
        try:
            res = poc_runner.build_and_test(wt / "poc", timeout_s, report)
        except (FileNotFoundError, ValueError) as e:
            res = {"build_ok": False, "test_ok": False, "error": str(e)}
        rec["build_ok"], rec["test_ok"] = res["build_ok"], res["test_ok"]
        rec["test_report"] = report.relative_to(self.paths.root).as_posix() if report.exists() else None
        self._put(run8, rec)
        return res

    def push(self, run8: str) -> None:
        rec = self.branches()[run8]
        self.git("push", "-u", "origin", rec["branch"], cwd=Path(rec["worktree"]))
        rec["pushed"] = True
        self._put(run8, rec)

    def _generated(self, path: str) -> bool:
        gens = self.cfg.get("generated_files", [])
        name = Path(path).name
        return any(path == g or name == g or (g.endswith("/") and path.startswith(g)) for g in gens)

    def conflict_check(self, run8: str, resolver: Callable[[str, str], list[dict[str, Any]]] | None,
                       timeout_s: float, regenerate: Callable[[Path, str], None] | None = None) -> str:
        rec = self.branches()[run8]
        wt = Path(rec["worktree"])
        self.git("fetch", "origin", cwd=wt)
        env = {"FRIDAY_AGENT": rec["agent"]}
        ident = ["-c", f"user.name=friday-{rec['agent']}", "-c", "user.email=agent@friday.local"]
        m = self.git(*ident, "merge", "--no-ff", "--no-edit", f"origin/{self.main}", cwd=wt, check=False, extra_env=env)
        if m.returncode == 0:
            rec["conflicts"] = "none"
            self._put(run8, rec)
            return "none"
        files = self.git("diff", "--name-only", "--diff-filter=U", cwd=wt).stdout.split()
        if not files:
            self.git("merge", "--abort", cwd=wt, check=False)
            raise GitError(f"trial merge failed without conflicts: {m.stderr.strip()}")
        if all(self._generated(f) for f in files):
            for f in files:
                self.git("checkout", "--theirs", "--", f, cwd=wt)
                if regenerate:
                    regenerate(wt, f)
                self.git("add", "--", f, cwd=wt)
            self.git(*ident, "commit", "--no-edit", cwd=wt, extra_env=env)
            rec["conflicts"] = "generated-only, regenerated"
        else:
            if resolver is None or rec["resolver_calls"] >= 1:
                self.git("merge", "--abort", cwd=wt, check=False)
                rec["conflicts"] = "real conflict, stopped for the person"
                self._put(run8, rec)
                return "stopped"
            hunks = "\n\n".join(f"===== {f} =====\n" + (wt / f).read_text(encoding="utf-8", errors="replace") for f in files)
            msgs = self.git("log", "--format=%s", "-n", "5", f"origin/{self.main}", cwd=wt).stdout + "\n---\n" + \
                self.git("log", "--format=%s", "-n", "5", "HEAD", cwd=wt).stdout
            rec["resolver_calls"] += 1
            self._put(run8, rec)
            resolved = resolver(hunks, msgs)
            for f in resolved:
                rel = f["path"].replace("\\", "/")
                if rel not in files:
                    continue
                write_text(wt / rel, f["content"])
                self.git("add", "--", rel, cwd=wt)
            left = self.git("diff", "--name-only", "--diff-filter=U", cwd=wt).stdout.split()
            if left:
                self.git("merge", "--abort", cwd=wt, check=False)
                rec["conflicts"] = f"resolver left conflicts in {left}, stopped"
                self._put(run8, rec)
                return "stopped"
            self.git(*ident, "commit", "--no-edit", cwd=wt, extra_env=env)
            rec = self.branches()[run8]
            rec["conflicts"] = "resolved by merge resolver"
        rec["head"] = self.git("rev-parse", "HEAD", cwd=wt).stdout.strip()
        self._put(run8, rec)
        self.build_test(run8, timeout_s)
        self.push(run8)
        return self.branches()[run8]["conflicts"]

    def up_to_date(self, run8: str) -> bool:
        rec = self.branches()[run8]
        wt = Path(rec["worktree"])
        self.git("fetch", "origin", cwd=wt)
        return self.git("merge-base", "--is-ancestor", f"origin/{self.main}", "HEAD", cwd=wt, check=False).returncode == 0

    def can_merge(self, run8: str) -> tuple[bool, list[str]]:
        rec = self.branches().get(run8)
        if not rec:
            return False, ["unknown run"]
        why = []
        if rec["state"] != "open":
            why.append(f"branch is {rec['state']}")
        if not rec.get("build_ok"):
            why.append("build did not pass")
        if not rec.get("test_ok"):
            why.append("tests did not pass")
        if rec.get("conflicts") not in ("none", "generated-only, regenerated", "resolved by merge resolver"):
            why.append(f"conflicts: {rec.get('conflicts')}")
        if rec["state"] == "open" and not self.up_to_date(run8):
            why.append(f"branch is behind origin/{self.main}")
        return not why, why

    def merge(self, run8: str, operator: str) -> str:
        if not operator:
            raise MergeBlocked("FRIDAY_OPERATOR is required to merge")
        ok, why = self.can_merge(run8)
        if not ok:
            raise MergeBlocked("merge disabled: " + "; ".join(why))
        rec = self.branches()[run8]
        root = self.paths.root
        self.git("fetch", "origin", cwd=root)
        self.git("merge", "--ff-only", f"origin/{self.main}", cwd=root, check=False)
        self.git("-c", f"user.name={operator}", "-c", f"user.email={operator}@friday.local", "merge", "--no-ff",
                 rec["branch"], "-m", f"Merge {rec['branch']} (run {rec['run_id']}) by operator {operator}", cwd=root)
        commit = self.git("rev-parse", "HEAD", cwd=root).stdout.strip()
        self.git("push", "origin", self.main, cwd=root)
        self._remove_worktree(rec)
        self.git("branch", "-D", rec["branch"], cwd=root, check=False)
        self.git("push", "origin", "--delete", rec["branch"], cwd=root, check=False)
        rec.update(state="merged", merge_commit=commit, merged_by=operator, merged_at=now_iso())
        self._put(run8, rec)
        return commit

    def reject(self, run8: str, reason: str, operator: str) -> None:
        rec = self.branches()[run8]
        root = self.paths.root
        if rec.get("pushed"):
            self.git("push", "origin", f"{rec['branch']}:refs/heads/rejected/{rec['branch']}", cwd=root, check=False)
            self.git("push", "origin", "--delete", rec["branch"], cwd=root, check=False)
        self._remove_worktree(rec)
        self.git("branch", "-D", rec["branch"], cwd=root, check=False)
        rec.update(state="rejected", rejected_by=operator, reason=reason, rejected_at=now_iso())
        self._put(run8, rec)

    def _remove_worktree(self, rec: dict[str, Any]) -> None:
        wt = Path(rec["worktree"])
        for pid in rec.get("pids", []):
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
        for attempt in range(5):
            r = self.git("worktree", "remove", "--force", str(wt), cwd=self.paths.root, check=False)
            if r.returncode == 0 or not wt.exists():
                break
            time.sleep(0.5 * (attempt + 1))
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        self.git("worktree", "prune", cwd=self.paths.root, check=False)

    def turn(self, *, agent: str, deliverable: str, run_id: str, files: list[dict[str, Any]], reqs: list[str],
             resolver: Callable[[str, str], list[dict[str, Any]]] | None = None, timeout_s: float = 300,
             checks: bool = True) -> dict[str, Any]:
        rec = self.start(agent, deliverable, run_id)
        run8 = rec["branch"].rsplit("/", 1)[1]
        self.apply(run8, files)
        self.commit(run8, reqs)
        if checks:
            self.build_test(run8, timeout_s)
        else:
            rec = self.branches()[run8]
            rec.update(build_ok=True, test_ok=True, test_report=None, checks="data-only turn: build and test not applicable")
            self._put(run8, rec)
        self.push(run8)
        self.conflict_check(run8, resolver, timeout_s)
        ok, why = self.can_merge(run8)
        rec = self.branches()[run8]
        rec["merge_ready"], rec["merge_blockers"] = ok, why
        self._put(run8, rec)
        return rec
