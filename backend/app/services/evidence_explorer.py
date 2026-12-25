"""Unified Evidence Explorer over the existing provenance records.

The explorer does not copy evidence into a new table. It reads the records
that M1-M5 already store and presents them with one consistent shape:
source records, source documents, organization aliases, relationship
evidence, notice versions, notice events and discrepancy findings.

Scale note: the dataset is a demo workspace, so each source type is read with
a hard cap and the merged list is sorted and paginated in memory. A larger
deployment should move this merge into a database view; the API shape would
not change.
"""

from __future__ import annotations

import math
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.discrepancy import DiscrepancyEvidence, DiscrepancyRecord
from app.models.evidence import SourceDocument, SourceRecord
from app.models.organization import Organization, OrganizationAlias
from app.models.procurement import (
    ProcurementNotice,
    ProcurementNoticeEvent,
    ProcurementNoticeVersion,
)
from app.models.relationship import Relationship, RelationshipEvidence
from app.schemas.evidence_explorer import (
    EvidenceDetail,
    EvidenceFixtureCounts,
    EvidenceItem,
    EvidenceListResponse,
    EvidenceNoticeRef,
    EvidenceOrganizationRef,
    EvidenceSourceRef,
    EvidenceSummary,
)
from app.services.organizations import escape_like

MAX_ROWS_PER_TYPE = 3000
RECENT_WINDOW_DAYS = 7

EVIDENCE_TYPES = (
    "source_record",
    "source_document",
    "organization_alias",
    "relationship_evidence",
    "notice_version",
    "notice_event",
    "discrepancy",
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


def _suffix(value: str) -> str:
    return value.strip().casefold()


def _source_ref(
    *,
    source_document_id: uuid.UUID | None = None,
    source_document_title: str | None = None,
    source_name: str,
    source_type: str,
    source_url: str | None = None,
    external_reference: str | None = None,
    retrieved_at: datetime | None = None,
    publication_date: date | None = None,
) -> EvidenceSourceRef:
    return EvidenceSourceRef(
        source_document_id=source_document_id,
        source_document_title=source_document_title,
        source_name=source_name,
        source_type=source_type,
        source_url=source_url,
        external_reference=external_reference,
        retrieved_at=retrieved_at,
        publication_date=publication_date.isoformat() if publication_date else None,
    )


def _org_ref(organization: Organization | None) -> EvidenceOrganizationRef | None:
    if organization is None:
        return None
    return EvidenceOrganizationRef(
        id=organization.id,
        canonical_name=organization.canonical_name,
        country=organization.country,
    )


def _notice_ref(notice: ProcurementNotice | None) -> EvidenceNoticeRef | None:
    if notice is None:
        return None
    return EvidenceNoticeRef(id=notice.id, title=notice.title, reference_number=notice.reference_number)


def _missing(*values: object) -> list[str]:
    labels = {
        "url": "Source URL is not stored.",
        "excerpt": "No source excerpt is stored.",
        "document": "No source document is linked.",
        "retrieved": "Retrieval time is not recorded.",
        "external": "No external source identifier is stored.",
        "publication": "Publication date is not recorded.",
    }
    return [labels[key] for key, value in values if not value]


def _uuid_from_ref(ref: str) -> uuid.UUID:
    try:
        return uuid.UUID(ref)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found") from None


def split_evidence_id(evidence_id: str) -> tuple[str, uuid.UUID]:
    if ":" not in evidence_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")
    kind, raw = evidence_id.split(":", 1)
    if kind not in EVIDENCE_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")
    return kind, _uuid_from_ref(raw)


def _discrepancy_links(db: Session, workspace_id: uuid.UUID) -> tuple[set[uuid.UUID], set[uuid.UUID]]:
    rows = db.execute(
        select(DiscrepancyEvidence.source_record_id, DiscrepancyEvidence.notice_version_id).where(
            DiscrepancyEvidence.workspace_id == workspace_id,
            or_(
                DiscrepancyEvidence.source_record_id.is_not(None),
                DiscrepancyEvidence.notice_version_id.is_not(None),
            ),
        )
    ).all()
    record_ids = {row[0] for row in rows if row[0] is not None}
    version_ids = {row[1] for row in rows if row[1] is not None}
    return record_ids, version_ids


def _discrepancy_counts(db: Session, workspace_id: uuid.UUID) -> dict[str, int]:
    rows = db.execute(
        select(DiscrepancyEvidence.source_record_id, func.count(DiscrepancyEvidence.id))
        .where(
            DiscrepancyEvidence.workspace_id == workspace_id,
            DiscrepancyEvidence.source_record_id.is_not(None),
        )
        .group_by(DiscrepancyEvidence.source_record_id)
    ).all()
    return {str(row[0]): int(row[1]) for row in rows}


def _record_item(
    record: SourceRecord,
    linked_records: set[uuid.UUID],
    linked_versions: set[uuid.UUID],
    counts: dict[str, int],
) -> EvidenceItem:
    document = record.source_document
    return EvidenceItem(
        id=f"source_record:{record.id}",
        evidence_type="source_record",
        title=document.title if document is not None else f"{record.source_name} record",
        excerpt=record.excerpt,
        description=f"Source record held for {record.organization.canonical_name}.",
        source=_source_ref(
            source_document_id=record.source_document_id,
            source_document_title=document.title if document is not None else None,
            source_name=record.source_name,
            source_type=record.source_type.value,
            source_url=record.source_url or (document.url if document is not None else None),
            external_reference=record.external_reference,
            retrieved_at=record.retrieved_at or (document.retrieved_at if document is not None else None),
            publication_date=document.publication_date if document is not None else None,
        ),
        organization=_org_ref(record.organization),
        notice=None,
        occurred_at=record.retrieved_at or record.created_at,
        created_at=record.created_at,
        has_discrepancy=record.id in linked_records,
        discrepancy_count=counts.get(str(record.id), 0),
        provenance_note="Values below come from this stored source record. The excerpt is not rewritten.",
        missing_information=_missing(
            ("url", record.source_url or (document.url if document is not None else None)),
            ("excerpt", record.excerpt),
            ("document", record.source_document_id),
            ("retrieved", record.retrieved_at),
            ("external", record.external_reference),
        ),
    )


def _document_item(
    document: SourceDocument,
    organization: Organization | None,
    notice: ProcurementNotice | None,
) -> EvidenceItem:
    return EvidenceItem(
        id=f"source_document:{document.id}",
        evidence_type="source_document",
        title=document.title,
        excerpt=None,
        description=f"Stored {document.document_type.value.replace('_', ' ')} document from {document.source_name}.",
        source=_source_ref(
            source_document_id=document.id,
            source_document_title=document.title,
            source_name=document.source_name,
            source_type="document",
            source_url=document.url,
            retrieved_at=document.retrieved_at,
            publication_date=document.publication_date,
        ),
        organization=_org_ref(organization),
        notice=_notice_ref(notice),
        occurred_at=document.retrieved_at or document.created_at,
        created_at=document.created_at,
        has_discrepancy=False,
        discrepancy_count=0,
        provenance_note="A document row holds the stored metadata. The original file is not stored by Verityra.",
        missing_information=_missing(
            ("url", document.url),
            ("retrieved", document.retrieved_at),
            ("publication", document.publication_date),
        ),
    )


def _alias_item(
    alias: OrganizationAlias,
    linked_records: set[uuid.UUID],
) -> EvidenceItem:
    document = alias.source_document
    return EvidenceItem(
        id=f"organization_alias:{alias.id}",
        evidence_type="organization_alias",
        title=alias.alias,
        excerpt=None,
        description=f"{alias.alias_type.value.replace('_', ' ').title()} for {alias.organization.canonical_name}.",
        source=_source_ref(
            source_document_id=alias.source_document_id,
            source_document_title=document.title if document is not None else None,
            source_name=document.source_name if document is not None else "Organization profile",
            source_type="alias",
            source_url=document.url if document is not None else None,
            retrieved_at=document.retrieved_at if document is not None else None,
        ),
        organization=_org_ref(alias.organization),
        notice=None,
        occurred_at=alias.created_at,
        created_at=alias.created_at,
        has_discrepancy=False,
        discrepancy_count=0,
        provenance_note="An alias is a stored alternate name. It is not proof that two organizations are the same.",
        missing_information=_missing(
            ("document", alias.source_document_id),
            ("url", document.url if document is not None else None),
        ),
    )


def _relationship_evidence_item(
    evidence: RelationshipEvidence,
    linked_records: set[uuid.UUID],
    counts: dict[str, int],
) -> EvidenceItem:
    record = evidence.source_record
    document = evidence.source_document or (record.source_document if record is not None else None)
    relationship = evidence.relationship
    pair = (
        f"{relationship.source_organization.canonical_name} → {relationship.target_organization.canonical_name}"
        if relationship is not None
        else "Unknown relationship"
    )
    return EvidenceItem(
        id=f"relationship_evidence:{evidence.id}",
        evidence_type="relationship_evidence",
        title=evidence.claim_supported,
        excerpt=evidence.evidence_excerpt,
        description=f"Evidence for a documented relationship: {pair}.",
        source=_source_ref(
            source_document_id=evidence.source_document_id,
            source_document_title=document.title if document is not None else None,
            source_name=record.source_name if record is not None else "Unknown source",
            source_type=record.source_type.value if record is not None else "other",
            source_url=evidence.source_url
            or (record.source_url if record is not None else None)
            or (document.url if document is not None else None),
            external_reference=record.external_reference if record is not None else None,
            retrieved_at=evidence.retrieved_at
            or (record.retrieved_at if record is not None else None)
            or (document.retrieved_at if document is not None else None),
            publication_date=document.publication_date if document is not None else None,
        ),
        organization=_org_ref(
            relationship.source_organization if relationship is not None else None
        ),
        notice=None,
        occurred_at=evidence.retrieved_at or evidence.created_at,
        created_at=evidence.created_at,
        has_discrepancy=bool(record and record.id in linked_records),
        discrepancy_count=counts.get(str(record.id), 0) if record is not None else 0,
        provenance_note="The excerpt and claim are stored exactly as attached to the relationship.",
        missing_information=_missing(
            ("url", evidence.source_url),
            ("retrieved", evidence.retrieved_at),
        ),
    )


def _version_item(
    version: ProcurementNoticeVersion,
    linked_versions: set[uuid.UUID],
) -> EvidenceItem:
    notice = version.notice
    document = version.source_document
    snapshot = version.snapshot or {}
    description = snapshot.get("description") if isinstance(snapshot, dict) else None
    return EvidenceItem(
        id=f"notice_version:{version.id}",
        evidence_type="notice_version",
        title=f"{notice.title} · version {version.created_at.date().isoformat()}"
        if notice is not None
        else "Notice version",
        excerpt=description or version.change_summary,
        description=version.change_summary or "Stored notice observation.",
        source=_source_ref(
            source_document_id=version.source_document_id,
            source_document_title=document.title if document is not None else None,
            source_name=version.source_name,
            source_type="notice_version",
            source_url=version.source_url,
            external_reference=version.source_identifier,
            retrieved_at=version.retrieved_at,
            publication_date=document.publication_date if document is not None else None,
        ),
        organization=None,
        notice=_notice_ref(notice),
        occurred_at=version.retrieved_at,
        created_at=version.created_at,
        has_discrepancy=version.id in linked_versions,
        discrepancy_count=1 if version.id in linked_versions else 0,
        provenance_note="This version keeps the source payload that was stored at retrieval time.",
        missing_information=_missing(
            ("url", version.source_url),
            ("document", version.source_document_id),
            ("external", version.source_identifier),
        ),
    )


def _event_item(event: ProcurementNoticeEvent) -> EvidenceItem:
    notice = event.notice
    document = notice.source_document if notice is not None else None
    return EvidenceItem(
        id=f"notice_event:{event.id}",
        evidence_type="notice_event",
        title=event.message,
        excerpt=None,
        description=event.event_type.value.replace("_", " ").capitalize(),
        source=_source_ref(
            source_document_id=document.id if document is not None else None,
            source_document_title=document.title if document is not None else None,
            source_name=notice.source_name if notice is not None else "Procurement source",
            source_type="notice_event",
            source_url=notice.source_url if notice is not None else None,
            external_reference=notice.source_identifier if notice is not None else None,
            retrieved_at=notice.last_seen_at if notice is not None else None,
            publication_date=notice.publication_date if notice is not None else None,
        ),
        organization=None,
        notice=_notice_ref(notice),
        occurred_at=event.created_at,
        created_at=event.created_at,
        has_discrepancy=False,
        discrepancy_count=0,
        provenance_note="An event is append-only. It records what the stored versions showed.",
        missing_information=[],
    )


def _discrepancy_item(record: DiscrepancyRecord) -> EvidenceItem:
    organization = record.organization
    notice = record.notice
    first = record.evidence[0] if record.evidence else None
    return EvidenceItem(
        id=f"discrepancy:{record.id}",
        evidence_type="discrepancy",
        title=record.summary,
        excerpt=record.detection_reason,
        description=record.detection_reason,
        source=_source_ref(
            source_document_id=first.source_document_id if first is not None else None,
            source_document_title=None,
            source_name=first.source_name if first is not None else "System rule",
            source_type="discrepancy",
            source_url=first.source_url if first is not None else None,
            external_reference=first.source_identifier if first is not None else None,
            retrieved_at=first.retrieved_at if first is not None else None,
        ),
        organization=_org_ref(organization),
        notice=_notice_ref(notice),
        occurred_at=record.last_detected_at,
        created_at=record.created_at,
        has_discrepancy=True,
        discrepancy_count=1,
        provenance_note="A system finding compares stored values. It is not a confirmed fact.",
        missing_information=[],
    )


def _matches_query(
    query: str | None,
    *fields: str | None,
) -> bool:
    if not query:
        return True
    haystack = " ".join(field or "" for field in fields).casefold()
    return all(token in haystack for token in query.casefold().split())


def collect_items(db: Session, workspace_id: uuid.UUID) -> list[EvidenceItem]:
    linked_records, linked_versions = _discrepancy_links(db, workspace_id)
    counts = _discrepancy_counts(db, workspace_id)
    items: list[EvidenceItem] = []

    records = db.scalars(
        select(SourceRecord)
        .options(
            joinedload(SourceRecord.organization),
            joinedload(SourceRecord.source_document),
        )
        .where(SourceRecord.workspace_id == workspace_id)
        .order_by(SourceRecord.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(_record_item(record, linked_records, linked_versions, counts) for record in records)

    documents = db.scalars(
        select(SourceDocument)
        .where(SourceDocument.workspace_id == workspace_id)
        .order_by(SourceDocument.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).all()
    document_records: dict[uuid.UUID, SourceRecord] = {}
    for record in records:
        if record.source_document_id is not None and record.source_document_id not in document_records:
            document_records[record.source_document_id] = record
    notices_by_document: dict[uuid.UUID, ProcurementNotice] = {}
    for notice in db.scalars(
        select(ProcurementNotice)
        .where(
            ProcurementNotice.workspace_id == workspace_id,
            ProcurementNotice.source_document_id.is_not(None),
        )
        .limit(MAX_ROWS_PER_TYPE)
    ).all():
        if notice.source_document_id is not None:
            notices_by_document[notice.source_document_id] = notice
    for document in documents:
        record = document_records.get(document.id)
        items.append(
            _document_item(
                document,
                record.organization if record is not None else None,
                notices_by_document.get(document.id),
            )
        )

    aliases = db.scalars(
        select(OrganizationAlias)
        .options(
            joinedload(OrganizationAlias.organization),
            joinedload(OrganizationAlias.source_document),
        )
        .where(OrganizationAlias.workspace_id == workspace_id)
        .order_by(OrganizationAlias.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(_alias_item(alias, linked_records) for alias in aliases)

    relationship_evidence = db.scalars(
        select(RelationshipEvidence)
        .options(
            joinedload(RelationshipEvidence.source_record).joinedload(SourceRecord.source_document),
            joinedload(RelationshipEvidence.source_document),
            joinedload(RelationshipEvidence.relationship).joinedload(Relationship.source_organization),
            joinedload(RelationshipEvidence.relationship).joinedload(Relationship.target_organization),
        )
        .where(RelationshipEvidence.workspace_id == workspace_id)
        .order_by(RelationshipEvidence.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(
        _relationship_evidence_item(evidence, linked_records, counts)
        for evidence in relationship_evidence
    )

    versions = db.scalars(
        select(ProcurementNoticeVersion)
        .options(
            joinedload(ProcurementNoticeVersion.notice).joinedload(ProcurementNotice.source_document),
            joinedload(ProcurementNoticeVersion.source_document),
        )
        .where(ProcurementNoticeVersion.workspace_id == workspace_id)
        .order_by(ProcurementNoticeVersion.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(_version_item(version, linked_versions) for version in versions)

    events = db.scalars(
        select(ProcurementNoticeEvent)
        .options(
            joinedload(ProcurementNoticeEvent.notice).joinedload(ProcurementNotice.source_document),
        )
        .where(ProcurementNoticeEvent.workspace_id == workspace_id)
        .order_by(ProcurementNoticeEvent.created_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(_event_item(event) for event in events)

    discrepancies = db.scalars(
        select(DiscrepancyRecord)
        .options(
            joinedload(DiscrepancyRecord.organization),
            joinedload(DiscrepancyRecord.notice),
            selectinload(DiscrepancyRecord.evidence),
        )
        .where(DiscrepancyRecord.workspace_id == workspace_id)
        .order_by(DiscrepancyRecord.last_detected_at.desc())
        .limit(MAX_ROWS_PER_TYPE)
    ).unique().all()
    items.extend(_discrepancy_item(record) for record in discrepancies)

    items.sort(key=lambda item: item.occurred_at or item.created_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return items


def _apply_filters(
    items: list[EvidenceItem],
    *,
    q: str | None,
    evidence_type: str | None,
    source_type: str | None,
    organization_id: uuid.UUID | None,
    notice_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    has_discrepancy: bool | None,
) -> list[EvidenceItem]:
    def keep(item: EvidenceItem) -> bool:
        if evidence_type and item.evidence_type != evidence_type:
            return False
        if source_type and item.source.source_type != source_type:
            return False
        if organization_id and (item.organization is None or item.organization.id != organization_id):
            return False
        if notice_id and (item.notice is None or item.notice.id != notice_id):
            return False
        if has_discrepancy is not None and item.has_discrepancy != has_discrepancy:
            return False
        if date_from or date_to:
            when = item.occurred_at or item.created_at
            if when is None:
                return False
            day = when.date()
            if date_from and day < date_from:
                return False
            if date_to and day > date_to:
                return False
        if not _matches_query(
            q,
            item.title,
            item.excerpt,
            item.description,
            item.organization.canonical_name if item.organization else None,
            item.notice.title if item.notice else None,
            item.notice.reference_number if item.notice else None,
            item.source.source_name,
            item.source.source_document_title,
            item.source.external_reference,
        ):
            return False
        return True

    return [item for item in items if keep(item)]


def list_evidence(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    q: str | None = None,
    evidence_type: str | None = None,
    source_type: str | None = None,
    organization_id: uuid.UUID | None = None,
    notice_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    has_discrepancy: bool | None = None,
) -> EvidenceListResponse:
    items = _apply_filters(
        collect_items(db, workspace_id),
        q=q,
        evidence_type=evidence_type,
        source_type=source_type,
        organization_id=organization_id,
        notice_id=notice_id,
        date_from=date_from,
        date_to=date_to,
        has_discrepancy=has_discrepancy,
    )
    total = len(items)
    start = (page - 1) * page_size
    selected = items[start : start + page_size]
    return EvidenceListResponse(items=selected, **_page_meta(total, page, page_size))


def _find_item(db: Session, workspace_id: uuid.UUID, kind: str, item_id: uuid.UUID) -> EvidenceItem:
    linked_records, linked_versions = _discrepancy_links(db, workspace_id)
    counts = _discrepancy_counts(db, workspace_id)

    if kind == "source_record":
        record = db.scalars(
            select(SourceRecord)
            .options(joinedload(SourceRecord.organization), joinedload(SourceRecord.source_document))
            .where(SourceRecord.id == item_id, SourceRecord.workspace_id == workspace_id)
        ).unique().first()
        if record is not None:
            return _record_item(record, linked_records, linked_versions, counts)
    elif kind == "source_document":
        document = db.scalar(
            select(SourceDocument).where(
                SourceDocument.id == item_id, SourceDocument.workspace_id == workspace_id
            )
        )
        if document is not None:
            record = db.scalars(
                select(SourceRecord)
                .options(joinedload(SourceRecord.organization))
                .where(
                    SourceRecord.source_document_id == item_id,
                    SourceRecord.workspace_id == workspace_id,
                )
                .limit(1)
            ).first()
            notice = db.scalar(
                select(ProcurementNotice)
                .where(
                    ProcurementNotice.source_document_id == item_id,
                    ProcurementNotice.workspace_id == workspace_id,
                )
                .limit(1)
            )
            return _document_item(document, record.organization if record else None, notice)
    elif kind == "organization_alias":
        alias = db.scalars(
            select(OrganizationAlias)
            .options(joinedload(OrganizationAlias.organization), joinedload(OrganizationAlias.source_document))
            .where(
                OrganizationAlias.id == item_id,
                OrganizationAlias.workspace_id == workspace_id,
            )
        ).unique().first()
        if alias is not None:
            return _alias_item(alias, linked_records)
    elif kind == "relationship_evidence":
        evidence = db.scalars(
            select(RelationshipEvidence)
            .options(
                joinedload(RelationshipEvidence.source_record).joinedload(SourceRecord.source_document),
                joinedload(RelationshipEvidence.source_document),
                joinedload(RelationshipEvidence.relationship).joinedload(Relationship.source_organization),
                joinedload(RelationshipEvidence.relationship).joinedload(Relationship.target_organization),
            )
            .where(
                RelationshipEvidence.id == item_id,
                RelationshipEvidence.workspace_id == workspace_id,
            )
        ).unique().first()
        if evidence is not None:
            return _relationship_evidence_item(evidence, linked_records, counts)
    elif kind == "notice_version":
        version = db.scalars(
            select(ProcurementNoticeVersion)
            .options(
                joinedload(ProcurementNoticeVersion.notice).joinedload(ProcurementNotice.source_document),
                joinedload(ProcurementNoticeVersion.source_document),
            )
            .where(
                ProcurementNoticeVersion.id == item_id,
                ProcurementNoticeVersion.workspace_id == workspace_id,
            )
        ).unique().first()
        if version is not None:
            return _version_item(version, linked_versions)
    elif kind == "notice_event":
        event = db.scalars(
            select(ProcurementNoticeEvent)
            .options(joinedload(ProcurementNoticeEvent.notice).joinedload(ProcurementNotice.source_document))
            .where(
                ProcurementNoticeEvent.id == item_id,
                ProcurementNoticeEvent.workspace_id == workspace_id,
            )
        ).unique().first()
        if event is not None:
            return _event_item(event)
    elif kind == "discrepancy":
        record = db.scalars(
            select(DiscrepancyRecord)
            .options(
                joinedload(DiscrepancyRecord.organization),
                joinedload(DiscrepancyRecord.notice),
                selectinload(DiscrepancyRecord.evidence),
            )
            .where(
                DiscrepancyRecord.id == item_id,
                DiscrepancyRecord.workspace_id == workspace_id,
            )
        ).unique().first()
        if record is not None:
            return _discrepancy_item(record)

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")


def _related_discrepancies(
    db: Session, workspace_id: uuid.UUID, kind: str, item_id: uuid.UUID
) -> list[dict]:
    conditions = [
        DiscrepancyRecord.workspace_id == workspace_id,
        DiscrepancyEvidence.workspace_id == workspace_id,
    ]
    if kind == "source_record":
        conditions.append(DiscrepancyEvidence.source_record_id == item_id)
    elif kind == "notice_version":
        conditions.append(DiscrepancyEvidence.notice_version_id == item_id)
    else:
        return []
    rows = db.execute(
        select(DiscrepancyRecord)
        .join(DiscrepancyEvidence, DiscrepancyEvidence.discrepancy_id == DiscrepancyRecord.id)
        .where(*conditions, DiscrepancyEvidence.discrepancy_id.is_not(None))
        .distinct()
        .limit(20)
    ).scalars().all()
    return [
        {
            "id": str(row.id),
            "category": row.category.value,
            "status": row.status.value,
            "summary": row.summary,
            "field_name": row.field_name,
        }
        for row in rows
    ]


def get_evidence(db: Session, workspace_id: uuid.UUID, evidence_id: str) -> EvidenceDetail:
    kind, item_id = split_evidence_id(evidence_id)
    item = _find_item(db, workspace_id, kind, item_id)

    related: list[EvidenceItem] = []
    if item.organization is not None:
        related = list_evidence(
            db,
            workspace_id=workspace_id,
            page=1,
            page_size=6,
            organization_id=item.organization.id,
        ).items
    elif item.notice is not None:
        related = list_evidence(
            db,
            workspace_id=workspace_id,
            page=1,
            page_size=6,
            notice_id=item.notice.id,
        ).items
    related = [entry for entry in related if entry.id != item.id][:5]

    version_history: list[dict] = []
    if item.notice is not None and kind in ("notice_version", "notice_event", "source_document"):
        versions = db.scalars(
            select(ProcurementNoticeVersion)
            .where(
                ProcurementNoticeVersion.notice_id == item.notice.id,
                ProcurementNoticeVersion.workspace_id == workspace_id,
            )
            .order_by(ProcurementNoticeVersion.created_at.desc())
            .limit(20)
        ).all()
        version_history = [
            {
                "id": str(version.id),
                "source_name": version.source_name,
                "retrieved_at": version.retrieved_at.isoformat(),
                "change_summary": version.change_summary,
                "content_hash": version.content_hash,
            }
            for version in versions
        ]

    original_content = item.excerpt
    content_available = bool(original_content and original_content.strip())
    return EvidenceDetail(
        **item.model_dump(),
        related_evidence=related,
        related_discrepancies=_related_discrepancies(db, workspace_id, kind, item_id),
        version_history=version_history,
        original_content=original_content,
        content_available=content_available,
        content_unavailable_reason=None
        if content_available
        else "No stored excerpt or content exists for this evidence item. Only the stored metadata is available.",
    )


def get_summary(db: Session, workspace_id: uuid.UUID) -> EvidenceSummary:
    def _count(model, *conditions) -> int:
        return int(
            db.scalar(
                select(func.count()).select_from(model).where(model.workspace_id == workspace_id, *conditions)
            )
            or 0
        )

    counts = EvidenceFixtureCounts(
        source_records=_count(SourceRecord),
        source_documents=_count(SourceDocument),
        organization_aliases=_count(OrganizationAlias),
        relationship_evidence=_count(RelationshipEvidence),
        notice_versions=_count(ProcurementNoticeVersion),
        notice_events=_count(ProcurementNoticeEvent),
        discrepancies=_count(DiscrepancyRecord),
    )
    total = sum(counts.model_dump().values())
    cutoff = datetime.now(timezone.utc) - timedelta(days=RECENT_WINDOW_DAYS)
    linked_records, linked_versions = _discrepancy_links(db, workspace_id)
    recent = (
        _count(SourceRecord, SourceRecord.created_at >= cutoff)
        + _count(SourceDocument, SourceDocument.created_at >= cutoff)
        + _count(OrganizationAlias, OrganizationAlias.created_at >= cutoff)
        + _count(RelationshipEvidence, RelationshipEvidence.created_at >= cutoff)
        + _count(ProcurementNoticeVersion, ProcurementNoticeVersion.created_at >= cutoff)
        + _count(ProcurementNoticeEvent, ProcurementNoticeEvent.created_at >= cutoff)
        + _count(DiscrepancyRecord, DiscrepancyRecord.created_at >= cutoff)
    )
    return EvidenceSummary(
        total_evidence=total,
        source_documents=counts.source_documents,
        organization_linked=counts.source_records
        + counts.organization_aliases
        + int(
            db.scalar(
                select(func.count())
                .select_from(RelationshipEvidence)
                .join(SourceRecord, SourceRecord.id == RelationshipEvidence.source_record_id)
                .where(
                    RelationshipEvidence.workspace_id == workspace_id,
                    SourceRecord.workspace_id == workspace_id,
                )
            )
            or 0
        ),
        notice_linked=counts.notice_versions + counts.notice_events,
        discrepancy_linked=len(linked_records) + len(linked_versions) + counts.discrepancies,
        recently_added=recent,
        recent_window_days=RECENT_WINDOW_DAYS,
        counts_by_type=counts,
        generated_at=datetime.now(timezone.utc),
        notes=[
            "Source verification status is not tracked, so the explorer does not show one.",
            "Evidence counts are live database counts, not sample figures.",
            "Original source content is shown only when a stored excerpt exists.",
        ],
    )


__all__ = [
    "EVIDENCE_TYPES",
    "collect_items",
    "get_evidence",
    "get_summary",
    "list_evidence",
    "split_evidence_id",
]
