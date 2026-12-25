"""Entity Match Review endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import Pagination, get_current_user, pagination_params, require_workspace_roles
from app.core.database import get_db
from app.models.entity_resolution import ReviewDecision, ReviewStatus
from app.models.user import User, WorkspaceRole
from app.schemas.entity import (
    CandidateDetail,
    CandidateGenerateResponse,
    CandidateListResponse,
    CandidateStats,
    ExplanationResponse,
    ReviewDecisionRequest,
    ReviewListResponse,
)
from app.services import entity_candidates as service

router = APIRouter(prefix="/entity-candidates", tags=["entity-resolution"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
PaginationDep = Annotated[Pagination, Depends(pagination_params)]
DataAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.ANALYST))]
ReviewAccess = [Depends(require_workspace_roles(WorkspaceRole.ADMIN, WorkspaceRole.REVIEWER))]


@router.post(
    "/generate",
    response_model=CandidateGenerateResponse,
    summary="Generate entity match candidates",
    description=(
        "Compare organizations that share blocking keys (name tokens, name prefix, registration identifier) "
        "and create candidate pairs at or above the score threshold. Existing pairs are kept unchanged."
    ),
    dependencies=DataAccess,
)
def generate_candidates(
    workspace_id: uuid.UUID, db: DbSession, current_user: CurrentUser
) -> CandidateGenerateResponse:
    return service.generate_candidates(db, workspace_id, actor=current_user)


@router.get("/summary", response_model=CandidateStats, summary="Candidate counts by review status")
def candidate_summary(workspace_id: uuid.UUID, db: DbSession) -> CandidateStats:
    return service.get_stats(db, workspace_id)


@router.get("", response_model=CandidateListResponse, summary="List entity match candidates")
def list_candidates(
    workspace_id: uuid.UUID,
    db: DbSession,
    pagination: PaginationDep,
    review_status: Annotated[
        ReviewStatus | None, Query(alias="status", description="Filter by review status.")
    ] = None,
    min_score: Annotated[float | None, Query(ge=0, le=100, description="Minimum match score.")] = None,
    sort: Annotated[Literal["score", "created_at"], Query(description="Sort field.")] = "score",
    order: Annotated[Literal["asc", "desc"], Query(description="Sort direction.")] = "desc",
) -> CandidateListResponse:
    return service.list_candidates(
        db,
        workspace_id=workspace_id,
        page=pagination.page,
        page_size=pagination.page_size,
        status_filter=review_status,
        min_score=min_score,
        sort=sort,
        order=order,
    )


@router.get(
    "/{candidate_id}",
    response_model=CandidateDetail,
    summary="Retrieve one candidate with its explanation and review history",
    responses={404: {"description": "Candidate not found"}},
)
def get_candidate(
    workspace_id: uuid.UUID, candidate_id: uuid.UUID, db: DbSession
) -> CandidateDetail:
    return service.get_candidate_detail(db, workspace_id, candidate_id)


@router.get(
    "/{candidate_id}/explanation",
    response_model=ExplanationResponse,
    summary="Retrieve matching explanations for a candidate",
    responses={404: {"description": "Candidate not found"}},
)
def get_candidate_explanation(
    workspace_id: uuid.UUID, candidate_id: uuid.UUID, db: DbSession
) -> ExplanationResponse:
    return service.get_candidate_explanation(db, workspace_id, candidate_id)


@router.get(
    "/{candidate_id}/reviews",
    response_model=ReviewListResponse,
    summary="Retrieve candidate review history",
    responses={404: {"description": "Candidate not found"}},
)
def list_candidate_reviews(
    workspace_id: uuid.UUID, candidate_id: uuid.UUID, db: DbSession
) -> ReviewListResponse:
    return service.list_reviews(db, workspace_id, candidate_id)


def _decide(
    db: Session,
    workspace_id: uuid.UUID,
    actor: User,
    candidate_id: uuid.UUID,
    decision: ReviewDecision,
    payload: ReviewDecisionRequest,
) -> CandidateDetail:
    return service.decide_candidate(
        db,
        workspace_id,
        candidate_id,
        decision,
        review_notes=payload.review_notes,
        reviewer_id=payload.reviewer_id,
        actor=actor,
    )


@router.post(
    "/{candidate_id}/accept",
    response_model=CandidateDetail,
    summary="Accept a candidate match",
    description=(
        "Record an accept decision and the reviewer. Both organization records stay unchanged; "
        "records are never merged or deleted."
    ),
    responses={
        404: {"description": "Candidate or reviewer not found"},
        409: {"description": "Candidate already has a final decision"},
    },
    dependencies=ReviewAccess,
)
def accept_candidate(
    workspace_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: ReviewDecisionRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> CandidateDetail:
    return _decide(db, workspace_id, current_user, candidate_id, ReviewDecision.ACCEPT, payload)


@router.post(
    "/{candidate_id}/reject",
    response_model=CandidateDetail,
    summary="Reject a candidate match",
    responses={
        404: {"description": "Candidate or reviewer not found"},
        409: {"description": "Candidate already has a final decision"},
    },
    dependencies=ReviewAccess,
)
def reject_candidate(
    workspace_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: ReviewDecisionRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> CandidateDetail:
    return _decide(db, workspace_id, current_user, candidate_id, ReviewDecision.REJECT, payload)


@router.post(
    "/{candidate_id}/defer",
    response_model=CandidateDetail,
    status_code=status.HTTP_200_OK,
    summary="Defer a candidate match",
    responses={
        404: {"description": "Candidate or reviewer not found"},
        409: {"description": "Candidate is already deferred or has a final decision"},
    },
    dependencies=ReviewAccess,
)
def defer_candidate(
    workspace_id: uuid.UUID,
    candidate_id: uuid.UUID,
    payload: ReviewDecisionRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> CandidateDetail:
    return _decide(db, workspace_id, current_user, candidate_id, ReviewDecision.DEFER, payload)
