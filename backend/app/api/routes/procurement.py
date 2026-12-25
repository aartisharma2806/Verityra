"""Procurement intelligence and notice monitoring endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.database import get_db
from app.models.organization import Organization
from app.models.procurement import (
    ImportJobStatus,
    NoticeEventType,
    ProcurementNoticeStatus,
    ProcurementSourceType,
)
from app.models.user import User, WorkspaceRole
from app.schemas.procurement import (
    CsvImportRequest,
    CsvPreviewRequest,
    CsvPreviewResponse,
    ImportIssue,
    ImportJobDetail,
    ImportJobListResponse,
    ImportResult,
    MatchReviewRequest,
    MatchReviewResponse,
    MonitoringSummary,
    NoticeCreate,
    NoticeDetail,
    NoticeEventListResponse,
    NoticeHistoryResponse,
    NoticeListResponse,
    NoticeVersionListResponse,
    SourceCapabilityListResponse,
)
from app.services import procurement as service

router = APIRouter(prefix="/procurement", tags=["procurement"])
organization_router = APIRouter(prefix="/organizations", tags=["procurement"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
DataAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]
ReviewAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.REVIEWER))]


@router.get("/sources", response_model=SourceCapabilityListResponse, summary="List source capabilities")
def list_sources() -> SourceCapabilityListResponse:
    return service.get_source_capabilities()


@router.get("/monitoring/summary", response_model=MonitoringSummary, summary="Procurement monitoring summary")
def monitoring_summary(workspace_id: uuid.UUID, db: DbSession) -> MonitoringSummary:
    return service.get_monitoring_summary(db, workspace_id)


@router.get("/timeline", response_model=NoticeEventListResponse, summary="Global procurement timeline")
def global_timeline(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    event_type: Annotated[NoticeEventType | None, Query()] = None,
    notice_id: Annotated[uuid.UUID | None, Query()] = None,
    organization_id: Annotated[uuid.UUID | None, Query()] = None,
    occurred_after: Annotated[str | None, Query()] = None,
    occurred_before: Annotated[str | None, Query()] = None,
) -> NoticeEventListResponse:
    from datetime import datetime

    after = datetime.fromisoformat(occurred_after.replace("Z", "+00:00")) if occurred_after else None
    before = datetime.fromisoformat(occurred_before.replace("Z", "+00:00")) if occurred_before else None
    return service.list_timeline(
        db,
        workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        event_type=event_type,
        notice_id=notice_id,
        organization_id=organization_id,
        occurred_after=after,
        occurred_before=before,
    )


@router.post(
    "/notices",
    response_model=NoticeDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a manual notice",
    dependencies=DataAccess,
)
def create_notice(
    workspace_id: uuid.UUID,
    payload: NoticeCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> NoticeDetail:
    return service.create_notice(db, workspace_id, payload, actor=current_user)


@router.get("/notices", response_model=NoticeListResponse, summary="List procurement notices")
def list_notices(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    notice_status: Annotated[ProcurementNoticeStatus | None, Query(alias="status")] = None,
    category: Annotated[str | None, Query()] = None,
    location: Annotated[str | None, Query()] = None,
    issuing_organization_id: Annotated[uuid.UUID | None, Query()] = None,
    linked_organization_id: Annotated[uuid.UUID | None, Query()] = None,
    has_pending_matches: Annotated[bool | None, Query()] = None,
    published_from: Annotated[str | None, Query()] = None,
    published_to: Annotated[str | None, Query()] = None,
    closing_before: Annotated[str | None, Query()] = None,
    closing_after: Annotated[str | None, Query()] = None,
    first_seen_after: Annotated[str | None, Query()] = None,
    sort: Annotated[Literal["publication_date", "submission_deadline", "first_seen", "updated", "title"], Query()] = "first_seen",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> NoticeListResponse:
    from datetime import date, datetime

    pf = date.fromisoformat(published_from) if published_from else None
    pt = date.fromisoformat(published_to) if published_to else None
    cb = datetime.fromisoformat(closing_before.replace("Z", "+00:00")) if closing_before else None
    ca = datetime.fromisoformat(closing_after.replace("Z", "+00:00")) if closing_after else None
    fsa = datetime.fromisoformat(first_seen_after.replace("Z", "+00:00")) if first_seen_after else None
    return service.list_notices(
        db,
        workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        q=q,
        notice_status=notice_status,
        category=category,
        location=location,
        issuing_organization_id=issuing_organization_id,
        linked_organization_id=linked_organization_id,
        has_pending_matches=has_pending_matches,
        published_from=pf,
        published_to=pt,
        closing_before=cb,
        closing_after=ca,
        first_seen_after=fsa,
        sort=sort,
        order=order,
    )


@router.get("/notices/{notice_id}", response_model=NoticeDetail, summary="Retrieve a notice")
def get_notice(workspace_id: uuid.UUID, notice_id: uuid.UUID, db: DbSession) -> NoticeDetail:
    return service.get_notice_detail(db, workspace_id, notice_id)


@router.get("/notices/{notice_id}/versions", response_model=NoticeVersionListResponse, summary="List source versions")
def list_versions(
    workspace_id: uuid.UUID, notice_id: uuid.UUID, db: DbSession
) -> NoticeVersionListResponse:
    return service.list_notice_versions(db, workspace_id, notice_id)


@router.get("/notices/{notice_id}/history", response_model=NoticeHistoryResponse, summary="Notice history")
def notice_history(
    workspace_id: uuid.UUID, notice_id: uuid.UUID, db: DbSession
) -> NoticeHistoryResponse:
    return service.get_notice_history(db, workspace_id, notice_id)


@router.get("/notices/{notice_id}/events", response_model=NoticeEventListResponse, summary="List notice events")
def list_notice_events(
    workspace_id: uuid.UUID,
    notice_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
) -> NoticeEventListResponse:
    return service.list_notice_events(
        db, workspace_id, notice_id, page=pagination.page, page_size=pagination.page_size
    )


@router.post(
    "/notices/{notice_id}/links/{link_id}/review",
    response_model=MatchReviewResponse,
    summary="Review a proposed organization match",
    responses={404: {"description": "Notice or link not found"}, 409: {"description": "Match already reviewed"}},
    dependencies=ReviewAccess,
)
def review_match(
    workspace_id: uuid.UUID,
    notice_id: uuid.UUID,
    link_id: uuid.UUID,
    payload: MatchReviewRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> MatchReviewResponse:
    return service.review_match(
        db, workspace_id, notice_id, link_id, payload, actor=current_user
    )


@router.post(
    "/imports/csv/preview",
    response_model=CsvPreviewResponse,
    summary="Preview a CSV import",
    dependencies=DataAccess,
)
def preview_csv(
    workspace_id: uuid.UUID, payload: CsvPreviewRequest, db: DbSession
) -> CsvPreviewResponse:
    return service.preview_csv(
        db,
        workspace_id,
        csv_text=payload.csv_text,
        source_name=payload.source_name,
        file_name=payload.file_name,
    )


@router.post(
    "/imports/csv",
    response_model=ImportResult,
    status_code=status.HTTP_201_CREATED,
    summary="Import a CSV file",
    dependencies=DataAccess,
)
def import_csv(
    workspace_id: uuid.UUID,
    payload: CsvImportRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> ImportResult:
    return service.import_csv(
        db,
        workspace_id,
        csv_text=payload.csv_text,
        source_name=payload.source_name,
        source_type=payload.source_type,
        file_name=payload.file_name,
        actor=current_user,
    )


@router.get("/imports", response_model=ImportJobListResponse, summary="List import jobs")
def list_import_jobs(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    job_status: Annotated[ImportJobStatus | None, Query(alias="status")] = None,
    source_name: Annotated[str | None, Query()] = None,
) -> ImportJobListResponse:
    return service.list_import_jobs(
        db,
        workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        job_status=job_status,
        source_name=source_name,
    )


@router.get("/imports/{job_id}", response_model=ImportJobDetail, summary="Import job detail")
def get_import_job(
    workspace_id: uuid.UUID, job_id: uuid.UUID, db: DbSession
) -> ImportJobDetail:
    return service.get_import_job(db, workspace_id, job_id)


@router.get("/imports/{job_id}/errors", response_model=list[ImportIssue], summary="Import job errors")
def list_import_errors(
    workspace_id: uuid.UUID,
    job_id: uuid.UUID,
    db: DbSession,
    severity: Annotated[str | None, Query()] = None,
) -> list:
    from app.models.procurement import ImportSeverity

    parsed = ImportSeverity(severity) if severity else None
    return service.list_import_errors(db, workspace_id, job_id, severity=parsed)


@organization_router.get("/{organization_id}/procurement-notices", response_model=NoticeListResponse, summary="Notices linked to an organization")
def organization_procurement_notices(
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    notice_status: Annotated[ProcurementNoticeStatus | None, Query(alias="status")] = None,
    has_pending_matches: Annotated[bool | None, Query()] = None,
    sort: Annotated[Literal["publication_date", "submission_deadline", "first_seen", "updated", "title"], Query()] = "first_seen",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> NoticeListResponse:
    if db.scalar(
        select(Organization.id).where(
            Organization.id == organization_id,
            Organization.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return service.list_notices(
        db,
        workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        q=q,
        notice_status=notice_status,
        linked_organization_id=organization_id,
        has_pending_matches=has_pending_matches,
        sort=sort,
        order=order,
    )
