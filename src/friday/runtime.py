"""Wire config, ledger, governor, registry, families and router together. Gate zero is enforced here."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from friday.config import Config
from friday.families import Resolver, Seat
from friday.governor import Governor
from friday.ledger import DecisionLog, Ledger
from friday.paths import Paths
from friday.registry import Registry
from friday.router import Router, http_client
from friday.schemas import GoNoGo
from friday.util import read_json, read_yaml


class GateZeroMissing(RuntimeError):
    pass


def load_dotenv_if_present(root: Path) -> None:
    env = root / ".env"
    if env.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(env, override=False)
        except ImportError:
            pass


def check_gate_zero(paths: Paths) -> dict[str, Any]:
    if not paths.go_nogo.exists():
        raise GateZeroMissing(
            "gate zero missing: state/go_nogo.yaml must record who confirmed (confirmed_by), when (confirmed_at) "
            "and the exact question asked (question) before any live call. Record it with "
            "`python -m friday gatezero --confirmed-by NAME --question \"...\"`.")
    data = read_yaml(paths.go_nogo) or {}
    GoNoGo.model_validate(data)
    return data


@dataclass
class Runtime:
    cfg: Config
    ledger: Ledger
    decisions: DecisionLog
    gov: Governor
    registry: Registry

    @classmethod
    def load(cls, root: Path | None = None) -> "Runtime":
        paths = Paths.discover(root)
        load_dotenv_if_present(paths.root)
        cfg = Config.load(paths)
        ledger = Ledger(paths.ledger)
        return cls(cfg, ledger, DecisionLog(paths.decisions), Governor(cfg, ledger), Registry(paths.prompts))

    @property
    def paths(self) -> Paths:
        return self.cfg.paths

    def available_models(self) -> list[str] | None:
        doc = read_json(self.paths.state / "doctor.json", None)
        return doc.get("models_available") if doc else None

    def seats(self, available: list[str] | None = None) -> dict[str, Seat]:
        avail = available if available is not None else self.available_models()
        ids = {m["id"] for m in self.cfg.models["models"]}
        return Resolver(self.cfg, [m for m in avail if m in ids] if avail else None).resolve()

    def router(self, *, transport: httpx.BaseTransport | None = None, base_url: str | None = None,
               api_key: str | None = None, local_estimate: bool = False, require_gate_zero: bool = True,
               seats: dict[str, Seat] | None = None, backoff: list[float] | None = None) -> Router:
        if require_gate_zero:
            check_gate_zero(self.paths)

        def live_check() -> None:
            if require_gate_zero:
                check_gate_zero(self.paths)
            self.gov.require_live_allowed(local_estimate)

        self.ledger.recover_crashes(float(self.cfg.pipeline["timeouts_s"]["a6c"]) * 2)
        client = http_client(self.cfg, transport=transport, base_url=base_url, api_key=api_key)
        return Router(self.cfg, self.ledger, self.gov, self.registry, client, seats or self.seats(),
                      backoff=backoff, live_check=live_check)


def key_present() -> bool:
    return bool(os.environ.get("LITELLM_API_KEY"))
