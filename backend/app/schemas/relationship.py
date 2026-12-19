"""Request and response schemas for the relationship intelligence graph."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.evidence import SourceType
from app.models.organization import OrganizationStatus
from app.models.relationship import (
    RelationshipReviewDecision,
    RelationshipStatus,
    RelationshipType,
)
from app.schemas.common import PageResponse


def _clean_text(value: str | None, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).split())
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")
    return cleaned


def _clean_excerpt(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 4000:
        raise ValueError("evidence_excerpt must be at most 4000 characters")
    return cleaned


def _optional_url(value: str | None, field: str, max_length: int = 1000) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"{field} must start with http:// or https:// and include a host")
    return cleaned


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class RelationshipTypeRead(BaseModel):
    value: RelationshipType
    label: str
    directed: bool
    description: str
    caution: str | None


class RelationshipTypeListResponse(BaseModel):
    items: list[RelationshipTypeRead]


class RelationshipEvidenceCreate(BaseModel):
    source_record_id: uuid.UUID
    evidence_excerpt: Annotated[str | None, Field(max_length=4000)] = None
    source_url: Annotated[str | None, Field(max_length=1000)] = None
    retrieved_at: datetime | None = None
    claim_supported: Annotated[str, Field(min_length=1, max_length=500)]

    @field_validator("evidence_excerpt")
    @classmethod
    def _clean_excerpt(cls, value: str | None) -> str | None:
        return _clean_excerpt(value)

    @field_validator("source_url")
    @classmethod
    def _clean_url(cls, value: str | None) -> str | None:
        return _optional_url(value, "source_url")

    @field_validator("retrieved_at")
    @classmethod
    def _clean_retrieved_at(cls, value: datetime | None) -> datetime | None:
        return _as_utc(value)

    @field_validator("claim_supported")
    @classmethod
    def _clean_claim(cls, value: str) -> str:
        cleaned = _clean_text(value, "claim_supported", 500)
        if not cleaned:
            raise ValueError("claim_supported must not be blank")
        return cleaned


class RelationshipCreate(BaseModel):
    source_organization_id: uuid.UUID
    target_organization_id: uuid.UUID
    relationship_type: RelationshipType
    description: Annotated[str, Field(min_length=1, max_length=2000)]
    evidence: Annotated[list[RelationshipEvidenceCreate], Field(min_length=1, max_length=20)]

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str) -> str:
        cleaned = _clean_text(value, "description", 2000)
        if not cleaned:
            raise ValueError("description must not be blank")
        return cleaned

    @model_validator(mode="after")
    def _distinct_organizations(self) -> RelationshipCreate:
        if self.source_organization_id == self.target_organization_id:
            raise ValueError("source_organization_id and target_organization_id must be different")
        seen: set[uuid.UUID] = set()
        for item in self.evidence:
            if item.source_record_id in seen:
                raise ValueError("Each source record can be attached only once")
            seen.add(item.source_record_id)
        return self


class RelationshipReviewRequest(BaseModel):
    review_notes: Annotated[str | None, Field(max_length=2000)] = None
    reviewer_id: uuid.UUID | None = None

    @field_validator("review_notes")
    @classmethod
    def _clean_notes(cls, value: str | None) -> str | None:
        return _clean_text(value, "review_notes", 2000)


class RelationshipOrganizationRef(BaseModel):
    id: uuid.UUID
    canonical_name: str
    country: str
    sector: str | None
    status: OrganizationStatus
    registration_identifier: str | None


class RelationshipEvidenceRead(BaseModel):
    id: uuid.UUID
    relationship_id: uuid.UUID
    source_record_id: uuid.UUID
    source_document_id: uuid.UUID | None
    source_document_title: str | None
    source_name: str
    source_type: SourceType
    external_reference: str | None
    evidence_excerpt: str
    source_url: str | None
    retrieved_at: datetime | None
    claim_supported: str
    created_at: datetime


class RelationshipReviewRead(BaseModel):
    id: uuid.UUID
    relationship_id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewer_name: str | None
    decision: RelationshipReviewDecision
    review_notes: str | None
    created_at: datetime


class RelationshipSummary(BaseModel):
    id: uuid.UUID
    source_organization: RelationshipOrganizationRef
    target_organization: RelationshipOrganizationRef
    relationship_type: RelationshipType
    directed: bool
    description: str
    status: RelationshipStatus
    evidence_count: int
    created_at: datetime
    updated_at: datetime


class RelationshipDetail(RelationshipSummary):
    evidence: list[RelationshipEvidenceRead]
    review_history: list[RelationshipReviewRead]
    allowed_actions: list[RelationshipReviewDecision]
    type_caution: str | None


class RelationshipListResponse(PageResponse[RelationshipSummary]):
    pass


class RelationshipReviewListResponse(BaseModel):
    items: list[RelationshipReviewRead]
    total: int


class RelationshipStats(BaseModel):
    total: int
    proposed: int
    verified: int
    rejected: int
    evidence_total: int


class GraphNode(BaseModel):
    id: uuid.UUID
    canonical_name: str
    country: str
    sector: str | None
    status: OrganizationStatus
    registration_identifier: str | None
    address: str | None


class GraphEdge(BaseModel):
    id: uuid.UUID
    source_organization_id: uuid.UUID
    target_organization_id: uuid.UUID
    relationship_type: RelationshipType
    directed: bool
    status: RelationshipStatus
    description: str
    evidence_count: int
    created_at: datetime
    updated_at: datetime


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    node_count: int
    edge_count: int
    focus_organization_id: uuid.UUID | None
    depth: int
    status_filter: RelationshipStatus | None
    type_filter: RelationshipType | None
