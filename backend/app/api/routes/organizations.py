"""Organization Intelligence endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.database import get_db
from app.models.evidence import SourceType
from app.models.organization import OrganizationStatus
from app.models.user import User, WorkspaceRole
from app.schemas.evidence import SourceRecordListResponse
from app.schemas.organization import (
    OrganizationAliasListResponse,
    OrganizationCreate,
    OrganizationListResponse,
    OrganizationRead,
    OrganizationSearchResponse,
    OrganizationUpdate,
)
from app.services import organizations as service

router = APIRouter(prefix="/organizations", tags=["organizations"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
WriteAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]


@router.post(
    "",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organization",
    responses={409: {"description": "Registration identifier already exists"}},
    dependencies=WriteAccess,
)
def create_organization(
    workspace_id: uuid.UUID,
    payload: OrganizationCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> OrganizationRead:
    return service.create_organization(db, workspace_id, payload, actor=current_user)


@router.get(
    "",
    response_model=OrganizationListResponse,
    summary="List organizations",
)
def list_organizations(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    country: Annotated[str | None, Query(max_length=100, description="Exact country name, case-insensitive.")] = None,
    sector: Annotated[str | None, Query(max_length=120, description="Exact sector name, case-insensitive.")] = None,
    org_status: Annotated[OrganizationStatus | None, Query(alias="status", description="Filter by status.")] = None,
    sort: Annotated[Literal["name", "created_at"], Query(description="Sort field.")] = "name",
    order: Annotated[Literal["asc", "desc"], Query(description="Sort direction.")] = "asc",
) -> OrganizationListResponse:
    return service.list_organizations(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        country=country,
        sector=sector,
        status_filter=org_status,
        sort=sort,
        order=order,
    )


@router.get(
    "/search",
    response_model=OrganizationSearchResponse,
    summary="Search organizations",
    description=(
        "Search by canonical name, alias, registration identifier, country or sector. "
        "Every query token must match at least one searchable field."
    ),
)
def search_organizations(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    q: Annotated[str, Query(min_length=1, max_length=200, description="Search text.")],
    country: Annotated[str | None, Query(max_length=100)] = None,
    sector: Annotated[str | None, Query(max_length=120)] = None,
    org_status: Annotated[OrganizationStatus | None, Query(alias="status")] = None,
) -> OrganizationSearchResponse:
    if not q.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Search query must not be blank.",
        )
    return service.search_organizations(
        db,
        workspace_id=workspace_id,
        q=q,
        page=pagination.page,
        page_size=pagination.page_size,
        country=country,
        sector=sector,
        status_filter=org_status,
    )


@router.get(
    "/{organization_id}",
    response_model=OrganizationRead,
    summary="Retrieve one organization",
    responses={404: {"description": "Organization not found"}},
)
def get_organization(
    workspace_id: uuid.UUID, organization_id: uuid.UUID, db: DbSession
) -> OrganizationRead:
    return service.get_organization_detail(db, workspace_id, organization_id)


@router.patch(
    "/{organization_id}",
    response_model=OrganizationRead,
    summary="Update an organization",
    responses={
        404: {"description": "Organization not found"},
        409: {"description": "Registration identifier already exists"},
    },
    dependencies=WriteAccess,
)
def update_organization(
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    payload: OrganizationUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> OrganizationRead:
    return service.update_organization(
        db, workspace_id, organization_id, payload, actor=current_user
    )


@router.get(
    "/{organization_id}/aliases",
    response_model=OrganizationAliasListResponse,
    summary="List organization aliases",
    responses={404: {"description": "Organization not found"}},
)
def list_organization_aliases(
    workspace_id: uuid.UUID, organization_id: uuid.UUID, db: DbSession
) -> OrganizationAliasListResponse:
    return service.list_aliases(db, workspace_id, organization_id)


@router.get(
    "/{organization_id}/source-records",
    response_model=SourceRecordListResponse,
    summary="List source records for an organization",
    responses={404: {"description": "Organization not found"}},
)
def list_organization_source_records(
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    source_type: Annotated[SourceType | None, Query(description="Filter by source type.")] = None,
) -> SourceRecordListResponse:
    return service.list_source_records(
        db,
        workspace_id,
        organization_id,
        page=pagination.page,
        page_size=pagination.page_size,
        source_type=source_type,
    )
