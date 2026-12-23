"""Request and response schemas for research reports and their export."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.reports import ReportItemType, ReportStatus
from app.schemas.common import PageResponse


def _clean_optional(value: str | None, limit: int, field: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        raise ValueError(f"{field} must be at most {limit} characters")
    return cleaned


class ReportItemCreate(BaseModel):
    item_type: ReportItemType
    item_ref: str = Field(min_length=1, max_length=120)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("item_ref")
    @classmethod
    def _clean_ref(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("item_ref must not be blank")
        return cleaned

    @field_validator("note")
    @classmethod
    def _clean_note(cls, value: str | None) -> str | None:
        return _clean_optional(value, 2000, "note")


class ReportCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    analyst_observations: str | None = Field(default=None, max_length=20000)
    findings: str | None = Field(default=None, max_length=20000)
    status: ReportStatus = ReportStatus.DRAFT
    items: list[ReportItemCreate] = Field(default_factory=list, max_length=200)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("title must not be blank")
        return cleaned

    @field_validator("description", "analyst_observations", "findings")
    @classmethod
    def _clean_text(cls, value: str | None) -> str | None:
        return _clean_optional(value, 20000, "text")


class ReportUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    analyst_observations: str | None = Field(default=None, max_length=20000)
    findings: str | None = Field(default=None, max_length=20000)
    status: ReportStatus | None = None
    items: list[ReportItemCreate] | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("title cannot be null")
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("title must not be blank")
        return cleaned

    @field_validator("description", "analyst_observations", "findings")
    @classmethod
    def _clean_text(cls, value: str | None) -> str | None:
        return _clean_optional(value, 20000, "text")

    @field_validator("status")
    @classmethod
    def _clean_status(cls, value: ReportStatus | None) -> ReportStatus:
        if value is None:
            raise ValueError("status cannot be null")
        return value


class ReportItemRead(BaseModel):
    id: uuid.UUID
    item_type: ReportItemType
    item_ref: str
    item_id: uuid.UUID | None
    label: str
    note: str | None
    snapshot: dict
    position: int
    created_at: datetime


class ReportSummary(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: ReportStatus
    item_count: int
    created_by_name: str | None
    created_at: datetime
    updated_at: datetime


class ReportListResponse(PageResponse[ReportSummary]):
    pass


class ReportFindingSource(BaseModel):
    """One inspectable source reference inside a report section."""

    label: str
    source_name: str | None = None
    source_url: str | None = None
    source_document_title: str | None = None
    retrieved_at: datetime | None = None
    value: str | None = None


class ReportSection(BaseModel):
    key: str
    title: str
    kind: str
    items: list[dict]
    source_references: list[ReportFindingSource]
    note: str


class ReportDetail(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: ReportStatus
    analyst_observations: str | None
    findings: str | None
    created_by_id: uuid.UUID | None
    created_by_name: str | None
    created_at: datetime
    updated_at: datetime
    items: list[ReportItemRead]
    sections: list[ReportSection]
    limitations: list[str]
    source_references: list[ReportFindingSource]


class ReportExportResponse(BaseModel):
    report_id: uuid.UUID
    file_name: str
    media_type: str
    content: str
    generated_at: datetime
