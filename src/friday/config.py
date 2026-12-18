from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from friday.paths import Paths
from friday.util import read_yaml

TOTAL_CENTS = 5000
WORKING = ("explore", "build", "validate")
WORKBOOK_REQS = [f"REQ-{i:03d}" for i in range(1, 48)]
REQ_RE = re.compile(r"^REQ-\d{3}$")


class ConfigError(ValueError):
    pass


@dataclass
class Config:
    paths: Paths
    budget: dict[str, Any] = field(default_factory=dict)
    models: dict[str, Any] = field(default_factory=dict)
    pipeline: dict[str, Any] = field(default_factory=dict)
    req_map: dict[str, Any] = field(default_factory=dict)
    git: dict[str, Any] = field(default_factory=dict)
    guardrails: list[dict[str, str]] = field(default_factory=list)

    @classmethod
    def load(cls, paths: Paths) -> "Config":
        c = paths.config
        cfg = cls(
            paths=paths,
            budget=read_yaml(c / "budget.yaml"),
            models=read_yaml(c / "model_assignment.yaml"),
            pipeline=read_yaml(c / "pipeline.yaml"),
            req_map=read_yaml(c / "req_map.yaml"),
            git=read_yaml(c / "git.yaml") if (c / "git.yaml").exists() else {},
        )
        from friday.guardrails import GuardrailError, validate_guardrails
        try:
            cfg.guardrails = validate_guardrails(read_yaml(c / "scoring_guardrails.yaml"))
        except GuardrailError as exc:
            raise ConfigError(str(exc)) from exc
        cfg.validate()
        return cfg

    def validate(self) -> None:
        env = self.budget["envelopes"]
        total = sum(int(e["cents"]) for e in env.values())
        if total != TOTAL_CENTS:
            raise ConfigError(f"envelopes sum to {total} cents, expected exactly {TOTAL_CENTS}")
        if set(env) != {*WORKING, "reserve"}:
            raise ConfigError("envelopes must be exactly explore, build, validate, reserve")
        if env["reserve"].get("spendable", False):
            raise ConfigError("reserve must be spendable: false")
        for name in ("selection_weights", "option_weights"):
            w = self.pipeline[name]
            if not all(isinstance(v, int) for v in w.values()):
                raise ConfigError(f"{name} must be integer percentages")
            if sum(w.values()) != 100:
                raise ConfigError(f"{name} sum to {sum(w.values())}, expected exactly 100")
        validate_req_map(self.req_map)

    def envelope_cents(self, phase: str) -> int:
        return int(self.budget["envelopes"][phase]["cents"])

    @cached_property
    def model_index(self) -> dict[str, dict[str, Any]]:
        return {m["id"]: m for m in self.models["models"]}

    def deliverable(self, d: str) -> dict[str, Any]:
        return self.pipeline["deliverables"][d]

    def input_path(self, key: str) -> Path:
        return self.paths.root / self.pipeline["inputs"][key]


def validate_req_map(req_map: dict[str, Any]) -> None:
    owned: set[str] = set()
    for agent, row in req_map["agents"].items():
        for r in row["reqs"]:
            if not REQ_RE.match(r):
                raise ConfigError(f"{agent} cites malformed requirement id {r}")
            n = int(r[4:])
            if n > 47 and r not in req_map.get("local_extensions", []):
                raise ConfigError(f"{agent} cites {r}, which is neither in the workbook nor a local extension")
            owned.add(r)
    missing = [r for r in WORKBOOK_REQS if r not in owned]
    if missing:
        raise ConfigError(f"workbook requirements with no owner: {missing}")
    unchecked = [r for r in WORKBOOK_REQS if r not in req_map.get("checks", {})]
    if unchecked:
        raise ConfigError(f"workbook requirements with no test or manual check: {unchecked}")
