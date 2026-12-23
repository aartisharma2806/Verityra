"""Source documents and the source records linked to organizations."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum as PyEnum

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DocumentType(str, PyEnum):
    REGISTRY_FILING = "registry_filing"
    PROCUREMENT_NOTICE = "procurement_notice"
    GAZETTE_NOTICE = "gazette_notice"
    AWARD_NOTICE = "award_notice"
    OTHER = "other"


class SourceType(str, PyEnum):
    REGISTRY = "registry"
    PROCUREMENT = "procurement"
    GAZETTE = "gazette"
    AWARD = "award"
    MANUAL = "manual"
    OTHER = "other"


def _string_enum(enum_cls: type[PyEnum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=30,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class SourceDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A stored document or filing that evidence can point to.

    A URL is stored only when a real source URL exists. Demo and manual entries
    keep ``url`` empty instead of inventing one.
    """

    __tablename__ = "source_documents"

    title: Mapped[str] = mapped_column(String(400), nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    document_type: Mapped[DocumentType] = mapped_column(
        _string_enum(DocumentType, "document_type"),
        nullable=False,
        default=DocumentType.OTHER,
        server_default=text("'other'"),
    )
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    records: Mapped[list["SourceRecord"]] = relationship(back_populates="source_document")

    __table_args__ = (
        CheckConstraint("btrim(title) <> ''", name="ck_source_documents_title_not_blank"),
        CheckConstraint("btrim(source_name) <> ''", name="ck_source_documents_source_name_not_blank"),
        CheckConstraint(
            "url IS NULL OR url LIKE 'http://%' OR url LIKE 'https://%'",
            name="ck_source_documents_url_scheme",
        ),
    )


class SourceRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A record extracted from a source for one organization.

    Provenance fields (source name, source URL, retrieval time, excerpt) stay on
    the record so a factual claim can always be traced back.
    """

    __tablename__ = "source_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(
        _string_enum(SourceType, "source_type"),
        nullable=False,
        default=SourceType.OTHER,
        server_default=text("'other'"),
    )
    external_reference: Mapped[str | None] = mapped_column(String(150), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Optional structured values extracted from this record (legal_name,
    # registration_identifier, address, country, website). The original excerpt
    # is never changed; these derived values exist only for side-by-side
    # comparison. NULL means no structured values were extracted.
    extracted_fields: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    organization: Mapped["Organization"] = relationship(back_populates="source_records")
    source_document: Mapped[SourceDocument | None] = relationship(back_populates="records")

    __table_args__ = (
        CheckConstraint("btrim(source_name) <> ''", name="ck_source_records_source_name_not_blank"),
        CheckConstraint(
            "source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'",
            name="ck_source_records_source_url_scheme",
        ),
        Index("ix_source_records_organization_created", "organization_id", "created_at"),
    )
