"""Explainable entity resolution: candidate match pairs and reviewer decisions."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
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

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ReviewStatus(str, PyEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DEFERRED = "deferred"


class ReviewDecision(str, PyEnum):
    ACCEPT = "accept"
    REJECT = "reject"
    DEFER = "defer"


def _string_enum(enum_cls: type[PyEnum], name: str, length: int = 30) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class EntityCandidate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A potential duplicate pair of organizations. Never merges the records."""

    __tablename__ = "entity_candidates"

    organization_a_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    organization_b_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    match_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    match_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    matching_signals: Mapped[dict] = mapped_column(JSONB, nullable=False)
    review_status: Mapped[ReviewStatus] = mapped_column(
        _string_enum(ReviewStatus, "review_status"),
        nullable=False,
        default=ReviewStatus.PENDING,
        server_default=text("'pending'"),
        index=True,
    )

    organization_a = relationship("Organization", foreign_keys=[organization_a_id])
    organization_b = relationship("Organization", foreign_keys=[organization_b_id])
    reviews: Mapped[list["EntityReview"]] = relationship(
        back_populates="candidate",
        order_by="EntityReview.created_at.desc()",
    )

    __table_args__ = (
        UniqueConstraint("organization_a_id", "organization_b_id", name="uq_entity_candidates_pair"),
        CheckConstraint("organization_a_id <> organization_b_id", name="ck_entity_candidates_distinct_orgs"),
        # The pair is always stored in a fixed order so reversed duplicates cannot exist.
        CheckConstraint("organization_a_id < organization_b_id", name="ck_entity_candidates_ordered_pair"),
        CheckConstraint(
            "match_score >= 0 AND match_score <= 100",
            name="ck_entity_candidates_score_range",
        ),
        CheckConstraint("btrim(match_explanation) <> ''", name="ck_entity_candidates_explanation_not_blank"),
        Index("ix_entity_candidates_status_score", "review_status", "match_score"),
    )


class EntityReview(UUIDPrimaryKeyMixin, Base):
    """Append-only reviewer decision on a candidate pair."""

    __tablename__ = "entity_reviews"

    candidate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("entity_candidates.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    decision: Mapped[ReviewDecision] = mapped_column(
        _string_enum(ReviewDecision, "review_decision", length=20),
        nullable=False,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )

    candidate: Mapped[EntityCandidate] = relationship(back_populates="reviews")
    reviewer = relationship("User")

    __table_args__ = (
        CheckConstraint(
            "review_notes IS NULL OR btrim(review_notes) <> ''",
            name="ck_entity_reviews_notes_not_blank",
        ),
        Index("ix_entity_reviews_candidate_created", "candidate_id", "created_at"),
    )
