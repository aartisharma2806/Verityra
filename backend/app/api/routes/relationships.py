"""Relationship Intelligence Graph endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.models.relationship import (
    RelationshipReviewDecision,
    RelationshipStatus,
    RelationshipType,
)
from app.models.user import User, WorkspaceRole
from app.schemas.relationship import (
    GraphResponse,
    RelationshipCreate,
    RelationshipDetail,
    RelationshipEvidenceCreate,
    RelationshipListResponse,
    RelationshipReviewListResponse,
    RelationshipReviewRequest,
    RelationshipStats,
    RelationshipTypeListResponse,
    RelationshipTypeRead,
)
from app.services import relationships as service
from app.services.relationship_types import enabled_relationship_types

router = APIRouter(prefix="/relationships", tags=["relationships"])
organization_router = APIRouter(prefix="/organizations", tags=["relationships"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
DataAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]
ReviewAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.REVIEWER))]
_MAX_GRAPH_DEPTH = max(1, int(get_settings().relationship_graph_max_depth))


@router.get(
    "/types",
    response_model=RelationshipTypeListResponse,
    summary="List configurable relationship types",
    description=(
        "Returns the enabled relationship types with their direction and guidance. "
        "Shared addresses and procurement links are documented links only and do not imply ownership or control."
    ),
)
def list_relationship_types() -> RelationshipTypeListResponse:
    items = [
        RelationshipTypeRead(
            value=item.value,
            label=item.label,
            directed=item.directed,
            description=item.description,
            caution=item.caution,
        )
        for item in enabled_relationship_types()
    ]
    return RelationshipTypeListResponse(items=items)


@router.get("/summary", response_model=RelationshipStats, summary="Relationship counts by status")
def relationship_summary(workspace_id: uuid.UUID, db: DbSession) -> RelationshipStats:
    return service.get_stats(db, workspace_id)


@router.get(
    "/graph",
    response_model=GraphResponse,
    summary="Retrieve relationship graph data",
    description=(
        "Returns organization nodes and relationship edges. Pass organization_id to walk up to "
        "depth hops from one organization for graph expansion."
    ),
    responses={404: {"description": "Organization not found"}},
)
def get_relationship_graph(
    workspace_id: uuid.UUID,
    db: DbSession,
    organization_id: Annotated[
        uuid.UUID | None, Query(description="Focus organization for a local graph expansion.")
    ] = None,
    depth: Annotated[
        int | None,
        Query(ge=1, le=_MAX_GRAPH_DEPTH, description="Hops to walk from the focus organization."),
    ] = None,
    relationship_status: Annotated[
        RelationshipStatus | None, Query(alias="status", description="Filter edges by status.")
    ] = None,
    relationship_type: Annotated[
        RelationshipType | None, Query(description="Filter edges by relationship type.")
    ] = None,
) -> GraphResponse:
    return service.get_graph(
        db,
        workspace_id=workspace_id,
        organization_id=organization_id,
        depth=depth,
        status_filter=relationship_status,
        relationship_type=relationship_type,
    )


@router.post(
    "",
    response_model=RelationshipDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Create a proposed relationship",
    description=(
        "Creates a proposed relationship with at least one stored evidence row. "
        "Evidence must reference an existing source record for the source or target organization. "
        "Source URLs are copied from stored records and are never invented."
    ),
    responses={
        404: {"description": "Organization or source record not found"},
        409: {"description": "Duplicate relationship or duplicate evidence"},
        422: {"description": "Validation error, self-link or disabled relationship type"},
    },
    dependencies=DataAccess,
)
def create_relationship(
    workspace_id: uuid.UUID,
    payload: RelationshipCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> RelationshipDetail:
    return service.create_relationship(db, workspace_id, payload, actor=current_user)


@router.get("", response_model=RelationshipListResponse, summary="List relationships")
def list_relationships(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    relationship_status: Annotated[
        RelationshipStatus | None, Query(alias="status", description="Filter by status.")
    ] = None,
    relationship_type: Annotated[
        RelationshipType | None, Query(description="Filter by relationship type.")
    ] = None,
    organization_id: Annotated[
        uuid.UUID | None, Query(description="Only relationships where this organization is a party.")
    ] = None,
    order: Annotated[Literal["asc", "desc"], Query(description="Created time order.")] = "desc",
) -> RelationshipListResponse:
    return service.list_relationships(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        status_filter=relationship_status,
        relationship_type=relationship_type,
        organization_id=organization_id,
        order=order,
    )


@router.get(
    "/{relationship_id}",
    response_model=RelationshipDetail,
    summary="Retrieve relationship details",
    responses={404: {"description": "Relationship not found"}},
)
def get_relationship(
    workspace_id: uuid.UUID, relationship_id: uuid.UUID, db: DbSession
) -> RelationshipDetail:
    return service.get_relationship_detail(db, workspace_id, relationship_id)


@router.get(
    "/{relationship_id}/reviews",
    response_model=RelationshipReviewListResponse,
    summary="Retrieve relationship review history",
    responses={404: {"description": "Relationship not found"}},
)
def list_relationship_reviews(
    workspace_id: uuid.UUID, relationship_id: uuid.UUID, db: DbSession
) -> RelationshipReviewListResponse:
    return service.list_relationship_reviews(db, workspace_id, relationship_id)


@router.post(
    "/{relationship_id}/evidence",
    response_model=RelationshipDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Add relationship evidence",
    description="Attach another source-backed evidence row to a proposed relationship.",
    responses={
        404: {"description": "Relationship or source record not found"},
        409: {"description": "Relationship is not proposed, or the source record is already attached"},
        422: {"description": "Source record does not belong to either organization or excerpt is missing"},
    },
    dependencies=DataAccess,
)
def add_relationship_evidence(
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: RelationshipEvidenceCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> RelationshipDetail:
    return service.add_relationship_evidence(
        db, workspace_id, relationship_id, payload, actor=current_user
    )


def _decide(
    db: Session,
    workspace_id: uuid.UUID,
    actor: User,
    relationship_id: uuid.UUID,
    decision: RelationshipReviewDecision,
    payload: RelationshipReviewRequest,
) -> RelationshipDetail:
    return service.decide_relationship(
        db,
        workspace_id,
        relationship_id,
        decision,
        review_notes=payload.review_notes,
        reviewer_id=payload.reviewer_id,
        actor=actor,
    )


@router.post(
    "/{relationship_id}/submit",
    response_model=RelationshipDetail,
    summary="Submit a relationship for review",
    description="Records a review action from the reviewer. The relationship stays proposed until verified or rejected.",
    responses={
        404: {"description": "Relationship or reviewer not found"},
        409: {"description": "Relationship is already verified or rejected, or no reviewer exists"},
    },
    dependencies=DataAccess,
)
def submit_relationship(
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: RelationshipReviewRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> RelationshipDetail:
    return _decide(
        db, workspace_id, current_user, relationship_id, RelationshipReviewDecision.SUBMIT_FOR_REVIEW, payload
    )


@router.post(
    "/{relationship_id}/verify",
    response_model=RelationshipDetail,
    summary="Verify a relationship",
    description="Marks a proposed relationship verified. At least one stored evidence row is required.",
    responses={
        404: {"description": "Relationship or reviewer not found"},
        409: {"description": "No supporting evidence, relationship is final, or no reviewer exists"},
    },
    dependencies=ReviewAccess,
)
def verify_relationship(
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: RelationshipReviewRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> RelationshipDetail:
    return _decide(db, workspace_id, current_user, relationship_id, RelationshipReviewDecision.VERIFY, payload)


@router.post(
    "/{relationship_id}/reject",
    response_model=RelationshipDetail,
    summary="Reject a relationship",
    responses={
        404: {"description": "Relationship or reviewer not found"},
        409: {"description": "Relationship is final, or no reviewer exists"},
    },
    dependencies=ReviewAccess,
)
def reject_relationship(
    workspace_id: uuid.UUID,
    relationship_id: uuid.UUID,
    payload: RelationshipReviewRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> RelationshipDetail:
    return _decide(db, workspace_id, current_user, relationship_id, RelationshipReviewDecision.REJECT, payload)


@organization_router.get(
    "/{organization_id}/relationships",
    response_model=RelationshipListResponse,
    summary="Retrieve relationships for one organization",
    responses={404: {"description": "Organization not found"}},
)
def list_organization_relationships(
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    relationship_status: Annotated[
        RelationshipStatus | None, Query(alias="status", description="Filter by status.")
    ] = None,
    relationship_type: Annotated[
        RelationshipType | None, Query(description="Filter by relationship type.")
    ] = None,
    order: Annotated[Literal["asc", "desc"], Query(description="Created time order.")] = "desc",
) -> RelationshipListResponse:
    return service.get_organization_relationships(
        db,
        workspace_id,
        organization_id,
        page=pagination.page,
        page_size=pagination.page_size,
        status_filter=relationship_status,
        relationship_type=relationship_type,
        order=order,
    )
