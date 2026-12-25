"""Shared API dependencies."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated, Callable

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import decode_access_token, utc_now
from app.models.auth import AuthSession
from app.models.user import User, Workspace, WorkspaceMember, WorkspaceRole

_settings = get_settings()


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: AuthSession


@dataclass(frozen=True)
class WorkspaceContext:
    workspace: Workspace
    membership: WorkspaceMember
    user: User
    session: AuthSession

    @property
    def role(self) -> WorkspaceRole:
        return self.membership.role


def _unauthorized(detail: str = "Authentication is required.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Validate the bearer access token and its server-side session."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        claims = decode_access_token(credentials.credentials, settings)
    except jwt.PyJWTError:
        raise _unauthorized("Your session has expired. Sign in again.") from None

    session = db.get(AuthSession, claims["sid"])
    now = utc_now()
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise _unauthorized("Your session has expired. Sign in again.")

    user = db.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise _unauthorized("Your session has expired. Sign in again.")

    if settings.auth_require_email_verification and user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email address before using Verityra.",
        )
    return AuthContext(user=user, session=session)


def get_current_user(context: Annotated[AuthContext, Depends(get_auth_context)]) -> User:
    return context.user


# Routers use this as a dependency so unauthenticated calls return 401.
require_authenticated_user = get_current_user


def get_workspace_context(
    workspace_id: uuid.UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    db: Annotated[Session, Depends(get_db)],
) -> WorkspaceContext:
    """Resolve the acting user's membership for the requested workspace.

    The membership is read from the database on every request, so role changes
    and membership removal take effect on the next request. A missing workspace
    and a workspace without membership both return 404.
    """
    membership = db.scalar(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.workspace))
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == auth.user.id,
        )
    )
    if membership is None or membership.workspace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )
    return WorkspaceContext(
        workspace=membership.workspace,
        membership=membership,
        user=auth.user,
        session=auth.session,
    )


def require_workspace_roles(*roles: WorkspaceRole) -> Callable[..., WorkspaceContext]:
    allowed = set(roles)

    def dependency(
        context: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    ) -> WorkspaceContext:
        if context.membership.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action in this workspace.",
            )
        return context

    return dependency


def pagination_params(
    page: int = Query(1, ge=1, description="Page number, starting at 1."),
    page_size: int = Query(
        _settings.default_page_size,
        ge=1,
        le=_settings.max_page_size,
        description=f"Items per page (maximum {_settings.max_page_size}).",
    ),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)
