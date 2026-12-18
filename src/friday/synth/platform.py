"""Postgres + pgvector data platform (REQ-048 / REQ-049).

Live PostgreSQL + pgvector is required via FRIDAY_POSTGRES_DSN.
File artifacts under platform/ are the audit trail only.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import shutil
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from friday.synth import WATERMARK
from friday.synth import live_pg
from friday.synth.generate import _csv, _rng, safe
from friday.util import write_text

INGEST_MODES = (
    {"id": "sample_1m", "label": "1-month sample", "purpose": "EDA and first-look profiling",
     "row_fraction": 0.25, "batches": 1},
    {"id": "historic_1y", "label": "1-year historic", "purpose": "Deep EDA, ML features, AI configuration",
     "row_fraction": 1.0, "batches": 4},
    {"id": "microbatch_nrt", "label": "Near-real-time micro-batch", "purpose": "Continuous feed as small batches",
     "row_fraction": 0.1, "batches": 3},
)

RETURNS_ASSETS = (
    {"id": "KA-RET-POLICY", "title": "Return policy handbook", "formats": ["pdf", "email"],
     "vectorise": True, "why": "Policy text grounds return eligibility decisions"},
    {"id": "KA-RET-INVOICE-BANDS", "title": "Invoice-value return segregation table", "formats": ["csv", "pdf"],
     "vectorise": True, "why": "Cost bands drive process path by invoice value"},
    {"id": "KA-RET-RL-CONTRACT", "title": "Reverse-logistics carrier contracts", "formats": ["pdf", "email"],
     "vectorise": True, "why": "Contract terms constrain pickup windows and SLAs"},
    {"id": "KA-RET-SHIP-INS", "title": "Insurance for reverse shipment", "formats": ["pdf", "email"],
     "vectorise": True, "why": "Coverage rules for goods in reverse transit"},
    {"id": "KA-RET-LOSS-INS", "title": "Insurance for post-return losses", "formats": ["pdf", "video_transcript"],
     "vectorise": True, "why": "Discounted resale, repair, and write-off loss cover"},
)

VOICE_ASSET = {
    "id": "KA-VOICE-INBOX", "title": "Customer voice messages", "formats": ["audio", "transcript"],
    "vectorise": True, "why": "Uploaded voice notes are transcribed then stored for retrieval",
}

EMBED_DIM = 32


def _batch_id(seed: int, mode: str, n: int) -> str:
    digest = hashlib.sha1(f"{seed}:{mode}:{n}".encode("utf-8")).hexdigest()[:10].upper()
    return f"B-{mode[:3].upper()}-{n:03d}-{digest}"


def identify_knowledge_assets(context: str, a6a: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Agent-side identification: cue match plus always-on returns/voice demonstration set."""
    text = (context or "").lower()
    design = json.dumps((a6a or {}).get("design") or {}, ensure_ascii=True).lower()
    blob = f"{text}\n{design}"
    queue: list[dict[str, Any]] = []
    returns_hit = bool(re.search(r"\breturns?\b|\breverse.?logistics\b|\bRMA\b", blob, re.I))
    voice_hit = bool(re.search(r"\bvoice\b|\btranscript\b|\baudio\b|\bspeech\b", blob, re.I))
    for asset in RETURNS_ASSETS:
        queue.append({
            **asset,
            "status": "queued",
            "trigger": "case_cue" if returns_hit else "demo_catalogue",
            "source": "agent_identify",
        })
    queue.append({
        **VOICE_ASSET,
        "status": "queued",
        "trigger": "case_cue" if voice_hit else "demo_catalogue",
        "source": "agent_identify",
    })
    for edge in ((a6a or {}).get("data_model") or {}).get("edge_cases") or []:
        slug = safe(str(edge))[:40]
        if not slug:
            continue
        queue.append({
            "id": f"KA-EDGE-{slug.upper()}",
            "title": f"Edge-case briefing: {edge}",
            "formats": ["pdf"],
            "vectorise": True,
            "why": "Edge case named in the A6a data model",
            "status": "queued",
            "trigger": "a6a_edge",
            "source": "agent_identify",
        })
    return queue


def ddl_sql() -> str:
    return "\n".join([
        "-- Friday synthetic data platform. Apply on Postgres 16+ with CREATE EXTENSION vector;",
        f"-- {WATERMARK}",
        "CREATE EXTENSION IF NOT EXISTS vector;",
        "",
        "CREATE SCHEMA IF NOT EXISTS staging;",
        "CREATE SCHEMA IF NOT EXISTS enriched;",
        "CREATE SCHEMA IF NOT EXISTS vectors;",
        "",
        "CREATE TABLE IF NOT EXISTS staging.batch_registry (",
        "  batch_id        text PRIMARY KEY,",
        "  ingest_mode     text NOT NULL CHECK (ingest_mode IN ('sample_1m','historic_1y','microbatch_nrt')),",
        "  source_uri      text NOT NULL,",
        "  loaded_at       timestamptz NOT NULL DEFAULT now(),",
        "  row_count       integer NOT NULL DEFAULT 0,",
        "  synthetic_label text NOT NULL",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS staging.entity_rows (",
        "  batch_id        text NOT NULL REFERENCES staging.batch_registry(batch_id),",
        "  entity_name     text NOT NULL,",
        "  row_payload     jsonb NOT NULL,",
        "  synthetic_label text NOT NULL",
        ");",
        "CREATE INDEX IF NOT EXISTS entity_rows_batch_idx ON staging.entity_rows (batch_id);",
        "",
        "CREATE TABLE IF NOT EXISTS staging.voice_uploads (",
        "  batch_id        text NOT NULL REFERENCES staging.batch_registry(batch_id),",
        "  upload_id       text PRIMARY KEY,",
        "  folder_uri      text NOT NULL,",
        "  filename        text NOT NULL,",
        "  uploaded_at     timestamptz NOT NULL,",
        "  transcript      text,",
        "  synthetic_label text NOT NULL",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS staging.knowledge_assets (",
        "  batch_id        text NOT NULL REFERENCES staging.batch_registry(batch_id),",
        "  asset_id        text NOT NULL,",
        "  title           text NOT NULL,",
        "  format          text NOT NULL,",
        "  body_uri        text NOT NULL,",
        "  status          text NOT NULL,",
        "  synthetic_label text NOT NULL,",
        "  PRIMARY KEY (batch_id, asset_id, format)",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS enriched.entity_facts (",
        "  entity_name     text NOT NULL,",
        "  business_key    text NOT NULL,",
        "  attrs           jsonb NOT NULL,",
        "  source_batch_id text NOT NULL,",
        "  ingest_mode     text NOT NULL,",
        "  published_at    timestamptz NOT NULL,",
        "  synthetic_label text NOT NULL,",
        "  PRIMARY KEY (entity_name, business_key, source_batch_id)",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS enriched.transcripts (",
        "  upload_id       text PRIMARY KEY,",
        "  transcript      text NOT NULL,",
        "  source_batch_id text NOT NULL,",
        "  published_at    timestamptz NOT NULL,",
        "  synthetic_label text NOT NULL",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS enriched.knowledge_ready (",
        "  asset_id        text NOT NULL,",
        "  title           text NOT NULL,",
        "  format          text NOT NULL,",
        "  body_uri        text NOT NULL,",
        "  source_batch_id text NOT NULL,",
        "  vectorised      boolean NOT NULL DEFAULT false,",
        "  published_at    timestamptz NOT NULL,",
        "  synthetic_label text NOT NULL,",
        "  PRIMARY KEY (asset_id, format, source_batch_id)",
        ");",
        "",
        "CREATE TABLE IF NOT EXISTS vectors.chunks (",
        "  chunk_id        text PRIMARY KEY,",
        "  asset_id        text NOT NULL,",
        "  batch_id        text NOT NULL,",
        "  format          text NOT NULL,",
        "  chunk_text      text NOT NULL,",
        f"  embedding       vector({EMBED_DIM}),",
        "  synthetic_label text NOT NULL",
        ");",
        "CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON vectors.chunks",
        "  USING ivfflat (embedding vector_cosine_ops) WITH (lists = 16);",
        "",
    ])


def _embed(seed: int, text: str, dim: int = EMBED_DIM) -> list[float]:
    r = random.Random(seed * 1_000_003 + zlib.crc32(text.encode("utf-8")))
    raw = [r.uniform(-1, 1) for _ in range(dim)]
    norm = math.sqrt(sum(x * x for x in raw)) or 1.0
    return [round(x / norm, 6) for x in raw]


def _slice_rows(rows: list[dict[str, Any]], fraction: float, seed: int, mode: str, batch_n: int) -> list[dict[str, Any]]:
    if not rows:
        return []
    r = _rng(seed, f"{mode}:{batch_n}")
    if mode == "historic_1y":
        n = max(1, int(math.ceil(len(rows) * fraction / 4)))
        start = (batch_n - 1) * n
        return rows[start:start + n] or rows[:n]
    if mode == "microbatch_nrt":
        n = max(1, int(math.ceil(len(rows) * fraction / max(1, batch_n))))
        idxs = sorted(r.sample(range(len(rows)), min(n, len(rows))))
        return [rows[i] for i in idxs]
    return rows[: max(1, int(math.ceil(len(rows) * fraction)))]


def stage_entity_batches(spec: dict[str, Any], rows: dict[str, list[dict[str, Any]]], out: Path) -> list[dict[str, Any]]:
    registry: list[dict[str, Any]] = []
    staging = out / "staging"
    for mode in INGEST_MODES:
        for b in range(1, mode["batches"] + 1):
            bid = _batch_id(spec["seed"], mode["id"], b)
            source = f"s3://synthetic-customer/{mode['id']}/{bid}/"
            total_rows = 0
            for name, rs in rows.items():
                chunk = _slice_rows(rs, mode["row_fraction"], spec["seed"], mode["id"], b)
                stamped = [{
                    **row,
                    "batch_id": bid,
                    "ingest_mode": mode["id"],
                    "source_uri": source,
                    "loaded_at": datetime(2026, 1, b, 12, 0, tzinfo=timezone.utc).isoformat(),
                } for row in chunk]
                total_rows += len(stamped)
                dest = staging / mode["id"] / safe(name)
                dest.mkdir(parents=True, exist_ok=True)
                write_text(dest / f"{bid}.csv", _csv(stamped))
                write_text(dest / f"{bid}.json", json.dumps(stamped, indent=1, sort_keys=True))
            registry.append({
                "batch_id": bid, "ingest_mode": mode["id"], "source_uri": source,
                "loaded_at": datetime(2026, 1, b, 12, 0, tzinfo=timezone.utc).isoformat(),
                "row_count": total_rows, "synthetic_label": WATERMARK,
            })
    write_text(staging / "batch_registry.csv", _csv(registry))
    write_text(staging / "batch_registry.json", json.dumps(registry, indent=1, sort_keys=True))
    return registry


def publish_enriched(spec: dict[str, Any], rows: dict[str, list[dict[str, Any]]],
                     registry: list[dict[str, Any]], out: Path) -> list[dict[str, Any]]:
    preferred = [b for b in registry if b["ingest_mode"] == "historic_1y"] or \
                [b for b in registry if b["ingest_mode"] == "sample_1m"]
    facts: list[dict[str, Any]] = []
    published_at = datetime(2026, 1, 15, 9, 0, tzinfo=timezone.utc).isoformat()
    by_name = {e["name"]: e for e in spec["entities"]}
    for name, rs in rows.items():
        fields = by_name.get(name, {}).get("fields", [])
        key_field = next((f["name"] for f in fields
                          if f.get("type") in ("id", "key") or f["name"].endswith("_id")), None)
        for i, row in enumerate(rs):
            batch = preferred[i % len(preferred)]
            biz = str(row.get(key_field) if key_field else f"{name}-{i + 1}")
            facts.append({
                "entity_name": name, "business_key": biz,
                "attrs": {k: v for k, v in row.items() if k != "synthetic_label"},
                "source_batch_id": batch["batch_id"], "ingest_mode": batch["ingest_mode"],
                "published_at": published_at, "synthetic_label": WATERMARK,
            })
    dest = out / "enriched"
    dest.mkdir(parents=True, exist_ok=True)
    write_text(dest / "entity_facts.json", json.dumps(facts, indent=1, sort_keys=True))
    flat = [{**{k: v for k, v in f.items() if k != "attrs"}, "attrs": json.dumps(f["attrs"], sort_keys=True)}
            for f in facts]
    write_text(dest / "entity_facts.csv", _csv(flat))
    return facts


def materialise_voice(seed: int, batch_id: str, out: Path) -> list[dict[str, Any]]:
    inbox = out / "inbox" / "voice"
    inbox.mkdir(parents=True, exist_ok=True)
    r = _rng(seed, "voice")
    uploads = []
    phrases = [
        "SYNTHETIC: please arrange a pickup for my return, order REF-1001",
        "SYNTHETIC: the item arrived damaged, I need a replacement",
        "SYNTHETIC: confirm the reverse shipment insurance covers liquid damage",
    ]
    for i, phrase in enumerate(phrases, 1):
        upload_id = f"VU-{i:04d}"
        filename = f"{upload_id}.voice.txt"
        write_text(inbox / filename, phrase + f"\n{WATERMARK}\n")
        uploads.append({
            "batch_id": batch_id, "upload_id": upload_id,
            "folder_uri": "inbox/voice/", "filename": filename,
            "uploaded_at": (datetime(2026, 1, 10, 8, 0, tzinfo=timezone.utc) + timedelta(minutes=i)).isoformat(),
            "transcript": phrase, "synthetic_label": WATERMARK,
            "duration_s": r.randint(8, 45),
        })
    write_text(out / "staging" / "voice_uploads.json", json.dumps(uploads, indent=1, sort_keys=True))
    write_text(out / "staging" / "voice_uploads.csv", _csv(uploads))
    enriched = [{
        "upload_id": u["upload_id"], "transcript": u["transcript"],
        "source_batch_id": batch_id, "published_at": datetime(2026, 1, 10, 9, 0, tzinfo=timezone.utc).isoformat(),
        "synthetic_label": WATERMARK,
    } for u in uploads]
    write_text(out / "enriched" / "transcripts.json", json.dumps(enriched, indent=1, sort_keys=True))
    write_text(out / "enriched" / "transcripts.csv", _csv(enriched))
    return uploads


def materialise_knowledge(queue: list[dict[str, Any]], seed: int, batch_id: str, out: Path) -> list[dict[str, Any]]:
    docs_dir = out / "knowledge" / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    generated: list[dict[str, Any]] = []
    r = _rng(seed, "knowledge")
    for asset in queue:
        bodies = []
        for fmt in asset["formats"]:
            if fmt == "audio":
                continue
            if fmt == "csv":
                body = _csv([
                    {"band": "under_50", "path": "customer_dropoff", "synthetic_label": WATERMARK},
                    {"band": "50_to_250", "path": "carrier_pickup", "synthetic_label": WATERMARK},
                    {"band": "over_250", "path": "insured_white_glove", "synthetic_label": WATERMARK},
                ])
                name = f"{asset['id']}.csv"
            elif fmt in ("video_transcript", "transcript"):
                body = (f"{WATERMARK}\nTitle: {asset['title']}\n"
                        f"Transcript: SYNTHETIC walkthrough of {asset['title'].lower()} covering "
                        f"eligibility, claims windows, and loss categories. Seed note {r.randint(1, 999)}.\n")
                name = f"{asset['id']}.transcript.txt"
            elif fmt == "email":
                body = (f"From: returns.ops@example.com\nTo: partner@example.com\n"
                        f"Subject: {asset['title']} ({WATERMARK})\n\n"
                        f"SYNTHETIC: attached terms for {asset['title'].lower()}. "
                        f"Batch {batch_id}. Do not treat as a real contract.\n")
                name = f"{asset['id']}.email.txt"
            else:
                body = (f"{WATERMARK}\n# {asset['title']}\n\n"
                        f"Purpose: {asset['why']}\n"
                        f"This document is synthetic sample content for RAG and policy retrieval.\n"
                        f"Clauses: eligibility, time windows, exclusions, escalation.\n"
                        f"Batch: {batch_id}\n")
                name = f"{asset['id']}.md"
            write_text(docs_dir / name, body)
            bodies.append({"format": fmt, "body_uri": f"knowledge/documents/{name}"})
            generated.append({
                "batch_id": batch_id, "asset_id": asset["id"], "title": asset["title"],
                "format": fmt, "body_uri": f"knowledge/documents/{name}",
                "status": "generated", "synthetic_label": WATERMARK,
                "trigger": asset.get("trigger"), "vectorise": asset.get("vectorise", True),
            })
        asset["status"] = "generated"
        asset["bodies"] = bodies
    write_text(out / "knowledge" / "queue.json", json.dumps(queue, indent=1, sort_keys=True))
    write_text(out / "staging" / "knowledge_assets.json", json.dumps(generated, indent=1, sort_keys=True))
    write_text(out / "staging" / "knowledge_assets.csv", _csv([
        {k: v for k, v in g.items() if k != "vectorise"} for g in generated
    ]))
    ready = [{
        "asset_id": g["asset_id"], "title": g["title"], "format": g["format"],
        "body_uri": g["body_uri"], "source_batch_id": batch_id, "vectorised": False,
        "published_at": datetime(2026, 1, 12, 10, 0, tzinfo=timezone.utc).isoformat(),
        "synthetic_label": WATERMARK,
    } for g in generated]
    write_text(out / "enriched" / "knowledge_ready.json", json.dumps(ready, indent=1, sort_keys=True))
    return generated


def vectorise_assets(generated: list[dict[str, Any]], seed: int, out: Path,
                     embeddings_status: str = "skipped") -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for g in generated:
        if not g.get("vectorise", True):
            continue
        path = out / g["body_uri"]
        text = path.read_text(encoding="utf-8") if path.exists() else g["title"]
        chunk_id = f"CH-{g['asset_id']}-{safe(g['format'])}"
        chunks.append({
            "chunk_id": chunk_id, "asset_id": g["asset_id"], "batch_id": g["batch_id"],
            "format": g["format"], "chunk_text": text[:2000],
            "embedding": _embed(seed, text),
            "embedding_source": "deterministic_stub" if embeddings_status != "allowed" else "deterministic_stub_pending_live",
            "synthetic_label": WATERMARK,
        })
    vec = out / "vectors"
    vec.mkdir(parents=True, exist_ok=True)
    write_text(vec / "chunks.jsonl", "\n".join(json.dumps(c, sort_keys=True) for c in chunks) + ("\n" if chunks else ""))
    inserts = [f"-- {WATERMARK} vector load ({embeddings_status})", "BEGIN;"]
    for c in chunks:
        lit = "[" + ",".join(str(x) for x in c["embedding"]) + "]"
        text = c["chunk_text"].replace("'", "''")
        inserts.append(
            "INSERT INTO vectors.chunks (chunk_id, asset_id, batch_id, format, chunk_text, embedding, synthetic_label) "
            f"VALUES ('{c['chunk_id']}', '{c['asset_id']}', '{c['batch_id']}', '{c['format']}', "
            f"'{text[:500]}', '{lit}'::vector, '{WATERMARK}') "
            "ON CONFLICT (chunk_id) DO NOTHING;"
        )
    inserts.append("COMMIT;")
    write_text(vec / "load_chunks.sql", "\n".join(inserts) + "\n")
    ready_path = out / "enriched" / "knowledge_ready.json"
    if ready_path.exists():
        ready = json.loads(ready_path.read_text(encoding="utf-8"))
        vectored = {c["asset_id"] for c in chunks}
        for row in ready:
            row["vectorised"] = row["asset_id"] in vectored
        write_text(ready_path, json.dumps(ready, indent=1, sort_keys=True))
    for g in generated:
        if g.get("vectorise", True):
            g["status"] = "vectorised"
    return chunks


def platform_readme() -> str:
    return "\n".join([
        f"# Data platform ({WATERMARK})",
        "",
        "Base store: **live** PostgreSQL. Vector store: **live** pgvector (`vectors.chunks.embedding`).",
        f"Connection: `${{{live_pg.DSN_ENV}}}` (mandatory). File artifacts here are the audit trail;",
        "the harness applies `ddl/001_schemas.sql` and loads staging / enriched / vectors into that instance.",
        "",
        "## Schemas",
        "",
        "- `staging` — raw customer loads, always stamped with `batch_id` and `ingest_mode`.",
        "- `enriched` — published facts, transcripts, and knowledge ready for analysis / RAG.",
        "- `vectors` — chunk embeddings linked back to `batch_id` and `asset_id`.",
        "",
        "## Ingest modes",
        "",
        "| Mode | Purpose |",
        "|---|---|",
        *[f"| `{m['id']}` | {m['purpose']} |" for m in INGEST_MODES],
        "",
        "## Navigations demonstrated",
        "",
        "1. Voice messages land in `inbox/voice/`, are transcribed into `staging.voice_uploads`,",
        "   and publish to `enriched.transcripts`.",
        "2. Returns knowledge (policies, invoice-value bands, reverse-logistics contracts,",
        "   reverse-shipment insurance, post-return loss insurance) is identified by the agent,",
        "   queued, generated under `knowledge/documents/`, then vectorised into `vectors.chunks`.",
        "",
    ])


def build_platform(spec: dict[str, Any], rows: dict[str, list[dict[str, Any]]], out: Path,
                   context: str = "", a6a: dict[str, Any] | None = None,
                   embeddings_status: str = "skipped",
                   pg_factory: live_pg.ConnectFactory | None = None) -> dict[str, Any]:
    """Write the pack under ``out/platform`` and apply it to live Postgres (required)."""
    root = out / "platform"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    ddl = ddl_sql()
    write_text(root / "ddl" / "001_schemas.sql", ddl)
    write_text(root / "README.md", platform_readme())
    registry = stage_entity_batches(spec, rows, root)
    facts = publish_enriched(spec, rows, registry, root)
    sample_batch = next(b["batch_id"] for b in registry if b["ingest_mode"] == "sample_1m")
    queue = identify_knowledge_assets(context, a6a or {"data_model": {"entities": spec["entities"],
                                                                       "edge_cases": spec.get("edge_cases", [])}})
    write_text(root / "knowledge" / "identified_queue.json", json.dumps(queue, indent=1, sort_keys=True))
    voice = materialise_voice(spec["seed"], sample_batch, root)
    generated = materialise_knowledge(queue, spec["seed"], sample_batch, root)
    chunks = vectorise_assets(generated, spec["seed"], root, embeddings_status=embeddings_status)
    write_text(root / "knowledge" / "queue.json", json.dumps(queue, indent=1, sort_keys=True))
    live = live_pg.apply_platform(
        ddl=ddl, registry=registry, facts=facts, voice=voice,
        generated=generated, chunks=chunks, factory=pg_factory,
    )
    summary = {
        "engine": "postgres+pgvector",
        "live_required": True,
        "live": live,
        "schemas": ["staging", "enriched", "vectors"],
        "ingest_modes": [m["id"] for m in INGEST_MODES],
        "batches": len(registry),
        "enriched_facts": len(facts),
        "voice_uploads": len(voice),
        "knowledge_assets_queued": len(queue),
        "knowledge_assets_generated": len(generated),
        "vector_chunks": len(chunks),
        "embeddings_status": embeddings_status,
        "watermark": WATERMARK,
        "ddl": "platform/ddl/001_schemas.sql",
    }
    write_text(root / "platform_manifest.json", json.dumps(summary, indent=1, sort_keys=True))
    return summary
