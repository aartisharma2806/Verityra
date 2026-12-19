"""Request and response schemas for entity resolution."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.entity_resolution import ReviewDecision, ReviewStatus
from app.models.organization import OrganizationStatus
from app.schemas.common import PageResponse


class OrganizationBrief(BaseModel):
    id: uuid.UUID
    canonical_name: str
    normalized_name: str
    registration_identifier: str | None
    country: str
    sector: str | None
    address: str | None
    status: OrganizationStatus


class SignalRead(BaseModel):
    key: str
    label: str
    weight: float
    status: str
    value: float | None
    contribution: float
    detail: str
    conflict: bool


class ConflictRead(BaseModel):
    key: str
    label: str
    detail: str


class CandidateSummary(BaseModel):
    id: uuid.UUID
    organization_a: OrganizationBrief
    organization_b: OrganizationBrief
    match_score: float
    review_status: ReviewStatus
    identifier_conflict: bool
    top_signals: list[SignalRead]
    match_explanation: str
    created_at: datetime
    updated_at: datetime


class CandidateListResponse(PageResponse[CandidateSummary]):
    pass


class CandidateAliasRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alias: str
    alias_type: str


class CandidateOrganization(BaseModel):
    id: uuid.UUID
    canonical_name: str
    normalized_name: str
    normalized_aliases: list[str]
    aliases: list[CandidateAliasRead]
    registration_identifier: str | None
    identifier_type: str | None
    country: str
    sector: str | None
    address: str | None
    website: str | None
    description: str | None
    status: OrganizationStatus
    created_at: datetime
    updated_at: datetime


class ReviewRead(BaseModel):
    id: uuid.UUID
    candidate_id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewer_name: str | None
    decision: ReviewDecision
    review_notes: str | None
    created_at: datetime


class CandidateDetail(BaseModel):
    id: uuid.UUID
    organization_a: CandidateOrganization
    organization_b: CandidateOrganization
    match_score: float
    review_status: ReviewStatus
    match_explanation: str
    identifier_conflict: bool
    signals: list[SignalRead]
    conflicts: list[ConflictRead]
    missing: list[str]
    generated_by: list[str]
    blocking_reasons: list[str]
    name_comparison: dict
    weights: dict[str, float]
    identifier_conflict_penalty: float
    method: str
    score_scale: str
    allowed_actions: list[ReviewDecision]
    review_history: list[ReviewRead]
    created_at: datetime
    updated_at: datetime


class ExplanationResponse(BaseModel):
    candidate_id: uuid.UUID
    match_score: float
    identifier_conflict: bool
    explanation: str
    signals: list[SignalRead]
    conflicts: list[ConflictRead]
    missing: list[str]
    generated_by: list[str]
    blocking_reasons: list[str]
    name_comparison: dict
    weights: dict[str, float]
    identifier_conflict_penalty: float
    method: str
    score_scale: str


class ReviewListResponse(BaseModel):
    items: list[ReviewRead]
    total: int


class CandidateStats(BaseModel):
    total: int
    pending: int
    accepted: int
    rejected: int
    deferred: int


class CandidateGenerateResponse(BaseModel):
    organizations_scanned: int
    blocks_considered: int
    blocks_skipped: int
    pairs_evaluated: int
    pairs_below_threshold: int
    candidates_created: int
    candidates_skipped_existing: int
    threshold: float
    weights: dict[str, float]


class ReviewDecisionRequest(BaseModel):
    review_notes: Annotated[str | None, Field(max_length=2000)] = None
    reviewer_id: uuid.UUID | None = None

    @field_validator("review_notes")
    @classmethod
    def _clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return cleaned


SortField = Literal["score", "created_at"]
SortOrder = Literal["asc", "desc"]
