"""Documented relationships between organizations, their evidence and reviews."""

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
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship as orm_relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, WorkspaceOwnedMixin


class RelationshipType(str, PyEnum):
    PARENT_ORGANIZATION = "parent_organization"
    SUBSIDIARY = "subsidiary"
    OWNERSHIP = "ownership"
    DIRECTOR_LEADERSHIP = "director_leadership"
    SHARED_ADDRESS = "shared_address"
    PROCUREMENT_SUPPLIER = "procurement_supplier"
    OTHER = "other"


class RelationshipStatus(str, PyEnum):
    PROPOSED = "proposed"
    VERIFIED = "verified"
    REJECTED = "rejected"


class RelationshipReviewDecision(str, PyEnum):
    SUBMIT_FOR_REVIEW = "submit_for_review"
    VERIFY = "verify"
    REJECT = "reject"


def _string_enum(enum_cls: type[PyEnum], name: str, length: int = 30) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class Relationship(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    """A claimed link between two organizations. Status starts as proposed."""

    __tablename__ = "relationships"

    source_organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    target_organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    relationship_type: Mapped[RelationshipType] = mapped_column(
        _string_enum(RelationshipType, "relationship_type"),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RelationshipStatus] = mapped_column(
        _string_enum(RelationshipStatus, "relationship_status", length=20),
        nullable=False,
        default=RelationshipStatus.PROPOSED,
        server_default=text("'proposed'"),
        index=True,
    )

    source_organization = orm_relationship("Organization", foreign_keys=[source_organization_id])
    target_organization = orm_relationship("Organization", foreign_keys=[target_organization_id])
    evidence: Mapped[list["RelationshipEvidence"]] = orm_relationship(
        back_populates="relationship",
        order_by="RelationshipEvidence.created_at.asc()",
    )
    reviews: Mapped[list["RelationshipReview"]] = orm_relationship(
        back_populates="relationship",
        order_by="RelationshipReview.created_at.desc()",
    )

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_relationships_id_workspace"),
        UniqueConstraint(
            "workspace_id",
            "source_organization_id",
            "target_organization_id",
            "relationship_type",
            name="uq_relationships_source_target_type",
        ),
        ForeignKeyConstraint(
            ["source_organization_id", "workspace_id"],
            ["organizations.id", "organizations.workspace_id"],
            ondelete="RESTRICT",
            name="fk_relationships_source_org_workspace",
        ),
        ForeignKeyConstraint(
            ["target_organization_id", "workspace_id"],
            ["organizations.id", "organizations.workspace_id"],
            ondelete="RESTRICT",
            name="fk_relationships_target_org_workspace",
        ),
        CheckConstraint(
            "source_organization_id <> target_organization_id",
            name="ck_relationships_distinct_orgs",
        ),
        # Shared addresses are symmetric, so they are stored in one fixed order.
        CheckConstraint(
            "relationship_type <> 'shared_address' OR source_organization_id < target_organization_id",
            name="ck_relationships_shared_address_ordered",
        ),
        CheckConstraint("btrim(description) <> ''", name="ck_relationships_description_not_blank"),
        Index("ix_relationships_status_type", "status", "relationship_type"),
        Index(
            "ix_relationships_workspace_status_type",
            "workspace_id",
            "status",
            "relationship_type",
        ),
        Index(
            "ix_relationships_workspace_source",
            "workspace_id",
            "source_organization_id",
        ),
        Index(
            "ix_relationships_workspace_target",
            "workspace_id",
            "target_organization_id",
        ),
    )


class RelationshipEvidence(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """A source-backed excerpt and claim supporting one relationship."""

    __tablename__ = "relationship_evidence"

    relationship_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    source_record_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )
    evidence_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claim_supported: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    relationship: Mapped[Relationship] = orm_relationship(back_populates="evidence")
    source_record = orm_relationship("SourceRecord")
    source_document = orm_relationship("SourceDocument")

    __table_args__ = (
        ForeignKeyConstraint(
            ["relationship_id", "workspace_id"],
            ["relationships.id", "relationships.workspace_id"],
            ondelete="RESTRICT",
            name="fk_relationship_evidence_relationship_workspace",
        ),
        ForeignKeyConstraint(
            ["source_record_id", "workspace_id"],
            ["source_records.id", "source_records.workspace_id"],
            ondelete="RESTRICT",
            name="fk_relationship_evidence_record_workspace",
        ),
        ForeignKeyConstraint(
            ["source_document_id", "workspace_id"],
            ["source_documents.id", "source_documents.workspace_id"],
            ondelete="SET NULL (source_document_id)",
            name="fk_relationship_evidence_document_workspace",
        ),
        UniqueConstraint(
            "relationship_id",
            "source_record_id",
            name="uq_relationship_evidence_relationship_record",
        ),
        CheckConstraint(
            "btrim(evidence_excerpt) <> ''",
            name="ck_relationship_evidence_excerpt_not_blank",
        ),
        CheckConstraint(
            "btrim(claim_supported) <> ''",
            name="ck_relationship_evidence_claim_not_blank",
        ),
        CheckConstraint(
            "source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'",
            name="ck_relationship_evidence_source_url_scheme",
        ),
        Index("ix_relationship_evidence_relationship_created", "relationship_id", "created_at"),
        Index(
            "ix_relationship_evidence_workspace_relationship_created",
            "workspace_id",
            "relationship_id",
            "created_at",
        ),
    )


class RelationshipReview(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """Append-only reviewer action on a relationship."""

    __tablename__ = "relationship_reviews"

    relationship_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    decision: Mapped[RelationshipReviewDecision] = mapped_column(
        _string_enum(RelationshipReviewDecision, "relationship_review_decision", length=30),
        nullable=False,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    relationship: Mapped[Relationship] = orm_relationship(back_populates="reviews")
    reviewer = orm_relationship("User")

    __table_args__ = (
        ForeignKeyConstraint(
            ["relationship_id", "workspace_id"],
            ["relationships.id", "relationships.workspace_id"],
            ondelete="RESTRICT",
            name="fk_relationship_reviews_relationship_workspace",
        ),
        ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            ondelete="RESTRICT",
            name="relationship_reviews_reviewer_id_fkey",
        ),
        CheckConstraint(
            "review_notes IS NULL OR btrim(review_notes) <> ''",
            name="ck_relationship_reviews_notes_not_blank",
        ),
        Index("ix_relationship_reviews_relationship_created", "relationship_id", "created_at"),
        Index(
            "ix_relationship_reviews_workspace_relationship_created",
            "workspace_id",
            "relationship_id",
            "created_at",
        ),
    )
