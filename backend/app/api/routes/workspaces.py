"""Workspace listing and admin-only membership management."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    AuthContext,
    WorkspaceContext,
    get_auth_context,
    get_workspace_context,
    require_workspace_roles,
)
from app.core.database import get_db
from app.models.user import User, WorkspaceMember, WorkspaceRole
from app.schemas.workspace import (
    WorkspaceListResponse,
    WorkspaceMemberCreate,
    WorkspaceMemberListResponse,
    WorkspaceMemberRead,
    WorkspaceMemberUpdate,
    WorkspaceRead,
)
from app.services.audit import record_audit

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
member_router = APIRouter(prefix="/workspaces/{workspace_id}/members", tags=["workspaces"])

DbSession = Annotated[Session, Depends(get_db)]
AdminOnly = Annotated[
    WorkspaceContext,
    Depends(require_workspace_roles(WorkspaceRole.ADMIN)),
]

ROLE_BY_VALUE = {role.value: role for role in WorkspaceRole}


def _workspace_read(context: WorkspaceContext) -> WorkspaceRead:
    return WorkspaceRead(
        id=context.workspace.id,
        name=context.workspace.name,
        slug=context.workspace.slug,
        description=context.workspace.description,
        role=context.membership.role.value,
    )


def _member_read(membership: WorkspaceMember) -> WorkspaceMemberRead:
    user = membership.user
    return WorkspaceMemberRead(
        id=membership.id,
        workspace_id=membership.workspace_id,
        user_id=membership.user_id,
        email=user.email if user is not None else "",
        full_name=user.full_name if user is not None else "",
        role=membership.role.value,
        created_at=membership.created_at,
    )


def _role(value: str) -> WorkspaceRole:
    return ROLE_BY_VALUE[value]


def _admin_count(db: Session, workspace_id: uuid.UUID) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(WorkspaceMember)
            .where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == WorkspaceRole.ADMIN,
            )
        )
        or 0
    )


@router.get("", response_model=WorkspaceListResponse, summary="List my workspaces")
def list_my_workspaces(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    db: DbSession,
) -> WorkspaceListResponse:
    memberships = db.scalars(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.workspace))
        .where(WorkspaceMember.user_id == auth.user.id)
        .order_by(WorkspaceMember.created_at.asc(), WorkspaceMember.id.asc())
    ).all()
    return WorkspaceListResponse(
        items=[
            WorkspaceRead(
                id=membership.workspace.id,
                name=membership.workspace.name,
                slug=membership.workspace.slug,
                description=membership.workspace.description,
                role=membership.role.value,
            )
            for membership in memberships
        ]
    )


@router.get(
    "/{workspace_id}",
    response_model=WorkspaceRead,
    summary="Retrieve one workspace I belong to",
    responses={404: {"description": "Workspace not found"}},
)
def get_workspace(
    context: Annotated[WorkspaceContext, Depends(get_workspace_context)],
) -> WorkspaceRead:
    return _workspace_read(context)


@member_router.get(
    "",
    response_model=WorkspaceMemberListResponse,
    summary="List workspace members",
    responses={404: {"description": "Workspace not found"}, 403: {"description": "Admin required"}},
)
def list_workspace_members(
    workspace_id: uuid.UUID,
    db: DbSession,
    context: AdminOnly,
) -> WorkspaceMemberListResponse:
    memberships = db.scalars(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at.asc(), WorkspaceMember.id.asc())
    ).all()
    return WorkspaceMemberListResponse(
        items=[_member_read(membership) for membership in memberships],
        total=len(memberships),
    )


@member_router.post(
    "",
    response_model=WorkspaceMemberRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a workspace member",
    responses={
        404: {"description": "Workspace or user not found"},
        409: {"description": "User is already a member"},
    },
)
def add_workspace_member(
    workspace_id: uuid.UUID,
    payload: WorkspaceMemberCreate,
    db: DbSession,
    context: AdminOnly,
) -> WorkspaceMemberRead:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user is already a member of the workspace.",
        )

    membership = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user.id,
        role=_role(payload.role),
    )
    db.add(membership)
    db.flush()
    record_audit(
        db,
        action="workspace.member_added",
        entity_type="workspace_member",
        entity_id=membership.id,
        summary=f"Member added to workspace: {user.email} ({payload.role})",
        details={
            "workspace_id": str(workspace_id),
            "user_id": str(user.id),
            "role": payload.role,
        },
        workspace_id=workspace_id,
        actor_user_id=context.user.id,
    )
    db.commit()
    db.refresh(membership)
    membership.user = user
    return _member_read(membership)


@member_router.patch(
    "/{user_id}",
    response_model=WorkspaceMemberRead,
    summary="Change a member role",
    responses={
        404: {"description": "Workspace or member not found"},
        409: {"description": "The workspace must keep at least one admin"},
    },
)
def update_workspace_member(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: WorkspaceMemberUpdate,
    db: DbSession,
    context: AdminOnly,
) -> WorkspaceMemberRead:
    membership = db.scalar(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace member not found")

    new_role = _role(payload.role)
    if membership.role == WorkspaceRole.ADMIN and new_role != WorkspaceRole.ADMIN:
        if _admin_count(db, workspace_id) <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A workspace must keep at least one admin.",
            )

    old_role = membership.role.value
    membership.role = new_role
    record_audit(
        db,
        action="workspace.member_role_changed",
        entity_type="workspace_member",
        entity_id=membership.id,
        summary=f"Member role changed for {membership.user.email}: {old_role} to {new_role.value}",
        details={
            "workspace_id": str(workspace_id),
            "user_id": str(user_id),
            "from": old_role,
            "to": new_role.value,
        },
        workspace_id=workspace_id,
        actor_user_id=context.user.id,
    )
    db.commit()
    db.refresh(membership)
    return _member_read(membership)


@member_router.delete(
    "/{user_id}",
    response_model=dict[str, str],
    summary="Remove a workspace member",
    responses={
        404: {"description": "Workspace or member not found"},
        409: {"description": "The workspace must keep at least one admin"},
    },
)
def remove_workspace_member(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    db: DbSession,
    context: AdminOnly,
) -> dict[str, str]:
    membership = db.scalar(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace member not found")

    if membership.role == WorkspaceRole.ADMIN and _admin_count(db, workspace_id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A workspace must keep at least one admin.",
        )

    member_id = membership.id
    member_email = membership.user.email if membership.user is not None else str(user_id)
    db.delete(membership)
    record_audit(
        db,
        action="workspace.member_removed",
        entity_type="workspace_member",
        entity_id=member_id,
        summary=f"Member removed from workspace: {member_email}",
        details={"workspace_id": str(workspace_id), "user_id": str(user_id)},
        workspace_id=workspace_id,
        actor_user_id=context.user.id,
    )
    db.commit()
    return {"message": "Workspace member removed."}
