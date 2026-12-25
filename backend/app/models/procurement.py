"""Procurement notices, their source versions, events and organization links.

Provenance is kept twice on purpose:
- each stored version keeps the source payload and retrieval time, and
- the notice keeps per-field provenance so a displayed value can point to the
  exact version and source that supplied it.

Unavailable values stay NULL. The module never invents a URL, a date or a
status that the source did not supply.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, WorkspaceOwnedMixin


class ProcurementNoticeStatus(str, PyEnum):
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"
    AWARDED = "awarded"


class ProcurementSourceType(str, PyEnum):
    PORTAL = "portal"
    DATASET = "dataset"
    MANUAL = "manual"
    CSV = "csv"
    OTHER = "other"


class NoticeRole(str, PyEnum):
    ISSUER = "issuer"
    SUPPLIER = "supplier"


class MatchStatus(str, PyEnum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class MatchDecision(str, PyEnum):
    CONFIRM = "confirm"
    REJECT = "reject"


class NoticeEventType(str, PyEnum):
    CREATED = "created"
    UPDATED = "updated"
    FIELD_CHANGED = "field_changed"
    ORGANIZATION_LINKED = "organization_linked"
    MATCH_REVIEWED = "match_reviewed"


class ImportMode(str, PyEnum):
    MANUAL = "manual"
    CSV = "csv"


class ImportJobStatus(str, PyEnum):
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class ImportSeverity(str, PyEnum):
    ERROR = "error"
    WARNING = "warning"


def _string_enum(enum_cls: type[PyEnum], name: str, length: int = 30) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class ProcurementNotice(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    """The current, deduplicated state of one public procurement notice."""

    __tablename__ = "procurement_notices"

    title: Mapped[str] = mapped_column(String(400), nullable=False, index=True)
    reference_number: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    issuing_organization_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    category: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    submission_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    notice_status: Mapped[ProcurementNoticeStatus | None] = mapped_column(
        _string_enum(ProcurementNoticeStatus, "procurement_notice_status"),
        nullable=True,
        index=True,
    )
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Source provenance. ``source_url`` is NULL when the source gives none.
    source_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    source_type: Mapped[ProcurementSourceType] = mapped_column(
        _string_enum(ProcurementSourceType, "procurement_source_type"),
        nullable=False,
        default=ProcurementSourceType.MANUAL,
        server_default=text("'manual'"),
    )
    source_identifier: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    # Stable matching key inside one source: the supplied identifier, or a
    # deterministic hash of title, publication date and issuer name.
    dedupe_key: Mapped[str] = mapped_column(String(300), nullable=False)

    # Per-field provenance: field name -> source version details.
    field_provenance: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    versions: Mapped[list["ProcurementNoticeVersion"]] = relationship(
        back_populates="notice",
        order_by="ProcurementNoticeVersion.created_at.asc()",
    )
    events: Mapped[list["ProcurementNoticeEvent"]] = relationship(
        back_populates="notice",
        order_by="ProcurementNoticeEvent.created_at.asc()",
    )
    organization_links: Mapped[list["ProcurementNoticeOrganization"]] = relationship(
        back_populates="notice",
        order_by="ProcurementNoticeOrganization.created_at.asc()",
    )
    source_document = relationship("SourceDocument")

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_procurement_notices_id_workspace"),
        UniqueConstraint(
            "workspace_id",
            "source_name",
            "dedupe_key",
            name="uq_procurement_notices_source_key",
        ),
        ForeignKeyConstraint(
            ["source_document_id", "workspace_id"],
            ["source_documents.id", "source_documents.workspace_id"],
            ondelete="SET NULL (source_document_id)",
            name="fk_procurement_notices_document_workspace",
        ),
        CheckConstraint("btrim(title) <> ''", name="ck_procurement_notices_title_not_blank"),
        CheckConstraint("btrim(source_name) <> ''", name="ck_procurement_notices_source_name_not_blank"),
        CheckConstraint("btrim(dedupe_key) <> ''", name="ck_procurement_notices_key_not_blank"),
        CheckConstraint(
            "estimated_value IS NULL OR estimated_value >= 0",
            name="ck_procurement_notices_value_non_negative",
        ),
        CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'",
            name="ck_procurement_notices_currency_format",
        ),
        CheckConstraint(
            "source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'",
            name="ck_procurement_notices_source_url_scheme",
        ),
        Index("ix_procurement_notices_status_deadline", "notice_status", "submission_deadline"),
        Index("ix_procurement_notices_first_seen", "first_seen_at"),
        Index(
            "ix_procurement_notices_workspace_status_deadline",
            "workspace_id",
            "notice_status",
            "submission_deadline",
        ),
        Index("ix_procurement_notices_workspace_first_seen", "workspace_id", "first_seen_at"),
    )


class ProcurementNoticeVersion(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """One stored observation of a notice from its source.

    ``snapshot`` holds the normalized field values for this observation.
    ``raw_payload`` holds the original source row when one exists. A CSV import
    stores the parsed row object; manual entry stores the submitted fields.
    """

    __tablename__ = "procurement_notice_versions"

    notice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_identifier: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    notice: Mapped[ProcurementNotice] = relationship(back_populates="versions")
    source_document = relationship("SourceDocument")

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_procurement_notice_versions_id_workspace"),
        ForeignKeyConstraint(
            ["notice_id", "workspace_id"],
            ["procurement_notices.id", "procurement_notices.workspace_id"],
            ondelete="RESTRICT",
            name="fk_procurement_versions_notice_workspace",
        ),
        ForeignKeyConstraint(
            ["import_job_id", "workspace_id"],
            ["procurement_import_jobs.id", "procurement_import_jobs.workspace_id"],
            ondelete="SET NULL (import_job_id)",
            name="fk_procurement_versions_job_workspace",
        ),
        ForeignKeyConstraint(
            ["source_document_id", "workspace_id"],
            ["source_documents.id", "source_documents.workspace_id"],
            ondelete="SET NULL (source_document_id)",
            name="fk_procurement_versions_document_workspace",
        ),
        CheckConstraint(
            "source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'",
            name="ck_procurement_notice_versions_url_scheme",
        ),
        Index("ix_procurement_versions_notice_created", "notice_id", "created_at"),
        Index(
            "ix_procurement_versions_workspace_notice_created",
            "workspace_id",
            "notice_id",
            "created_at",
        ),
    )


class ProcurementNoticeEvent(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """Append-only notice timeline entry."""

    __tablename__ = "procurement_notice_events"

    notice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    event_type: Mapped[NoticeEventType] = mapped_column(
        _string_enum(NoticeEventType, "procurement_notice_event_type"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str | None] = mapped_column(String(60), nullable=True)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    notice: Mapped[ProcurementNotice] = relationship(back_populates="events")

    __table_args__ = (
        ForeignKeyConstraint(
            ["notice_id", "workspace_id"],
            ["procurement_notices.id", "procurement_notices.workspace_id"],
            ondelete="RESTRICT",
            name="fk_procurement_events_notice_workspace",
        ),
        ForeignKeyConstraint(
            ["version_id", "workspace_id"],
            ["procurement_notice_versions.id", "procurement_notice_versions.workspace_id"],
            ondelete="SET NULL (version_id)",
            name="fk_procurement_events_version_workspace",
        ),
        CheckConstraint("btrim(message) <> ''", name="ck_procurement_events_message_not_blank"),
        Index("ix_procurement_events_notice_created", "notice_id", "created_at"),
        Index(
            "ix_procurement_events_workspace_notice_created",
            "workspace_id",
            "notice_id",
            "created_at",
        ),
    )


class ProcurementNoticeOrganization(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    """A link between a notice and an existing Verityra organization.

    Linking never merges organizations and never changes an organization row.
    ``recorded_name`` keeps the name exactly as the procurement source wrote it.
    Every automatic match starts as ``proposed``; only a human review confirms it.
    """

    __tablename__ = "procurement_notice_organizations"

    notice_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    role: Mapped[NoticeRole] = mapped_column(
        _string_enum(NoticeRole, "procurement_notice_role"),
        nullable=False,
        index=True,
    )
    recorded_name: Mapped[str] = mapped_column(String(300), nullable=False)
    match_status: Mapped[MatchStatus] = mapped_column(
        _string_enum(MatchStatus, "procurement_match_status"),
        nullable=False,
        default=MatchStatus.PROPOSED,
        server_default=text("'proposed'"),
        index=True,
    )
    match_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    match_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    match_signals: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    match_method: Mapped[str] = mapped_column(
        String(60), nullable=False, default="rule_score", server_default=text("'rule_score'")
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    notice: Mapped[ProcurementNotice] = relationship(back_populates="organization_links")
    organization = relationship("Organization")
    source_record = relationship("SourceRecord")
    reviews: Mapped[list["ProcurementNoticeMatchReview"]] = relationship(
        back_populates="link",
        order_by="ProcurementNoticeMatchReview.created_at.desc()",
    )

    __table_args__ = (
        UniqueConstraint(
            "id", "workspace_id", name="uq_procurement_notice_organizations_id_workspace"
        ),
        UniqueConstraint(
            "notice_id", "organization_id", "role", name="uq_procurement_links_notice_org_role"
        ),
        ForeignKeyConstraint(
            ["notice_id", "workspace_id"],
            ["procurement_notices.id", "procurement_notices.workspace_id"],
            ondelete="RESTRICT",
            name="fk_procurement_links_notice_workspace",
        ),
        ForeignKeyConstraint(
            ["organization_id", "workspace_id"],
            ["organizations.id", "organizations.workspace_id"],
            ondelete="RESTRICT",
            name="fk_procurement_links_organization_workspace",
        ),
        ForeignKeyConstraint(
            ["source_record_id", "workspace_id"],
            ["source_records.id", "source_records.workspace_id"],
            ondelete="SET NULL (source_record_id)",
            name="fk_procurement_links_record_workspace",
        ),
        CheckConstraint(
            "match_score IS NULL OR (match_score >= 0 AND match_score <= 100)",
            name="ck_procurement_links_score_range",
        ),
        CheckConstraint("btrim(recorded_name) <> ''", name="ck_procurement_links_name_not_blank"),
        Index("ix_procurement_links_org_status", "organization_id", "match_status"),
        Index(
            "ix_procurement_links_workspace_org_status",
            "workspace_id",
            "organization_id",
            "match_status",
        ),
        Index("ix_procurement_links_workspace_notice", "workspace_id", "notice_id"),
    )


class ProcurementNoticeMatchReview(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """Append-only reviewer decision on a notice organization match."""

    __tablename__ = "procurement_notice_match_reviews"

    link_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    decision: Mapped[MatchDecision] = mapped_column(
        _string_enum(MatchDecision, "procurement_match_decision", length=20), nullable=False
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    link: Mapped[ProcurementNoticeOrganization] = relationship(back_populates="reviews")
    reviewer = relationship("User")

    __table_args__ = (
        ForeignKeyConstraint(
            ["link_id", "workspace_id"],
            ["procurement_notice_organizations.id", "procurement_notice_organizations.workspace_id"],
            ondelete="RESTRICT",
            name="fk_procurement_reviews_link_workspace",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="procurement_notice_match_reviews_reviewer_id_fkey",
        ),
        CheckConstraint(
            "review_notes IS NULL OR btrim(review_notes) <> ''",
            name="ck_procurement_match_reviews_notes_not_blank",
        ),
        Index("ix_procurement_match_reviews_link_created", "link_id", "created_at"),
        Index(
            "ix_procurement_match_reviews_workspace_link_created",
            "workspace_id",
            "link_id",
            "created_at",
        ),
    )


class ProcurementImportJob(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """One manual import or CSV import run."""

    __tablename__ = "procurement_import_jobs"

    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[ProcurementSourceType] = mapped_column(
        _string_enum(ProcurementSourceType, "procurement_source_type"),
        nullable=False,
        default=ProcurementSourceType.CSV,
        server_default=text("'csv'"),
    )
    mode: Mapped[ImportMode] = mapped_column(
        _string_enum(ImportMode, "procurement_import_mode"), nullable=False
    )
    status: Mapped[ImportJobStatus] = mapped_column(
        _string_enum(ImportJobStatus, "procurement_import_status"),
        nullable=False,
        default=ImportJobStatus.COMPLETED,
        server_default=text("'completed'"),
    )
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    unchanged_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    errors: Mapped[list["ProcurementImportError"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="ProcurementImportError.row_number.asc()",
    )

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_procurement_import_jobs_id_workspace"),
        ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            ondelete="SET NULL",
            name="procurement_import_jobs_created_by_id_fkey",
        ),
        CheckConstraint("btrim(source_name) <> ''", name="ck_procurement_imports_source_not_blank"),
        Index("ix_procurement_imports_status_created", "status", "created_at"),
        Index(
            "ix_procurement_imports_workspace_status_created",
            "workspace_id",
            "status",
            "created_at",
        ),
    )


class ProcurementImportError(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """A row-level import error or validation warning."""

    __tablename__ = "procurement_import_errors"

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[ImportSeverity] = mapped_column(
        _string_enum(ImportSeverity, "procurement_import_severity"), nullable=False
    )
    field: Mapped[str | None] = mapped_column(String(60), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    job: Mapped[ProcurementImportJob] = relationship(back_populates="errors")

    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id", "workspace_id"],
            ["procurement_import_jobs.id", "procurement_import_jobs.workspace_id"],
            ondelete="CASCADE",
            name="fk_procurement_import_errors_job_workspace",
        ),
        CheckConstraint("btrim(message) <> ''", name="ck_procurement_import_errors_message_not_blank"),
        Index("ix_procurement_import_errors_job_row", "job_id", "row_number"),
        Index(
            "ix_procurement_import_errors_workspace_job_row",
            "workspace_id",
            "job_id",
            "row_number",
        ),
    )
