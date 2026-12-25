"""Procurement notice ingestion, monitoring, linking and review."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import get_settings
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import Organization
from app.models.user import User
from app.models.procurement import (
    ImportJobStatus,
    ImportMode,
    ImportSeverity,
    MatchDecision,
    MatchStatus,
    NoticeEventType,
    NoticeRole,
    ProcurementImportError,
    ProcurementImportJob,
    ProcurementNotice,
    ProcurementNoticeEvent,
    ProcurementNoticeMatchReview,
    ProcurementNoticeOrganization,
    ProcurementNoticeStatus,
    ProcurementNoticeVersion,
    ProcurementSourceType,
)
from app.schemas.procurement import (
    CsvPreviewResponse,
    CsvPreviewRow,
    FieldProvenance,
    ImportIssue,
    ImportJobDetail,
    ImportJobListResponse,
    ImportJobRead,
    ImportResult,
    MatchReviewRequest,
    MatchReviewResponse,
    MonitoringSummary,
    NoticeCreate,
    NoticeDetail,
    NoticeEventListResponse,
    NoticeEventRead,
    NoticeHistoryResponse,
    NoticeListResponse,
    NoticeMatchReviewRead,
    NoticeOrganizationLink,
    NoticeOrganizationRef,
    NoticeSummary,
    NoticeVersionListResponse,
    NoticeVersionRead,
    SourceCapability,
    SourceCapabilityListResponse,
)
from app.services.audit import record_audit
from app.services.entity_matching import MatchWeights, OrganizationSnapshot, score_pair
from app.services.name_normalization import normalize_name
from app.services.organizations import escape_like
from app.services.reviewers import resolve_reviewer

PROCUREMENT_CSV_COLUMNS = [
    "title",
    "reference_number",
    "source_identifier",
    "issuing_organization_name",
    "supplier_names",
    "category",
    "description",
    "estimated_value",
    "currency",
    "publication_date",
    "submission_deadline",
    "notice_status",
    "location",
    "source_url",
]

HEADER_ALIASES = {
    "title": "title",
    "notice_title": "title",
    "tender_title": "title",
    "reference_number": "reference_number",
    "reference": "reference_number",
    "notice_reference": "reference_number",
    "tender_reference": "reference_number",
    "source_identifier": "source_identifier",
    "source_id": "source_identifier",
    "notice_id": "source_identifier",
    "external_reference": "source_identifier",
    "issuing_organization_name": "issuing_organization_name",
    "issuing_organization": "issuing_organization_name",
    "issuer": "issuing_organization_name",
    "buyer": "issuing_organization_name",
    "contracting_authority": "issuing_organization_name",
    "supplier_names": "supplier_names",
    "supplier_name": "supplier_names",
    "suppliers": "supplier_names",
    "awarded_supplier": "supplier_names",
    "category": "category",
    "procurement_category": "category",
    "cpv_category": "category",
    "description": "description",
    "notice_description": "description",
    "estimated_value": "estimated_value",
    "value": "estimated_value",
    "estimated_value_amount": "estimated_value",
    "contract_value": "estimated_value",
    "currency": "currency",
    "currency_code": "currency",
    "publication_date": "publication_date",
    "published_date": "publication_date",
    "publication": "publication_date",
    "submission_deadline": "submission_deadline",
    "deadline": "submission_deadline",
    "closing_date": "submission_deadline",
    "closing_datetime": "submission_deadline",
    "notice_status": "notice_status",
    "status": "notice_status",
    "location": "location",
    "place": "location",
    "region": "location",
    "source_url": "source_url",
    "url": "source_url",
    "notice_url": "source_url",
}

TRACKED_FIELDS = [
    ("title", "Title"),
    ("reference_number", "Reference number"),
    ("issuing_organization_name", "Issuing organization"),
    ("category", "Category"),
    ("description", "Description"),
    ("estimated_value", "Estimated value"),
    ("currency", "Currency"),
    ("publication_date", "Publication date"),
    ("submission_deadline", "Submission deadline"),
    ("notice_status", "Status"),
    ("location", "Location"),
    ("source_url", "Source URL"),
]

STATUS_VALUES = {
    "open": ProcurementNoticeStatus.OPEN,
    "closed": ProcurementNoticeStatus.CLOSED,
    "cancelled": ProcurementNoticeStatus.CANCELLED,
    "canceled": ProcurementNoticeStatus.CANCELLED,
    "awarded": ProcurementNoticeStatus.AWARDED,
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


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _key_part(value: str) -> str:
    return " ".join(value.casefold().split())


def _derived_key(title: str, publication_date: date | None, issuer: str | None) -> str:
    basis = "|".join(
        [
            _key_part(title),
            publication_date.isoformat() if publication_date else "",
            _key_part(issuer or ""),
        ]
    )
    return f"derived:{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:24]}"


def _stable_key(
    source_identifier: str | None,
    reference_number: str | None,
    title: str,
    publication_date: date | None,
    issuer: str | None,
) -> str:
    if source_identifier:
        return f"id:{_key_part(source_identifier)}"
    if reference_number:
        return f"ref:{_key_part(reference_number)}"
    return _derived_key(title, publication_date, issuer)


def _display(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _as_utc(value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if hasattr(value, "value"):
        return str(value.value)
    return str(value)


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, datetime):
        return _as_utc(value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "value"):
        return value.value
    return value


def _snapshot(values: dict[str, Any], supplier_names: list[str] | None = None) -> dict[str, Any]:
    payload = {
        field: _display(values.get(field))
        for field in PROCUREMENT_CSV_COLUMNS
        if field != "supplier_names"
    }
    payload["supplier_names"] = supplier_names or []
    return payload


def _content_hash(snapshot: dict[str, Any]) -> str:
    encoded = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _issue(
    row_number: int | None,
    severity: ImportSeverity,
    field: str | None,
    message: str,
    raw_value: str | None = None,
) -> ImportIssue:
    return ImportIssue(
        row_number=row_number,
        severity=severity,
        field=field,
        message=message,
        raw_value=raw_value,
    )


def _org_ref(organization: Organization) -> NoticeOrganizationRef:
    return NoticeOrganizationRef(
        id=organization.id,
        canonical_name=organization.canonical_name,
        country=organization.country,
        sector=organization.sector,
        status=organization.status.value,
        registration_identifier=organization.registration_identifier,
    )


def _parse_decimal(raw: str, row_number: int) -> tuple[Decimal | None, list[ImportIssue]]:
    cleaned = raw.strip().replace(",", "")
    if not cleaned:
        return None, []
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None, [
            _issue(row_number, ImportSeverity.ERROR, "estimated_value", "Estimated value must be a number, for example 125000.00.", raw)
        ]
    if value < 0:
        return None, [_issue(row_number, ImportSeverity.ERROR, "estimated_value", "Estimated value cannot be negative.", raw)]
    if value > Decimal("9999999999999999.99"):
        return None, [_issue(row_number, ImportSeverity.ERROR, "estimated_value", "Estimated value is too large.", raw)]
    return value.quantize(Decimal("0.01")), []


def _parse_date(raw: str, row_number: int, field: str) -> tuple[date | None, list[ImportIssue]]:
    cleaned = raw.strip()
    if not cleaned:
        return None, []
    try:
        return date.fromisoformat(cleaned), []
    except ValueError:
        return None, [_issue(row_number, ImportSeverity.ERROR, field, f"{field} must use ISO format YYYY-MM-DD.", raw)]


def _parse_datetime(raw: str, row_number: int) -> tuple[datetime | None, list[ImportIssue]]:
    cleaned = raw.strip()
    if not cleaned:
        return None, []
    try:
        parsed = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    except ValueError:
        return None, [
            _issue(row_number, ImportSeverity.ERROR, "submission_deadline", "Submission deadline must use ISO format YYYY-MM-DD or YYYY-MM-DDTHH:MM.", raw)
        ]
    if len(cleaned) == 10:
        return datetime(parsed.year, parsed.month, parsed.day, 23, 59, 59, tzinfo=timezone.utc), [
            _issue(row_number, ImportSeverity.WARNING, "submission_deadline", "No deadline time was supplied. The deadline is stored at 23:59 UTC on that day.", raw)
        ]
    return _as_utc(parsed), []


def _parse_status(raw: str, row_number: int) -> tuple[ProcurementNoticeStatus | None, list[ImportIssue]]:
    cleaned = raw.strip()
    if not cleaned:
        return None, []
    mapped = STATUS_VALUES.get(cleaned.casefold())
    if mapped is None:
        return None, [
            _issue(row_number, ImportSeverity.ERROR, "notice_status", "Status must be open, closed, cancelled or awarded. Leave the field empty when the source states no status.", raw)
        ]
    return mapped, []


def _split_suppliers(raw: str) -> list[str]:
    cleaned = raw.strip()
    if not cleaned:
        return []
    parts = cleaned.replace("|", ";").split(";")
    names = []
    for part in parts:
        name = " ".join(part.split())
        if name and name.casefold() not in {item.casefold() for item in names}:
            names.append(name)
    return names


def _normalize_row(raw_row, row_number):
    issues = []
    raw_payload = {str(key): ("" if value is None else value) for key, value in raw_row.items() if key is not None}

    values = {
        "title": None,
        "reference_number": None,
        "issuing_organization_name": None,
        "category": None,
        "description": None,
        "estimated_value": None,
        "currency": None,
        "publication_date": None,
        "submission_deadline": None,
        "notice_status": None,
        "location": None,
        "source_url": None,
    }

    for field in ("title", "reference_number", "issuing_organization_name", "category", "location"):
        value = (raw_row.get(field) or "").strip()
        if value:
            values[field] = " ".join(value.split())

    description = (raw_row.get("description") or "").strip()
    if description:
        values["description"] = description

    title = values["title"]
    if not title:
        issues.append(_issue(row_number, ImportSeverity.ERROR, "title", "Title is required.", None))
    elif len(title) > 400:
        issues.append(_issue(row_number, ImportSeverity.ERROR, "title", "Title must be at most 400 characters.", title))
    if values["reference_number"] and len(values["reference_number"]) > 150:
        issues.append(_issue(row_number, ImportSeverity.ERROR, "reference_number", "Reference number must be at most 150 characters.", values["reference_number"]))
    if values["issuing_organization_name"] and len(values["issuing_organization_name"]) > 300:
        issues.append(_issue(row_number, ImportSeverity.ERROR, "issuing_organization_name", "Issuing organization must be at most 300 characters.", values["issuing_organization_name"]))

    value, value_issues = _parse_decimal(raw_row.get("estimated_value") or "", row_number)
    values["estimated_value"] = value
    issues.extend(value_issues)

    currency = (raw_row.get("currency") or "").strip().upper()
    if currency:
        if len(currency) == 3 and currency.isalpha():
            values["currency"] = currency
        else:
            issues.append(_issue(row_number, ImportSeverity.ERROR, "currency", "Currency must be a three-letter code such as EUR.", currency))
    if currency and value is None:
        issues.append(_issue(row_number, ImportSeverity.WARNING, "currency", "Currency is present without an estimated value. Currency is not stored.", currency))
        values["currency"] = None
    elif value is not None and not currency:
        issues.append(_issue(row_number, ImportSeverity.WARNING, "estimated_value", "Estimated value has no currency. The value is stored without a currency.", raw_row.get("estimated_value")))

    published, published_issues = _parse_date(raw_row.get("publication_date") or "", row_number, "publication_date")
    values["publication_date"] = published
    issues.extend(published_issues)

    deadline, deadline_issues = _parse_datetime(raw_row.get("submission_deadline") or "", row_number)
    values["submission_deadline"] = deadline
    issues.extend(deadline_issues)

    notice_status, status_issues = _parse_status(raw_row.get("notice_status") or "", row_number)
    values["notice_status"] = notice_status
    issues.extend(status_issues)

    url = (raw_row.get("source_url") or "").strip()
    if url:
        if not (url.startswith("http://") or url.startswith("https://")):
            issues.append(_issue(row_number, ImportSeverity.ERROR, "source_url", "Source URL must start with http:// or https://.", url))
        elif len(url) > 1000:
            issues.append(_issue(row_number, ImportSeverity.ERROR, "source_url", "Source URL must be at most 1000 characters.", url))
        else:
            values["source_url"] = url

    supplier_names = _split_suppliers(raw_row.get("supplier_names") or "")

    if not (raw_row.get("source_identifier") or "").strip() and not (raw_row.get("reference_number") or "").strip():
        issues.append(_issue(row_number, ImportSeverity.WARNING, "source_identifier", "No source identifier or reference number was supplied. A stable key is derived from the title, publication date and issuing organization.", None))
    if not (raw_row.get("source_url") or "").strip():
        issues.append(_issue(row_number, ImportSeverity.WARNING, "source_url", "No source URL was supplied. The notice keeps no source link.", None))

    return values, issues, {"raw": raw_payload, "supplier_names": supplier_names}


def _parse_csv(csv_text):
    text = csv_text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(text))
    try:
        raw_headers = next(reader)
    except StopIteration:
        return [], [], ["title"], [_issue(None, ImportSeverity.ERROR, None, "The CSV file is empty.", None)]

    headers = [" ".join(header.strip().split()).lower().replace(" ", "_") for header in raw_headers]
    canonical = [HEADER_ALIASES.get(header) for header in headers]
    columns = [header for header in headers if header]
    missing = ["title"] if "title" not in canonical else []

    issues = []
    if missing:
        issues.append(_issue(None, ImportSeverity.ERROR, "title", "The CSV file must contain a title column. Recognised headings: " + ", ".join(PROCUREMENT_CSV_COLUMNS) + ".", None))
        return [], columns, missing, issues

    ignored_columns = sorted({header for header, mapped in zip(headers, canonical) if header and mapped is None})
    if ignored_columns:
        issues.append(_issue(None, ImportSeverity.WARNING, None, "Ignored columns that are not part of the import format: " + ", ".join(ignored_columns)))

    rows = []
    for row_number, raw_values in enumerate(reader, start=2):
        if not any(value.strip() for value in raw_values):
            continue
        raw_row = {}
        for index, header in enumerate(headers):
            field = canonical[index] if index < len(canonical) else None
            if field is None:
                continue
            raw_row[field] = raw_values[index].strip() if index < len(raw_values) else ""
        values, row_issues, extra = _normalize_row(raw_row, row_number)
        rows.append({"row_number": row_number, "values": values, "issues": row_issues, "raw": extra["raw"], "supplier_names": extra["supplier_names"]})
    return rows, columns, missing, issues


def _row_has_error(issues):
    return any(issue.severity == ImportSeverity.ERROR for issue in issues)


def _provenance_entry(value, *, version, source_name, source_identifier, source_url, retrieved_at, changed_at):
    return {
        "value": _display(value),
        "source_name": source_name,
        "source_identifier": source_identifier,
        "source_url": source_url,
        "retrieved_at": retrieved_at.isoformat(),
        "version_id": str(version.id),
        "import_job_id": str(version.import_job_id) if version.import_job_id else None,
        "changed_at": changed_at.isoformat(),
    }


def _add_version(db, notice, *, values, supplier_names, source_name, source_identifier, source_url, retrieved_at, import_job_id, raw_payload, change_summary):
    snapshot = _snapshot(values, supplier_names)
    version = ProcurementNoticeVersion(
        workspace_id=notice.workspace_id,
        notice_id=notice.id,
        import_job_id=import_job_id,
        source_document_id=notice.source_document_id,
        source_name=source_name,
        source_identifier=source_identifier,
        source_url=source_url,
        retrieved_at=retrieved_at,
        content_hash=_content_hash(snapshot),
        snapshot=snapshot,
        raw_payload=_jsonable(raw_payload) if raw_payload is not None else None,
        change_summary=change_summary,
        created_at=retrieved_at,
    )
    db.add(version)
    db.flush()
    return version


def _source_type_for_record(source_type):
    if source_type == ProcurementSourceType.MANUAL:
        return SourceType.MANUAL
    if source_type in (ProcurementSourceType.PORTAL, ProcurementSourceType.DATASET, ProcurementSourceType.CSV):
        return SourceType.PROCUREMENT
    return SourceType.OTHER


def _match_weights():
    settings = get_settings()
    return MatchWeights(
        name=settings.match_weight_name,
        identifier=settings.match_weight_identifier,
        country=settings.match_weight_country,
        address=settings.match_weight_address,
        sector=settings.match_weight_sector,
        website=settings.match_weight_website,
        identifier_conflict_penalty=settings.identifier_conflict_penalty,
    )


def _org_snapshot(organization):
    return OrganizationSnapshot(
        id=str(organization.id),
        canonical_name=organization.canonical_name,
        aliases=tuple(alias.alias for alias in organization.aliases),
        registration_identifier=organization.registration_identifier,
        country=organization.country,
        sector=organization.sector,
        address=organization.address,
        website=organization.website,
        normalized_name=normalize_name(organization.canonical_name),
    )


def best_organization_match(db, workspace_id, recorded_name):
    settings = get_settings()
    threshold = float(settings.procurement_match_threshold)
    incoming = OrganizationSnapshot(
        id="procurement-notice",
        canonical_name=recorded_name,
        normalized_name=normalize_name(recorded_name),
    )
    organizations = db.scalars(
        select(Organization)
        .options(selectinload(Organization.aliases))
        .where(Organization.workspace_id == workspace_id)
        .order_by(Organization.id.asc())
        .limit(5000)
    ).all()

    best = None
    weights = _match_weights()
    for organization in organizations:
        scored = score_pair(incoming, _org_snapshot(organization), weights)
        if scored["score"] < threshold:
            continue
        if best is None or scored["score"] > best[1]["score"]:
            best = (organization, scored)
    return best


def _match_signals(scored, recorded_name, organization):
    return {
        "method": scored["method"],
        "score_scale": scored["score_scale"],
        "score": scored["score"],
        "signals": scored["signals"],
        "conflicts": scored["conflicts"],
        "missing": scored["missing"],
        "name_comparison": scored["name_comparison"],
        "weights": scored["weights"],
        "recorded_name": recorded_name,
        "candidate_organization_id": str(organization.id),
    }


def _add_link(db, workspace_id, notice, organization, *, role, recorded_name, now, match_status, match_score, match_explanation, match_signals, match_method):
    existing = db.scalar(
        select(ProcurementNoticeOrganization.id).where(
            ProcurementNoticeOrganization.workspace_id == workspace_id,
            ProcurementNoticeOrganization.notice_id == notice.id,
            ProcurementNoticeOrganization.organization_id == organization.id,
            ProcurementNoticeOrganization.role == role,
        )
    )
    if existing is not None:
        return None

    record = SourceRecord(
        workspace_id=workspace_id,
        organization_id=organization.id,
        source_document_id=notice.source_document_id,
        source_name=notice.source_name,
        source_type=_source_type_for_record(notice.source_type),
        external_reference=notice.source_identifier or notice.dedupe_key,
        source_url=notice.source_url,
        retrieved_at=now,
        excerpt=notice.description or notice.title,
    )
    db.add(record)
    db.flush()

    link = ProcurementNoticeOrganization(
        workspace_id=workspace_id,
        notice_id=notice.id,
        organization_id=organization.id,
        role=role,
        recorded_name=recorded_name,
        match_status=match_status,
        match_score=match_score,
        match_explanation=match_explanation,
        match_signals=_jsonable(match_signals) if match_signals is not None else None,
        match_method=match_method,
        source_record_id=record.id,
        reviewed_at=now if match_status != MatchStatus.PROPOSED else None,
    )
    db.add(link)
    db.flush()

    role_label = "issuer" if role == NoticeRole.ISSUER else "supplier"
    if match_method == "manual":
        message = f"{recorded_name} was linked as {role_label} to {organization.canonical_name} by an analyst."
    else:
        message = f"Possible {role_label} match: {recorded_name} linked to {organization.canonical_name} with a rule score of {match_score}. The match needs review."
    db.add(
        ProcurementNoticeEvent(
            workspace_id=workspace_id,
            notice_id=notice.id,
            version_id=None,
            event_type=NoticeEventType.ORGANIZATION_LINKED,
            field_name=role.value,
            old_value=None,
            new_value=organization.canonical_name,
            message=message,
            created_at=now,
        )
    )
    return link


def _ensure_links(db, workspace_id, notice, *, supplier_names, now, explicit_issuer_id=None, allow_issuer_match=True):
    issuer_link_exists = db.scalar(
        select(ProcurementNoticeOrganization.id)
        .where(
            ProcurementNoticeOrganization.workspace_id == workspace_id,
            ProcurementNoticeOrganization.notice_id == notice.id,
            ProcurementNoticeOrganization.role == NoticeRole.ISSUER,
        )
        .limit(1)
    )

    if explicit_issuer_id is not None and issuer_link_exists is None:
        organization = db.scalar(
            select(Organization).where(
                Organization.id == explicit_issuer_id,
                Organization.workspace_id == workspace_id,
            )
        )
        if organization is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issuing organization not found")
        _add_link(
            db, workspace_id, notice, organization, role=NoticeRole.ISSUER,
            recorded_name=notice.issuing_organization_name or organization.canonical_name,
            now=now, match_status=MatchStatus.CONFIRMED, match_score=None,
            match_explanation="The analyst selected this organization during manual notice entry. No automated score was used.",
            match_signals=None, match_method="manual",
        )
    elif allow_issuer_match and issuer_link_exists is None and notice.issuing_organization_name:
        best = best_organization_match(db, workspace_id, notice.issuing_organization_name)
        if best is not None:
            organization, scored = best
            _add_link(
                db, workspace_id, notice, organization, role=NoticeRole.ISSUER,
                recorded_name=notice.issuing_organization_name,
                now=now, match_status=MatchStatus.PROPOSED, match_score=scored["score"],
                match_explanation=scored["explanation"],
                match_signals=_match_signals(scored, notice.issuing_organization_name, organization),
                match_method=scored["method"],
            )

    for supplier_name in supplier_names:
        best = best_organization_match(db, workspace_id, supplier_name)
        if best is None:
            continue
        organization, scored = best
        _add_link(
            db, workspace_id, notice, organization, role=NoticeRole.SUPPLIER,
            recorded_name=supplier_name,
            now=now, match_status=MatchStatus.PROPOSED, match_score=scored["score"],
            match_explanation=scored["explanation"],
            match_signals=_match_signals(scored, supplier_name, organization),
            match_method=scored["method"],
        )


def _apply_values(notice, values):
    for field in ("title", "reference_number", "issuing_organization_name", "category", "description", "estimated_value", "currency", "publication_date", "submission_deadline", "notice_status", "location", "source_url"):
        setattr(notice, field, values.get(field))


def _create_notice(db, workspace_id, *, values, supplier_names, source_name, source_type, source_identifier, dedupe_key, import_job_id, raw_payload, now, actor, explicit_issuer_id=None):
    document = SourceDocument(
        workspace_id=workspace_id,
        title=values["title"],
        source_name=source_name,
        document_type=DocumentType.PROCUREMENT_NOTICE,
        url=values.get("source_url"),
        publication_date=values.get("publication_date"),
        retrieved_at=now,
    )
    db.add(document)
    db.flush()

    notice = ProcurementNotice(
        workspace_id=workspace_id,
        source_document_id=document.id,
        source_name=source_name,
        source_type=source_type,
        source_identifier=source_identifier,
        dedupe_key=dedupe_key,
        first_seen_at=now,
        last_seen_at=now,
        last_changed_at=None,
        field_provenance={},
    )
    _apply_values(notice, values)
    db.add(notice)
    db.flush()

    version = _add_version(
        db, notice, values=values, supplier_names=supplier_names,
        source_name=source_name, source_identifier=source_identifier,
        source_url=values.get("source_url"), retrieved_at=now,
        import_job_id=import_job_id, raw_payload=raw_payload,
        change_summary="First observation of this notice.",
    )

    notice.field_provenance = {
        field: _provenance_entry(
            values.get(field), version=version, source_name=source_name,
            source_identifier=source_identifier, source_url=values.get("source_url"),
            retrieved_at=now, changed_at=now,
        )
        for field in PROCUREMENT_CSV_COLUMNS
        if field != "supplier_names" and values.get(field) is not None
    }

    identifier_note = source_identifier or dedupe_key
    db.add(ProcurementNoticeEvent(
        workspace_id=workspace_id,
        notice_id=notice.id,
        version_id=version.id,
        event_type=NoticeEventType.CREATED,
        message=f"Notice first recorded from {source_name} (source key {identifier_note}).",
        created_at=now,
    ))

    _ensure_links(db, workspace_id, notice, supplier_names=supplier_names, now=now, explicit_issuer_id=explicit_issuer_id)

    record_audit(
        db, action="procurement.notice_created", entity_type="procurement_notice", entity_id=notice.id,
        summary=f"Procurement notice imported: {notice.title}",
        details={
            "notice_id": str(notice.id),
            "source_name": source_name,
            "source_identifier": source_identifier,
            "dedupe_key": dedupe_key,
            "import_job_id": str(import_job_id) if import_job_id else None,
            "has_source_url": notice.source_url is not None,
            "version_id": str(version.id),
        },
        workspace_id=workspace_id,
        actor_user_id=actor.id,
    )
    return notice


def _same_value(current, incoming):
    if isinstance(current, datetime) and isinstance(incoming, datetime):
        return _as_utc(current) == _as_utc(incoming)
    if isinstance(current, Decimal) or isinstance(incoming, Decimal):
        return Decimal(str(current)) == Decimal(str(incoming))
    if hasattr(current, "value") or hasattr(incoming, "value"):
        return _display(current) == _display(incoming)
    return current == incoming


def _update_notice(db, notice, *, values, supplier_names, source_identifier, import_job_id, raw_payload, now, actor):
    changes = []
    for field, label in TRACKED_FIELDS:
        incoming = values.get(field)
        if incoming is None:
            continue
        current = getattr(notice, field)
        if current is not None and _same_value(current, incoming):
            continue
        changes.append((field, label, current, incoming))

    if not changes:
        notice.last_seen_at = now
        return False, []

    summary = "Changed " + ", ".join(label for _, label, _, _ in changes) + "."
    version = _add_version(
        db, notice, values=values, supplier_names=supplier_names,
        source_name=notice.source_name,
        source_identifier=source_identifier if source_identifier is not None else notice.source_identifier,
        source_url=values.get("source_url") or notice.source_url,
        retrieved_at=now, import_job_id=import_job_id, raw_payload=raw_payload,
        change_summary=summary,
    )

    provenance = dict(notice.field_provenance or {})
    for field, label, old, new in changes:
        setattr(notice, field, new)
        provenance[field] = _provenance_entry(
            new, version=version, source_name=notice.source_name,
            source_identifier=version.source_identifier, source_url=version.source_url,
            retrieved_at=now, changed_at=now,
        )
        db.add(ProcurementNoticeEvent(
            workspace_id=notice.workspace_id,
            notice_id=notice.id,
            version_id=version.id,
            event_type=NoticeEventType.FIELD_CHANGED,
            field_name=field,
            old_value=_display(old),
            new_value=_display(new),
            message=f"{label} changed from {_display(old) or 'not stated'} to {_display(new) or 'not stated'}.",
            created_at=now,
        ))
    notice.field_provenance = provenance
    notice.last_seen_at = now
    notice.last_changed_at = now
    db.add(ProcurementNoticeEvent(
        workspace_id=notice.workspace_id,
        notice_id=notice.id,
        version_id=version.id,
        event_type=NoticeEventType.UPDATED,
        message=summary,
        created_at=now,
    ))
    record_audit(
        db, action="procurement.notice_updated", entity_type="procurement_notice", entity_id=notice.id,
        summary=f"Procurement notice updated: {notice.title}",
        details={
            "notice_id": str(notice.id),
            "version_id": str(version.id),
            "changed_fields": {field: {"from": _display(old), "to": _display(new)} for field, _label, old, new in changes},
            "import_job_id": str(import_job_id) if import_job_id else None,
        },
        workspace_id=notice.workspace_id,
        actor_user_id=actor.id,
    )
    return True, changes


def _new_import_job(db, workspace_id, *, source_name, source_type, mode, file_name, actor):
    job = ProcurementImportJob(
        workspace_id=workspace_id,
        created_by_id=actor.id,
        source_name=source_name,
        source_type=source_type,
        mode=mode,
        status=ImportJobStatus.COMPLETED,
        file_name=file_name,
        total_rows=0,
        created_count=0,
        updated_count=0,
        unchanged_count=0,
        error_count=0,
        warning_count=0,
    )
    db.add(job)
    db.flush()
    return job


def _job_read(job):
    return ImportJobRead(
        id=job.id,
        source_name=job.source_name,
        source_type=job.source_type,
        mode=job.mode,
        status=job.status,
        file_name=job.file_name,
        total_rows=job.total_rows,
        created_count=job.created_count,
        updated_count=job.updated_count,
        unchanged_count=job.unchanged_count,
        error_count=job.error_count,
        warning_count=job.warning_count,
        summary=job.summary,
        details=job.details,
        completed_at=job.completed_at,
        created_at=job.created_at,
    )


def _store_job_issues(db, job, issues):
    for issue in issues:
        db.add(ProcurementImportError(
            workspace_id=job.workspace_id,
            job_id=job.id,
            row_number=issue.row_number,
            severity=issue.severity,
            field=issue.field,
            message=issue.message,
            raw_value=issue.raw_value,
        ))


def preview_csv(db, workspace_id, *, csv_text, source_name, file_name):
    settings = get_settings()
    max_rows = int(settings.procurement_csv_max_rows)
    rows, columns, missing, file_issues = _parse_csv(csv_text)

    truncated = len(rows) > max_rows
    if truncated:
        rows = rows[:max_rows]
        file_issues.append(_issue(None, ImportSeverity.WARNING, None, f"Only the first {max_rows} rows are previewed and imported. Split the file to import more."))

    preview_rows = []
    valid_rows = 0
    error_rows = 0
    warning_count = sum(1 for issue in file_issues if issue.severity == ImportSeverity.WARNING)
    new_notices = 0
    existing_notices = 0
    duplicate_rows = 0
    seen_keys = set()

    for row in rows:
        issues = list(row["issues"])
        warning_count += sum(1 for issue in issues if issue.severity == ImportSeverity.WARNING)
        if _row_has_error(issues):
            error_rows += 1
            preview_rows.append(_preview_row(row, issues, "skip", None))
            continue

        values = row["values"]
        dedupe_key = _stable_key(
            (row["raw"].get("source_identifier") or "").strip() or None,
            values.get("reference_number"),
            values["title"],
            values.get("publication_date"),
            values.get("issuing_organization_name"),
        )
        existing = db.scalar(
            select(ProcurementNotice.id).where(
                ProcurementNotice.workspace_id == workspace_id,
                ProcurementNotice.source_name == source_name,
                ProcurementNotice.dedupe_key == dedupe_key,
            )
        )
        if dedupe_key in seen_keys:
            duplicate_rows += 1
            issues.append(_issue(row["row_number"], ImportSeverity.WARNING, "source_identifier", "This row repeats a key that appears earlier in the file. The repeated row will be skipped."))
            preview_rows.append(_preview_row(row, issues, "skip", None))
            continue
        seen_keys.add(dedupe_key)
        valid_rows += 1
        if existing is not None:
            existing_notices += 1
            action = "update"
        else:
            new_notices += 1
            action = "create"
        preview_rows.append(_preview_row(row, issues, action, existing))

    preview_issues = list(file_issues)
    preview_issues.extend(issue for row in rows for issue in row["issues"] if issue.severity == ImportSeverity.ERROR)

    return CsvPreviewResponse(
        source_name=source_name,
        file_name=file_name,
        total_rows=len(rows),
        columns=columns,
        missing_required_columns=missing,
        valid_rows=valid_rows,
        error_rows=error_rows,
        warning_count=warning_count,
        new_notices=new_notices,
        existing_notices=existing_notices,
        duplicate_rows_in_file=duplicate_rows,
        rows=preview_rows[:50],
        issues=preview_issues[:100],
        truncated=truncated,
    )


def _preview_row(row, issues, action, existing_notice_id):
    values = row["values"]
    return CsvPreviewRow(
        row_number=row["row_number"],
        title=values.get("title"),
        reference_number=values.get("reference_number"),
        source_identifier=(row["raw"].get("source_identifier") or "").strip() or None,
        issuing_organization_name=values.get("issuing_organization_name"),
        category=values.get("category"),
        estimated_value=values.get("estimated_value"),
        currency=values.get("currency"),
        publication_date=values.get("publication_date"),
        submission_deadline=values.get("submission_deadline"),
        notice_status=values.get("notice_status"),
        location=values.get("location"),
        source_url=values.get("source_url"),
        action=action,
        existing_notice_id=existing_notice_id,
        issues=issues,
    )


def import_csv(db, workspace_id, *, csv_text, source_name, source_type, file_name, actor):
    settings = get_settings()
    max_rows = int(settings.procurement_csv_max_rows)
    now = datetime.now(timezone.utc)
    rows, _columns, missing, file_issues = _parse_csv(csv_text)
    if missing:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The CSV file must contain a title column.")
    if len(rows) > max_rows:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"The CSV file has more than {max_rows} rows. Split the file and import it in parts.")

    job = _new_import_job(db, workspace_id, source_name=source_name, source_type=source_type, mode=ImportMode.CSV, file_name=file_name, actor=actor)
    job.total_rows = len(rows)
    _store_job_issues(db, job, file_issues)

    error_count = sum(1 for issue in file_issues if issue.severity == ImportSeverity.ERROR)
    warning_count = sum(1 for issue in file_issues if issue.severity == ImportSeverity.WARNING)
    created = 0
    updated = 0
    unchanged = 0
    error_rows = 0
    duplicate_rows = 0
    touched = []
    seen_keys = set()

    for row in rows:
        issues = list(row["issues"])
        if _row_has_error(issues):
            _store_job_issues(db, job, issues)
            error_count += sum(1 for issue in issues if issue.severity == ImportSeverity.ERROR)
            warning_count += sum(1 for issue in issues if issue.severity == ImportSeverity.WARNING)
            error_rows += 1
            continue
        values = row["values"]
        source_identifier = (row["raw"].get("source_identifier") or "").strip() or None
        dedupe_key = _stable_key(source_identifier, values.get("reference_number"), values["title"], values.get("publication_date"), values.get("issuing_organization_name"))
        if dedupe_key in seen_keys:
            duplicate = _issue(row["row_number"], ImportSeverity.WARNING, "source_identifier", "Repeated source key in the same file. This row was skipped.")
            _store_job_issues(db, job, [duplicate])
            warning_count += 1
            duplicate_rows += 1
            continue
        seen_keys.add(dedupe_key)

        notice = db.scalar(
            select(ProcurementNotice).where(
                ProcurementNotice.workspace_id == workspace_id,
                ProcurementNotice.source_name == source_name,
                ProcurementNotice.dedupe_key == dedupe_key,
            )
        )
        if notice is None:
            notice = _create_notice(db, workspace_id, values=values, supplier_names=row["supplier_names"], source_name=source_name, source_type=source_type, source_identifier=source_identifier, dedupe_key=dedupe_key, import_job_id=job.id, raw_payload={"csv_row": row["raw"]}, now=now, actor=actor)
            created += 1
            touched.append(notice.id)
        else:
            changed, _changes = _update_notice(db, notice, values=values, supplier_names=row["supplier_names"], source_identifier=source_identifier, import_job_id=job.id, raw_payload={"csv_row": row["raw"]}, now=now, actor=actor)
            if changed:
                updated += 1
                touched.append(notice.id)
            else:
                unchanged += 1
            _ensure_links(db, workspace_id, notice, supplier_names=row["supplier_names"], now=now, allow_issuer_match=False)

        _store_job_issues(db, job, issues)
        warning_count += sum(1 for issue in issues if issue.severity == ImportSeverity.WARNING)

    job.created_count = created
    job.updated_count = updated
    job.unchanged_count = unchanged
    job.error_count = error_count
    job.warning_count = warning_count
    job.completed_at = now
    job.status = ImportJobStatus.COMPLETED_WITH_ERRORS if error_count > 0 else ImportJobStatus.COMPLETED
    job.summary = f"{created} created, {updated} updated, {unchanged} unchanged, {error_count} error(s), {warning_count} warning(s)."
    job.details = {
        "missing_required_columns": missing,
        "error_rows": error_rows,
        "duplicate_rows_in_file": duplicate_rows,
        "tracked_fields": [field for field, _label in TRACKED_FIELDS],
        "retrieved_at": now.isoformat(),
    }
    record_audit(
        db, action="procurement.import_completed", entity_type="procurement_import", entity_id=job.id,
        summary=f"Procurement CSV import from {source_name}: {job.summary}",
        details={
            "job_id": str(job.id),
            "source_name": source_name,
            "source_type": source_type.value,
            "file_name": file_name,
            "created": created,
            "updated": updated,
            "unchanged": unchanged,
            "errors": error_count,
            "warnings": warning_count,
        },
        workspace_id=workspace_id,
        actor_user_id=actor.id,
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The import conflicted with another request. Reload and try again.") from None

    return ImportResult(
        job=_job_read(job),
        created_notices=created,
        updated_notices=updated,
        unchanged_notices=unchanged,
        error_rows=error_rows,
        warning_count=warning_count,
        notices=touched,
    )


def create_notice(db, workspace_id, payload, *, actor):
    now = datetime.now(timezone.utc)
    values = {
        "title": payload.title,
        "reference_number": payload.reference_number,
        "issuing_organization_name": payload.issuing_organization_name,
        "category": payload.category,
        "description": payload.description,
        "estimated_value": payload.estimated_value,
        "currency": payload.currency,
        "publication_date": payload.publication_date,
        "submission_deadline": payload.submission_deadline,
        "notice_status": payload.notice_status,
        "location": payload.location,
        "source_url": payload.source_url,
    }
    dedupe_key = _stable_key(payload.source_identifier, payload.reference_number, payload.title, payload.publication_date, payload.issuing_organization_name)
    existing = db.scalar(
        select(ProcurementNotice.id).where(
            ProcurementNotice.workspace_id == workspace_id,
            ProcurementNotice.source_name == payload.source_name,
            ProcurementNotice.dedupe_key == dedupe_key,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A notice with this source and source identifier already exists.")

    if payload.issuing_organization_id is not None and db.scalar(
        select(Organization.id).where(
            Organization.id == payload.issuing_organization_id,
            Organization.workspace_id == workspace_id,
        )
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issuing organization not found")

    job = _new_import_job(db, workspace_id, source_name=payload.source_name, source_type=payload.source_type, mode=ImportMode.MANUAL, file_name=None, actor=actor)
    job.total_rows = 1
    job.status = ImportJobStatus.COMPLETED
    job.completed_at = now

    notice = _create_notice(
        db, workspace_id, values=values, supplier_names=payload.supplier_names,
        source_name=payload.source_name, source_type=payload.source_type,
        source_identifier=payload.source_identifier, dedupe_key=dedupe_key,
        import_job_id=job.id, raw_payload=payload.model_dump(mode="json"), now=now,
        actor=actor, explicit_issuer_id=payload.issuing_organization_id,
    )
    job.created_count = 1
    job.summary = "Manual notice created."
    job.details = {"manual_entry": True, "issuing_organization_id": (str(payload.issuing_organization_id) if payload.issuing_organization_id else None), "retrieved_at": now.isoformat()}

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A notice with this source and source identifier already exists.") from None

    db.expire_all()
    return get_notice_detail(db, workspace_id, notice.id)


def _notice_or_404(db, workspace_id, notice_id):
    notice = db.scalars(
        select(ProcurementNotice)
        .options(
            joinedload(ProcurementNotice.source_document),
            selectinload(ProcurementNotice.organization_links).joinedload(ProcurementNoticeOrganization.organization),
            selectinload(ProcurementNotice.organization_links).selectinload(ProcurementNoticeOrganization.reviews).joinedload(ProcurementNoticeMatchReview.reviewer),
        )
        .where(
            ProcurementNotice.id == notice_id,
            ProcurementNotice.workspace_id == workspace_id,
        )
    ).unique().first()
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found")
    return notice


def _link_read(link):
    return NoticeOrganizationLink(
        id=link.id,
        organization_id=link.organization_id,
        organization=_org_ref(link.organization),
        role=link.role,
        recorded_name=link.recorded_name,
        match_status=link.match_status,
        match_score=float(link.match_score) if link.match_score is not None else None,
        match_explanation=link.match_explanation,
        match_signals=link.match_signals,
        match_method=link.match_method,
        source_record_id=link.source_record_id,
        reviewed_at=link.reviewed_at,
        created_at=link.created_at,
        updated_at=link.updated_at,
        allowed_review_actions=([MatchDecision.CONFIRM, MatchDecision.REJECT] if link.match_status == MatchStatus.PROPOSED else []),
    )


def _issuer_link(links):
    issuer_links = [link for link in links if link.role == NoticeRole.ISSUER]
    if not issuer_links:
        return None
    priority = {MatchStatus.CONFIRMED: 0, MatchStatus.PROPOSED: 1, MatchStatus.REJECTED: 2}
    issuer_links.sort(key=lambda link: (priority.get(link.match_status, 3), link.created_at, str(link.id)))
    return issuer_links[0]


def _summary_from_notice(notice, links, *, supplier_count, pending_count):
    issuer = _issuer_link(links)
    return NoticeSummary(
        id=notice.id,
        title=notice.title,
        reference_number=notice.reference_number,
        issuing_organization_name=notice.issuing_organization_name,
        issuer_organization=_org_ref(issuer.organization) if issuer is not None else None,
        supplier_count=supplier_count,
        category=notice.category,
        estimated_value=float(notice.estimated_value) if notice.estimated_value is not None else None,
        currency=notice.currency,
        publication_date=notice.publication_date,
        submission_deadline=notice.submission_deadline,
        notice_status=notice.notice_status,
        location=notice.location,
        source_name=notice.source_name,
        source_type=notice.source_type,
        source_identifier=notice.source_identifier,
        source_url=notice.source_url,
        first_seen_at=notice.first_seen_at,
        last_seen_at=notice.last_seen_at,
        last_changed_at=notice.last_changed_at,
        pending_match_count=pending_count,
        created_at=notice.created_at,
        updated_at=notice.updated_at,
    )


def _supplier_count_expression():
    return (select(func.count(ProcurementNoticeOrganization.id)).where(ProcurementNoticeOrganization.notice_id == ProcurementNotice.id, ProcurementNoticeOrganization.role == NoticeRole.SUPPLIER).correlate(ProcurementNotice).scalar_subquery())


def _pending_count_expression():
    return (select(func.count(ProcurementNoticeOrganization.id)).where(ProcurementNoticeOrganization.notice_id == ProcurementNotice.id, ProcurementNoticeOrganization.match_status == MatchStatus.PROPOSED).correlate(ProcurementNotice).scalar_subquery())


def _issuer_links_for(db, workspace_id, notice_ids):
    grouped = {}
    if not notice_ids:
        return grouped
    links = db.scalars(
        select(ProcurementNoticeOrganization)
        .options(joinedload(ProcurementNoticeOrganization.organization))
        .where(
            ProcurementNoticeOrganization.workspace_id == workspace_id,
            ProcurementNoticeOrganization.notice_id.in_(notice_ids),
            ProcurementNoticeOrganization.role == NoticeRole.ISSUER,
        )
        .order_by(ProcurementNoticeOrganization.created_at.asc())
    ).all()
    for link in links:
        grouped.setdefault(link.notice_id, []).append(link)
    return grouped


def list_notices(db, workspace_id, *, page, page_size, q=None, notice_status=None, category=None, location=None, issuing_organization_id=None, linked_organization_id=None, has_pending_matches=None, published_from=None, published_to=None, closing_before=None, closing_after=None, first_seen_after=None, sort="first_seen", order="desc"):
    conditions = [ProcurementNotice.workspace_id == workspace_id]
    if q and q.strip():
        pattern = f"%{escape_like(' '.join(q.split()))}%"
        conditions.append(or_(
            ProcurementNotice.title.ilike(pattern, escape="\\"),
            ProcurementNotice.reference_number.ilike(pattern, escape="\\"),
            ProcurementNotice.issuing_organization_name.ilike(pattern, escape="\\"),
            ProcurementNotice.source_identifier.ilike(pattern, escape="\\"),
            ProcurementNotice.category.ilike(pattern, escape="\\"),
        ))
    if notice_status is not None:
        conditions.append(ProcurementNotice.notice_status == notice_status)
    if category and category.strip():
        conditions.append(func.lower(func.coalesce(ProcurementNotice.category, "")) == category.strip().lower())
    if location and location.strip():
        conditions.append(func.lower(func.coalesce(ProcurementNotice.location, "")) == location.strip().lower())
    if published_from is not None:
        conditions.append(ProcurementNotice.publication_date >= published_from)
    if published_to is not None:
        conditions.append(ProcurementNotice.publication_date <= published_to)
    if closing_before is not None:
        conditions.append(ProcurementNotice.submission_deadline <= _as_utc(closing_before))
    if closing_after is not None:
        conditions.append(ProcurementNotice.submission_deadline >= _as_utc(closing_after))
    if first_seen_after is not None:
        conditions.append(ProcurementNotice.first_seen_at >= _as_utc(first_seen_after))
    if issuing_organization_id is not None:
        conditions.append(select(ProcurementNoticeOrganization.id).where(ProcurementNoticeOrganization.workspace_id == ProcurementNotice.workspace_id, ProcurementNoticeOrganization.notice_id == ProcurementNotice.id, ProcurementNoticeOrganization.role == NoticeRole.ISSUER, ProcurementNoticeOrganization.organization_id == issuing_organization_id).correlate(ProcurementNotice).exists())
    if linked_organization_id is not None:
        conditions.append(select(ProcurementNoticeOrganization.id).where(ProcurementNoticeOrganization.workspace_id == ProcurementNotice.workspace_id, ProcurementNoticeOrganization.notice_id == ProcurementNotice.id, ProcurementNoticeOrganization.organization_id == linked_organization_id).correlate(ProcurementNotice).exists())
    if has_pending_matches is not None:
        pending_exists = select(ProcurementNoticeOrganization.id).where(ProcurementNoticeOrganization.workspace_id == ProcurementNotice.workspace_id, ProcurementNoticeOrganization.notice_id == ProcurementNotice.id, ProcurementNoticeOrganization.match_status == MatchStatus.PROPOSED).correlate(ProcurementNotice).exists()
        conditions.append(pending_exists if has_pending_matches else ~pending_exists)

    total = db.scalar(select(func.count()).select_from(ProcurementNotice).where(*conditions)) or 0

    sort_columns = {
        "publication_date": ProcurementNotice.publication_date,
        "submission_deadline": ProcurementNotice.submission_deadline,
        "first_seen": ProcurementNotice.first_seen_at,
        "updated": ProcurementNotice.updated_at,
        "title": func.lower(ProcurementNotice.title),
    }
    sort_column = sort_columns[sort]
    order_clause = sort_column.desc() if order == "desc" else sort_column.asc()
    tie_breaker = ProcurementNotice.id.desc() if order == "desc" else ProcurementNotice.id.asc()

    rows = db.execute(
        select(ProcurementNotice, _supplier_count_expression().label("supplier_count"), _pending_count_expression().label("pending_count"))
        .where(*conditions)
        .order_by(order_clause, tie_breaker)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    notice_ids = [row[0].id for row in rows]
    issuer_links = _issuer_links_for(db, workspace_id, notice_ids)
    items = [_summary_from_notice(notice, issuer_links.get(notice.id, []), supplier_count=int(supplier_count or 0), pending_count=int(pending_count or 0)) for notice, supplier_count, pending_count in rows]
    return NoticeListResponse(items=items, **_page_meta(total, page, page_size))


def _field_provenance(notice):
    payload = notice.field_provenance or {}
    items = []
    for field, _label in TRACKED_FIELDS:
        entry = payload.get(field)
        if not entry:
            continue
        items.append(FieldProvenance(
            field=field,
            value=entry.get("value"),
            source_name=entry.get("source_name"),
            source_identifier=entry.get("source_identifier"),
            source_url=entry.get("source_url"),
            retrieved_at=entry.get("retrieved_at"),
            version_id=entry.get("version_id"),
            import_job_id=entry.get("import_job_id"),
            changed_at=entry.get("changed_at"),
        ))
    return items


def get_notice_detail(db, workspace_id, notice_id):
    notice = _notice_or_404(db, workspace_id, notice_id)
    links = sorted(notice.organization_links, key=lambda link: (link.created_at, str(link.id)))
    supplier_count = sum(1 for link in links if link.role == NoticeRole.SUPPLIER)
    pending_count = sum(1 for link in links if link.match_status == MatchStatus.PROPOSED)
    version_count = db.scalar(select(func.count()).select_from(ProcurementNoticeVersion).where(ProcurementNoticeVersion.workspace_id == workspace_id, ProcurementNoticeVersion.notice_id == notice.id)) or 0
    latest = db.scalars(select(ProcurementNoticeVersion).where(ProcurementNoticeVersion.workspace_id == workspace_id, ProcurementNoticeVersion.notice_id == notice.id).order_by(ProcurementNoticeVersion.created_at.desc(), ProcurementNoticeVersion.id.desc()).limit(1)).first()
    created_event_at = db.scalar(select(func.min(ProcurementNoticeEvent.created_at)).where(ProcurementNoticeEvent.workspace_id == workspace_id, ProcurementNoticeEvent.notice_id == notice.id, ProcurementNoticeEvent.event_type == NoticeEventType.CREATED))
    summary = _summary_from_notice(notice, links, supplier_count=supplier_count, pending_count=pending_count)
    return NoticeDetail(
        **summary.model_dump(),
        description=notice.description,
        source_document_id=notice.source_document_id,
        source_document_title=notice.source_document.title if notice.source_document else None,
        dedupe_key=notice.dedupe_key,
        field_provenance=_field_provenance(notice),
        organization_links=[_link_read(link) for link in links],
        version_count=int(version_count),
        latest_version_retrieved_at=latest.retrieved_at if latest is not None else None,
        created_event_at=created_event_at,
        allowed_actions=["review_matches"] if pending_count > 0 else [],
    )


def _version_read(version):
    return NoticeVersionRead(
        id=version.id,
        notice_id=version.notice_id,
        import_job_id=version.import_job_id,
        source_name=version.source_name,
        source_identifier=version.source_identifier,
        source_url=version.source_url,
        retrieved_at=version.retrieved_at,
        content_hash=version.content_hash,
        snapshot=version.snapshot,
        raw_payload=version.raw_payload,
        change_summary=version.change_summary,
        created_at=version.created_at,
    )


def _event_read(event, notice_title):
    return NoticeEventRead(
        id=event.id,
        notice_id=event.notice_id,
        notice_title=notice_title,
        version_id=event.version_id,
        event_type=event.event_type,
        field_name=event.field_name,
        old_value=event.old_value,
        new_value=event.new_value,
        message=event.message,
        created_at=event.created_at,
    )


def list_notice_versions(db, workspace_id, notice_id):
    notice = db.scalar(select(ProcurementNotice.id).where(ProcurementNotice.id == notice_id, ProcurementNotice.workspace_id == workspace_id))
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found")
    versions = db.scalars(select(ProcurementNoticeVersion).where(ProcurementNoticeVersion.workspace_id == workspace_id, ProcurementNoticeVersion.notice_id == notice_id).order_by(ProcurementNoticeVersion.created_at.desc(), ProcurementNoticeVersion.id.desc())).all()
    return NoticeVersionListResponse(items=[_version_read(version) for version in versions], total=len(versions))


def get_notice_history(db, workspace_id, notice_id):
    notice = db.scalar(select(ProcurementNotice).where(ProcurementNotice.id == notice_id, ProcurementNotice.workspace_id == workspace_id))
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found")
    versions = db.scalars(select(ProcurementNoticeVersion).where(ProcurementNoticeVersion.workspace_id == workspace_id, ProcurementNoticeVersion.notice_id == notice_id).order_by(ProcurementNoticeVersion.created_at.asc(), ProcurementNoticeVersion.id.asc())).all()
    events = db.scalars(select(ProcurementNoticeEvent).where(ProcurementNoticeEvent.workspace_id == workspace_id, ProcurementNoticeEvent.notice_id == notice_id).order_by(ProcurementNoticeEvent.created_at.asc(), ProcurementNoticeEvent.id.asc())).all()
    return NoticeHistoryResponse(notice_id=notice_id, versions=[_version_read(version) for version in versions], events=[_event_read(event, notice.title) for event in events], last_changed_at=notice.last_changed_at)


def list_notice_events(db, workspace_id, notice_id, *, page, page_size):
    notice = db.scalar(select(ProcurementNotice).where(ProcurementNotice.id == notice_id, ProcurementNotice.workspace_id == workspace_id))
    if notice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notice not found")
    conditions = [ProcurementNoticeEvent.workspace_id == workspace_id, ProcurementNoticeEvent.notice_id == notice_id]
    total = db.scalar(select(func.count()).select_from(ProcurementNoticeEvent).where(*conditions)) or 0
    events = db.scalars(select(ProcurementNoticeEvent).where(*conditions).order_by(ProcurementNoticeEvent.created_at.desc(), ProcurementNoticeEvent.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return NoticeEventListResponse(items=[_event_read(event, notice.title) for event in events], **_page_meta(total, page, page_size))


def list_timeline(db, workspace_id, *, page, page_size, event_type=None, notice_id=None, organization_id=None, occurred_after=None, occurred_before=None):
    conditions = [ProcurementNoticeEvent.workspace_id == workspace_id]
    if event_type is not None:
        conditions.append(ProcurementNoticeEvent.event_type == event_type)
    if notice_id is not None:
        conditions.append(ProcurementNoticeEvent.notice_id == notice_id)
    if organization_id is not None:
        conditions.append(select(ProcurementNoticeOrganization.id).where(ProcurementNoticeOrganization.workspace_id == workspace_id, ProcurementNoticeOrganization.notice_id == ProcurementNoticeEvent.notice_id, ProcurementNoticeOrganization.organization_id == organization_id).correlate(ProcurementNoticeEvent).exists())
    if occurred_after is not None:
        conditions.append(ProcurementNoticeEvent.created_at >= _as_utc(occurred_after))
    if occurred_before is not None:
        conditions.append(ProcurementNoticeEvent.created_at <= _as_utc(occurred_before))

    total = db.scalar(select(func.count()).select_from(ProcurementNoticeEvent).where(*conditions)) or 0
    rows = db.execute(
        select(ProcurementNoticeEvent, ProcurementNotice.title)
        .join(ProcurementNotice, ProcurementNotice.id == ProcurementNoticeEvent.notice_id)
        .where(*conditions, ProcurementNotice.workspace_id == workspace_id)
        .order_by(ProcurementNoticeEvent.created_at.desc(), ProcurementNoticeEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return NoticeEventListResponse(items=[_event_read(event, title) for event, title in rows], **_page_meta(total, page, page_size))


def get_monitoring_summary(db, workspace_id, *, now=None):
    settings = get_settings()
    current = _as_utc(now) if now is not None else datetime.now(timezone.utc)
    new_days = max(1, int(settings.procurement_new_window_days))
    closing_days = max(1, int(settings.procurement_closing_soon_days))
    closed_days = max(1, int(settings.procurement_recently_closed_days))
    new_since = current - timedelta(days=new_days)
    closed_since = current - timedelta(days=closed_days)
    closing_until = current + timedelta(days=closing_days)

    total = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id)) or 0
    status_rows = db.execute(select(ProcurementNotice.notice_status, func.count()).where(ProcurementNotice.workspace_id == workspace_id).group_by(ProcurementNotice.notice_status)).all()
    status_counts = {notice_status: count for notice_status, count in status_rows}

    new_notices = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id, ProcurementNotice.first_seen_at >= new_since)) or 0
    updated_notices = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id, ProcurementNotice.last_changed_at.is_not(None), ProcurementNotice.last_changed_at >= new_since)) or 0
    closing_soon = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id, ProcurementNotice.notice_status == ProcurementNoticeStatus.OPEN, ProcurementNotice.submission_deadline.is_not(None), ProcurementNotice.submission_deadline >= current, ProcurementNotice.submission_deadline <= closing_until)) or 0
    recently_closed = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id, ProcurementNotice.notice_status == ProcurementNoticeStatus.CLOSED, func.coalesce(ProcurementNotice.last_changed_at, ProcurementNotice.last_seen_at, ProcurementNotice.first_seen_at) >= closed_since)) or 0
    pending_matches = db.scalar(select(func.count()).select_from(ProcurementNoticeOrganization).where(ProcurementNoticeOrganization.workspace_id == workspace_id, ProcurementNoticeOrganization.match_status == MatchStatus.PROPOSED)) or 0
    missing_url = db.scalar(select(func.count()).select_from(ProcurementNotice).where(ProcurementNotice.workspace_id == workspace_id, ProcurementNotice.source_url.is_(None))) or 0

    return MonitoringSummary(
        total_notices=int(total),
        open_notices=int(status_counts.get(ProcurementNoticeStatus.OPEN, 0)),
        closed_notices=int(status_counts.get(ProcurementNoticeStatus.CLOSED, 0)),
        awarded_notices=int(status_counts.get(ProcurementNoticeStatus.AWARDED, 0)),
        cancelled_notices=int(status_counts.get(ProcurementNoticeStatus.CANCELLED, 0)),
        status_unknown=int(status_counts.get(None, 0)),
        new_notices=int(new_notices),
        updated_notices=int(updated_notices),
        closing_soon=int(closing_soon),
        recently_closed=int(recently_closed),
        pending_matches=int(pending_matches),
        notices_missing_source_url=int(missing_url),
        new_window_days=new_days,
        closing_soon_window_days=closing_days,
        recently_closed_window_days=closed_days,
        generated_at=current,
    )


def review_match(db, workspace_id, notice_id, link_id, payload, *, actor: User):
    link = db.scalars(select(ProcurementNoticeOrganization).where(ProcurementNoticeOrganization.workspace_id == workspace_id, ProcurementNoticeOrganization.id == link_id, ProcurementNoticeOrganization.notice_id == notice_id).with_for_update()).first()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization link not found")
    if link.match_status != MatchStatus.PROPOSED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"This match is already {link.match_status.value}. A reviewed match cannot be changed.")

    reviewer = resolve_reviewer(db, payload.reviewer_id, actor=actor)
    now = datetime.now(timezone.utc)
    decision = payload.decision
    new_status = MatchStatus.CONFIRMED if decision == MatchDecision.CONFIRM else MatchStatus.REJECTED

    review = ProcurementNoticeMatchReview(workspace_id=workspace_id, link_id=link.id, reviewer_id=reviewer.id, decision=decision, review_notes=payload.review_notes, created_at=now)
    db.add(review)
    link.match_status = new_status
    link.reviewed_at = now

    organization = db.scalar(select(Organization).where(Organization.id == link.organization_id, Organization.workspace_id == workspace_id))
    organization_name = organization.canonical_name if organization is not None else str(link.organization_id)
    verb = "confirmed" if decision == MatchDecision.CONFIRM else "rejected"
    db.add(ProcurementNoticeEvent(
        workspace_id=workspace_id,
        notice_id=link.notice_id,
        version_id=None,
        event_type=NoticeEventType.MATCH_REVIEWED,
        field_name=link.role.value,
        old_value=link.recorded_name,
        new_value=organization_name,
        message=f"Organization match {verb}: {link.recorded_name} / {organization_name}. Reviewer: {reviewer.full_name}.",
        created_at=now,
    ))
    record_audit(
        db, action=f"procurement.match_{verb}", entity_type="procurement_notice_link", entity_id=link.id,
        summary=f"Procurement match {verb}: {link.recorded_name} / {organization_name}",
        details={
            "notice_id": str(link.notice_id),
            "link_id": str(link.id),
            "organization_id": str(link.organization_id),
            "recorded_name": link.recorded_name,
            "decision": decision.value,
            "previous_status": MatchStatus.PROPOSED.value,
            "status": new_status.value,
            "reviewer_id": str(reviewer.id),
            "review_notes": payload.review_notes,
            "match_score": float(link.match_score) if link.match_score is not None else None,
        },
        workspace_id=workspace_id,
        actor_user_id=reviewer.id,
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The review could not be saved because of a concurrent change. Reload and try again.") from None

    review_id = review.id
    reviewer_id = reviewer.id
    reviewer_name = reviewer.full_name
    review_notes = payload.review_notes
    created_at = review.created_at
    db.expire_all()
    refreshed = db.scalars(
        select(ProcurementNoticeOrganization)
        .options(joinedload(ProcurementNoticeOrganization.organization), selectinload(ProcurementNoticeOrganization.reviews).joinedload(ProcurementNoticeMatchReview.reviewer))
        .where(ProcurementNoticeOrganization.id == link_id, ProcurementNoticeOrganization.workspace_id == workspace_id)
    ).unique().first()
    assert refreshed is not None
    return MatchReviewResponse(
        link=_link_read(refreshed),
        review=NoticeMatchReviewRead(
            id=review_id,
            link_id=link_id,
            reviewer_id=reviewer_id,
            reviewer_name=reviewer_name,
            decision=decision,
            review_notes=review_notes,
            created_at=created_at,
        ),
    )


def list_import_jobs(db, workspace_id, *, page, page_size, job_status=None, source_name=None):
    conditions = [ProcurementImportJob.workspace_id == workspace_id]
    if job_status is not None:
        conditions.append(ProcurementImportJob.status == job_status)
    if source_name and source_name.strip():
        conditions.append(func.lower(ProcurementImportJob.source_name) == source_name.strip().lower())
    total = db.scalar(select(func.count()).select_from(ProcurementImportJob).where(*conditions)) or 0
    jobs = db.scalars(select(ProcurementImportJob).where(*conditions).order_by(ProcurementImportJob.created_at.desc(), ProcurementImportJob.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return ImportJobListResponse(items=[_job_read(job) for job in jobs], **_page_meta(total, page, page_size))


def _job_issues(job):
    return [ImportIssue(row_number=error.row_number, severity=error.severity, field=error.field, message=error.message, raw_value=error.raw_value) for error in job.errors]


def get_import_job(db, workspace_id, job_id):
    job = db.scalars(select(ProcurementImportJob).options(selectinload(ProcurementImportJob.errors)).where(ProcurementImportJob.id == job_id, ProcurementImportJob.workspace_id == workspace_id)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import job not found")
    return ImportJobDetail(**_job_read(job).model_dump(), errors=_job_issues(job))


def list_import_errors(db, workspace_id, job_id, *, severity=None):
    if db.scalar(select(ProcurementImportJob.id).where(ProcurementImportJob.id == job_id, ProcurementImportJob.workspace_id == workspace_id)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import job not found")
    conditions = [ProcurementImportError.workspace_id == workspace_id, ProcurementImportError.job_id == job_id]
    if severity is not None:
        conditions.append(ProcurementImportError.severity == severity)
    errors = db.scalars(select(ProcurementImportError).where(*conditions).order_by(ProcurementImportError.row_number.asc(), ProcurementImportError.id.asc())).all()
    return [ImportIssue(row_number=error.row_number, severity=error.severity, field=error.field, message=error.message, raw_value=error.raw_value) for error in errors]


def get_source_capabilities():
    return SourceCapabilityListResponse(
        items=[
            SourceCapability(key="manual", name="Manual notice entry", source_type=ProcurementSourceType.MANUAL, status="available", description="Create one notice by hand from a public notice you have read. No source URL is generated; leave it empty when the source gives none.", live_sync=False, notes=["Every notice is stored with a source version and a retrieval time.", "Unfilled fields stay empty. They are never estimated."]),
            SourceCapability(key="csv", name="CSV file import", source_type=ProcurementSourceType.CSV, status="available", description="Upload a CSV export that you are permitted to use. The import validates every row, shows a preview, and records errors and warnings.", live_sync=False, notes=["Repeat imports update stored notices by source identifier and record each change.", "A missing value in a later file does not erase a stored value.", "A row with a validation error is not imported."]),
            SourceCapability(key="public-dataset", name="Public procurement dataset or API", source_type=ProcurementSourceType.DATASET, status="not_configured", description="No live public dataset or API feed is connected. This build does not fetch from a procurement portal automatically.", live_sync=False, notes=["You can export a permitted dataset to CSV and import it here.", "Live monitoring is not implemented. The monitoring summary is built from stored imports only."]),
        ],
        monitoring_note="Monitoring compares stored source versions. A notice is reported as new, updated or recently closed only from its stored first-seen, last-changed and retrieval times. No background job checks external sites.",
    )
