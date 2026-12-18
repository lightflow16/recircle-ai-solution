"""Workbook harness requirements with no agent behind them: init, prompt show, save, log import, req export."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

from friday.blackboard import DeliverableStore
from friday.config import Config
from friday.ledger import Ledger
from friday.paths import Paths
from friday.registry import PLACEHOLDER, Registry
from friday.util import new_run_id, read_json, write_text

TOOLS = ["kilo", "codex-cli", "gemini-cli", "anythingllm", "dyad", "ai-genie", "other"]
SPEND_TOOLS = {"kilo", "codex-cli"}

READ_PATHS = {
    "case_lock": ["context/case_locks.yaml"],
    "case_slice": ["context/cases/<case_id>.md"],
    "d_spec": ["context/d_specs/<Wn>.md"],
    "upstream_summary": ["context/summaries/<upstream Wn>.md"],
    "upstream_full": ["deliverables/<frozen upstream Wn>.md"],
    "stakeholders": ["context/stakeholders.json"],
    "baseline": ["context/artifacts/A1b.json", "context/artifacts/A2a.json", "context/artifacts/A2b.json", "context/artifacts/A2c.json"],
    "numbers": ["context/artifacts/numbers.json"],
    "personas": ["context/artifacts/A2a.json"],
    "interviews": ["context/artifacts/A2b.json"],
    "options": ["context/artifacts/A3.json"],
    "design": ["context/artifacts/A6a.json"],
    "current_text": ["deliverables/versions/<Wn>/v<latest>.md"],
    "v3_instructions": ["quality_bar.md"],
    "evidence_table": ["evidence/d5_evidence_table.json"],
    "d4_evidence": ["deliverables/W4_POC_validation_evidence.md"],
    "schedule": ["config/stage_contract.yaml"],
    "d1_problem": ["deliverables/W1_Problem_and_success_snapshot.md"],
    "d1_use_case": ["deliverables/W1_Problem_and_success_snapshot.md"],
    "d2_current_state": ["deliverables/W2_Architecture_options_and_decision.md"],
    "d1_template": ["prompts/STAGE_W1_template.md"],
    "case_title": ["context/case_locks.yaml"],
    "draft": ["deliverables/versions/<Wn>/v<latest>.md"],
}


def init_layout(paths: Paths) -> list[str]:
    created = [p.relative_to(paths.root).as_posix() for p in paths.ensure()]
    for sub in ("cases", "d_specs", "summaries", "artifacts"):
        (paths.context / sub).mkdir(parents=True, exist_ok=True)
    return created


def prompt_show(reg: Registry, ledger: Ledger, paths: Paths, template_id: str | None = None,
                run_id: str | None = None, render: bool = False) -> str:
    if run_id:
        row = ledger.calls().get(run_id) or next((r for k, r in ledger.calls().items() if k.startswith(run_id)), None)
        if not row:
            raise KeyError(f"unknown run {run_id}")
        if not row.get("prompt_path"):
            raise KeyError(f"run {run_id} has no saved prompt")
        return (paths.root / row["prompt_path"]).read_text(encoding="utf-8")
    t = reg.get(template_id)
    if not render:
        return t.path.read_text(encoding="utf-8")
    names = sorted(set(PLACEHOLDER.findall(t.body)))
    ctx = {n: f"(read: {', '.join(READ_PATHS.get(n, ['ask the operator for ' + n]))})" for n in names}
    text = reg.render(t.id, ctx)
    reads = sorted({p for n in names for p in READ_PATHS.get(n, [])})
    footer = ["", "---", "Paths to read (and nothing else; never open inputs_so_far/ yourself):"]
    footer += [f"- {p}" for p in reads] or ["- none"]
    footer += [f"Save the output with: python -m friday save --run <RUN_ID> --file <PATH>", ""]
    return text + "\n".join(footer)


def log_import(cfg: Config, ledger: Ledger, tool: str, prompt_file: Path, response_file: Path | None = None,
               parent: str | None = None, deliverable: str | None = None, governor: Any = None) -> str:
    if tool not in TOOLS:
        raise ValueError(f"--tool must be one of {TOOLS}")
    run_id = new_run_id()
    ev = cfg.paths.evidence / run_id
    ev.mkdir(parents=True, exist_ok=True)
    p_dst = ev / ("imported_prompt" + prompt_file.suffix)
    shutil.copyfile(prompt_file, p_dst)
    r_dst = None
    if response_file:
        r_dst = ev / ("imported_response" + response_file.suffix)
        shutil.copyfile(response_file, r_dst)
    ledger.start(run_id=run_id, parent_run_id=parent, agent=f"external:{tool}", deliverable=deliverable,
                 phase=governor.active_phase if governor else None, source=tool, estimate_usd=0.0,
                 prompt_path=p_dst.relative_to(cfg.paths.root).as_posix(),
                 response_path=r_dst.relative_to(cfg.paths.root).as_posix() if r_dst else None)
    ledger.finish(run_id, status="imported", usd=0.0, cost_source="none", disposition="verbatim import; cost via spend import")
    if governor and tool in SPEND_TOOLS:
        governor.mark_external_session(tool, deliverable)
    return run_id


def save_output(cfg: Config, ledger: Ledger, run_id: str, file: Path) -> dict[str, Any]:
    calls = ledger.calls()
    row = calls.get(run_id) or next((r for k, r in calls.items() if k.startswith(run_id)), None)
    if not row:
        raise KeyError(f"unknown run {run_id}")
    text = file.read_text(encoding="utf-8")
    d = row.get("deliverable")
    if d in cfg.pipeline["deliverables"]:
        store = DeliverableStore(cfg.paths, cfg.pipeline["deliverables"])
        return store.save(d, text, disposition="manual save", run_id=row["run_id"],
                          parent_version=(store.latest(d) or {}).get("version"), note=f"saved from {file.name}")
    ev = cfg.paths.evidence / row["run_id"]
    n = len(list(ev.glob("saved_*"))) + 1
    dst = ev / f"saved_{n}_{file.name}"
    write_text(dst, text)
    return {"path": dst.relative_to(cfg.paths.root).as_posix()}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def req_export(cfg: Config) -> Path:
    import warnings
    import openpyxl
    src = cfg.input_path("accelerator_xlsx")
    if not src.exists():
        raise FileNotFoundError(f"{src} missing")
    before = sha256_file(src)
    dst = cfg.paths.deliverables / "AI_Engineering_Accelerator_Requirements_status.xlsx"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    status = read_json(cfg.paths.state / "req_status.json", {}) or {}
    owners: dict[str, list[str]] = {}
    for agent, row in cfg.req_map["agents"].items():
        for r in row["reqs"]:
            owners.setdefault(r, []).append(agent)
    checks = cfg.req_map.get("checks", {})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(dst)
    ws = next((w for w in wb.worksheets if "Master Requirements" in w.title), None)
    if ws is not None:
        head = [c.value for c in ws[1]]
        ci, cs, co = head.index("ID") + 1, head.index("Status") + 1, head.index("Owner") + 1
        for r in range(2, ws.max_row + 1):
            rid = ws.cell(r, ci).value
            if not rid:
                continue
            st = status.get(rid, {})
            ws.cell(r, cs).value = st.get("status", "Implemented in harness" if rid in checks else "Not started")
            ws.cell(r, co).value = st.get("owner", ", ".join(owners.get(rid, [])) or "Unassigned")
    acc = next((w for w in wb.worksheets if "Acceptance" in w.title), None)
    if acc is not None:
        head = [c.value for c in acc[1]]
        ci, cr = head.index("Requirement") + 1, head.index("Result") + 1
        for r in range(2, acc.max_row + 1):
            rid = acc.cell(r, ci).value
            if rid:
                st = status.get(rid, {})
                acc.cell(r, cr).value = st.get("result", f"check: {checks.get(rid, 'none')}")
    wb.save(dst)
    if sha256_file(src) != before:
        raise RuntimeError("input workbook changed during export")
    return dst
