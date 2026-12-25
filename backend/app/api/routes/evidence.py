"""Evidence Explorer endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, pagination_params
from app.core.database import get_db
from app.schemas.evidence_explorer import (
    EvidenceDetail,
    EvidenceListResponse,
    EvidenceSummary,
)
from app.services import evidence_explorer as service

router = APIRouter(prefix="/evidence", tags=["evidence"])

DbSession = Annotated[Session, Depends(get_db)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]


@router.get("", response_model=EvidenceListResponse, summary="List evidence")
def list_evidence(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str | None, Query()] = None,
    evidence_type: Annotated[str | None, Query()] = None,
    source_type: Annotated[str | None, Query()] = None,
    organization_id: Annotated[uuid.UUID | None, Query()] = None,
    notice_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    has_discrepancy: Annotated[bool | None, Query()] = None,
) -> EvidenceListResponse:
    if evidence_type and evidence_type not in service.EVIDENCE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="evidence_type must be one of: " + ", ".join(service.EVIDENCE_TYPES),
        )
    return service.list_evidence(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        q=q,
        evidence_type=evidence_type,
        source_type=source_type,
        organization_id=organization_id,
        notice_id=notice_id,
        date_from=date_from,
        date_to=date_to,
        has_discrepancy=has_discrepancy,
    )


@router.get("/summary", response_model=EvidenceSummary, summary="Evidence overview statistics")
def evidence_summary(workspace_id: uuid.UUID, db: DbSession) -> EvidenceSummary:
    return service.get_summary(db, workspace_id)


@router.get("/{evidence_id}", response_model=EvidenceDetail, summary="Evidence detail")
def evidence_detail(workspace_id: uuid.UUID, evidence_id: str, db: DbSession) -> EvidenceDetail:
    return service.get_evidence(db, workspace_id, evidence_id)
