"""Audit trail helper for critical operations."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.models import AuditEvent


def record(
    db: Session,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    detail: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        detail=detail or {},
    )
    db.add(event)
    return event
