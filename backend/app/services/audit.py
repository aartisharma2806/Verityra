"""Audit log writes.

Every audit row must carry a trusted workspace context. The acting user is
always passed by the caller; the API passes the authenticated user and never a
client-supplied ID.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    summary: str,
    workspace_id: uuid.UUID,
    actor_user_id: uuid.UUID | None = None,
    details: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        details=details,
    )
    db.add(entry)
    return entry
