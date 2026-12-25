"""Organization records and their aliases."""

from __future__ import annotations

import uuid
from enum import Enum as PyEnum

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, WorkspaceOwnedMixin


class OrganizationStatus(str, PyEnum):
    ACTIVE = "active"
    UNDER_REVIEW = "under_review"
    INACTIVE = "inactive"


class AliasType(str, PyEnum):
    LEGAL_NAME = "legal_name"
    TRADING_NAME = "trading_name"
    FORMER_NAME = "former_name"
    TRANSLATION = "translation"
    ABBREVIATION = "abbreviation"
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


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    __tablename__ = "organizations"

    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    registration_identifier: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    identifier_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    sector: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[OrganizationStatus] = mapped_column(
        _string_enum(OrganizationStatus, "organization_status"),
        nullable=False,
        default=OrganizationStatus.ACTIVE,
        server_default=text("'active'"),
        index=True,
    )

    aliases: Mapped[list[OrganizationAlias]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
        order_by="OrganizationAlias.alias",
    )
    source_records: Mapped[list["SourceRecord"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_organizations_id_workspace"),
        UniqueConstraint(
            "workspace_id",
            "registration_identifier",
            name="uq_organizations_workspace_identifier",
        ),
        CheckConstraint("btrim(canonical_name) <> ''", name="ck_organizations_name_not_blank"),
        CheckConstraint("btrim(country) <> ''", name="ck_organizations_country_not_blank"),
        CheckConstraint(
            "registration_identifier IS NULL OR btrim(registration_identifier) <> ''",
            name="ck_organizations_identifier_not_blank",
        ),
        CheckConstraint(
            "website IS NULL OR website LIKE 'http://%' OR website LIKE 'https://%'",
            name="ck_organizations_website_scheme",
        ),
        Index("ix_organizations_workspace_name", "workspace_id", "canonical_name"),
        Index("ix_organizations_workspace_country", "workspace_id", "country"),
        Index("ix_organizations_workspace_sector", "workspace_id", "sector"),
        Index("ix_organizations_workspace_status", "workspace_id", "status"),
    )


class OrganizationAlias(UUIDPrimaryKeyMixin, TimestampMixin, WorkspaceOwnedMixin, Base):
    __tablename__ = "organization_aliases"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
    alias: Mapped[str] = mapped_column(String(255), nullable=False)
    alias_type: Mapped[AliasType] = mapped_column(
        _string_enum(AliasType, "alias_type"),
        nullable=False,
        default=AliasType.OTHER,
        server_default=text("'other'"),
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    organization: Mapped[Organization] = relationship(back_populates="aliases")
    source_document: Mapped["SourceDocument | None"] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "workspace_id"],
            ["organizations.id", "organizations.workspace_id"],
            ondelete="CASCADE",
            name="fk_organization_aliases_organization_workspace",
        ),
        ForeignKeyConstraint(
            ["source_document_id", "workspace_id"],
            ["source_documents.id", "source_documents.workspace_id"],
            ondelete="SET NULL (source_document_id)",
            name="fk_organization_aliases_document_workspace",
        ),
        UniqueConstraint("organization_id", "alias", name="uq_organization_aliases_org_alias"),
        CheckConstraint("btrim(alias) <> ''", name="ck_organization_aliases_alias_not_blank"),
        Index("ix_organization_aliases_workspace_org", "workspace_id", "organization_id"),
    )
