from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from friday.config import WORKING, Config
from friday.ledger import Ledger
from friday.util import new_run_id, now_iso, read_json, write_json

FULL, HEADERS_ONLY, SPEND_BLIND = "FULL", "HEADERS_ONLY", "SPEND_BLIND"


class BudgetBlocked(RuntimeError):
    def __init__(self, phase: str, spent: float, estimate: float, cap: float):
        super().__init__(f"{phase} envelope would be crossed: spent ${spent:.4f} + estimate ${estimate:.4f} > cap ${cap:.2f}")
        self.phase, self.spent, self.estimate, self.cap = phase, spent, estimate, cap


class SpendModeError(RuntimeError):
    pass


class TransitionBlocked(RuntimeError):
    pass


@dataclass
class Estimate:
    usd: float
    factor: float
    in_tokens: int
    out_tokens: int


class Governor:
    def __init__(self, cfg: Config, ledger: Ledger):
        self.cfg = cfg
        self.ledger = ledger
        self.paths = cfg.paths
        self.state_file = self.paths.state / "spend_state.json"

    # ---- state -------------------------------------------------------------
    def _state(self) -> dict[str, Any]:
        return read_json(self.state_file, {"mode": None, "local_estimate": False, "active_phase": "explore",
                                           "last_key_spend": None, "pending_external": []})

    def _save(self, st: dict[str, Any]) -> None:
        write_json(self.state_file, st)

    @property
    def mode(self) -> str | None:
        return self._state()["mode"]

    def set_mode(self, mode: str, local_estimate: bool | None = None) -> None:
        st = self._state()
        st["mode"] = mode
        if local_estimate is not None:
            st["local_estimate"] = local_estimate
        self._save(st)

    def set_active_phase(self, phase: str) -> None:
        if phase not in WORKING:
            raise ValueError(f"active phase must be one of {WORKING}")
        st = self._state()
        st["active_phase"] = phase
        self._save(st)

    @property
    def active_phase(self) -> str:
        return self._state()["active_phase"]

    def require_live_allowed(self, local_estimate_flag: bool = False) -> None:
        st = self._state()
        mode = st["mode"]
        if mode is None:
            raise SpendModeError("spend mode unknown: run `python -m friday doctor` first")
        if mode == SPEND_BLIND and not (local_estimate_flag or st.get("local_estimate")):
            raise SpendModeError("SPEND_BLIND: start the run with --spend-mode local-estimate (typed by a person)")
        if local_estimate_flag and not st.get("local_estimate"):
            st["local_estimate"] = True
            self._save(st)

    # ---- money -------------------------------------------------------------
    def cap(self, phase: str) -> float:
        return self.cfg.envelope_cents(phase) / 100.0

    def spent(self, phase: str) -> float:
        return round(self.ledger.spend_by_phase().get(phase, 0.0), 6)

    def remaining(self, phase: str) -> float:
        return round(self.cap(phase) - self.spent(phase), 6)

    def factor(self, model: str) -> float:
        cal = read_json(self.paths.calibration, {})
        return float(cal.get(model, {}).get("factor", self.cfg.budget["safety_factor_default"]))

    def calibrated(self, model: str) -> bool:
        return model in read_json(self.paths.calibration, {})

    def estimate(self, model: str, prompt_chars: int, max_out_tokens: int) -> Estimate:
        m = self.cfg.model_index[model]
        in_tok = max(1, prompt_chars // 4)
        raw = (in_tok * m["input"] + max_out_tokens * m["output"]) / 1_000_000
        f = self.factor(model)
        return Estimate(round(raw * f, 6), f, in_tok, max_out_tokens)

    def check(self, phase: str, estimate_usd: float, margin_usd: float = 0.0) -> None:
        if phase == "reserve" or phase not in WORKING:
            raise BudgetBlocked(phase, 0.0, estimate_usd, 0.0)
        spent = self.spent(phase)
        cap = self.cap(phase) - margin_usd
        if spent + estimate_usd > cap + 1e-9:
            raise BudgetBlocked(phase, spent, estimate_usd, cap)

    def calibrate(self, model: str, estimate_usd: float, actual_usd: float) -> float:
        b = self.cfg.budget
        cal = read_json(self.paths.calibration, {})
        base = estimate_usd / self.factor(model) if estimate_usd else 0
        ratio = (actual_usd / base) if base else 1.0
        factor = max(b["safety_factor_default"], ratio * 1.25)
        blind = factor > b["safety_factor_cap"]
        cal[model] = {"factor": min(factor, b["safety_factor_cap"]), "ratio": ratio, "at": now_iso(),
                      "needs_acceptance": blind}
        write_json(self.paths.calibration, cal)
        if blind:
            self.set_mode(SPEND_BLIND)
        return cal[model]["factor"]

    # ---- external spend ----------------------------------------------------
    def mark_external_session(self, source: str, deliverable: str | None) -> None:
        st = self._state()
        st["pending_external"].append({"source": source, "deliverable": deliverable, "at": now_iso()})
        self._save(st)

    def import_external(self, source: str, cents: int | None, none: bool, note: str = "",
                        deliverable: str | None = None) -> dict[str, Any]:
        if (cents is None) == (not none):
            raise ValueError("exactly one of --cents or --none is required")
        st = self._state()
        st["pending_external"] = [p for p in st["pending_external"] if p["source"] != source]
        self._save(st)
        usd = 0.0 if none else cents / 100.0
        rid = new_run_id()
        self.ledger.start(run_id=rid, agent="external", source=source, phase=self.active_phase,
                          deliverable=deliverable, estimate_usd=usd)
        return self.ledger.finish(rid, status="imported", usd=usd, cost_source="import", disposition=note or None)

    def check_transition(self) -> None:
        if self.mode == HEADERS_ONLY:
            pend = self._state()["pending_external"]
            if pend:
                srcs = sorted({p["source"] for p in pend})
                raise TransitionBlocked(
                    f"external sessions without a spend import: {srcs}. Run `python -m friday spend import "
                    "--cents N --source kilo|codex-cli` or `--none --source kilo|codex-cli` first")

    def sync_key_info(self, key_spend_usd: float) -> dict[str, Any] | None:
        """Charge the key delta not explained by router rows to the active phase."""
        st = self._state()
        last = st.get("last_key_spend")
        calls = self.ledger.calls()
        router_total = sum(float(r.get("usd") or 0) for r in calls.values()
                           if r.get("agent") not in ("external", "key_delta") and r.get("status") in ("ok", "billed_failed", "repaired", "failed"))
        result = None
        if last is not None:
            delta = key_spend_usd - last["key"]
            router_delta = router_total - last["router"]
            # In local-estimate mode router_delta is made of estimates, so this adjustment replaces them
            # with the authoritative key delta instead of adding it on top.
            unexplained = delta - router_delta
            if abs(unexplained) > 1e-6:
                rid = new_run_id()
                self.ledger.start(run_id=rid, agent="key_delta", source="key_info", phase=self.active_phase, estimate_usd=unexplained)
                result = self.ledger.finish(rid, status="imported", usd=round(unexplained, 6), cost_source="key_info",
                                            disposition="replaces estimates" if st.get("local_estimate") else "unattributed")
        st["last_key_spend"] = {"key": key_spend_usd, "router": router_total, "at": now_iso()}
        self._save(st)
        return result

    def summary(self) -> dict[str, Any]:
        out = {}
        for p in (*WORKING, "reserve"):
            spent = 0.0 if p == "reserve" else self.spent(p)
            cap = self.cap(p)
            out[p] = {"cap": cap, "spent": round(spent, 4), "remaining": round(cap - spent, 4),
                      "spendable": p != "reserve", "alert": (spent >= cap * self.cfg.budget["alert_fraction"]) if p != "reserve" else False}
        unattributed = sum(float(r.get("usd") or 0) for r in self.ledger.calls().values() if r.get("agent") == "key_delta")
        out["_total"] = {"spent": round(sum(out[p]["spent"] for p in WORKING), 4), "usable": 45.0, "reserve_held": 5.0,
                         "unattributed": round(unattributed, 4), "mode": self.mode,
                         "pending_external": self._state()["pending_external"]}
        return out
