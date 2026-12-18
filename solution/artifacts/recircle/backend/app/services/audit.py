"""Append-only audit log. Every agent output, human decision and system action is recorded."""
from ..db import J, execute


def log(return_id: str | None, actor: str, actor_type: str, event: str, detail: dict | None = None) -> None:
    execute(
        "INSERT INTO audit_events(return_id, actor, actor_type, event, detail) VALUES (%s,%s,%s,%s,%s)",
        (return_id, actor, actor_type, event, J(detail or {})),
    )
