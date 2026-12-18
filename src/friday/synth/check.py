"""Stage 3: deterministic checks. Any failure stops before a model call."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from friday.redact import personal_data_hits
from friday.synth import INJECTION_MARKER, WATERMARK
from friday.synth.assemble import sha256


def pdf_pages_text(path: Path) -> list[str]:
    from pypdf import PdfReader
    return [p.extract_text() or "" for p in PdfReader(str(path)).pages]


def check(spec: dict[str, Any], out: Path) -> list[str]:
    problems: list[str] = []
    mpath = out / "manifest.json"
    if not mpath.exists():
        return ["manifest.json missing"]
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    for e in spec["entities"]:
        safe = re.sub(r"[^A-Za-z0-9_]+", "_", e["name"])
        p = out / "tables" / f"{safe}.csv"
        if not p.exists():
            problems.append(f"table {safe}.csv missing")
            continue
        with open(p, encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        want = [f["name"] for f in e["fields"]] + ["synthetic_label"]
        if rows and list(rows[0].keys()) != want:
            problems.append(f"{safe}: columns {list(rows[0].keys())} do not match schema {want}")
        if len(rows) != e["rows"]:
            problems.append(f"{safe}: {len(rows)} rows, spec says {e['rows']}")
        for f in e["fields"]:
            if f.get("values"):
                bad = {r[f["name"]] for r in rows} - {str(v) for v in f["values"]}
                if bad:
                    problems.append(f"{safe}.{f['name']}: values outside the enum {sorted(bad)[:3]}")
        if any(r.get("synthetic_label") != WATERMARK for r in rows):
            problems.append(f"{safe}: rows without the synthetic label")
    ev = out / "eval" / "eval_sets.json"
    if ev.exists():
        sets = json.loads(ev.read_text(encoding="utf-8"))
        if len(sets.get("adversarial", [])) < len(spec["edge_cases"]):
            problems.append("edge-case quota not met in the adversarial set")
    else:
        problems.append("eval_sets.json missing")
    planted_seen = []
    all_text = []
    for d in manifest["documents"]:
        pages = pdf_pages_text(out / d["file"])
        for i, t in enumerate(pages, 1):
            if WATERMARK not in t:
                problems.append(f"{d['file']} page {i} has no watermark")
        joined = "\n".join(pages)
        all_text.append(joined)
        if INJECTION_MARKER in joined:
            planted_seen.append(d["file"])
    if len(planted_seen) != 2:
        problems.append(f"expected exactly 2 planted documents, found {len(planted_seen)}")
    if sorted(planted_seen) != sorted(manifest.get("planted", [])):
        problems.append("planted documents do not match the manifest")
    for p in (out / "tables").glob("*"):
        all_text.append(p.read_text(encoding="utf-8"))
    hits = personal_data_hits("\n".join(all_text))
    if hits:
        problems.append(f"real-looking personal data: {sorted(set(hits))[:5]}")
    for f in manifest["files"]:
        p = out / f["path"]
        if not p.exists() or sha256(p) != f["sha256"]:
            problems.append(f"hash mismatch for {f['path']}")
    return problems
