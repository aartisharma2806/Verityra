"""Request and response schemas for discrepancy detection and review."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.discrepancy import (
    DiscrepancyCategory,
    DiscrepancyEntityType,
    DiscrepancyReviewDecision,
    DiscrepancySeverity,
    DiscrepancyStatus,
)
from app.schemas.common import PageResponse


class DiscrepancyOrganizationRef(BaseModel):
    id: uuid.UUID
    canonical_name: str
    country: str
    registration_identifier: str | None


class DiscrepancyNoticeRef(BaseModel):
    id: uuid.UUID
    title: str
    reference_number: str | None


class DiscrepancyEvidenceRead(BaseModel):
    id: uuid.UUID
    side: str
    source_record_id: uuid.UUID | None
    notice_version_id: uuid.UUID | None
    source_document_id: uuid.UUID | None
    source_document_title: str | None
    source_name: str
    source_type: str | None
    value_text: str
    excerpt: str | None
    source_url: str | None
    source_identifier: str | None
    retrieved_at: datetime | None
    created_at: datetime


class DiscrepancySummary(BaseModel):
    id: uuid.UUID
    category: DiscrepancyCategory
    entity_type: DiscrepancyEntityType
    organization: DiscrepancyOrganizationRef | None
    notice: DiscrepancyNoticeRef | None
    field_name: str
    severity: DiscrepancySeverity
    status: DiscrepancyStatus
    summary: str
    current_values: dict
    evidence_count: int
    detection_count: int
    first_detected_at: datetime
    last_detected_at: datetime
    superseded_by_id: uuid.UUID | None


class DiscrepancyListResponse(PageResponse[DiscrepancySummary]):
    pass


class DiscrepancyReviewRead(BaseModel):
    id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewer_name: str | None
    decision: DiscrepancyReviewDecision
    from_status: DiscrepancyStatus | None
    to_status: DiscrepancyStatus
    review_notes: str | None
    created_at: datetime


class DiscrepancyDetail(DiscrepancySummary):
    detection_reason: str
    rule_version: str
    evidence: list[DiscrepancyEvidenceRead]
    review_history: list[DiscrepancyReviewRead]
    allowed_actions: list[DiscrepancyReviewDecision]
    status_note: str
    superseded_by: uuid.UUID | None


class DiscrepancyReviewRequest(BaseModel):
    review_notes: str | None = Field(default=None, max_length=4000)
    reviewer_id: uuid.UUID | None = None

    @field_validator("review_notes")
    @classmethod
    def _clean_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 4000:
            raise ValueError("review_notes must be at most 4000 characters")
        return cleaned


class DiscrepancyStatusCounts(BaseModel):
    total: int
    pending: int
    investigating: int
    confirmed: int
    rejected: int
    deferred: int
    resolved: int


class DiscrepancySummaryResponse(BaseModel):
    counts: DiscrepancyStatusCounts
    by_category: dict[str, int]
    by_severity: dict[str, int]
    superseded: int
    generated_at: datetime


class DetectionRequest(BaseModel):
    organization_id: uuid.UUID | None = None
    notice_id: uuid.UUID | None = None


class DetectionResponse(BaseModel):
    scanned_organizations: int
    scanned_notices: int
    created: int
    updated: int
    superseded: int
    unchanged: int
    findings_by_category: dict[str, int]
    generated_at: datetime
    rules: list[str]
    notes: list[str]
