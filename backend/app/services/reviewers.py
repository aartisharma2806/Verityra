"""Resolve the acting reviewer for review workflows.

Review records and audit logs always use the authenticated actor. A client may
still send ``reviewer_id`` for compatibility, but it is never trusted: a value
that does not match the authenticated user is rejected.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User


def resolve_reviewer(
    db: Session, reviewer_id: uuid.UUID | None, *, actor: User | None = None
) -> User:
    if actor is None or not actor.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No authenticated reviewer is available.",
        )
    if reviewer_id is not None and reviewer_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only record reviews as your own account.",
        )
    return actor
