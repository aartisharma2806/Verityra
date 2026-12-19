"""Resolve the acting reviewer for review workflows.

Authentication is not built yet. An explicit reviewer_id is validated, and
otherwise the first active seeded user with the reviewer role is used.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, WorkspaceMember, WorkspaceRole


def resolve_reviewer(db: Session, reviewer_id: uuid.UUID | None) -> User:
    if reviewer_id is not None:
        reviewer = db.get(User, reviewer_id)
        if reviewer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reviewer not found")
        if not reviewer.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reviewer account is not active.",
            )
        return reviewer

    reviewer = db.scalar(
        select(User)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.role == WorkspaceRole.REVIEWER, User.is_active.is_(True))
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(1)
    )
    if reviewer is None:
        reviewer = db.scalar(
            select(User).where(User.is_active.is_(True)).order_by(User.created_at.asc(), User.id.asc()).limit(1)
        )
    if reviewer is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No reviewer is available. Pass reviewer_id or create a user first.",
        )
    return reviewer
