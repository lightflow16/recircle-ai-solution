"""A10 pack: storyline from the model; summary, owner check, trace matrix, privacy scan and manifest from code."""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
from pathlib import Path
from typing import Any

from friday.config import WORKING
from friday.redact import find_secrets, personal_data_hits
from friday.util import read_json, write_text

TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".csv", ".txt", ".yaml", ".yml", ".py", ".js", ".ts", ".html"}


class PrivacyBlocked(RuntimeError):
    def __init__(self, hits: list[str]):
        super().__init__("privacy scan blocked the manifest: " + "; ".join(hits[:10]))
        self.hits = hits


def privacy_scan(roots: list[Path], base: Path) -> list[str]:
    hits = []
    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            rel = p.relative_to(base).as_posix()
            hits += [f"{rel}: secret {h}" for h in find_secrets(text)]
            hits += [f"{rel}: {h}" for h in personal_data_hits(text)]
    return hits


def expected_files(cfg_manifest: dict[str, list[str]]) -> list[str]:
    return [f for group in ("deliverables", "qa_reports", "pack") for f in cfg_manifest[group]]


def check_manifest(root: Path, cfg_manifest: dict[str, list[str]], spend: dict[str, Any] | None = None) -> dict[str, Any]:
    rows, missing = [], []
    for f in expected_files(cfg_manifest):
        if "[date]" in f:
            pat = re.compile("^" + re.escape(Path(f).name).replace(re.escape("[date]"), r"\d{4}-\d{2}-\d{2}") + "$")
            found = sorted(p for p in (root / Path(f).parent).glob("*") if pat.match(p.name)) if (root / Path(f).parent).exists() else []
            present = bool(found)
            actual = found[-1].relative_to(root).as_posix() if found else None
        else:
            present = (root / f).exists()
            actual = f if present else None
        rows.append({"expected": f, "present": present, "actual": actual})
        if not present:
            missing.append(f)
    crossed = []
    for ph in WORKING:
        s = (spend or {}).get(ph)
        if s and s["spent"] > s["cap"] + 1e-9:
            crossed.append(ph)
    if not (root / "poc").exists() or not any((root / "poc").iterdir()):
        missing.append("poc/")
    return {"files": rows, "missing": missing, "envelopes_crossed": crossed, "complete": not missing and not crossed}


def _section_of(text: str, needle: str) -> str | None:
    head = None
    for ln in text.splitlines():
        if ln.startswith("#"):
            head = ln.lstrip("#").strip()
        if needle in ln:
            return head or "(top)"
    return None


def owner_check(requirements: list[dict[str, Any]], frozen: dict[str, str]) -> tuple[str, list[str]]:
    lines = ["# Requirement owner check", "", "| Requirement | Text | Deliverable | Section | Owner status |", "|---|---|---|---|---|"]
    unowned = []
    for r in requirements:
        hit = None
        for d, text in frozen.items():
            sec = _section_of(text, r["id"])
            if sec:
                hit = (d, sec)
                break
        if hit:
            lines.append(f"| {r['id']} | {r['text']} | {hit[0]} | {hit[1]} | evidenced |")
        else:
            unowned.append(r["id"])
            lines.append(f"| {r['id']} | {r['text']} | - | - | NO OWNER (flagged) |")
    lines += ["", f"Unowned requirements: {', '.join(unowned) if unowned else 'none'}", ""]
    return "\n".join(lines), unowned


def trace_matrix(a1b: dict[str, Any], a6a: dict[str, Any] | None, poc: Path, evidence_ids: list[str]) -> list[dict[str, str]]:
    code_tags: dict[str, list[str]] = {}
    test_ids: dict[str, list[str]] = {}
    if poc.exists():
        for p in sorted(poc.rglob("*")):
            if p.is_file() and p.suffix in (".py", ".js", ".ts", ".tsx") and "synthetic" not in p.parts:
                t = p.read_text(encoding="utf-8", errors="replace")
                rel = p.relative_to(poc.parent).as_posix()
                for rid in set(re.findall(r"#\s*(R-\d+)", t)) | set(re.findall(r"//\s*(R-\d+)", t)):
                    code_tags.setdefault(rid, []).append(rel)
                for tid in set(re.findall(r"\b(T-\d+)\b", t)):
                    for rid in set(re.findall(r"R-\d+", t)):
                        test_ids.setdefault(rid, []).append(tid)
    des_for: dict[str, list[str]] = {}
    for c in (a6a or {}).get("design", {}).get("components", []):
        for rid in c.get("reqs", []):
            des_for.setdefault(rid, []).append(c["id"])
    reqs = list(a1b.get("requirements", [])) + [{"id": r["id"], "bn": [], "cap": []} for r in (a6a or {}).get("requirements", [])]
    rows = []
    for r in reqs:
        rid = r["id"]
        rows.append({"business_need": ";".join(r.get("bn", [])), "capability": ";".join(r.get("cap", [])),
                     "requirement": rid, "design": ";".join(des_for.get(rid, [])),
                     "code": ";".join(sorted(set(code_tags.get(rid, [])))), "tests": ";".join(sorted(set(test_ids.get(rid, [])))),
                     "evidence": ";".join(evidence_ids)})
    return rows


def write_trace(rows: list[dict[str, str]], path: Path) -> None:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=["business_need", "capability", "requirement", "design", "code", "tests", "evidence"],
                       lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    write_text(path, buf.getvalue())


def quality_summary(m, open_questions: list[dict[str, Any]], manifest: dict[str, Any] | None) -> str:
    lines = ["# Quality status summary (V3 final cumulative pack mode)", "",
             "| Deliverable | Accepted score | Gate status | Critical / High | Due-now coverage | EQI | Verdict |",
             "|---|---|---|---|---|---|---|"]
    for d in ("D1", "D2", "D3", "D4", "D5"):
        name = m.cfg.deliverable(d)["name"]
        if d == "D4":
            ev = "exempt, evidence present" if m.d4_accepted() else "exempt, evidence MISSING"
            lines.append(f"| D4 {name} | {ev} | exempt | - | - | - | {ev} |")
            continue
        fz = m.store.frozen(d)
        rev = None
        if fz:
            ver = next((v for v in m.store.versions(d) if v["version"] == fz["version"]), None)
            rev = (ver or {}).get("reviews", [None])[-1]
        if not rev:
            lines.append(f"| {d} {name} | not accepted | open | - | - | - | - |")
            continue
        s = rev["summary"]
        lines.append(f"| {d} {name} | {s['overall']} | {'PASS' if rev['passed'] else 'FAIL'} | "
                     f"{s.get('open_critical', 0)} / {s.get('open_high', 0)} | "
                     f"Critical {s.get('due_now_critical_pct')}% / Essential {s.get('due_now_essential_pct')}% | "
                     f"{s.get('eqi')} | {s['verdict']} |")
    lines += ["", "## Open questions", "", "| Id | Topic | Owner | Status | Working assumption |", "|---|---|---|---|---|"]
    lines += [f"| {q['id']} | {q['topic']} | {q['owner_role']} | {q['status']} | ASSUMPTION: {q['working_assumption']} |"
              for q in open_questions] or ["| - | none | - | - | - |"]
    if manifest:
        lines += ["", "## Submission manifest", "", "| Expected file | Present |", "|---|---|"]
        lines += [f"| {r['expected']} | {'yes: ' + r['actual'] if r['present'] else 'MISSING'} |" for r in manifest["files"]]
        if manifest["envelopes_crossed"]:
            lines.append(f"\nEnvelopes crossed: {', '.join(manifest['envelopes_crossed'])}")
    return "\n".join(lines) + "\n"


def build_pack(m, storyline: bool = True) -> dict[str, Any]:
    """m is a Machine. Requires frozen D5."""
    if not m.frozen("D5"):
        from friday.machine import SequenceError
        raise SequenceError("A10 refuses to start: D5 is not frozen")
    root = m.paths.root
    a1b = m._artifact("A1b") or {}
    a6a = m._artifact("A6a")
    frozen = {d: m.store.canonical_path(d).read_text(encoding="utf-8") for d in ("D1", "D2", "D3", "D4", "D5")
              if m.store.canonical_path(d).exists()}
    ev_ids = [f"EV-{i + 1}" for i, _ in enumerate(sorted((root / "evidence").glob("poc_*/test_report.json")))] or ["EV-1"]
    rows = trace_matrix(a1b, a6a, m.paths.poc, ev_ids)
    write_trace(rows, root / "evidence" / "trace_matrix.csv")
    owner_md, unowned = owner_check(a1b.get("requirements", []), {d: t for d, t in frozen.items() if d != "D4"})
    write_text(root / "deliverables" / "Requirement_Owner_Check.md", owner_md)
    shutil.copy2(m.paths.ledger, root / "evidence" / "ledger_export.jsonl") if m.paths.ledger.exists() else \
        write_text(root / "evidence" / "ledger_export.jsonl", "")
    shutil.copy2(m.paths.decisions, root / "evidence" / "decision_log_export.jsonl") if m.paths.decisions.exists() else \
        write_text(root / "evidence" / "decision_log_export.jsonl", "")
    lock = m.lock()
    if storyline and not (root / "deliverables" / "Demo_Storyline.md").exists():
        reviews = {}
        for d in ("D1", "D2", "D3", "D5"):
            rev = m.latest_review(d)
            reviews[d] = rev["summary"] if rev else None
        inputs = "\n\n".join(f"===== {d} =====\n{t}" for d, t in frozen.items())
        inputs += "\n\n===== accepted review summaries =====\n" + json.dumps(reviews, indent=1)
        inputs += "\n\n===== trace matrix =====\n" + (root / "evidence" / "trace_matrix.csv").read_text(encoding="utf-8")[:4000]
        r = m._call("A10", {"pack_inputs": inputs}, deliverable="Submission", phase="validate", max_out=m.caps["draft"])
        write_text(root / "deliverables" / "Demo_Storyline.md", r.text)
    write_text(root / "deliverables" / "Quality_Status_Summary.md", quality_summary(m, lock.get("open_questions", []), None))
    hits = privacy_scan([root / "deliverables", root / "evidence"], root)
    if hits:
        raise PrivacyBlocked(hits)
    manifest = check_manifest(root, m.cfg.pipeline["manifest"], m.gov.summary())
    write_text(root / "deliverables" / "Quality_Status_Summary.md", quality_summary(m, lock.get("open_questions", []), manifest))
    return {"manifest": manifest, "unowned": unowned, "trace_rows": len(rows)}
