"""Run POC build and test commands: list arguments, no shell, whole process tree killed on timeout."""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass
class CmdResult:
    cmd: list[str]
    returncode: int | None
    timed_out: bool
    seconds: float
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def resolve(cmd: list[str]) -> list[str]:
    exe = cmd[0]
    if exe in ("python", "python3", "py") and not shutil.which(exe):
        return [sys.executable, *cmd[1:]]
    if exe in ("python", "python3"):
        return [sys.executable, *cmd[1:]]
    found = shutil.which(exe)
    if not found:
        raise FileNotFoundError(f"executable not found on PATH: {exe}")
    return [found, *cmd[1:]]


def kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()


def run(cmd: list[str], cwd: Path, timeout_s: float, env: dict[str, str] | None = None) -> CmdResult:
    full = resolve(cmd)
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    t0 = time.monotonic()
    proc = subprocess.Popen(full, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", env=env, **kwargs)
    try:
        out, err = proc.communicate(timeout=timeout_s)
        return CmdResult(cmd, proc.returncode, False, round(time.monotonic() - t0, 2), out[-4000:], err[-4000:])
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        return CmdResult(cmd, None, True, round(time.monotonic() - t0, 2), (out or "")[-4000:], (err or "")[-4000:])


def load_build_file(poc_dir: Path) -> dict[str, list[list[str]]]:
    p = poc_dir / "friday_build.yaml"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing: A6a writes it and A6f confirms it")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    for k in ("build", "test"):
        if not all(isinstance(c, list) and c and all(isinstance(x, str) for x in c) for c in data.get(k, [])):
            raise ValueError(f"friday_build.yaml '{k}' must be a list of argument lists")
    return {"build": data.get("build", []), "test": data.get("test", [])}


def build_and_test(poc_dir: Path, timeout_s: float, report_path: Path | None = None) -> dict[str, Any]:
    spec = load_build_file(poc_dir)
    results: dict[str, Any] = {"build": [], "test": []}
    ok = True
    for phase in ("build", "test"):
        if phase == "test" and not ok:
            results["test"].append({"skipped": "build failed"})
            continue
        for cmd in spec[phase]:
            r = run(cmd, poc_dir, timeout_s)
            results[phase].append(asdict(r) | {"ok": r.ok})
            ok = ok and r.ok
    results["build_ok"] = all(x.get("ok") for x in results["build"])
    results["test_ok"] = bool(results["test"]) and all(x.get("ok") for x in results["test"])
    if report_path:
        import json
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(results, indent=2), encoding="utf-8", newline="\n")
    return results
