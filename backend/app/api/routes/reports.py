"""Research report endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.database import get_db
from app.models.reports import ReportStatus
from app.models.user import User, WorkspaceRole
from app.schemas.report import (
    ReportCreate,
    ReportDetail,
    ReportExportResponse,
    ReportListResponse,
    ReportUpdate,
)
from app.services import reports as service

router = APIRouter(prefix="/reports", tags=["reports"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
DataAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]


@router.get("", response_model=ReportListResponse, summary="List research reports")
def list_reports(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    status_filter: Annotated[ReportStatus | None, Query(alias="status")] = None,
) -> ReportListResponse:
    return service.list_reports(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        q=q,
        status_filter=status_filter,
    )


@router.post(
    "",
    response_model=ReportDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a research report",
    dependencies=DataAccess,
)
def create_report(
    workspace_id: uuid.UUID,
    payload: ReportCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> ReportDetail:
    return service.create_report(db, workspace_id, payload, actor=current_user)


@router.get("/{report_id}", response_model=ReportDetail, summary="Retrieve a research report")
def get_report(
    workspace_id: uuid.UUID, report_id: uuid.UUID, db: DbSession
) -> ReportDetail:
    return service.get_report(db, workspace_id, report_id)


@router.patch(
    "/{report_id}",
    response_model=ReportDetail,
    summary="Update a research report",
    dependencies=DataAccess,
)
def update_report(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> ReportDetail:
    return service.update_report(
        db, workspace_id, report_id, payload, actor=current_user
    )


@router.post(
    "/{report_id}/export",
    response_model=ReportExportResponse,
    summary="Export a print-friendly report",
)
def export_report(
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> ReportExportResponse:
    return service.export_report(db, workspace_id, report_id, actor=current_user)
