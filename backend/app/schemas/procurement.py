"""Request and response schemas for procurement intelligence."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.procurement import (
    ImportJobStatus,
    ImportMode,
    ImportSeverity,
    MatchDecision,
    MatchStatus,
    NoticeEventType,
    NoticeRole,
    ProcurementNoticeStatus,
    ProcurementSourceType,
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


def _clean_description(value: str | None, max_length: int = 10000) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValueError(f"description must be at most {max_length} characters")
    return cleaned


def _optional_url(value: str | None, field: str = "source_url", max_length: int = 1000) -> str | None:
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


class NoticeCreate(BaseModel):
    """Manual notice creation. Missing values stay NULL; none are generated."""

    title: Annotated[str, Field(min_length=1, max_length=400)]
    reference_number: Annotated[str | None, Field(max_length=150)] = None
    source_identifier: Annotated[str | None, Field(max_length=200)] = None
    issuing_organization_name: Annotated[str | None, Field(max_length=300)] = None
    issuing_organization_id: uuid.UUID | None = None
    supplier_names: Annotated[list[str], Field(max_length=50)] = []
    category: Annotated[str | None, Field(max_length=150)] = None
    description: Annotated[str | None, Field(max_length=10000)] = None
    estimated_value: Annotated[Decimal | None, Field(ge=0, max_digits=18, decimal_places=2)] = None
    currency: Annotated[str | None, Field(max_length=3)] = None
    publication_date: date | None = None
    submission_deadline: datetime | None = None
    notice_status: ProcurementNoticeStatus | None = None
    location: Annotated[str | None, Field(max_length=200)] = None
    source_name: Annotated[str, Field(min_length=1, max_length=200)] = "Manual entry"
    source_type: ProcurementSourceType = ProcurementSourceType.MANUAL
    source_url: Annotated[str | None, Field(max_length=1000)] = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = _clean_text(value, "title", 400)
        if not cleaned:
            raise ValueError("title must not be blank")
        return cleaned

    @field_validator("reference_number", "source_identifier")
    @classmethod
    def _clean_reference(cls, value: str | None, info) -> str | None:
        return _clean_text(value, info.field_name, 200 if info.field_name == "source_identifier" else 150)

    @field_validator("issuing_organization_name")
    @classmethod
    def _clean_issuer(cls, value: str | None) -> str | None:
        return _clean_text(value, "issuing_organization_name", 300)

    @field_validator("supplier_names")
    @classmethod
    def _clean_suppliers(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            name = _clean_text(item, "supplier_names", 300)
            if name and name.casefold() not in {existing.casefold() for existing in cleaned}:
                cleaned.append(name)
        return cleaned

    @field_validator("category")
    @classmethod
    def _clean_category(cls, value: str | None) -> str | None:
        return _clean_text(value, "category", 150)

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str | None) -> str | None:
        return _clean_description(value)

    @field_validator("currency")
    @classmethod
    def _clean_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            return None
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("currency must be a three-letter code such as EUR")
        return cleaned

    @field_validator("location")
    @classmethod
    def _clean_location(cls, value: str | None) -> str | None:
        return _clean_text(value, "location", 200)

    @field_validator("source_name")
    @classmethod
    def _clean_source_name(cls, value: str) -> str:
        cleaned = _clean_text(value, "source_name", 200)
        if not cleaned:
            raise ValueError("source_name must not be blank")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def _clean_url(cls, value: str | None) -> str | None:
        return _optional_url(value)

    @field_validator("submission_deadline")
    @classmethod
    def _clean_deadline(cls, value: datetime | None) -> datetime | None:
        return _as_utc(value)

    @model_validator(mode="after")
    def _identifier_present(self) -> NoticeCreate:
        if not self.source_identifier and not self.reference_number:
            # A derived key is allowed, but the analyst must know the source name.
            if not self.title.strip():
                raise ValueError("title is required")
        return self


class CsvPreviewRequest(BaseModel):
    csv_text: Annotated[str, Field(min_length=1, max_length=2_000_000)]
    source_name: Annotated[str, Field(min_length=1, max_length=200)]
    source_type: ProcurementSourceType = ProcurementSourceType.CSV
    file_name: Annotated[str | None, Field(max_length=255)] = None

    @field_validator("source_name")
    @classmethod
    def _clean_source_name(cls, value: str) -> str:
        cleaned = _clean_text(value, "source_name", 200)
        if not cleaned:
            raise ValueError("source_name must not be blank")
        return cleaned


class CsvImportRequest(CsvPreviewRequest):
    pass


class ImportIssue(BaseModel):
    row_number: int | None
    severity: ImportSeverity
    field: str | None
    message: str
    raw_value: str | None = None


class CsvPreviewRow(BaseModel):
    row_number: int
    title: str | None
    reference_number: str | None
    source_identifier: str | None
    issuing_organization_name: str | None
    category: str | None
    estimated_value: Decimal | None
    currency: str | None
    publication_date: date | None
    submission_deadline: datetime | None
    notice_status: ProcurementNoticeStatus | None
    location: str | None
    source_url: str | None
    action: str
    existing_notice_id: uuid.UUID | None
    issues: list[ImportIssue] = []


class CsvPreviewResponse(BaseModel):
    source_name: str
    file_name: str | None
    total_rows: int
    columns: list[str]
    missing_required_columns: list[str]
    valid_rows: int
    error_rows: int
    warning_count: int
    new_notices: int
    existing_notices: int
    duplicate_rows_in_file: int
    rows: list[CsvPreviewRow]
    issues: list[ImportIssue] = []
    truncated: bool = False


class NoticeOrganizationRef(BaseModel):
    id: uuid.UUID
    canonical_name: str
    country: str
    sector: str | None
    status: str
    registration_identifier: str | None


class NoticeOrganizationLink(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    organization: NoticeOrganizationRef
    role: NoticeRole
    recorded_name: str
    match_status: MatchStatus
    match_score: float | None
    match_explanation: str | None
    match_signals: dict | None
    match_method: str
    source_record_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    allowed_review_actions: list[MatchDecision] = []


class NoticeMatchReviewRead(BaseModel):
    id: uuid.UUID
    link_id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewer_name: str | None
    decision: MatchDecision
    review_notes: str | None
    created_at: datetime


class FieldProvenance(BaseModel):
    field: str
    value: str | None
    source_name: str | None
    source_identifier: str | None
    source_url: str | None
    retrieved_at: datetime | None
    version_id: uuid.UUID | None
    import_job_id: uuid.UUID | None
    changed_at: datetime | None


class NoticeSummary(BaseModel):
    id: uuid.UUID
    title: str
    reference_number: str | None
    issuing_organization_name: str | None
    issuer_organization: NoticeOrganizationRef | None
    supplier_count: int
    category: str | None
    estimated_value: float | None
    currency: str | None
    publication_date: date | None
    submission_deadline: datetime | None
    notice_status: ProcurementNoticeStatus | None
    location: str | None
    source_name: str
    source_type: ProcurementSourceType
    source_identifier: str | None
    source_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    last_changed_at: datetime | None
    pending_match_count: int
    created_at: datetime
    updated_at: datetime


class NoticeDetail(NoticeSummary):
    description: str | None
    source_document_id: uuid.UUID | None
    source_document_title: str | None
    dedupe_key: str
    field_provenance: list[FieldProvenance]
    organization_links: list[NoticeOrganizationLink]
    version_count: int
    latest_version_retrieved_at: datetime | None
    created_event_at: datetime | None
    allowed_actions: list[str] = []


class NoticeListResponse(PageResponse[NoticeSummary]):
    pass


class NoticeVersionRead(BaseModel):
    id: uuid.UUID
    notice_id: uuid.UUID
    import_job_id: uuid.UUID | None
    source_name: str
    source_identifier: str | None
    source_url: str | None
    retrieved_at: datetime
    content_hash: str
    snapshot: dict
    raw_payload: dict | None
    change_summary: str | None
    created_at: datetime


class NoticeVersionListResponse(BaseModel):
    items: list[NoticeVersionRead]
    total: int


class NoticeEventRead(BaseModel):
    id: uuid.UUID
    notice_id: uuid.UUID
    notice_title: str | None
    version_id: uuid.UUID | None
    event_type: NoticeEventType
    field_name: str | None
    old_value: str | None
    new_value: str | None
    message: str
    created_at: datetime


class NoticeEventListResponse(PageResponse[NoticeEventRead]):
    pass


class NoticeHistoryResponse(BaseModel):
    notice_id: uuid.UUID
    versions: list[NoticeVersionRead]
    events: list[NoticeEventRead]
    last_changed_at: datetime | None


class MatchReviewRequest(BaseModel):
    decision: MatchDecision
    review_notes: Annotated[str | None, Field(max_length=2000)] = None
    reviewer_id: uuid.UUID | None = None

    @field_validator("review_notes")
    @classmethod
    def _clean_notes(cls, value: str | None) -> str | None:
        return _clean_text(value, "review_notes", 2000)


class MatchReviewResponse(BaseModel):
    link: NoticeOrganizationLink
    review: NoticeMatchReviewRead


class MonitoringSummary(BaseModel):
    total_notices: int
    open_notices: int
    closed_notices: int
    awarded_notices: int
    cancelled_notices: int
    status_unknown: int
    new_notices: int
    updated_notices: int
    closing_soon: int
    recently_closed: int
    pending_matches: int
    notices_missing_source_url: int
    new_window_days: int
    closing_soon_window_days: int
    recently_closed_window_days: int
    generated_at: datetime


class ImportJobRead(BaseModel):
    id: uuid.UUID
    source_name: str
    source_type: ProcurementSourceType
    mode: ImportMode
    status: ImportJobStatus
    file_name: str | None
    total_rows: int
    created_count: int
    updated_count: int
    unchanged_count: int
    error_count: int
    warning_count: int
    summary: str | None
    details: dict | None
    completed_at: datetime | None
    created_at: datetime


class ImportJobDetail(ImportJobRead):
    errors: list[ImportIssue]


class ImportJobListResponse(PageResponse[ImportJobRead]):
    pass


class ImportListResponse(BaseModel):
    items: list[ImportIssue]
    total: int


class ImportResult(BaseModel):
    job: ImportJobRead
    created_notices: int
    updated_notices: int
    unchanged_notices: int
    error_rows: int
    warning_count: int
    notices: list[uuid.UUID] = []


class SourceCapability(BaseModel):
    key: str
    name: str
    source_type: ProcurementSourceType
    status: str
    description: str
    live_sync: bool
    notes: list[str] = []


class SourceCapabilityListResponse(BaseModel):
    items: list[SourceCapability]
    monitoring_note: str
