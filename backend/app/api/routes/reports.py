"""Research report endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params
from app.core.database import get_db
from app.models.reports import ReportStatus
from app.models.user import User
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


@router.get("", response_model=ReportListResponse, summary="List research reports")
def list_reports(
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    status_filter: Annotated[ReportStatus | None, Query(alias="status")] = None,
) -> ReportListResponse:
    return service.list_reports(
        db, page=pagination.page, page_size=pagination.page_size, q=q, status_filter=status_filter
    )


@router.post(
    "",
    response_model=ReportDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a research report",
)
def create_report(payload: ReportCreate, db: DbSession, current_user: CurrentUser) -> ReportDetail:
    return service.create_report(db, payload, actor=current_user)


@router.get("/{report_id}", response_model=ReportDetail, summary="Retrieve a research report")
def get_report(report_id: uuid.UUID, db: DbSession) -> ReportDetail:
    return service.get_report(db, report_id)


@router.patch("/{report_id}", response_model=ReportDetail, summary="Update a research report")
def update_report(report_id: uuid.UUID, payload: ReportUpdate, db: DbSession) -> ReportDetail:
    return service.update_report(db, report_id, payload)


@router.post(
    "/{report_id}/export",
    response_model=ReportExportResponse,
    summary="Export a print-friendly report",
)
def export_report(report_id: uuid.UUID, db: DbSession) -> ReportExportResponse:
    return service.export_report(db, report_id)
