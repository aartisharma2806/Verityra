"""Explainable discrepancy findings, their supporting evidence and reviews.

A discrepancy is a recorded difference between values that come from real
source records or notice versions. It is never a claim of wrongdoing. The
original evidence is referenced, never copied over or deleted.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKeyConstraint,
    Index,
    Integer,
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


class DiscrepancyCategory(str, PyEnum):
    ORGANIZATION_NAME_INCONSISTENCY = "organization_name_inconsistency"
    ORGANIZATION_IDENTIFIER_CONFLICT = "organization_identifier_conflict"
    ORGANIZATION_ADDRESS_INCONSISTENCY = "organization_address_inconsistency"
    ORGANIZATION_COUNTRY_INCONSISTENCY = "organization_country_inconsistency"
    ORGANIZATION_WEBSITE_INCONSISTENCY = "organization_website_inconsistency"
    PROCUREMENT_FIELD_CHANGE = "procurement_field_change"


class DiscrepancyEntityType(str, PyEnum):
    ORGANIZATION = "organization"
    PROCUREMENT_NOTICE = "procurement_notice"


class DiscrepancyStatus(str, PyEnum):
    PENDING = "pending"
    INVESTIGATING = "investigating"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    RESOLVED = "resolved"


class DiscrepancySeverity(str, PyEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class DiscrepancyReviewDecision(str, PyEnum):
    INVESTIGATE = "investigate"
    CONFIRM = "confirm"
    REJECT = "reject"
    DEFER = "defer"
    RESOLVE = "resolve"
    NOTE = "note"


def _string_enum(enum_cls: type[PyEnum], name: str, length: int = 40) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class DiscrepancyRecord(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    """One explainable finding for an organization or a procurement notice.

    ``match_key`` is stable for the affected entity and field. ``fingerprint``
    also includes the compared values, so a repeated detection with the same
    values updates ``last_detected_at`` while a changed value creates a new
    finding and marks the old one as superseded.
    """

    __tablename__ = "discrepancy_records"

    category: Mapped[DiscrepancyCategory] = mapped_column(
        _string_enum(DiscrepancyCategory, "discrepancy_category"),
        nullable=False,
        index=True,
    )
    entity_type: Mapped[DiscrepancyEntityType] = mapped_column(
        _string_enum(DiscrepancyEntityType, "discrepancy_entity_type", length=30),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    notice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    severity: Mapped[DiscrepancySeverity] = mapped_column(
        _string_enum(DiscrepancySeverity, "discrepancy_severity", length=20),
        nullable=False,
        default=DiscrepancySeverity.LOW,
        server_default=text("'low'"),
        index=True,
    )
    status: Mapped[DiscrepancyStatus] = mapped_column(
        _string_enum(DiscrepancyStatus, "discrepancy_status", length=20),
        nullable=False,
        default=DiscrepancyStatus.PENDING,
        server_default=text("'pending'"),
        index=True,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    detection_reason: Mapped[str] = mapped_column(Text, nullable=False)
    rule_version: Mapped[str] = mapped_column(
        String(40), nullable=False, default="rules_v1", server_default=text("'rules_v1'")
    )
    match_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    current_values: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    detection_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    first_detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    last_detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    superseded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    organization = relationship("Organization")
    notice = relationship("ProcurementNotice")
    evidence: Mapped[list["DiscrepancyEvidence"]] = relationship(
        back_populates="discrepancy",
        order_by="DiscrepancyEvidence.created_at.asc()",
    )
    reviews: Mapped[list["DiscrepancyReview"]] = relationship(
        back_populates="discrepancy",
        order_by="DiscrepancyReview.created_at.desc()",
    )

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_discrepancy_records_id_workspace"),
        UniqueConstraint("workspace_id", "fingerprint", name="uq_discrepancy_records_workspace_fingerprint"),
        ForeignKeyConstraint(
            ["organization_id", "workspace_id"],
            ["organizations.id", "organizations.workspace_id"],
            ondelete="RESTRICT",
            name="fk_discrepancy_records_organization_workspace",
        ),
        ForeignKeyConstraint(
            ["notice_id", "workspace_id"],
            ["procurement_notices.id", "procurement_notices.workspace_id"],
            ondelete="RESTRICT",
            name="fk_discrepancy_records_notice_workspace",
        ),
        ForeignKeyConstraint(
            ["superseded_by_id", "workspace_id"],
            ["discrepancy_records.id", "discrepancy_records.workspace_id"],
            ondelete="SET NULL (superseded_by_id)",
            name="fk_discrepancy_records_superseded_workspace",
        ),
        CheckConstraint("btrim(summary) <> ''", name="ck_discrepancies_summary_not_blank"),
        CheckConstraint(
            "btrim(detection_reason) <> ''", name="ck_discrepancies_reason_not_blank"
        ),
        # Exactly one supported entity must own the finding.
        CheckConstraint(
            "(organization_id IS NOT NULL AND notice_id IS NULL) OR "
            "(organization_id IS NULL AND notice_id IS NOT NULL)",
            name="ck_discrepancies_one_entity",
        ),
        Index("ix_discrepancies_status_category", "status", "category"),
        Index("ix_discrepancies_entity_field", "entity_type", "field_name"),
        Index("ix_discrepancies_match_key_status", "match_key", "status"),
        Index(
            "ix_discrepancies_workspace_status_category",
            "workspace_id",
            "status",
            "category",
        ),
        Index(
            "ix_discrepancies_workspace_entity_field",
            "workspace_id",
            "entity_type",
            "field_name",
        ),
        Index(
            "ix_discrepancies_workspace_match_key_status",
            "workspace_id",
            "match_key",
            "status",
        ),
    )


class DiscrepancyEvidence(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """One side of a comparison: a source record value or a notice version value."""

    __tablename__ = "discrepancy_evidence"

    discrepancy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    notice_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    evidence_key: Mapped[str] = mapped_column(String(160), nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    value_text: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_identifier: Mapped[str | None] = mapped_column(String(200), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    discrepancy: Mapped[DiscrepancyRecord] = relationship(back_populates="evidence")
    source_record = relationship("SourceRecord")
    notice_version = relationship("ProcurementNoticeVersion")
    source_document = relationship("SourceDocument")

    __table_args__ = (
        ForeignKeyConstraint(
            ["discrepancy_id", "workspace_id"],
            ["discrepancy_records.id", "discrepancy_records.workspace_id"],
            ondelete="RESTRICT",
            name="fk_discrepancy_evidence_discrepancy_workspace",
        ),
        ForeignKeyConstraint(
            ["source_record_id", "workspace_id"],
            ["source_records.id", "source_records.workspace_id"],
            ondelete="SET NULL (source_record_id)",
            name="fk_discrepancy_evidence_record_workspace",
        ),
        ForeignKeyConstraint(
            ["notice_version_id", "workspace_id"],
            ["procurement_notice_versions.id", "procurement_notice_versions.workspace_id"],
            ondelete="SET NULL (notice_version_id)",
            name="fk_discrepancy_evidence_version_workspace",
        ),
        ForeignKeyConstraint(
            ["source_document_id", "workspace_id"],
            ["source_documents.id", "source_documents.workspace_id"],
            ondelete="SET NULL (source_document_id)",
            name="fk_discrepancy_evidence_document_workspace",
        ),
        UniqueConstraint(
            "discrepancy_id", "evidence_key", name="uq_discrepancy_evidence_key"
        ),
        CheckConstraint("side IN ('a', 'b')", name="ck_discrepancy_evidence_side"),
        CheckConstraint("btrim(source_name) <> ''", name="ck_discrepancy_evidence_source_not_blank"),
        CheckConstraint("btrim(value_text) <> ''", name="ck_discrepancy_evidence_value_not_blank"),
        CheckConstraint(
            "source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'",
            name="ck_discrepancy_evidence_url_scheme",
        ),
        Index("ix_discrepancy_evidence_discrepancy_side", "discrepancy_id", "side"),
        Index(
            "ix_discrepancy_evidence_workspace_discrepancy_side",
            "workspace_id",
            "discrepancy_id",
            "side",
        ),
    )


class DiscrepancyReview(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """Append-only reviewer action on a discrepancy finding."""

    __tablename__ = "discrepancy_reviews"

    discrepancy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    decision: Mapped[DiscrepancyReviewDecision] = mapped_column(
        _string_enum(DiscrepancyReviewDecision, "discrepancy_review_decision", length=20),
        nullable=False,
    )
    from_status: Mapped[DiscrepancyStatus | None] = mapped_column(
        _string_enum(DiscrepancyStatus, "discrepancy_previous_status"),
        nullable=True,
    )
    to_status: Mapped[DiscrepancyStatus] = mapped_column(
        _string_enum(DiscrepancyStatus, "discrepancy_status"),
        nullable=False,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    discrepancy: Mapped[DiscrepancyRecord] = relationship(back_populates="reviews")
    reviewer = relationship("User")

    __table_args__ = (
        ForeignKeyConstraint(
            ["discrepancy_id", "workspace_id"],
            ["discrepancy_records.id", "discrepancy_records.workspace_id"],
            ondelete="RESTRICT",
            name="fk_discrepancy_reviews_discrepancy_workspace",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="discrepancy_reviews_reviewer_id_fkey",
        ),
        CheckConstraint(
            "review_notes IS NULL OR btrim(review_notes) <> ''",
            name="ck_discrepancy_reviews_notes_not_blank",
        ),
        Index("ix_discrepancy_reviews_discrepancy_created", "discrepancy_id", "created_at"),
        Index(
            "ix_discrepancy_reviews_workspace_discrepancy_created",
            "workspace_id",
            "discrepancy_id",
            "created_at",
        ),
    )


__all__ = [
    "DiscrepancyCategory",
    "DiscrepancyEntityType",
    "DiscrepancyEvidence",
    "DiscrepancyRecord",
    "DiscrepancyReview",
    "DiscrepancyReviewDecision",
    "DiscrepancySeverity",
    "DiscrepancyStatus",
]
