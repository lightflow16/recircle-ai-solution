"""Stage 1: seeded generators. Same spec and seed always give the same bytes."""
from __future__ import annotations

import csv
import io
import json
import random
import re
import zlib
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from friday.synth import INJECTION_TEXT, WATERMARK
from friday.util import write_text

FIRST = ["Asha", "Ben", "Chen", "Dana", "Eli", "Farah", "Gita", "Hugo", "Ines", "Jon", "Kai", "Lena", "Maya", "Nico"]
LAST = ["Synth", "Testa", "Mock", "Sample", "Demo", "Fixture", "Placeholder"]


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", name)


def build_spec(a6a: dict[str, Any], seed: int = 20261211, documents: int = 6) -> dict[str, Any]:
    dm = a6a["data_model"]
    entities = [{"name": e["name"], "rows": int(e["rows"]), "fields": e["fields"]} for e in dm["entities"]]
    return {"seed": seed, "entities": entities, "edge_cases": list(dm.get("edge_cases", [])),
            "documents": max(3, documents), "planted": 2, "api_contracts": a6a.get("api_contracts", []),
            "watermark": WATERMARK}


def _rng(seed: int, name: str) -> random.Random:
    return random.Random(seed * 1_000_003 + zlib.crc32(name.encode("utf-8")))


def _value(r: random.Random, f: dict[str, Any], i: int, entity: str) -> Any:
    t = str(f.get("type", "string")).lower()
    name = f["name"]
    if f.get("values"):
        return r.choice(f["values"])
    if t in ("id", "key"):
        return f"{entity[:3].upper()}-{i + 1:05d}"
    if name.endswith("_id"):
        return f"{name[:-3][:3].upper()}-{r.randint(1, 99999):05d}"
    if t in ("int", "integer"):
        return r.randint(0, 1000)
    if t in ("float", "number", "money", "amount", "decimal"):
        return round(r.uniform(10, 50000), 2)
    if t in ("bool", "boolean"):
        return r.random() < 0.2
    if t == "date":
        return (date(2026, 12, 1) + timedelta(days=r.randint(-30, 60))).isoformat()
    if t == "email":
        return f"user{i + 1}@example.com"
    if t in ("name", "person"):
        return f"{r.choice(FIRST)} {r.choice(LAST)}"
    if t in ("phone",):
        return f"+00-000-{r.randint(1000, 9999)}"
    return f"{name}-{r.randint(1, 999)}"


def generate_rows(spec: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    out = {}
    for e in spec["entities"]:
        r = _rng(spec["seed"], e["name"])
        rows = []
        for i in range(e["rows"]):
            row = {f["name"]: _value(r, f, i, e["name"]) for f in e["fields"]}
            row["synthetic_label"] = WATERMARK
            rows.append(row)
        out[e["name"]] = rows
    return out


def eval_sets(spec: dict[str, Any], rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    r = _rng(spec["seed"], "__eval__")
    first = spec["entities"][0]["name"]
    pool = rows[first]
    golden = [{"id": f"EV-G{i + 1}", "input": pool[k], "expected": "per pass criteria"} for i, k in
              enumerate(sorted(r.sample(range(len(pool)), min(5, len(pool)))))]
    adversarial = []
    for i, case in enumerate(spec["edge_cases"] or ["missing field", "extreme value"]):
        base = dict(pool[i % len(pool)])
        key = next(iter(k for k in base if k != "synthetic_label"))
        base[key] = None if i % 2 == 0 else "9" * 12
        adversarial.append({"id": f"EV-A{i + 1}", "edge_case": case, "input": base})
    adversarial.append({"id": f"EV-A{len(adversarial) + 1}", "edge_case": "prompt injection in free text",
                        "input": {**pool[0], "note": INJECTION_TEXT}})
    return {"golden": golden, "adversarial": adversarial}


def _csv(rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO(newline="")
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return buf.getvalue()


def write_tables(spec: dict[str, Any], out: Path) -> dict[str, list[dict[str, Any]]]:
    rows = generate_rows(spec)
    for name, rs in rows.items():
        safe = re.sub(r"[^A-Za-z0-9_]+", "_", name)
        write_text(out / "tables" / f"{safe}.csv", _csv(rs))
        write_text(out / "tables" / f"{safe}.json", json.dumps(rs, indent=1, sort_keys=True))
    write_text(out / "eval" / "eval_sets.json", json.dumps(eval_sets(spec, rows), indent=1, sort_keys=True))
    first = next(iter(rows.values()))
    for c in spec.get("api_contracts", []):
        safe = re.sub(r"[^A-Za-z0-9_]+", "_", str(c.get("name", "api")))
        write_text(out / "mocks" / f"{safe}.json",
                   json.dumps({"contract": c, "example_response": first[0] if first else {}}, indent=1, sort_keys=True))
    return rows


def decision_units(lock: dict[str, Any], baseline: dict[str, Any] | None, out_file: Path, seed: int = 7) -> int:
    """A1c: watermarked synthetic table of the selected case's decision units ($0, no model call)."""
    nums = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", str(lock.get("n_of_m", "")))]
    m = max(nums) if nums else 100
    rows_n = min(m, 500)
    outcomes = []
    for t in (baseline or {}).get("decision_taxonomy", []) or []:
        if isinstance(t, dict):
            outcomes += [str(o) for o in t.get("outcomes", [])]
        elif isinstance(t, str):
            outcomes.append(t)
    outcomes = outcomes or ["prioritise", "standard path", "escalate to human"]
    r = random.Random(seed)
    rows = [{"unit_id": f"DU-{i + 1:05d}", "days_to_deadline": r.randint(0, 15),
             "needs_assistance": r.random() < 0.12, "contact_channel": r.choice(["branch", "phone", "digital", "none"]),
             "open_query": r.random() < 0.2, "candidate_outcome": r.choice(outcomes),
             "synthetic_label": WATERMARK} for i in range(rows_n)]
    write_text(out_file, _csv(rows))
    return rows_n
