"""Deterministic discrepancy detection and the human review workflow.

Rules compare stored values only. A difference is presented as a change or an
inconsistency between recorded values, never as fraud or misconduct. Rule
scores do not exist here, so no confidence probability is reported.
"""

from __future__ import annotations

import hashlib
import math
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import String, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.discrepancy import (
    DiscrepancyCategory,
    DiscrepancyEntityType,
    DiscrepancyEvidence,
    DiscrepancyRecord,
    DiscrepancyReview,
    DiscrepancyReviewDecision,
    DiscrepancySeverity,
    DiscrepancyStatus,
)
from app.models.evidence import SourceRecord
from app.models.organization import Organization
from app.models.user import User
from app.models.procurement import (
    NoticeEventType,
    ProcurementNotice,
    ProcurementNoticeEvent,
    ProcurementNoticeVersion,
)
from app.schemas.discrepancy import (
    DetectionResponse,
    DiscrepancyDetail,
    DiscrepancyEvidenceRead,
    DiscrepancyListResponse,
    DiscrepancyNoticeRef,
    DiscrepancyOrganizationRef,
    DiscrepancyReviewRead,
    DiscrepancyStatusCounts,
    DiscrepancySummary,
    DiscrepancySummaryResponse,
)
from app.services.audit import record_audit
from app.services.reviewers import resolve_reviewer

RULE_VERSION = "rules_v1"

FIELD_GROUPS: dict[str, tuple[DiscrepancyCategory, str, tuple[str, ...], DiscrepancySeverity]] = {
    "legal_name": (
        DiscrepancyCategory.ORGANIZATION_NAME_INCONSISTENCY,
        "legal_name",
        ("legal_name", "name", "organization_name", "canonical_name"),
        DiscrepancySeverity.LOW,
    ),
    "registration_identifier": (
        DiscrepancyCategory.ORGANIZATION_IDENTIFIER_CONFLICT,
        "registration_identifier",
        ("registration_identifier", "registration_number", "identifier", "company_number"),
        DiscrepancySeverity.HIGH,
    ),
    "address": (
        DiscrepancyCategory.ORGANIZATION_ADDRESS_INCONSISTENCY,
        "address",
        ("address", "registered_address"),
        DiscrepancySeverity.MEDIUM,
    ),
    "country": (
        DiscrepancyCategory.ORGANIZATION_COUNTRY_INCONSISTENCY,
        "country",
        ("country", "jurisdiction"),
        DiscrepancySeverity.MEDIUM,
    ),
    "website": (
        DiscrepancyCategory.ORGANIZATION_WEBSITE_INCONSISTENCY,
        "website",
        ("website", "domain"),
        DiscrepancySeverity.LOW,
    ),
}

CATEGORY_LABELS = {
    DiscrepancyCategory.ORGANIZATION_NAME_INCONSISTENCY: "Organization name inconsistency",
    DiscrepancyCategory.ORGANIZATION_IDENTIFIER_CONFLICT: "Registration identifier conflict",
    DiscrepancyCategory.ORGANIZATION_ADDRESS_INCONSISTENCY: "Organization address inconsistency",
    DiscrepancyCategory.ORGANIZATION_COUNTRY_INCONSISTENCY: "Country or jurisdiction inconsistency",
    DiscrepancyCategory.ORGANIZATION_WEBSITE_INCONSISTENCY: "Website or domain inconsistency",
    DiscrepancyCategory.PROCUREMENT_FIELD_CHANGE: "Procurement notice field change",
}

PROCUREMENT_FIELD_LABELS = {
    "title": "Title",
    "reference_number": "Reference number",
    "issuing_organization_name": "Issuing organization",
    "category": "Category",
    "description": "Description",
    "estimated_value": "Estimated value",
    "currency": "Currency",
    "publication_date": "Publication date",
    "submission_deadline": "Submission deadline",
    "notice_status": "Status",
    "location": "Location",
    "source_url": "Source URL",
}

PROCUREMENT_SEVERITY = {
    "estimated_value": DiscrepancySeverity.HIGH,
    "submission_deadline": DiscrepancySeverity.MEDIUM,
    "notice_status": DiscrepancySeverity.MEDIUM,
    "currency": DiscrepancySeverity.MEDIUM,
}

TRANSITIONS: dict[DiscrepancyStatus, dict[DiscrepancyReviewDecision, DiscrepancyStatus]] = {
    DiscrepancyStatus.PENDING: {
        DiscrepancyReviewDecision.INVESTIGATE: DiscrepancyStatus.INVESTIGATING,
        DiscrepancyReviewDecision.CONFIRM: DiscrepancyStatus.CONFIRMED,
        DiscrepancyReviewDecision.REJECT: DiscrepancyStatus.REJECTED,
        DiscrepancyReviewDecision.DEFER: DiscrepancyStatus.DEFERRED,
    },
    DiscrepancyStatus.INVESTIGATING: {
        DiscrepancyReviewDecision.CONFIRM: DiscrepancyStatus.CONFIRMED,
        DiscrepancyReviewDecision.REJECT: DiscrepancyStatus.REJECTED,
        DiscrepancyReviewDecision.DEFER: DiscrepancyStatus.DEFERRED,
    },
    DiscrepancyStatus.DEFERRED: {
        DiscrepancyReviewDecision.INVESTIGATE: DiscrepancyStatus.INVESTIGATING,
        DiscrepancyReviewDecision.CONFIRM: DiscrepancyStatus.CONFIRMED,
        DiscrepancyReviewDecision.REJECT: DiscrepancyStatus.REJECTED,
    },
    DiscrepancyStatus.CONFIRMED: {
        DiscrepancyReviewDecision.RESOLVE: DiscrepancyStatus.RESOLVED,
    },
    DiscrepancyStatus.REJECTED: {},
    DiscrepancyStatus.RESOLVED: {},
}

STATUS_NOTE = (
    "A confirmed finding records an analyst review decision. It is not proof of "
    "misconduct. A field change shows a difference between stored versions, not an error."
)

DECISION_NOTES = {
    DiscrepancyReviewDecision.INVESTIGATE: "Started investigation.",
    DiscrepancyReviewDecision.CONFIRM: "Findings confirmed by an analyst.",
    DiscrepancyReviewDecision.REJECT: "Finding rejected by an analyst.",
    DiscrepancyReviewDecision.DEFER: "Review deferred.",
    DiscrepancyReviewDecision.RESOLVE: "Finding resolved.",
    DiscrepancyReviewDecision.NOTE: "Review note added.",
}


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


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize(field: str, value: str) -> str:
    text = " ".join(value.casefold().split())
    if field in ("registration_identifier", "legal_name"):
        return "".join(character for character in text if character.isalnum())
    if field == "website":
        return text.replace("https://", "").replace("http://", "").removeprefix("www.").rstrip("/")
    if field == "address":
        return " ".join(
            part for part in text.replace(",", " ").split() if part not in {"the", "of"}
        )
    return text


def _display(value: object) -> str:
    return " ".join(str(value).split())


def _match_key(
    category: DiscrepancyCategory,
    entity_type: DiscrepancyEntityType,
    entity_id: uuid.UUID,
    field_name: str,
    *extra: str,
) -> str:
    basis = "|".join(
        [category.value, entity_type.value, str(entity_id), field_name, *sorted(extra)]
    )
    return _hash(basis)


def _fingerprint(match_key: str, values: list[str]) -> str:
    return _hash("|".join([match_key, *sorted(values)]))


def _org_ref(organization: Organization | None) -> DiscrepancyOrganizationRef | None:
    if organization is None:
        return None
    return DiscrepancyOrganizationRef(
        id=organization.id,
        canonical_name=organization.canonical_name,
        country=organization.country,
        registration_identifier=organization.registration_identifier,
    )


def _notice_ref(notice: ProcurementNotice | None) -> DiscrepancyNoticeRef | None:
    if notice is None:
        return None
    return DiscrepancyNoticeRef(id=notice.id, title=notice.title, reference_number=notice.reference_number)


def _evidence_read(evidence: DiscrepancyEvidence) -> DiscrepancyEvidenceRead:
    record = evidence.source_record
    version = evidence.notice_version
    document = evidence.source_document
    return DiscrepancyEvidenceRead(
        id=evidence.id,
        side=evidence.side,
        source_record_id=evidence.source_record_id,
        notice_version_id=evidence.notice_version_id,
        source_document_id=evidence.source_document_id,
        source_document_title=document.title if document is not None else None,
        source_name=evidence.source_name,
        source_type=(
            record.source_type.value
            if record is not None
            else "notice_version"
            if version is not None
            else None
        ),
        value_text=evidence.value_text,
        excerpt=evidence.excerpt,
        source_url=evidence.source_url,
        source_identifier=evidence.source_identifier,
        retrieved_at=evidence.retrieved_at,
        created_at=evidence.created_at,
    )


def _summary(record: DiscrepancyRecord) -> DiscrepancySummary:
    return DiscrepancySummary(
        id=record.id,
        category=record.category,
        entity_type=record.entity_type,
        organization=_org_ref(record.organization),
        notice=_notice_ref(record.notice),
        field_name=record.field_name,
        severity=record.severity,
        status=record.status,
        summary=record.summary,
        current_values=record.current_values or {},
        evidence_count=len(record.evidence),
        detection_count=record.detection_count,
        first_detected_at=record.first_detected_at,
        last_detected_at=record.last_detected_at,
        superseded_by_id=record.superseded_by_id,
    )


def _review_read(review: DiscrepancyReview) -> DiscrepancyReviewRead:
    return DiscrepancyReviewRead(
        id=review.id,
        reviewer_id=review.reviewer_id,
        reviewer_name=review.reviewer.full_name if review.reviewer is not None else None,
        decision=review.decision,
        from_status=review.from_status,
        to_status=review.to_status,
        review_notes=review.review_notes,
        created_at=review.created_at,
    )


def _allowed_actions(record_status: DiscrepancyStatus) -> list[DiscrepancyReviewDecision]:
    if record_status in (DiscrepancyStatus.REJECTED, DiscrepancyStatus.RESOLVED):
        return [DiscrepancyReviewDecision.NOTE]
    return [*TRANSITIONS[record_status].keys(), DiscrepancyReviewDecision.NOTE]


def _to_detail(record: DiscrepancyRecord) -> DiscrepancyDetail:
    evidence = sorted(record.evidence, key=lambda item: (item.side, item.created_at))
    reviews = sorted(record.reviews, key=lambda item: (item.created_at, str(item.id)), reverse=True)
    return DiscrepancyDetail(
        **_summary(record).model_dump(),
        detection_reason=record.detection_reason,
        rule_version=record.rule_version,
        evidence=[_evidence_read(item) for item in evidence],
        review_history=[_review_read(item) for item in reviews],
        allowed_actions=_allowed_actions(record.status),
        status_note=STATUS_NOTE,
        superseded_by=record.superseded_by_id,
    )


def _base_query():
    return select(DiscrepancyRecord).options(
        joinedload(DiscrepancyRecord.organization),
        joinedload(DiscrepancyRecord.notice),
        selectinload(DiscrepancyRecord.evidence).joinedload(DiscrepancyEvidence.source_record),
        selectinload(DiscrepancyRecord.evidence).joinedload(DiscrepancyEvidence.notice_version),
        selectinload(DiscrepancyRecord.evidence).joinedload(DiscrepancyEvidence.source_document),
    )


def get_record_or_404(
    db: Session, workspace_id: uuid.UUID, discrepancy_id: uuid.UUID
) -> DiscrepancyRecord:
    record = db.scalars(
        _base_query()
        .options(
            selectinload(DiscrepancyRecord.reviews).joinedload(DiscrepancyReview.reviewer),
        )
        .where(
            DiscrepancyRecord.id == discrepancy_id,
            DiscrepancyRecord.workspace_id == workspace_id,
        )
    ).unique().first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discrepancy not found")
    return record


def list_discrepancies(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    q: str | None = None,
    category: DiscrepancyCategory | None = None,
    status_filter: DiscrepancyStatus | None = None,
    severity: DiscrepancySeverity | None = None,
    organization_id: uuid.UUID | None = None,
    notice_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    include_superseded: bool = False,
    sort: Literal["detected", "status", "severity"] = "detected",
    order: Literal["asc", "desc"] = "desc",
) -> DiscrepancyListResponse:
    conditions = [DiscrepancyRecord.workspace_id == workspace_id]
    if not include_superseded:
        conditions.append(DiscrepancyRecord.superseded_by_id.is_(None))
    if category is not None:
        conditions.append(DiscrepancyRecord.category == category)
    if status_filter is not None:
        conditions.append(DiscrepancyRecord.status == status_filter)
    if severity is not None:
        conditions.append(DiscrepancyRecord.severity == severity)
    if organization_id is not None:
        conditions.append(DiscrepancyRecord.organization_id == organization_id)
    if notice_id is not None:
        conditions.append(DiscrepancyRecord.notice_id == notice_id)
    if date_from is not None:
        conditions.append(DiscrepancyRecord.last_detected_at >= date_from)
    if date_to is not None:
        conditions.append(DiscrepancyRecord.last_detected_at <= date_to)
    if q and q.strip():
        from app.services.organizations import escape_like

        for token in q.strip().split():
            pattern = f"%{escape_like(token)}%"
            conditions.append(
                or_(
                    DiscrepancyRecord.summary.ilike(pattern, escape="\\"),
                    DiscrepancyRecord.detection_reason.ilike(pattern, escape="\\"),
                    DiscrepancyRecord.field_name.ilike(pattern, escape="\\"),
                    DiscrepancyRecord.id.cast(String).ilike(pattern, escape="\\"),
                    DiscrepancyRecord.organization.has(
                        or_(
                            Organization.canonical_name.ilike(pattern, escape="\\"),
                            Organization.registration_identifier.ilike(pattern, escape="\\"),
                        )
                    ),
                    DiscrepancyRecord.notice.has(
                        or_(
                            ProcurementNotice.title.ilike(pattern, escape="\\"),
                            ProcurementNotice.reference_number.ilike(pattern, escape="\\"),
                        )
                    ),
                )
            )

    total = db.scalar(select(func.count()).select_from(DiscrepancyRecord).where(*conditions)) or 0

    if sort == "status":
        sort_column = DiscrepancyRecord.status
    elif sort == "severity":
        sort_column = DiscrepancyRecord.severity
    else:
        sort_column = DiscrepancyRecord.last_detected_at
    order_clause = sort_column.desc() if order == "desc" else sort_column.asc()
    id_clause = DiscrepancyRecord.id.desc() if order == "desc" else DiscrepancyRecord.id.asc()

    rows = (
        db.scalars(
            _base_query()
            .where(*conditions)
            .order_by(order_clause, id_clause)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return DiscrepancyListResponse(
        items=[_summary(record) for record in rows],
        **_page_meta(total, page, page_size),
    )


def get_discrepancy(
    db: Session, workspace_id: uuid.UUID, discrepancy_id: uuid.UUID
) -> DiscrepancyDetail:
    return _to_detail(get_record_or_404(db, workspace_id, discrepancy_id))


def get_summary(db: Session, workspace_id: uuid.UUID) -> DiscrepancySummaryResponse:
    rows = db.execute(
        select(DiscrepancyRecord.status, func.count())
        .where(
            DiscrepancyRecord.workspace_id == workspace_id,
            DiscrepancyRecord.superseded_by_id.is_(None),
        )
        .group_by(DiscrepancyRecord.status)
    ).all()
    counts = {record_status: int(count) for record_status, count in rows}
    category_rows = db.execute(
        select(DiscrepancyRecord.category, func.count())
        .where(
            DiscrepancyRecord.workspace_id == workspace_id,
            DiscrepancyRecord.superseded_by_id.is_(None),
        )
        .group_by(DiscrepancyRecord.category)
    ).all()
    severity_rows = db.execute(
        select(DiscrepancyRecord.severity, func.count())
        .where(
            DiscrepancyRecord.workspace_id == workspace_id,
            DiscrepancyRecord.superseded_by_id.is_(None),
        )
        .group_by(DiscrepancyRecord.severity)
    ).all()
    superseded = int(
        db.scalar(
            select(func.count())
            .select_from(DiscrepancyRecord)
            .where(
                DiscrepancyRecord.workspace_id == workspace_id,
                DiscrepancyRecord.superseded_by_id.is_not(None),
            )
        )
        or 0
    )
    return DiscrepancySummaryResponse(
        counts=DiscrepancyStatusCounts(
            total=sum(counts.values()),
            pending=counts.get(DiscrepancyStatus.PENDING, 0),
            investigating=counts.get(DiscrepancyStatus.INVESTIGATING, 0),
            confirmed=counts.get(DiscrepancyStatus.CONFIRMED, 0),
            rejected=counts.get(DiscrepancyStatus.REJECTED, 0),
            deferred=counts.get(DiscrepancyStatus.DEFERRED, 0),
            resolved=counts.get(DiscrepancyStatus.RESOLVED, 0),
        ),
        by_category={key.value: int(value) for key, value in category_rows},
        by_severity={key.value: int(value) for key, value in severity_rows},
        superseded=superseded,
        generated_at=datetime.now(timezone.utc),
    )


def _create_evidence(
    *,
    workspace_id: uuid.UUID,
    side: str,
    evidence_key: str,
    source_name: str,
    value_text: str,
    excerpt: str | None,
    source_url: str | None,
    source_identifier: str | None,
    retrieved_at: datetime | None,
    source_record_id: uuid.UUID | None = None,
    notice_version_id: uuid.UUID | None = None,
    source_document_id: uuid.UUID | None = None,
) -> DiscrepancyEvidence:
    return DiscrepancyEvidence(
        workspace_id=workspace_id,
        side=side,
        evidence_key=evidence_key,
        source_name=source_name,
        value_text=value_text,
        excerpt=excerpt,
        source_url=source_url,
        source_identifier=source_identifier,
        retrieved_at=retrieved_at,
        source_record_id=source_record_id,
        notice_version_id=notice_version_id,
        source_document_id=source_document_id,
    )


def _persist_finding(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    category: DiscrepancyCategory,
    entity_type: DiscrepancyEntityType,
    organization_id: uuid.UUID | None,
    notice_id: uuid.UUID | None,
    field_name: str,
    severity: DiscrepancySeverity,
    summary: str,
    detection_reason: str,
    match_key: str,
    values: list[str],
    evidence_factory,
    now: datetime,
) -> str:
    """Create, refresh or supersede one finding. Returns created|updated|unchanged|superseded."""
    fingerprint = _fingerprint(match_key, values)
    existing = db.scalar(
        select(DiscrepancyRecord).where(
            DiscrepancyRecord.workspace_id == workspace_id,
            DiscrepancyRecord.fingerprint == fingerprint,
        )
    )
    if existing is not None:
        existing.last_detected_at = now
        existing.detection_count = existing.detection_count + 1
        return "unchanged"

    active = db.scalar(
        select(DiscrepancyRecord)
        .where(
            DiscrepancyRecord.workspace_id == workspace_id,
            DiscrepancyRecord.match_key == match_key,
            DiscrepancyRecord.superseded_by_id.is_(None),
        )
        .order_by(DiscrepancyRecord.created_at.desc())
        .limit(1)
    )
    record = DiscrepancyRecord(
        workspace_id=workspace_id,
        category=category,
        entity_type=entity_type,
        organization_id=organization_id,
        notice_id=notice_id,
        field_name=field_name,
        severity=severity,
        status=DiscrepancyStatus.PENDING,
        summary=summary,
        detection_reason=detection_reason,
        rule_version=RULE_VERSION,
        match_key=match_key,
        fingerprint=fingerprint,
        current_values={"a": values[0] if values else None, "b": values[1] if len(values) > 1 else None},
        detection_count=1,
        first_detected_at=now,
        last_detected_at=now,
    )
    db.add(record)
    db.flush()
    for item in evidence_factory():
        item.discrepancy_id = record.id
        db.add(item)
    if active is not None and active.id != record.id:
        active.superseded_by_id = record.id
        result = "superseded"
    else:
        result = "created"
    return result


def _group_records_by_field(
    records: list[SourceRecord],
) -> dict[uuid.UUID, dict[str, dict[str, list[tuple[SourceRecord, str]]]]]:
    """Group extracted values per organization, per field, per normalised value."""
    groups: dict[uuid.UUID, dict[str, dict[str, list[tuple[SourceRecord, str]]]]] = {}
    for record in records:
        extracted = record.extracted_fields or {}
        if not isinstance(extracted, dict):
            continue
        for field, (_category, _name, keys, _severity) in FIELD_GROUPS.items():
            for key in keys:
                raw = extracted.get(key)
                if raw is None:
                    continue
                display = _display(raw)
                if not display:
                    continue
                normalized = _normalize(field, display)
                if not normalized:
                    continue
                org_group = groups.setdefault(record.organization_id, {})
                field_group = org_group.setdefault(field, {})
                field_group.setdefault(normalized, []).append((record, display))
                break
    return groups


def detect_discrepancies(
    db: Session,
    workspace_id: uuid.UUID,
    *,
    actor: User,
    organization_id: uuid.UUID | None = None,
    notice_id: uuid.UUID | None = None,
) -> DetectionResponse:
    if organization_id is not None and db.scalar(
        select(Organization.id).where(
            Organization.id == organization_id,
            Organization.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if notice_id is not None and db.scalar(
        select(ProcurementNotice.id).where(
            ProcurementNotice.id == notice_id,
            ProcurementNotice.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found")
    now = datetime.now(timezone.utc)
    created = updated = unchanged = superseded = 0
    findings: dict[str, int] = {}

    record_query = (
        select(SourceRecord)
        .options(
            joinedload(SourceRecord.source_document),
            joinedload(SourceRecord.organization),
        )
        .where(SourceRecord.workspace_id == workspace_id)
        .order_by(SourceRecord.created_at.asc())
    )
    if organization_id is not None:
        record_query = record_query.where(SourceRecord.organization_id == organization_id)

    records = db.scalars(record_query).unique().all()
    organizations = {record.organization_id for record in records}
    groups = _group_records_by_field(records)

    for org_id, field_map in groups.items():
        for field, value_map in field_map.items():
            category, canonical_field, _keys, severity = FIELD_GROUPS[field]
            distinct = list(value_map.items())
            if len(distinct) < 2:
                continue
            org_entries = [entry for entries in value_map.values() for entry in entries]
            org_values = [normalized for normalized in value_map.keys()]
            org = org_entries[0][0].organization
            match_key = _match_key(category, DiscrepancyEntityType.ORGANIZATION, org_id, canonical_field)
            label = CATEGORY_LABELS[category]
            value_a = value_map[org_values[0]][0][1]
            value_b = value_map[org_values[1]][0][1]

            def factory(entries=org_entries, values=org_values):
                rows = []
                for record, display in entries:
                    side = "a" if _normalize(field, display) == values[0] else "b"
                    document = record.source_document
                    rows.append(
                        _create_evidence(
                            workspace_id=workspace_id,
                            side=side,
                            evidence_key=f"record:{record.id}",
                            source_name=record.source_name,
                            value_text=display,
                            excerpt=record.excerpt,
                            source_url=record.source_url
                            or (document.url if document is not None else None),
                            source_identifier=record.external_reference,
                            retrieved_at=record.retrieved_at,
                            source_record_id=record.id,
                            source_document_id=record.source_document_id,
                        )
                    )
                return rows

            result = _persist_finding(
                db,
                workspace_id=workspace_id,
                category=category,
                entity_type=DiscrepancyEntityType.ORGANIZATION,
                organization_id=org_id,
                notice_id=None,
                field_name=canonical_field,
                severity=severity,
                summary=f"{label}: {org.canonical_name} has different recorded {canonical_field.replace('_', ' ')} values.",
                detection_reason=(
                    f"Rule {RULE_VERSION} compared the {canonical_field.replace('_', ' ')} values "
                    f"stored in {len(org_entries)} source record(s) for {org.canonical_name}. "
                    f"The values “{value_a}” and “{value_b}” differ after normalisation. "
                    "The rule compares stored values only; it does not decide which value is correct."
                ),
                match_key=match_key,
                values=[value_a, value_b],
                evidence_factory=factory,
                now=now,
            )
            findings[category.value] = findings.get(category.value, 0) + 1
            if result == "created":
                created += 1
            elif result == "superseded":
                superseded += 1
            elif result == "unchanged":
                unchanged += 1
            else:
                updated += 1

    event_query = (
        select(ProcurementNoticeEvent)
        .options(
            joinedload(ProcurementNoticeEvent.notice).joinedload(ProcurementNotice.source_document)
        )
        .where(
            ProcurementNoticeEvent.workspace_id == workspace_id,
            ProcurementNoticeEvent.event_type == NoticeEventType.FIELD_CHANGED,
        )
        .order_by(ProcurementNoticeEvent.created_at.asc())
    )
    if notice_id is not None:
        event_query = event_query.where(ProcurementNoticeEvent.notice_id == notice_id)

    events = db.scalars(event_query).unique().all()
    scanned_notices = {event.notice_id for event in events}
    for event in events:
        if not event.field_name or event.new_value is None:
            continue
        notice = event.notice
        if notice is None:
            continue
        field_label = PROCUREMENT_FIELD_LABELS.get(event.field_name, event.field_name)
        severity = PROCUREMENT_SEVERITY.get(event.field_name, DiscrepancySeverity.LOW)
        new_version = (
            db.scalar(
                select(ProcurementNoticeVersion).where(
                    ProcurementNoticeVersion.id == event.version_id,
                    ProcurementNoticeVersion.workspace_id == workspace_id,
                )
            )
            if event.version_id
            else None
        )
        old_version = None
        if new_version is not None:
            old_version = db.scalar(
                select(ProcurementNoticeVersion)
                .where(
                    ProcurementNoticeVersion.notice_id == notice.id,
                    ProcurementNoticeVersion.workspace_id == workspace_id,
                    ProcurementNoticeVersion.created_at < new_version.created_at,
                )
                .order_by(ProcurementNoticeVersion.created_at.desc())
                .limit(1)
            )
        match_key = _match_key(
            DiscrepancyCategory.PROCUREMENT_FIELD_CHANGE,
            DiscrepancyEntityType.PROCUREMENT_NOTICE,
            notice.id,
            event.field_name,
            str(event.id),
        )
        old_value = event.old_value or "not stated"
        new_value = event.new_value or "not stated"

        def factory(new_version=new_version, old_version=old_version, old_value=old_value, new_value=new_value):
            rows = []
            if old_version is not None:
                rows.append(
                    _create_evidence(
                        workspace_id=workspace_id,
                        side="a",
                        evidence_key=f"version:{old_version.id}:old",
                        source_name=old_version.source_name,
                        value_text=old_value,
                        excerpt=old_version.change_summary,
                        source_url=old_version.source_url,
                        source_identifier=old_version.source_identifier,
                        retrieved_at=old_version.retrieved_at,
                        notice_version_id=old_version.id,
                        source_document_id=old_version.source_document_id,
                    )
                )
            if new_version is not None:
                rows.append(
                    _create_evidence(
                        workspace_id=workspace_id,
                        side="b",
                        evidence_key=f"version:{new_version.id}:new",
                        source_name=new_version.source_name,
                        value_text=new_value,
                        excerpt=new_version.change_summary,
                        source_url=new_version.source_url,
                        source_identifier=new_version.source_identifier,
                        retrieved_at=new_version.retrieved_at,
                        notice_version_id=new_version.id,
                        source_document_id=new_version.source_document_id,
                    )
                )
            return rows

        result = _persist_finding(
            db,
            workspace_id=workspace_id,
            category=DiscrepancyCategory.PROCUREMENT_FIELD_CHANGE,
            entity_type=DiscrepancyEntityType.PROCUREMENT_NOTICE,
            organization_id=None,
            notice_id=notice.id,
            field_name=event.field_name,
            severity=severity,
            summary=f"{field_label} changed between stored versions of {notice.title}.",
            detection_reason=(
                f"Rule {RULE_VERSION} read an append-only notice event. {field_label} was recorded as "
                f"“{old_value}” and later as “{new_value}” from {new_version.source_name if new_version else notice.source_name}. "
                "A changed value is not automatically an error or suspicious. It shows what the stored versions contained."
            ),
            match_key=match_key,
            values=[old_value, new_value],
            evidence_factory=factory,
            now=now,
        )
        findings[DiscrepancyCategory.PROCUREMENT_FIELD_CHANGE.value] = (
            findings.get(DiscrepancyCategory.PROCUREMENT_FIELD_CHANGE.value, 0) + 1
        )
        if result == "created":
            created += 1
        elif result == "superseded":
            superseded += 1
        elif result == "unchanged":
            unchanged += 1
        else:
            updated += 1

    record_audit(
        db,
        action="discrepancies.detected",
        entity_type="discrepancy",
        entity_id=None,
        summary=f"Discrepancy detection created {created}, superseded {superseded}, refreshed {unchanged} finding(s).",
        details={
            "created": created,
            "superseded": superseded,
            "unchanged": unchanged,
            "rule_version": RULE_VERSION,
            "findings_by_category": findings,
        },
        workspace_id=workspace_id,
        actor_user_id=actor.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Detection conflicted with another request. Try again.",
        ) from None

    return DetectionResponse(
        scanned_organizations=len(organizations),
        scanned_notices=len(scanned_notices),
        created=created,
        updated=updated,
        superseded=superseded,
        unchanged=unchanged,
        findings_by_category=findings,
        generated_at=now,
        rules=[
            "Organization name, address, country, website and registration identifier are compared across source records that hold extracted field values.",
            "Procurement notice field changes are read from append-only FIELD_CHANGED events and their stored versions.",
            "Values are normalised for case, spacing and punctuation before comparison.",
            "Supported categories are limited to fields that existing records store. Supplier identity mismatch and cross-entity notice conflicts are not detected because no comparable stored fields exist.",
        ],
        notes=[
            "A finding is an explainable comparison of stored values, not a confirmed fact.",
            "Repeated detection with the same values does not create duplicates.",
            "A changed underlying value creates a new finding and marks the earlier one as superseded.",
        ],
    )


def decide_discrepancy(
    db: Session,
    workspace_id: uuid.UUID,
    discrepancy_id: uuid.UUID,
    decision: DiscrepancyReviewDecision,
    *,
    review_notes: str | None = None,
    reviewer_id: uuid.UUID | None = None,
    actor: User,
) -> DiscrepancyDetail:
    record = db.scalars(
        select(DiscrepancyRecord)
        .where(
            DiscrepancyRecord.id == discrepancy_id,
            DiscrepancyRecord.workspace_id == workspace_id,
        )
        .with_for_update()
    ).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discrepancy not found")
    if record.superseded_by_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This finding was superseded by a newer detection and cannot be reviewed.",
        )

    current = record.status
    if decision == DiscrepancyReviewDecision.NOTE:
        new_status = current
    else:
        transitions = TRANSITIONS.get(current, {})
        if decision not in transitions:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"The action '{decision.value}' is not allowed while the finding is {current.value}.",
            )
        new_status = transitions[decision]

    latest = db.scalar(
        select(DiscrepancyReview)
        .where(
            DiscrepancyReview.discrepancy_id == record.id,
            DiscrepancyReview.workspace_id == workspace_id,
        )
        .order_by(DiscrepancyReview.created_at.desc(), DiscrepancyReview.id.desc())
        .limit(1)
    )
    if (
        latest is not None
        and decision != DiscrepancyReviewDecision.NOTE
        and latest.decision == decision
        and latest.to_status == new_status
        and latest.from_status == current
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This review action was already recorded. Reload the finding before trying again.",
        )

    reviewer = resolve_reviewer(db, reviewer_id, actor=actor)
    review = DiscrepancyReview(
        workspace_id=workspace_id,
        discrepancy_id=record.id,
        reviewer_id=reviewer.id,
        decision=decision,
        from_status=current,
        to_status=new_status,
        review_notes=review_notes,
        created_at=datetime.now(timezone.utc),
    )
    db.add(review)
    if new_status != current:
        record.status = new_status

    record_audit(
        db,
        action=f"discrepancy.{decision.value}",
        entity_type="discrepancy",
        entity_id=record.id,
        summary=f"Discrepancy {DECISION_NOTES[decision].lower()} {record.summary}",
        details={
            "discrepancy_id": str(record.id),
            "decision": decision.value,
            "from_status": current.value,
            "to_status": new_status.value,
            "reviewer_id": str(reviewer.id),
            "review_notes": review_notes,
        },
        workspace_id=workspace_id,
        actor_user_id=reviewer.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The review decision could not be saved because of a concurrent change. Reload and try again.",
        ) from None

    db.expire_all()
    return get_discrepancy(db, workspace_id, discrepancy_id)


def list_history(
    db: Session, workspace_id: uuid.UUID, discrepancy_id: uuid.UUID
) -> list[DiscrepancyReviewRead]:
    if db.scalar(
        select(DiscrepancyRecord.id).where(
            DiscrepancyRecord.id == discrepancy_id,
            DiscrepancyRecord.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discrepancy not found")
    reviews = db.scalars(
        select(DiscrepancyReview)
        .options(joinedload(DiscrepancyReview.reviewer))
        .where(
            DiscrepancyReview.discrepancy_id == discrepancy_id,
            DiscrepancyReview.workspace_id == workspace_id,
        )
        .order_by(DiscrepancyReview.created_at.desc(), DiscrepancyReview.id.desc())
    ).unique().all()
    return [_review_read(review) for review in reviews]
