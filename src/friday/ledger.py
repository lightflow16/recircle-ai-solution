from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from friday.redact import scrub
from friday.util import file_lock, now_iso

GENESIS = "0" * 64

LEDGER_FIELDS = [
    "run_id", "parent_run_id", "agent", "template_id", "template_version", "template_sha256",
    "git_commit", "git_dirty", "deliverable", "phase", "operator",
    "model_requested", "model_returned", "family", "response_id",
    "started_at", "finished_at", "latency_ms",
    "tokens_in", "tokens_out", "tokens_cached", "tokens_reasoning", "tokens_per_s",
    "usd", "cost_source", "estimate_usd", "safety_factor",
    "http_status", "finish_reason", "status", "retries", "schema_ok", "disposition",
    "prompt_path", "response_path", "source", "langfuse_trace_id",
]
STATUSES = {"started", "ok", "billed_failed", "repaired", "refused_budget", "failed", "imported"}


class ChainError(RuntimeError):
    pass


def _canon(row: dict[str, Any]) -> str:
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class ChainLog:
    """Append-only JSONL where every line carries the sha256 of the previous line."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = path.parent / "locks" / (path.name + ".lock")

    def rows(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def _last_hash(self) -> str:
        if not self.path.exists():
            return GENESIS
        last = None
        with open(self.path, "rb") as fh:
            for line in fh:
                if line.strip():
                    last = line.strip()
        return hashlib.sha256(last).hexdigest() if last else GENESIS

    def append(self, row: dict[str, Any]) -> dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with file_lock(self.lock):
            clean = json.loads(scrub(json.dumps(row, ensure_ascii=False)))
            clean["prev_sha256"] = self._last_hash()
            clean.setdefault("logged_at", now_iso())
            line = _canon(clean)
            with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")
        return clean

    def verify(self) -> None:
        prev = GENESIS
        if not self.path.exists():
            return
        with open(self.path, "rb") as fh:
            for i, raw in enumerate(fh, 1):
                raw = raw.strip()
                if not raw:
                    continue
                row = json.loads(raw)
                if row.get("prev_sha256") != prev:
                    raise ChainError(f"chain broken at line {i}")
                prev = hashlib.sha256(raw).hexdigest()


class Ledger(ChainLog):
    def calls(self) -> dict[str, dict[str, Any]]:
        """Fold rows by run_id; later rows update earlier ones."""
        out: dict[str, dict[str, Any]] = {}
        for row in self.rows():
            rid = row.get("run_id")
            if not rid:
                continue
            out.setdefault(rid, {}).update({k: v for k, v in row.items() if v is not None})
        return out

    def start(self, **fields: Any) -> dict[str, Any]:
        row = {k: None for k in LEDGER_FIELDS}
        row.update(fields)
        row["status"] = "started"
        row["started_at"] = row.get("started_at") or now_iso()
        return self.append(row)

    def finish(self, run_id: str, **fields: Any) -> dict[str, Any]:
        if fields.get("status") not in STATUSES:
            raise ValueError(f"bad status {fields.get('status')}")
        row = {"run_id": run_id, **fields}
        row.setdefault("finished_at", now_iso())
        return self.append(row)

    def stale_started(self, timeout_s: float) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        out = []
        for row in self.calls().values():
            if row.get("status") != "started":
                continue
            started = datetime.fromisoformat(row["started_at"])
            if (now - started).total_seconds() > timeout_s:
                out.append(row)
        return out

    def recover_crashes(self, timeout_s: float) -> list[str]:
        """Crash rule: a started row older than the timeout is billed_failed at its estimate."""
        fixed = []
        for row in self.stale_started(timeout_s):
            self.finish(row["run_id"], status="billed_failed", usd=row.get("estimate_usd") or 0.0,
                        cost_source="estimate", finish_reason="crash_recovered")
            fixed.append(row["run_id"])
        return fixed

    def spend_by_phase(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for row in self.calls().values():
            if row.get("status") in ("ok", "billed_failed", "repaired", "imported", "failed") and row.get("usd"):
                totals[row.get("phase") or "unattributed"] = totals.get(row.get("phase") or "unattributed", 0.0) + float(row["usd"])
        return totals


class DecisionLog(ChainLog):
    def record(self, action: str, operator: str | None, reason: str = "", **extra: Any) -> dict[str, Any]:
        return self.append({"decision_id": "DEC-" + now_iso().replace(":", "").replace("-", "")[:15] + "-" + str(len(self.rows()) + 1),
                            "action": action, "operator": operator, "reason": reason, "at": now_iso(), **extra})

    def by_action(self, *actions: str) -> list[dict[str, Any]]:
        return [r for r in self.rows() if r.get("action") in actions]


def git_head(root: Path) -> tuple[str, bool]:
    """Read HEAD from the .git folder without running git (the authoring PC never runs git)."""
    git = root / ".git"
    if not git.is_dir():
        return "none", False
    head = (git / "HEAD").read_text(encoding="utf-8").strip()
    if head.startswith("ref:"):
        ref = git / head.split(" ", 1)[1].strip()
        if ref.exists():
            return ref.read_text(encoding="utf-8").strip(), False
        packed = git / "packed-refs"
        if packed.exists():
            name = head.split(" ", 1)[1].strip()
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.endswith(" " + name):
                    return line.split(" ")[0], False
        return "unborn", False
    return head, False


def iter_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    return ChainLog(path).rows()
