"""Schemas for the unified Evidence Explorer.

Evidence is not one physical table. Each item is a view over an existing
provenance record and keeps a composite id of ``type:uuid``.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import PageResponse

EvidenceType = Literal[
    "source_record",
    "source_document",
    "organization_alias",
    "relationship_evidence",
    "notice_version",
    "notice_event",
    "discrepancy",
]


class EvidenceOrganizationRef(BaseModel):
    id: uuid.UUID
    canonical_name: str
    country: str


class EvidenceNoticeRef(BaseModel):
    id: uuid.UUID
    title: str
    reference_number: str | None


class EvidenceSourceRef(BaseModel):
    source_document_id: uuid.UUID | None = None
    source_document_title: str | None = None
    source_name: str
    source_type: str
    source_url: str | None = None
    external_reference: str | None = None
    retrieved_at: datetime | None = None
    publication_date: str | None = None


class EvidenceItem(BaseModel):
    id: str
    evidence_type: EvidenceType
    title: str
    excerpt: str | None
    description: str | None
    source: EvidenceSourceRef
    organization: EvidenceOrganizationRef | None = None
    notice: EvidenceNoticeRef | None = None
    occurred_at: datetime | None
    created_at: datetime | None
    has_discrepancy: bool
    discrepancy_count: int
    provenance_note: str | None
    missing_information: list[str]


class EvidenceListResponse(PageResponse[EvidenceItem]):
    pass


class EvidenceDetail(EvidenceItem):
    related_evidence: list[EvidenceItem]
    related_discrepancies: list[dict]
    version_history: list[dict]
    original_content: str | None
    content_available: bool
    content_unavailable_reason: str | None


class EvidenceFixtureCounts(BaseModel):
    source_records: int
    source_documents: int
    organization_aliases: int
    relationship_evidence: int
    notice_versions: int
    notice_events: int
    discrepancies: int


class EvidenceSummary(BaseModel):
    total_evidence: int
    source_documents: int
    organization_linked: int
    notice_linked: int
    discrepancy_linked: int
    recently_added: int
    recent_window_days: int
    counts_by_type: EvidenceFixtureCounts
    generated_at: datetime
    notes: list[str]
