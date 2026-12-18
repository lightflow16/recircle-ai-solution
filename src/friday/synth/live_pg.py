"""Live PostgreSQL + pgvector store. Required for the D4 data platform — not optional."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Callable

from friday.synth import WATERMARK

DSN_ENV = "FRIDAY_POSTGRES_DSN"
ALT_DSN_ENV = "POSTGRES_DSN"


class PlatformError(RuntimeError):
    """Live Postgres is missing, unreachable, or missing pgvector."""


ConnectFactory = Callable[[str], Any]


def postgres_dsn() -> str:
    dsn = (os.environ.get(DSN_ENV) or os.environ.get(ALT_DSN_ENV) or "").strip()
    if not dsn:
        raise PlatformError(
            f"{DSN_ENV} is required — live PostgreSQL with the pgvector extension is mandatory "
            "(file-backed DDL alone is not enough)"
        )
    return dsn


def connect(dsn: str | None = None, *, factory: ConnectFactory | None = None) -> Any:
    target = dsn or postgres_dsn()
    if factory is not None:
        return factory(target)
    try:
        import psycopg
    except ImportError as e:
        raise PlatformError("psycopg is required for live Postgres (pip install 'psycopg[binary]')") from e
    try:
        return psycopg.connect(target)
    except Exception as e:  # noqa: BLE001
        raise PlatformError(f"cannot connect to live Postgres ({DSN_ENV}): {e}") from e


def probe(dsn: str | None = None, *, factory: ConnectFactory | None = None) -> dict[str, Any]:
    conn = connect(dsn, factory=factory)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            version = cur.fetchone()[0]
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            conn.commit()
            cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            row = cur.fetchone()
            if not row:
                raise PlatformError("pgvector extension is not installed on the live Postgres instance")
            vector_version = row[0]
        return {"ok": True, "server_version": version, "pgvector": vector_version, "dsn_env": DSN_ENV}
    finally:
        conn.close()


def _split_sql(script: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    for line in script.splitlines():
        if line.strip().startswith("--"):
            continue
        buf.append(line)
        if line.rstrip().endswith(";"):
            stmt = "\\n".join(buf).strip()
            if stmt:
                parts.append(stmt)
            buf = []
    tail = "\\n".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def apply_ddl(conn: Any, ddl: str) -> int:
    n = 0
    with conn.cursor() as cur:
        for stmt in _split_sql(ddl):
            cur.execute(stmt)
            n += 1
    conn.commit()
    return n


def _exec_many(conn: Any, sql: str, rows: list[tuple[Any, ...]]) -> None:
    if not rows:
        return
    with conn.cursor() as cur:
        cur.executemany(sql, rows)
    conn.commit()


def load_platform(conn: Any, *, registry: list[dict[str, Any]], facts: list[dict[str, Any]],
                  voice: list[dict[str, Any]], generated: list[dict[str, Any]],
                  chunks: list[dict[str, Any]], transcripts: list[dict[str, Any]] | None = None) -> dict[str, int]:
    counts = {"batches": 0, "facts": 0, "voice": 0, "knowledge": 0, "chunks": 0, "transcripts": 0}
    _exec_many(conn,
               "INSERT INTO staging.batch_registry "
               "(batch_id, ingest_mode, source_uri, loaded_at, row_count, synthetic_label) "
               "VALUES (%s, %s, %s, %s::timestamptz, %s, %s) "
               "ON CONFLICT (batch_id) DO UPDATE SET row_count = EXCLUDED.row_count, "
               "source_uri = EXCLUDED.source_uri, synthetic_label = EXCLUDED.synthetic_label",
               [(b["batch_id"], b["ingest_mode"], b["source_uri"], b["loaded_at"],
                 b["row_count"], b.get("synthetic_label") or WATERMARK) for b in registry])
    counts["batches"] = len(registry)
    _exec_many(conn,
               "INSERT INTO enriched.entity_facts "
               "(entity_name, business_key, attrs, source_batch_id, ingest_mode, published_at, synthetic_label) "
               "VALUES (%s, %s, %s::jsonb, %s, %s, %s::timestamptz, %s) "
               "ON CONFLICT (entity_name, business_key, source_batch_id) DO UPDATE SET "
               "attrs = EXCLUDED.attrs, ingest_mode = EXCLUDED.ingest_mode, "
               "published_at = EXCLUDED.published_at, synthetic_label = EXCLUDED.synthetic_label",
               [(f["entity_name"], f["business_key"], json.dumps(f["attrs"], sort_keys=True),
                 f["source_batch_id"], f["ingest_mode"], f["published_at"],
                 f.get("synthetic_label") or WATERMARK) for f in facts])
    counts["facts"] = len(facts)
    _exec_many(conn,
               "INSERT INTO staging.voice_uploads "
               "(batch_id, upload_id, folder_uri, filename, uploaded_at, transcript, synthetic_label) "
               "VALUES (%s, %s, %s, %s, %s::timestamptz, %s, %s) "
               "ON CONFLICT (upload_id) DO UPDATE SET transcript = EXCLUDED.transcript, "
               "batch_id = EXCLUDED.batch_id, synthetic_label = EXCLUDED.synthetic_label",
               [(v["batch_id"], v["upload_id"], v["folder_uri"], v["filename"],
                 v["uploaded_at"], v.get("transcript"), v.get("synthetic_label") or WATERMARK) for v in voice])
    counts["voice"] = len(voice)
    ready_transcripts = transcripts or [{
        "upload_id": v["upload_id"], "transcript": v.get("transcript") or "",
        "source_batch_id": v["batch_id"], "published_at": v["uploaded_at"],
        "synthetic_label": v.get("synthetic_label") or WATERMARK,
    } for v in voice]
    _exec_many(conn,
               "INSERT INTO enriched.transcripts "
               "(upload_id, transcript, source_batch_id, published_at, synthetic_label) "
               "VALUES (%s, %s, %s, %s::timestamptz, %s) "
               "ON CONFLICT (upload_id) DO UPDATE SET transcript = EXCLUDED.transcript, "
               "source_batch_id = EXCLUDED.source_batch_id, published_at = EXCLUDED.published_at",
               [(t["upload_id"], t["transcript"], t["source_batch_id"], t["published_at"],
                 t.get("synthetic_label") or WATERMARK) for t in ready_transcripts])
    counts["transcripts"] = len(ready_transcripts)
    _exec_many(conn,
               "INSERT INTO staging.knowledge_assets "
               "(batch_id, asset_id, title, format, body_uri, status, synthetic_label) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s) "
               "ON CONFLICT (batch_id, asset_id, format) DO UPDATE SET status = EXCLUDED.status, "
               "body_uri = EXCLUDED.body_uri, title = EXCLUDED.title",
               [(g["batch_id"], g["asset_id"], g["title"], g["format"], g["body_uri"],
                 g.get("status") or "generated", g.get("synthetic_label") or WATERMARK) for g in generated])
    counts["knowledge"] = len(generated)
    _exec_many(conn,
               "INSERT INTO enriched.knowledge_ready "
               "(asset_id, title, format, body_uri, source_batch_id, vectorised, published_at, synthetic_label) "
               "VALUES (%s, %s, %s, %s, %s, %s, now(), %s) "
               "ON CONFLICT (asset_id, format, source_batch_id) DO UPDATE SET "
               "vectorised = EXCLUDED.vectorised, body_uri = EXCLUDED.body_uri",
               [(g["asset_id"], g["title"], g["format"], g["body_uri"], g["batch_id"],
                 bool(g.get("vectorise", True)), g.get("synthetic_label") or WATERMARK) for g in generated])
    chunk_rows = []
    for c in chunks:
        emb = c.get("embedding") or []
        lit = "[" + ",".join(str(x) for x in emb) + "]"
        chunk_rows.append((c["chunk_id"], c["asset_id"], c["batch_id"], c["format"],
                           c["chunk_text"][:2000], lit, c.get("synthetic_label") or WATERMARK))
    _exec_many(conn,
               "INSERT INTO vectors.chunks "
               "(chunk_id, asset_id, batch_id, format, chunk_text, embedding, synthetic_label) "
               "VALUES (%s, %s, %s, %s, %s, %s::vector, %s) "
               "ON CONFLICT (chunk_id) DO UPDATE SET chunk_text = EXCLUDED.chunk_text, "
               "embedding = EXCLUDED.embedding, batch_id = EXCLUDED.batch_id",
               chunk_rows)
    counts["chunks"] = len(chunk_rows)
    return counts


def apply_platform(*, ddl: str, registry: list[dict[str, Any]], facts: list[dict[str, Any]],
                   voice: list[dict[str, Any]], generated: list[dict[str, Any]],
                   chunks: list[dict[str, Any]],
                   dsn: str | None = None, factory: ConnectFactory | None = None) -> dict[str, Any]:
    info = probe(dsn, factory=factory)
    conn = connect(dsn, factory=factory)
    try:
        stmts = apply_ddl(conn, ddl)
        counts = load_platform(conn, registry=registry, facts=facts, voice=voice,
                               generated=generated, chunks=chunks)
        return {
            "applied": True,
            "required": True,
            "server_version": info["server_version"],
            "pgvector": info["pgvector"],
            "ddl_statements": stmts,
            "loaded": counts,
            "dsn_env": DSN_ENV,
        }
    finally:
        conn.close()


def redact_dsn(dsn: str) -> str:
    return re.sub(r":([^:@/]+)@", ":***@", dsn, count=1)
