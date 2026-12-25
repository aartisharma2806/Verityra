"""Discrepancy detection, listing and human review endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.database import get_db
from app.models.discrepancy import (
    DiscrepancyCategory,
    DiscrepancyReviewDecision,
    DiscrepancySeverity,
    DiscrepancyStatus,
)
from app.models.user import User, WorkspaceRole
from app.schemas.discrepancy import (
    DetectionRequest,
    DetectionResponse,
    DiscrepancyDetail,
    DiscrepancyListResponse,
    DiscrepancyReviewRead,
    DiscrepancyReviewRequest,
    DiscrepancySummaryResponse,
)
from app.services import discrepancies as service

router = APIRouter(prefix="/discrepancies", tags=["discrepancies"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
DataAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]
ReviewAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.REVIEWER))]


@router.get("", response_model=DiscrepancyListResponse, summary="List discrepancies")
def list_discrepancies(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    category: Annotated[DiscrepancyCategory | None, Query()] = None,
    status_filter: Annotated[DiscrepancyStatus | None, Query(alias="status")] = None,
    severity: Annotated[DiscrepancySeverity | None, Query()] = None,
    organization_id: Annotated[uuid.UUID | None, Query()] = None,
    notice_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
    include_superseded: Annotated[bool, Query()] = False,
    sort: Annotated[Literal["detected", "status", "severity"], Query()] = "detected",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> DiscrepancyListResponse:
    return service.list_discrepancies(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        q=q,
        category=category,
        status_filter=status_filter,
        severity=severity,
        organization_id=organization_id,
        notice_id=notice_id,
        date_from=date_from,
        date_to=date_to,
        include_superseded=include_superseded,
        sort=sort,
        order=order,
    )


@router.get("/summary", response_model=DiscrepancySummaryResponse, summary="Discrepancy overview")
def discrepancy_summary(workspace_id: uuid.UUID, db: DbSession) -> DiscrepancySummaryResponse:
    return service.get_summary(db, workspace_id)


@router.post(
    "/detect",
    response_model=DetectionResponse,
    summary="Run deterministic detection",
    dependencies=DataAccess,
)
def detect(
    workspace_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DetectionRequest | None = None,
) -> DetectionResponse:
    return service.detect_discrepancies(
        db,
        workspace_id,
        actor=current_user,
        organization_id=payload.organization_id if payload else None,
        notice_id=payload.notice_id if payload else None,
    )


@router.get("/{discrepancy_id}", response_model=DiscrepancyDetail, summary="Discrepancy detail")
def get_discrepancy(
    workspace_id: uuid.UUID, discrepancy_id: uuid.UUID, db: DbSession
) -> DiscrepancyDetail:
    return service.get_discrepancy(db, workspace_id, discrepancy_id)


@router.get(
    "/{discrepancy_id}/history",
    response_model=list[DiscrepancyReviewRead],
    summary="Discrepancy review history",
)
def get_history(
    workspace_id: uuid.UUID, discrepancy_id: uuid.UUID, db: DbSession
) -> list[DiscrepancyReviewRead]:
    return service.list_history(db, workspace_id, discrepancy_id)


def _decide(
    db: Session,
    workspace_id: uuid.UUID,
    actor: User,
    discrepancy_id: uuid.UUID,
    decision: DiscrepancyReviewDecision,
    payload: DiscrepancyReviewRequest | None,
) -> DiscrepancyDetail:
    body = payload or DiscrepancyReviewRequest()
    return service.decide_discrepancy(
        db,
        workspace_id,
        discrepancy_id,
        decision,
        review_notes=body.review_notes,
        reviewer_id=body.reviewer_id,
        actor=actor,
    )


@router.post(
    "/{discrepancy_id}/investigate",
    response_model=DiscrepancyDetail,
    summary="Start investigation",
    dependencies=ReviewAccess,
)
def investigate(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.INVESTIGATE, payload
    )


@router.post(
    "/{discrepancy_id}/confirm",
    response_model=DiscrepancyDetail,
    summary="Confirm finding",
    dependencies=ReviewAccess,
)
def confirm(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.CONFIRM, payload
    )


@router.post(
    "/{discrepancy_id}/reject",
    response_model=DiscrepancyDetail,
    summary="Reject finding",
    dependencies=ReviewAccess,
)
def reject(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.REJECT, payload
    )


@router.post(
    "/{discrepancy_id}/defer",
    response_model=DiscrepancyDetail,
    summary="Defer finding",
    dependencies=ReviewAccess,
)
def defer(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.DEFER, payload
    )


@router.post(
    "/{discrepancy_id}/resolve",
    response_model=DiscrepancyDetail,
    summary="Resolve finding",
    dependencies=ReviewAccess,
)
def resolve(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.RESOLVE, payload
    )


@router.post(
    "/{discrepancy_id}/notes",
    response_model=DiscrepancyDetail,
    summary="Add a review note",
    dependencies=ReviewAccess,
)
def add_note(
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    payload: DiscrepancyReviewRequest | None = None,
) -> DiscrepancyDetail:
    return _decide(
        db, workspace_id, current_user, discrepancy_id, DiscrepancyReviewDecision.NOTE, payload
    )
