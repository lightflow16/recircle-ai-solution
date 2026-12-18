"""Postgres access: a small connection pool and query helpers (psycopg 3)."""
import json
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool, PoolTimeout

from .config import DATABASE_URL

# Stay closed until a query needs Postgres, so the demo-account list can be
# served before the database is up. A down database must fail in a few seconds
# rather than hold a worker for the default 30s, or the API stops accepting
# connections and the browser reports it as unreachable.
pool = ConnectionPool(
    DATABASE_URL,
    min_size=0,
    max_size=12,
    timeout=4,
    kwargs={"autocommit": True, "row_factory": dict_row, "connect_timeout": 3},
    open=False,
)


class DatabaseUnavailable(Exception):
    """Raised when Postgres cannot be reached. The API turns this into HTTP 503."""


def _ready():
    if pool.closed:
        try:
            pool.open(wait=False)
        except (PoolTimeout, psycopg.OperationalError) as exc:
            raise DatabaseUnavailable("The database is not running.") from exc


def _unavailable(exc: Exception) -> DatabaseUnavailable:
    return DatabaseUnavailable("The database is not running.")


def J(value):
    """Wrap a Python object for a jsonb column."""
    return Jsonb(value)


def vec(values) -> str:
    """Format a vector literal for pgvector (cast with ::vector)."""
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


def q(sql: str, params=None) -> list[dict]:
    _ready()
    try:
        with pool.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else []
    except (PoolTimeout, psycopg.OperationalError) as exc:
        raise _unavailable(exc) from exc


def q1(sql: str, params=None) -> dict | None:
    rows = q(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params=None) -> None:
    _ready()
    try:
        with pool.connection() as conn:
            conn.execute(sql, params)
    except (PoolTimeout, psycopg.OperationalError) as exc:
        raise _unavailable(exc) from exc


def executemany(sql: str, seq) -> None:
    _ready()
    try:
        with pool.connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(sql, seq)
    except (PoolTimeout, psycopg.OperationalError) as exc:
        raise _unavailable(exc) from exc


@contextmanager
def transaction():
    _ready()
    try:
        with pool.connection() as conn:
            with conn.transaction():
                yield conn
    except (PoolTimeout, psycopg.OperationalError) as exc:
        raise _unavailable(exc) from exc


def next_id(prefix: str, width: int = 6) -> str:
    n = q1("SELECT nextval('id_seq') AS n")["n"]
    return f"{prefix}-{n:0{width}d}"


def meta_get(key: str, default=None):
    row = q1("SELECT value FROM app_meta WHERE key=%s", (key,))
    return row["value"] if row else default


def meta_set(key: str, value) -> None:
    execute("INSERT INTO app_meta(key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", (key, J(value)))


def dumps(obj) -> str:
    return json.dumps(obj, default=_default)


def _default(o):
    if hasattr(o, "isoformat"):
        return o.isoformat()
    return str(o)
