"""Stage 4 plus orchestration: generate -> assemble -> check -> one LLM validation, one regeneration, then stop."""
from __future__ import annotations

import json
import random
import shutil
from pathlib import Path
from typing import Any, Callable

from friday.synth.assemble import assemble
from friday.synth.check import check, pdf_pages_text
from friday.synth.generate import safe, write_tables


class SynthStop(RuntimeError):
    pass


def build(spec: dict[str, Any], out: Path) -> dict[str, Any]:
    if out.exists():
        shutil.rmtree(out)
    rows = write_tables(spec, out)
    return assemble(spec, rows, out)


def validator_inputs(spec: dict[str, Any], out: Path) -> dict[str, str]:
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    r = random.Random(spec["seed"])
    sample = {}
    for name in manifest["entities"]:
        p = out / "tables" / f"{safe(name)}.json"
        rows = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        sample[name] = [rows[i] for i in sorted(r.sample(range(len(rows)), min(4, len(rows))))]
    docs = manifest["documents"][:3]
    pdf_text = "\n\n".join(f"--- {d['file']} ---\n" + "\n".join(pdf_pages_text(out / d["file"]))[:2500] for d in docs)
    return {"synth_spec": json.dumps({k: v for k, v in spec.items() if k != "api_contracts"}, indent=1),
            "manifest": json.dumps({k: manifest[k] for k in ("seed", "documents", "planted", "entities")}, indent=1),
            "data_card": (out / "data_card.md").read_text(encoding="utf-8"),
            "sample_rows": json.dumps(sample, indent=1), "pdf_text": pdf_text}


def run(spec: dict[str, Any], out: Path, validate: Callable[[dict[str, str]], dict[str, Any]],
        on_event: Callable[[str, Any], None] = lambda *_: None) -> dict[str, Any]:
    """validate() is the A6b model call; it returns the parsed verdict and cannot write files."""
    attempt = 0
    current = dict(spec)
    while True:
        attempt += 1
        manifest = build(current, out)
        problems = check(current, out)
        on_event("check", problems)
        if problems:
            raise SynthStop("deterministic checks failed before any model call: " + "; ".join(problems))
        before = sorted(p.as_posix() for p in out.rglob("*"))
        verdict = validate(validator_inputs(current, out))
        after = sorted(p.as_posix() for p in out.rglob("*"))
        if before != after:
            raise SynthStop("validator changed the data pack; it may not write files")
        on_event("verdict", verdict)
        if verdict.get("verdict") == "pass":
            return {"spec": current, "manifest": manifest, "verdict": verdict, "attempts": attempt}
        if attempt >= 2:
            raise SynthStop(f"validator failed the pack twice: {verdict.get('notes', '')}")
        if verdict.get("issue_kind") == "sampling":
            current = {**current, "seed": current["seed"] + 1}
        else:
            current = {**current, "documents": current["documents"] + 1,
                       "entities": [{**e, "rows": min(5000, e["rows"] + max(1, e["rows"] // 5))}
                                    for e in current["entities"]]}
