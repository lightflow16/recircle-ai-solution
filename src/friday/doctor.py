"""friday doctor and friday smoke."""
from __future__ import annotations

import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
from typing import Any

import httpx

from friday.families import FamilyError
from friday.governor import FULL, HEADERS_ONLY, SPEND_BLIND
from friday.registry import RegistryError
from friday.runtime import GateZeroMissing, Runtime, check_gate_zero
from friday.util import now_iso, write_json

KILO_IDS = ("kilocode.kilo-code", "kilocode.kilo-code-nightly")


def _version(cmd: list[str]) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=20)
        return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr) else "present"
    except Exception:
        return "present (version check failed)"


def tools() -> dict[str, Any]:
    res: dict[str, Any] = {"python": platform.python_version(), "python_ok": sys.version_info >= (3, 11),
                           "git": _version(["git", "--version"]), "node": _version(["node", "--version"]),
                           "npm": _version(["npm", "--version"])}
    code = shutil.which("code")
    if code:
        try:
            out = subprocess.run([code, "--list-extensions"], capture_output=True, text=True, timeout=60).stdout
            exts = [e.strip().lower() for e in out.splitlines()]
            res["vscode"] = "present"
            res["kilo"] = next((e for e in exts if e in KILO_IDS or "kilo" in e), None) or "not installed"
        except Exception:
            res["vscode"], res["kilo"] = "present (extension list failed)", "unknown"
    else:
        res["vscode"], res["kilo"] = "not on PATH", "unknown"
    return res


def langfuse_status() -> str:
    pk, sk, host = (os.environ.get(k) for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST"))
    if not (pk and sk and host):
        return "off"
    try:
        r = httpx.get(host.rstrip("/") + "/api/public/health", timeout=2.0)
        return "on" if r.status_code < 500 else "unreachable"
    except Exception:
        return "unreachable"


def decide_mode(cost_header: bool, key_info_status: int | None) -> str:
    if cost_header and key_info_status == 200:
        return FULL
    if cost_header:
        return HEADERS_ONLY
    return SPEND_BLIND


def run_doctor(rt: Runtime, *, transport: httpx.BaseTransport | None = None, base_url: str | None = None,
               api_key: str | None = None, probe_call: bool = True, authoring: bool | None = None) -> tuple[int, dict[str, Any]]:
    rep: dict[str, Any] = {"at": now_iso(), "problems": [], "warnings": []}
    cfg = rt.cfg
    key = api_key if api_key is not None else os.environ.get("LITELLM_API_KEY", "")
    rep["key"] = "present" if key else "missing"
    if key and not key.startswith("sk-"):
        rep["warnings"].append("LITELLM_API_KEY does not start with sk- (warning only)")
    try:
        rt.registry.check_agents()
        rt.registry.check_eligibility()
        rep["prompts"] = len(rt.registry.templates)
    except RegistryError as e:
        rep["problems"].append(str(e))
    rep["envelopes_cents"] = {k: v["cents"] for k, v in cfg.budget["envelopes"].items()}
    rep["weights_ok"] = True
    v3 = cfg.input_path("v3_instructions")
    if v3.exists():
        text = v3.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"V\d+(\.\d+)?", text[:2000])
        rep["v3"] = {"sha256": hashlib.sha256(v3.read_bytes()).hexdigest()[:16], "version": m.group(0) if m else "unknown"}
    else:
        rep["warnings"].append(f"V3 instructions missing at {v3}")
    for k in ("workbook_html", "selection_brief", "accelerator_xlsx"):
        if not cfg.input_path(k).exists():
            rep["warnings"].append(f"input missing: {cfg.pipeline['inputs'][k]}")
    rep["tools"] = tools()
    if not rep["tools"]["git"]:
        rep["problems"].append("git is not on PATH")
    if not rep["tools"]["python_ok"]:
        rep["problems"].append("Python 3.11 or later is required")
    if rep["tools"]["vscode"] != "present" or rep["tools"]["kilo"] in ("not installed", "unknown"):
        note = "not present on authoring PC (expected)" if authoring else "VS Code or Kilo not found"
        (rep["warnings"]).append(f"VS Code/Kilo: {note}")
    rep["langfuse"] = langfuse_status()
    models_available, key_info, cost_header = None, None, False
    if key:
        from friday.router import http_client
        client = http_client(cfg, transport=transport, base_url=base_url, api_key=key)
        try:
            r = client.get("/v1/models", timeout=15)
            rep["models_status"] = r.status_code
            if r.status_code == 200:
                models_available = [m["id"] for m in r.json().get("data", [])]
        except httpx.HTTPError as e:
            rep["problems"].append(f"/v1/models unreachable: {e}")
        for path, keyname in (("/key/info", "key_info_status"), ("/openapi.json", "openapi_status"),
                              ("/spend/logs", "spend_logs_status")):
            try:
                rep[keyname] = client.get(path, timeout=15).status_code
            except httpx.HTTPError:
                rep[keyname] = None
        key_info = rep.get("key_info_status")
    rep["models_available"] = models_available
    try:
        seats = rt.seats(models_available)
        rep["families"] = {r: {"model": s.model, "family": s.family, "alternate": s.alternate, "reason": s.reason}
                           for r, s in sorted(seats.items())}
    except FamilyError as e:
        rep["problems"].append(f"family table cannot be resolved: {e}")
        seats = None
    if key and seats and probe_call:
        try:
            check_gate_zero(rt.paths)
            model = seats["A1a"].model
            r = client.post("/v1/chat/completions", json={"model": model, "max_tokens": 4,
                                   "messages": [{"role": "user", "content": "Reply OK"}], "metadata": {"friday_agent": "smoke"}})
            cost_header = r.headers.get("x-litellm-response-cost") is not None
            usd = float(r.headers.get("x-litellm-response-cost") or 0)
            rid = __import__("friday.util", fromlist=["new_run_id"]).new_run_id()
            rt.ledger.start(run_id=rid, agent="doctor_probe", phase="explore", model_requested=model, source="router",
                            estimate_usd=0.0001, family=cfg.model_index[model]["family"])
            rt.ledger.finish(rid, status="ok" if r.status_code == 200 else "failed", usd=usd,
                             cost_source="header" if cost_header else "none", http_status=r.status_code)
            rep["probe"] = {"status": r.status_code, "cost_header": cost_header}
        except GateZeroMissing:
            rep["warnings"].append("probe call skipped: gate zero missing (spend mode from previous smoke if any)")
            cost_header = bool((rt.gov._state() or {}).get("last_cost_header"))
        except httpx.HTTPError as e:
            rep["problems"].append(f"probe call failed: {e}")
    if key:
        mode = decide_mode(cost_header, key_info)
        rt.gov.set_mode(mode)
        rep["spend_mode"] = mode
        if mode == HEADERS_ONLY:
            rep["warnings"].append("HEADERS_ONLY: Kilo/Codex spend is unseen; `spend import` is required before each transition")
    else:
        rep["spend_mode"] = "NO_KEY"
    write_json(rt.paths.state / "doctor.json", rep)
    if rep["problems"]:
        code = 1
    elif rep["spend_mode"] in (FULL, HEADERS_ONLY):
        code = 0
    elif rep["spend_mode"] == SPEND_BLIND:
        code = 3
    else:
        code = 2
    return code, rep


def run_smoke(rt: Runtime, *, transport: httpx.BaseTransport | None = None, base_url: str | None = None,
              api_key: str | None = None) -> dict[str, Any]:
    key = api_key if api_key is not None else os.environ.get("LITELLM_API_KEY", "")
    if not key:
        return {"skipped": "no LITELLM_API_KEY: smoke does nothing"}
    router = rt.router(transport=transport, base_url=base_url, api_key=key, backoff=[0, 0])
    out: dict[str, Any] = {}
    avail = rt.available_models()
    for m in [x["id"] for x in rt.cfg.models["models"]]:
        if avail is not None and m not in avail:
            out[m] = "not offered by /models"
            continue
        try:
            res = router.call("smoke", {}, deliverable=None, phase="explore", max_out=8, model=m, template_id="SMOKE-001",
                              preamble=False, repair=False)
            row = rt.ledger.calls()[res.run_id]
            if row.get("cost_source") == "header":
                f = rt.gov.calibrate(m, row["estimate_usd"], res.usd)
                out[m] = {"usd": res.usd, "factor": f}
            else:
                out[m] = {"usd": res.usd, "factor": "uncalibrated (no cost header)"}
        except Exception as e:  # noqa: BLE001 - one bad model must not stop calibration of the rest
            out[m] = f"failed: {type(e).__name__}: {e}"[:200]
    st = rt.gov._state()
    st["last_cost_header"] = any(isinstance(v, dict) and isinstance(v.get("factor"), float) for v in out.values())
    rt.gov._save(st)
    return out
