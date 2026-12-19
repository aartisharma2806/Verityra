"""Response schemas for source records and their documents."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.evidence import DocumentType, SourceType
from app.schemas.common import PageResponse


class SourceDocumentBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_name: str
    document_type: DocumentType
    url: str | None
    publication_date: date | None


class SourceRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    source_document_id: uuid.UUID | None
    source_name: str
    source_type: SourceType
    external_reference: str | None
    source_url: str | None
    retrieved_at: datetime | None
    excerpt: str | None
    source_document: SourceDocumentBrief | None
    created_at: datetime
    updated_at: datetime


class SourceRecordListResponse(PageResponse[SourceRecordRead]):
    pass
