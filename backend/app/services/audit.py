"""Audit log writes."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import Workspace


def default_workspace_id(db: Session) -> uuid.UUID | None:
    """Return the first workspace so early audit rows have a workspace context.

    Authentication is not implemented yet. When sessions arrive, the acting
    workspace (and actor) will be passed in instead of this fallback.
    """
    return db.scalar(select(Workspace.id).order_by(Workspace.created_at.asc(), Workspace.id.asc()).limit(1))


def record_audit(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    summary: str,
    details: dict | None = None,
    workspace_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> AuditLog:
    entry = AuditLog(
        workspace_id=workspace_id if workspace_id is not None else default_workspace_id(db),
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        details=details,
    )
    db.add(entry)
    return entry
