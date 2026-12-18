from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

LAYOUT = ["prompts", "context", "deliverables", "evidence", "src", "poc", "state", "config", "tests", "docs"]

STAGE_FILE = {"D1": "W1", "D2": "W2", "D3": "W3", "D4": "W4", "D5": "W5"}


def stage_file(stage: str) -> str:
    """Folder and file name for a stage. The pipeline id stays D1–D5."""
    return STAGE_FILE.get(stage, stage)


def find_root(start: Path | None = None) -> Path:
    env = os.environ.get("FRIDAY_HOME")
    if env:
        return Path(env).resolve()
    here = (start or Path.cwd()).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "config" / "budget.yaml").is_file():
            return candidate
    raise FileNotFoundError("No config/budget.yaml found; run from the harness folder or set FRIDAY_HOME")


@dataclass(frozen=True)
class Paths:
    root: Path

    @classmethod
    def discover(cls, start: Path | None = None) -> "Paths":
        return cls(find_root(start))

    @property
    def config(self) -> Path:
        return self.root / "config"

    @property
    def prompts(self) -> Path:
        return self.root / "prompts"

    @property
    def state(self) -> Path:
        return self.root / "state"

    @property
    def context(self) -> Path:
        return self.root / "context"

    @property
    def deliverables(self) -> Path:
        return self.root / "deliverables"

    @property
    def evidence(self) -> Path:
        return self.root / "evidence"

    @property
    def poc(self) -> Path:
        return self.root / "poc"

    @property
    def docs(self) -> Path:
        return self.root / "docs"

    @property
    def ledger(self) -> Path:
        return self.state / "prompt_ledger.jsonl"

    @property
    def decisions(self) -> Path:
        return self.state / "decision_log.jsonl"

    @property
    def go_nogo(self) -> Path:
        return self.state / "go_nogo.yaml"

    @property
    def case_locks(self) -> Path:
        return self.context / "case_locks.yaml"

    @property
    def stakeholders(self) -> Path:
        return self.context / "stakeholders.json"

    @property
    def calibration(self) -> Path:
        return self.state / "calibration.json"

    def ensure(self) -> list[Path]:
        created = []
        for name in LAYOUT:
            p = self.root / name
            if not p.exists():
                p.mkdir(parents=True)
                created.append(p)
        for sub in ["locks", "archive"]:
            (self.state / sub).mkdir(parents=True, exist_ok=True)
        (self.deliverables / "versions").mkdir(parents=True, exist_ok=True)
        return created
