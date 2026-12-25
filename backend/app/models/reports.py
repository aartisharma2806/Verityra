"""Research reports and their source-linked items."""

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


class ReportStatus(str, PyEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    FINAL = "final"


class ReportItemType(str, PyEnum):
    ORGANIZATION = "organization"
    PROCUREMENT_NOTICE = "procurement_notice"
    EVIDENCE = "evidence"
    DISCREPANCY = "discrepancy"


def _string_enum(enum_cls: type[PyEnum], name: str, length: int = 30) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        values_callable=lambda members: [member.value for member in members],
    )


class ResearchReport(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    """An analyst-authored report. Text stays separate from source facts."""

    __tablename__ = "research_reports"

    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyst_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ReportStatus] = mapped_column(
        _string_enum(ReportStatus, "report_status", length=20),
        nullable=False,
        default=ReportStatus.DRAFT,
        server_default=text("'draft'"),
        index=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    created_by = relationship("User")
    items: Mapped[list["ResearchReportItem"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="ResearchReportItem.position.asc()",
    )

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_research_reports_id_workspace"),
        ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            ondelete="SET NULL",
            name="research_reports_created_by_id_fkey",
        ),
        CheckConstraint("btrim(title) <> ''", name="ck_research_reports_title_not_blank"),
        Index("ix_research_reports_status_updated", "status", "updated_at"),
        Index(
            "ix_research_reports_workspace_status_updated",
            "workspace_id",
            "status",
            "updated_at",
        ),
        Index("ix_research_reports_workspace_title", "workspace_id", "title"),
    )


class ResearchReportItem(UUIDPrimaryKeyMixin, WorkspaceOwnedMixin, Base):
    """A selected organization, notice, evidence item or discrepancy.

    ``snapshot`` keeps the label and key facts as they were when the analyst
    added the item, so a later source change does not silently rewrite a report.
    """

    __tablename__ = "research_report_items"

    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    item_type: Mapped[ReportItemType] = mapped_column(
        _string_enum(ReportItemType, "report_item_type", length=30),
        nullable=False,
        index=True,
    )
    item_ref: Mapped[str] = mapped_column(String(120), nullable=False)
    item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    label: Mapped[str] = mapped_column(String(400), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    position: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    report: Mapped[ResearchReport] = relationship(back_populates="items")

    __table_args__ = (
        ForeignKeyConstraint(
            ["report_id", "workspace_id"],
            ["research_reports.id", "research_reports.workspace_id"],
            ondelete="CASCADE",
            name="fk_research_report_items_report_workspace",
        ),
        UniqueConstraint(
            "report_id", "item_type", "item_ref", name="uq_report_items_type_ref"
        ),
        CheckConstraint("btrim(item_ref) <> ''", name="ck_report_items_ref_not_blank"),
        CheckConstraint("btrim(label) <> ''", name="ck_report_items_label_not_blank"),
        Index("ix_report_items_report_position", "report_id", "position"),
        Index(
            "ix_research_report_items_workspace_report_position",
            "workspace_id",
            "report_id",
            "position",
        ),
    )


__all__ = ["ReportItemType", "ReportStatus", "ResearchReport", "ResearchReportItem"]
