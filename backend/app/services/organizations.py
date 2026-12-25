"""Organization queries and write operations, scoped to one workspace."""

from __future__ import annotations

import math
import uuid
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.evidence import SourceRecord, SourceType
from app.models.organization import Organization, OrganizationAlias, OrganizationStatus
from app.models.user import User
from app.schemas.evidence import SourceRecordListResponse, SourceRecordRead
from app.schemas.organization import (
    OrganizationAliasListResponse,
    OrganizationAliasRead,
    OrganizationCreate,
    OrganizationListResponse,
    OrganizationRead,
    OrganizationSearchResponse,
    OrganizationSearchResult,
    OrganizationUpdate,
)
from app.services.audit import record_audit

LIKE_ESCAPE = "\\"
UPDATABLE_FIELDS = (
    "canonical_name",
    "registration_identifier",
    "identifier_type",
    "country",
    "sector",
    "address",
    "website",
    "description",
    "status",
)


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _alias_count_expression():
    return (
        select(func.count(OrganizationAlias.id))
        .where(
            OrganizationAlias.organization_id == Organization.id,
            OrganizationAlias.workspace_id == Organization.workspace_id,
        )
        .correlate(Organization)
        .scalar_subquery()
    )


def _source_count_expression():
    return (
        select(func.count(SourceRecord.id))
        .where(
            SourceRecord.organization_id == Organization.id,
            SourceRecord.workspace_id == Organization.workspace_id,
        )
        .correlate(Organization)
        .scalar_subquery()
    )


def _pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size) if total > 0 else 0


def _page_meta(total: int, page: int, page_size: int) -> dict:
    pages = _pages(total, page_size)
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": pages,
        "has_next": page < pages,
        "has_previous": page > 1,
    }


def _to_read(organization: Organization, alias_count: int, source_count: int) -> OrganizationRead:
    return OrganizationRead.model_validate(organization).model_copy(
        update={"alias_count": int(alias_count or 0), "source_count": int(source_count or 0)}
    )


def _filter_conditions(
    *,
    workspace_id: uuid.UUID,
    country: str | None = None,
    sector: str | None = None,
    status_filter: OrganizationStatus | None = None,
) -> list:
    conditions = [Organization.workspace_id == workspace_id]
    if country and country.strip():
        conditions.append(func.lower(Organization.country) == country.strip().lower())
    if sector and sector.strip():
        conditions.append(func.lower(func.coalesce(Organization.sector, "")) == sector.strip().lower())
    if status_filter is not None:
        conditions.append(Organization.status == status_filter)
    return conditions


def get_organization_or_404(
    db: Session, workspace_id: uuid.UUID, organization_id: uuid.UUID
) -> Organization:
    organization = db.scalar(
        select(Organization).where(
            Organization.id == organization_id,
            Organization.workspace_id == workspace_id,
        )
    )
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return organization


def _identifier_taken(
    db: Session,
    workspace_id: uuid.UUID,
    identifier: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    stmt = select(Organization.id).where(
        Organization.workspace_id == workspace_id,
        func.lower(Organization.registration_identifier) == identifier.lower(),
    )
    if exclude_id is not None:
        stmt = stmt.where(Organization.id != exclude_id)
    return db.scalar(stmt.limit(1)) is not None


def list_organizations(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    country: str | None = None,
    sector: str | None = None,
    status_filter: OrganizationStatus | None = None,
    sort: Literal["name", "created_at"] = "name",
    order: Literal["asc", "desc"] = "asc",
) -> OrganizationListResponse:
    conditions = _filter_conditions(
        workspace_id=workspace_id, country=country, sector=sector, status_filter=status_filter
    )
    total = db.scalar(select(func.count()).select_from(Organization).where(*conditions)) or 0

    if sort == "created_at":
        sort_column = Organization.created_at
        tie_breaker = Organization.id
    else:
        sort_column = func.lower(Organization.canonical_name)
        tie_breaker = Organization.id
    if order == "desc":
        order_clause = [sort_column.desc(), tie_breaker.desc()]
    else:
        order_clause = [sort_column.asc(), tie_breaker.asc()]

    stmt = (
        select(
            Organization,
            _alias_count_expression().label("alias_count"),
            _source_count_expression().label("source_count"),
        )
        .where(*conditions)
        .order_by(*order_clause)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.execute(stmt).all()
    items = [_to_read(org, alias_count, source_count) for org, alias_count, source_count in rows]
    return OrganizationListResponse(items=items, **_page_meta(total, page, page_size))


def _search_conditions(q: str, workspace_id: uuid.UUID) -> list:
    normalized = " ".join(q.split()).lower()
    tokens = normalized.split(" ")
    conditions = [Organization.workspace_id == workspace_id]
    for token in tokens:
        if not token:
            continue
        pattern = f"%{escape_like(token)}%"
        compact_token = token.replace("-", "")
        compact_pattern = f"%{escape_like(compact_token)}%"
        alias_match = (
            select(OrganizationAlias.id)
            .where(
                OrganizationAlias.organization_id == Organization.id,
                OrganizationAlias.workspace_id == Organization.workspace_id,
                OrganizationAlias.alias.ilike(pattern, escape=LIKE_ESCAPE),
            )
            .correlate(Organization)
            .exists()
        )
        conditions.append(
            or_(
                Organization.canonical_name.ilike(pattern, escape=LIKE_ESCAPE),
                alias_match,
                Organization.registration_identifier.ilike(pattern, escape=LIKE_ESCAPE),
                func.replace(func.lower(func.coalesce(Organization.registration_identifier, "")), "-", "").like(
                    compact_pattern, escape=LIKE_ESCAPE
                ),
                Organization.country.ilike(pattern, escape=LIKE_ESCAPE),
                func.coalesce(Organization.sector, "").ilike(pattern, escape=LIKE_ESCAPE),
            )
        )
    return conditions


def search_organizations(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    q: str,
    page: int,
    page_size: int,
    country: str | None = None,
    sector: str | None = None,
    status_filter: OrganizationStatus | None = None,
) -> OrganizationSearchResponse:
    normalized = " ".join(q.split()).lower()
    compact_query = normalized.replace("-", "")
    full_pattern = f"%{escape_like(normalized)}%"
    prefix_pattern = f"{escape_like(normalized)}%"
    compact_pattern = f"%{escape_like(compact_query)}%"
    compact_identifier = func.replace(func.lower(func.coalesce(Organization.registration_identifier, "")), "-", "")

    alias_full_match = (
        select(OrganizationAlias.id)
        .where(
            OrganizationAlias.organization_id == Organization.id,
            OrganizationAlias.workspace_id == Organization.workspace_id,
            OrganizationAlias.alias.ilike(full_pattern, escape=LIKE_ESCAPE),
        )
        .correlate(Organization)
        .exists()
    )
    matched_alias_expression = (
        select(OrganizationAlias.alias)
        .where(
            OrganizationAlias.organization_id == Organization.id,
            OrganizationAlias.workspace_id == Organization.workspace_id,
            OrganizationAlias.alias.ilike(full_pattern, escape=LIKE_ESCAPE),
        )
        .order_by(func.length(OrganizationAlias.alias), OrganizationAlias.alias)
        .limit(1)
        .correlate(Organization)
        .scalar_subquery()
    )
    rank_expression = case(
        (Organization.canonical_name.ilike(prefix_pattern, escape=LIKE_ESCAPE), 0),
        (Organization.canonical_name.ilike(full_pattern, escape=LIKE_ESCAPE), 1),
        (alias_full_match, 2),
        (compact_identifier.like(compact_pattern, escape=LIKE_ESCAPE), 2),
        (Organization.registration_identifier.ilike(full_pattern, escape=LIKE_ESCAPE), 2),
        (Organization.country.ilike(full_pattern, escape=LIKE_ESCAPE), 3),
        (func.coalesce(Organization.sector, "").ilike(full_pattern, escape=LIKE_ESCAPE), 3),
        else_=4,
    )

    conditions = _search_conditions(q, workspace_id) + [
        condition
        for condition in _filter_conditions(
            workspace_id=workspace_id, country=country, sector=sector, status_filter=status_filter
        )
        if condition is not None
    ]
    # _filter_conditions already includes workspace_id; keep only one copy.
    conditions = list(dict.fromkeys(conditions))
    total = db.scalar(select(func.count()).select_from(Organization).where(*conditions)) or 0

    stmt = (
        select(
            Organization,
            _alias_count_expression().label("alias_count"),
            _source_count_expression().label("source_count"),
            rank_expression.label("rank"),
            matched_alias_expression.label("matched_alias"),
        )
        .where(*conditions)
        .order_by(
            rank_expression.asc(),
            func.lower(Organization.canonical_name).asc(),
            Organization.id.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.execute(stmt).all()

    items: list[OrganizationSearchResult] = []
    for org, alias_count, source_count, _rank, matched_alias in rows:
        base = _to_read(org, alias_count, source_count)
        matched_on = _matched_on(org, matched_alias, normalized, compact_query)
        items.append(
            OrganizationSearchResult(
                **base.model_dump(),
                matched_on=matched_on,
                matched_alias=matched_alias if matched_on == "alias" else None,
            )
        )
    return OrganizationSearchResponse(items=items, **_page_meta(total, page, page_size))


def _matched_on(
    organization: Organization,
    matched_alias: str | None,
    normalized_query: str,
    compact_query: str,
) -> str:
    if normalized_query in organization.canonical_name.lower():
        return "name"
    if matched_alias:
        return "alias"
    identifier = (organization.registration_identifier or "").lower()
    if identifier and (
        normalized_query in identifier or compact_query in identifier.replace("-", "")
    ):
        return "identifier"
    if normalized_query in organization.country.lower():
        return "country"
    if normalized_query in (organization.sector or "").lower():
        return "sector"
    return "name"


def create_organization(
    db: Session,
    workspace_id: uuid.UUID,
    payload: OrganizationCreate,
    *,
    actor: User,
) -> OrganizationRead:
    if payload.registration_identifier and _identifier_taken(
        db, workspace_id, payload.registration_identifier
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An organization with this registration identifier already exists.",
        )

    organization = Organization(
        workspace_id=workspace_id,
        canonical_name=payload.canonical_name,
        registration_identifier=payload.registration_identifier,
        identifier_type=payload.identifier_type,
        country=payload.country,
        sector=payload.sector,
        address=payload.address,
        website=payload.website,
        description=payload.description,
        status=payload.status,
    )
    for alias in payload.aliases:
        organization.aliases.append(
            OrganizationAlias(
                workspace_id=workspace_id,
                alias=alias.alias,
                alias_type=alias.alias_type,
            )
        )
    db.add(organization)
    try:
        db.flush()
        record_audit(
            db,
            action="organization.created",
            entity_type="organization",
            entity_id=organization.id,
            summary=f"Organization created: {organization.canonical_name}",
            details={"canonical_name": organization.canonical_name, "alias_count": len(payload.aliases)},
            workspace_id=workspace_id,
            actor_user_id=actor.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An organization with this registration identifier already exists.",
        ) from None
    db.refresh(organization)
    return _to_read(organization, len(payload.aliases), 0)


def update_organization(
    db: Session,
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    payload: OrganizationUpdate,
    *,
    actor: User,
) -> OrganizationRead:
    organization = get_organization_or_404(db, workspace_id, organization_id)
    changes: dict[str, dict[str, str | None]] = {}

    for field in UPDATABLE_FIELDS:
        if field not in payload.model_fields_set:
            continue
        new_value = getattr(payload, field)
        old_value = getattr(organization, field)
        if new_value == old_value:
            continue
        if field == "registration_identifier" and new_value is not None:
            if _identifier_taken(db, workspace_id, new_value, exclude_id=organization.id):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An organization with this registration identifier already exists.",
                )
        changes[field] = {
            "from": None if old_value is None else str(getattr(old_value, "value", old_value)),
            "to": None if new_value is None else str(getattr(new_value, "value", new_value)),
        }
        setattr(organization, field, new_value)

    if changes:
        try:
            record_audit(
                db,
                action="organization.updated",
                entity_type="organization",
                entity_id=organization.id,
                summary=f"Organization updated: {organization.canonical_name}",
                details={"changed_fields": changes},
                workspace_id=workspace_id,
                actor_user_id=actor.id,
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An organization with this registration identifier already exists.",
            ) from None
        db.refresh(organization)

    counts = db.execute(
        select(_alias_count_expression(), _source_count_expression()).where(
            Organization.id == organization.id, Organization.workspace_id == workspace_id
        )
    ).one()
    return _to_read(organization, counts[0], counts[1])


def list_aliases(
    db: Session, workspace_id: uuid.UUID, organization_id: uuid.UUID
) -> OrganizationAliasListResponse:
    get_organization_or_404(db, workspace_id, organization_id)
    aliases = (
        db.scalars(
            select(OrganizationAlias)
            .where(
                OrganizationAlias.organization_id == organization_id,
                OrganizationAlias.workspace_id == workspace_id,
            )
            .order_by(func.lower(OrganizationAlias.alias).asc(), OrganizationAlias.id.asc())
        ).all()
    )
    return OrganizationAliasListResponse(
        items=[OrganizationAliasRead.model_validate(alias) for alias in aliases],
        total=len(aliases),
    )


def list_source_records(
    db: Session,
    workspace_id: uuid.UUID,
    organization_id: uuid.UUID,
    *,
    page: int,
    page_size: int,
    source_type: SourceType | None = None,
) -> SourceRecordListResponse:
    get_organization_or_404(db, workspace_id, organization_id)
    conditions = [
        SourceRecord.organization_id == organization_id,
        SourceRecord.workspace_id == workspace_id,
    ]
    if source_type is not None:
        conditions.append(SourceRecord.source_type == source_type)

    total = db.scalar(select(func.count()).select_from(SourceRecord).where(*conditions)) or 0
    records = (
        db.scalars(
            select(SourceRecord)
            .options(selectinload(SourceRecord.source_document))
            .where(*conditions)
            .order_by(SourceRecord.created_at.desc(), SourceRecord.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return SourceRecordListResponse(
        items=[SourceRecordRead.model_validate(record) for record in records],
        **_page_meta(total, page, page_size),
    )


def get_organization_detail(
    db: Session, workspace_id: uuid.UUID, organization_id: uuid.UUID
) -> OrganizationRead:
    organization = get_organization_or_404(db, workspace_id, organization_id)
    counts = db.execute(
        select(_alias_count_expression(), _source_count_expression()).where(
            Organization.id == organization.id, Organization.workspace_id == workspace_id
        )
    ).one()
    return _to_read(organization, counts[0], counts[1])


__all__ = [
    "create_organization",
    "escape_like",
    "get_organization_detail",
    "get_organization_or_404",
    "list_aliases",
    "list_organizations",
    "list_source_records",
    "search_organizations",
    "update_organization",
]
