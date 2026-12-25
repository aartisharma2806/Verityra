"""Research report storage, composition and print-friendly export.

Report text is analyst-authored and kept separate from source facts. Every
selected item keeps a snapshot of the label and key facts, plus source
references the analyst can inspect. Missing information is listed explicitly.
"""

from __future__ import annotations

import html
import math
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.discrepancy import DiscrepancyEvidence, DiscrepancyRecord
from app.models.organization import Organization
from app.models.procurement import ProcurementNotice
from app.models.reports import ReportItemType, ReportStatus, ResearchReport, ResearchReportItem
from app.models.user import User
from app.schemas.report import (
    ReportCreate,
    ReportDetail,
    ReportExportResponse,
    ReportFindingSource,
    ReportItemCreate,
    ReportItemRead,
    ReportListResponse,
    ReportSection,
    ReportSummary,
    ReportUpdate,
)
from app.services.audit import record_audit
from app.services.evidence_explorer import get_evidence
from app.services.reviewers import resolve_reviewer

LIMITATIONS = [
    "Live external source monitoring is not implemented. Evidence is limited to stored records and imported files.",
    "Source verification status is not tracked. An excerpt is a stored source record, not an independently verified fact.",
    "Workspace isolation and role-based authorization are enforced. Every read and write is limited to the acting workspace and role.",
    "A system-generated comparison is not a finding of misconduct.",
    "Missing source URLs, dates and excerpts are shown as unavailable and are never invented.",
]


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


def _source_reference(
    *,
    label: str,
    source_name: str | None = None,
    source_url: str | None = None,
    source_document_title: str | None = None,
    retrieved_at: str | None = None,
    value: str | None = None,
) -> ReportFindingSource:
    return ReportFindingSource(
        label=label,
        source_name=source_name,
        source_url=source_url,
        source_document_title=source_document_title,
        retrieved_at=datetime.fromisoformat(retrieved_at) if retrieved_at else None,
        value=value,
    )


def _item_read(item: ResearchReportItem) -> ReportItemRead:
    return ReportItemRead(
        id=item.id,
        item_type=item.item_type,
        item_ref=item.item_ref,
        item_id=item.item_id,
        label=item.label,
        note=item.note,
        snapshot=item.snapshot or {},
        position=item.position,
        created_at=item.created_at,
    )


def _build_item(
    db: Session,
    workspace_id: uuid.UUID,
    payload: ReportItemCreate,
    position: int,
) -> ResearchReportItem:
    if payload.item_type == ReportItemType.ORGANIZATION:
        try:
            organization_id = uuid.UUID(payload.item_ref)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Organization report items need a UUID reference.",
            ) from None
        organization = db.scalar(
            select(Organization).where(
                Organization.id == organization_id,
                Organization.workspace_id == workspace_id,
            )
        )
        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found",
            )
        return ResearchReportItem(
            workspace_id=workspace_id,
            item_type=payload.item_type,
            item_ref=str(organization.id),
            item_id=organization.id,
            label=organization.canonical_name,
            note=payload.note,
            position=position,
            snapshot={
                "id": str(organization.id),
                "canonical_name": organization.canonical_name,
                "country": organization.country,
                "sector": organization.sector,
                "status": organization.status.value,
                "registration_identifier": organization.registration_identifier,
                "website": organization.website,
                "address": organization.address,
                "created_at": organization.created_at.isoformat(),
            },
        )

    if payload.item_type == ReportItemType.PROCUREMENT_NOTICE:
        try:
            notice_id = uuid.UUID(payload.item_ref)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Procurement notice report items need a UUID reference.",
            ) from None
        notice = db.scalar(
            select(ProcurementNotice).where(
                ProcurementNotice.id == notice_id,
                ProcurementNotice.workspace_id == workspace_id,
            )
        )
        if notice is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Procurement notice not found",
            )
        return ResearchReportItem(
            workspace_id=workspace_id,
            item_type=payload.item_type,
            item_ref=str(notice.id),
            item_id=notice.id,
            label=notice.title,
            note=payload.note,
            position=position,
            snapshot={
                "id": str(notice.id),
                "title": notice.title,
                "reference_number": notice.reference_number,
                "issuing_organization_name": notice.issuing_organization_name,
                "status": notice.notice_status.value if notice.notice_status else None,
                "publication_date": notice.publication_date.isoformat()
                if notice.publication_date
                else None,
                "source_name": notice.source_name,
                "source_url": notice.source_url,
                "first_seen_at": notice.first_seen_at.isoformat(),
            },
        )

    if payload.item_type == ReportItemType.EVIDENCE:
        evidence = get_evidence(db, workspace_id, payload.item_ref)
        return ResearchReportItem(
            workspace_id=workspace_id,
            item_type=payload.item_type,
            item_ref=payload.item_ref,
            item_id=None,
            label=evidence.title,
            note=payload.note,
            position=position,
            snapshot={
                "evidence_type": evidence.evidence_type,
                "title": evidence.title,
                "excerpt": evidence.excerpt,
                "source_name": evidence.source.source_name,
                "source_url": evidence.source.source_url,
                "source_document_title": evidence.source.source_document_title,
                "retrieved_at": evidence.source.retrieved_at.isoformat()
                if evidence.source.retrieved_at
                else None,
                "organization": evidence.organization.model_dump(mode="json")
                if evidence.organization
                else None,
                "notice": evidence.notice.model_dump(mode="json") if evidence.notice else None,
                "content_available": evidence.content_available,
            },
        )

    if payload.item_type == ReportItemType.DISCREPANCY:
        try:
            discrepancy_id = uuid.UUID(payload.item_ref)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Discrepancy report items need a UUID reference.",
            ) from None
        record = db.scalars(
            select(DiscrepancyRecord)
            .options(
                joinedload(DiscrepancyRecord.organization),
                joinedload(DiscrepancyRecord.notice),
                selectinload(DiscrepancyRecord.evidence).joinedload(DiscrepancyEvidence.source_record),
            )
            .where(
                DiscrepancyRecord.id == discrepancy_id,
                DiscrepancyRecord.workspace_id == workspace_id,
            )
        ).unique().first()
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discrepancy not found")
        return ResearchReportItem(
            workspace_id=workspace_id,
            item_type=payload.item_type,
            item_ref=str(record.id),
            item_id=record.id,
            label=record.summary,
            note=payload.note,
            position=position,
            snapshot={
                "id": str(record.id),
                "category": record.category.value,
                "status": record.status.value,
                "severity": record.severity.value,
                "summary": record.summary,
                "field_name": record.field_name,
                "detection_reason": record.detection_reason,
                "first_detected_at": record.first_detected_at.isoformat(),
                "evidence": [
                    {
                        "side": evidence.side,
                        "source_name": evidence.source_name,
                        "value": evidence.value_text,
                        "source_url": evidence.source_url,
                        "retrieved_at": evidence.retrieved_at.isoformat()
                        if evidence.retrieved_at
                        else None,
                    }
                    for evidence in record.evidence
                ],
            },
        )

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="Unsupported report item type.",
    )


def _replace_items(
    db: Session,
    workspace_id: uuid.UUID,
    report: ResearchReport,
    items: list[ReportItemCreate],
) -> None:
    seen: set[tuple[str, str]] = set()
    built: list[ResearchReportItem] = []
    for position, payload in enumerate(items):
        key = (payload.item_type.value, payload.item_ref)
        if key in seen:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="The same item is selected more than once.",
            )
        seen.add(key)
        built.append(_build_item(db, workspace_id, payload, position))
    # Delete the old items and flush before inserting replacements so the
    # (report_id, item_type, item_ref) unique constraint is not hit when an
    # existing item is kept or reordered.
    report.items.clear()
    db.flush()
    report.items.extend(built)


def _sections(report: ResearchReport) -> tuple[list[ReportSection], list[ReportFindingSource]]:
    sections: list[ReportSection] = []
    references: list[ReportFindingSource] = []
    items = sorted(report.items, key=lambda item: item.position)

    sections.append(
        ReportSection(
            key="summary",
            title="Executive summary",
            kind="analyst_text",
            items=[{"description": report.description}],
            source_references=[],
            note="Written by the analyst. No source value is implied.",
        )
    )
    sections.append(
        ReportSection(
            key="scope",
            title="Scope of investigation",
            kind="analyst_text",
            items=[
                {"description": report.description},
                {"selected_items": len(items)},
                {
                    "selected_types": sorted({item.item_type.value for item in items}),
                },
            ],
            source_references=[],
            note="The scope lists only items the analyst selected.",
        )
    )

    def section_for(
        key: str, title: str, item_type: ReportItemType, note: str
    ) -> ReportSection:
        selected = [item for item in items if item.item_type == item_type]
        rows = []
        local_refs: list[ReportFindingSource] = []
        for item in selected:
            snapshot = item.snapshot or {}
            rows.append({"label": item.label, "note": item.note, "snapshot": snapshot})
            if item_type == ReportItemType.EVIDENCE:
                local_refs.append(
                    _source_reference(
                        label=item.label,
                        source_name=snapshot.get("source_name"),
                        source_url=snapshot.get("source_url"),
                        source_document_title=snapshot.get("source_document_title"),
                        retrieved_at=snapshot.get("retrieved_at"),
                        value=snapshot.get("excerpt"),
                    )
                )
            elif item_type == ReportItemType.PROCUREMENT_NOTICE:
                local_refs.append(
                    _source_reference(
                        label=item.label,
                        source_name=snapshot.get("source_name"),
                        source_url=snapshot.get("source_url"),
                        value=snapshot.get("reference_number"),
                    )
                )
            elif item_type == ReportItemType.DISCREPANCY:
                for evidence in snapshot.get("evidence", []):
                    local_refs.append(
                        _source_reference(
                            label=f"{item.label} ({evidence.get('side', '').upper()} value)",
                            source_name=evidence.get("source_name"),
                            source_url=evidence.get("source_url"),
                            retrieved_at=evidence.get("retrieved_at"),
                            value=evidence.get("value"),
                        )
                    )
        references.extend(local_refs)
        return ReportSection(
            key=key,
            title=title,
            kind="selected_items",
            items=rows,
            source_references=local_refs,
            note=note,
        )

    sections.append(
        section_for(
            "organizations",
            "Organizations examined",
            ReportItemType.ORGANIZATION,
            "Profile values are stored organization fields. They are not live registry checks.",
        )
    )
    sections.append(
        section_for(
            "notices",
            "Relevant procurement notices",
            ReportItemType.PROCUREMENT_NOTICE,
            "Notice values come from the stored source versions.",
        )
    )
    sections.append(
        section_for(
            "evidence",
            "Evidence reviewed",
            ReportItemType.EVIDENCE,
            "Excerpts are stored evidence. Missing source URLs stay empty.",
        )
    )
    sections.append(
        section_for(
            "discrepancies",
            "Discrepancies identified",
            ReportItemType.DISCREPANCY,
            "Findings are system comparisons with their review status. A confirmed finding is an analyst decision, not proof of misconduct.",
        )
    )
    sections.append(
        ReportSection(
            key="observations",
            title="Analyst observations",
            kind="analyst_text",
            items=[{"observations": report.analyst_observations}],
            source_references=[],
            note="Written by the analyst.",
        )
    )
    sections.append(
        ReportSection(
            key="findings",
            title="Findings",
            kind="analyst_text",
            items=[{"findings": report.findings}],
            source_references=[],
            note="Analyst-confirmed findings are separate from system-generated comparisons.",
        )
    )
    sections.append(
        ReportSection(
            key="sources",
            title="Source references",
            kind="source_references",
            items=[
                {
                    "label": reference.label,
                    "source_name": reference.source_name,
                    "source_url": reference.source_url,
                    "source_document_title": reference.source_document_title,
                    "retrieved_at": reference.retrieved_at.isoformat()
                    if reference.retrieved_at
                    else None,
                }
                for reference in references
            ],
            source_references=references,
            note="Only stored source metadata is listed. No URL or citation is generated.",
        )
    )
    sections.append(
        ReportSection(
            key="limitations",
            title="Limitations and missing information",
            kind="limitations",
            items=[{"limitation": limitation} for limitation in LIMITATIONS],
            source_references=[],
            note="These limitations apply to every report.",
        )
    )
    return sections, references


def _report_detail(db: Session, report: ResearchReport) -> ReportDetail:
    sections, references = _sections(report)
    return ReportDetail(
        id=report.id,
        title=report.title,
        description=report.description,
        status=report.status,
        analyst_observations=report.analyst_observations,
        findings=report.findings,
        created_by_id=report.created_by_id,
        created_by_name=report.created_by.full_name if report.created_by is not None else None,
        created_at=report.created_at,
        updated_at=report.updated_at,
        items=[_item_read(item) for item in sorted(report.items, key=lambda item: item.position)],
        sections=sections,
        limitations=LIMITATIONS,
        source_references=references,
    )


def _loaded_query():
    return select(ResearchReport).options(
        joinedload(ResearchReport.created_by),
        selectinload(ResearchReport.items),
    )


def get_report_or_404(
    db: Session, workspace_id: uuid.UUID, report_id: uuid.UUID
) -> ResearchReport:
    report = db.scalars(
        _loaded_query().where(
            ResearchReport.id == report_id,
            ResearchReport.workspace_id == workspace_id,
        )
    ).unique().first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


def create_report(
    db: Session,
    workspace_id: uuid.UUID,
    payload: ReportCreate,
    *,
    actor: User,
) -> ReportDetail:
    report = ResearchReport(
        workspace_id=workspace_id,
        title=payload.title,
        description=payload.description,
        analyst_observations=payload.analyst_observations,
        findings=payload.findings,
        status=payload.status,
    )
    reviewer = resolve_reviewer(db, None, actor=actor)
    report.created_by_id = reviewer.id

    _replace_items(db, workspace_id, report, payload.items)
    db.add(report)
    try:
        db.flush()
        record_audit(
            db,
            action="report.created",
            entity_type="research_report",
            entity_id=report.id,
            summary=f"Research report created: {report.title}",
            details={"report_id": str(report.id), "item_count": len(report.items)},
            workspace_id=workspace_id,
            actor_user_id=actor.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The report could not be saved. Check for duplicate items and try again.",
        ) from None

    db.expire_all()
    return _report_detail(db, get_report_or_404(db, workspace_id, report.id))


def list_reports(
    db: Session,
    *,
    workspace_id: uuid.UUID,
    page: int,
    page_size: int,
    q: str | None = None,
    status_filter: ReportStatus | None = None,
) -> ReportListResponse:
    conditions = [ResearchReport.workspace_id == workspace_id]
    if status_filter is not None:
        conditions.append(ResearchReport.status == status_filter)
    if q and q.strip():
        from app.services.organizations import escape_like

        pattern = f"%{escape_like(q.strip())}%"
        conditions.append(
            ResearchReport.title.ilike(pattern, escape="\\")
            | ResearchReport.description.ilike(pattern, escape="\\")
        )
    total = db.scalar(select(func.count()).select_from(ResearchReport).where(*conditions)) or 0
    rows = (
        db.scalars(
            _loaded_query()
            .where(*conditions)
            .order_by(ResearchReport.updated_at.desc(), ResearchReport.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    items = [
        ReportSummary(
            id=report.id,
            title=report.title,
            description=report.description,
            status=report.status,
            item_count=len(report.items),
            created_by_name=report.created_by.full_name if report.created_by is not None else None,
            created_at=report.created_at,
            updated_at=report.updated_at,
        )
        for report in rows
    ]
    return ReportListResponse(items=items, **_page_meta(total, page, page_size))


def get_report(db: Session, workspace_id: uuid.UUID, report_id: uuid.UUID) -> ReportDetail:
    return _report_detail(db, get_report_or_404(db, workspace_id, report_id))


def update_report(
    db: Session,
    workspace_id: uuid.UUID,
    report_id: uuid.UUID,
    payload: ReportUpdate,
    *,
    actor: User,
) -> ReportDetail:
    report = db.scalars(
        select(ResearchReport)
        .options(selectinload(ResearchReport.items))
        .where(
            ResearchReport.id == report_id,
            ResearchReport.workspace_id == workspace_id,
        )
        .with_for_update()
    ).first()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    fields_set = payload.model_fields_set
    if "title" in fields_set:
        report.title = payload.title or report.title
    if "description" in fields_set:
        report.description = payload.description
    if "analyst_observations" in fields_set:
        report.analyst_observations = payload.analyst_observations
    if "findings" in fields_set:
        report.findings = payload.findings
    if "status" in fields_set and payload.status is not None:
        report.status = payload.status
    if "items" in fields_set and payload.items is not None:
        _replace_items(db, workspace_id, report, payload.items)

    try:
        record_audit(
            db,
            action="report.updated",
            entity_type="research_report",
            entity_id=report.id,
            summary=f"Research report updated: {report.title}",
            details={
                "report_id": str(report.id),
                "changed_fields": sorted(fields_set),
                "item_count": len(report.items),
            },
            workspace_id=workspace_id,
            actor_user_id=actor.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The report could not be updated because of a concurrent change. Reload and try again.",
        ) from None

    db.expire_all()
    return _report_detail(db, get_report_or_404(db, workspace_id, report_id))


def _html_escape(value: object) -> str:
    if value is None:
        return ""
    return html.escape(str(value))


def _render_item_html(item: dict) -> str:
    label = item.get("label")
    note = item.get("note")
    snapshot = item.get("snapshot") or {}
    parts = [f"<h3>{_html_escape(label)}</h3>"]
    if note:
        parts.append(f"<p class='note'>{_html_escape(note)}</p>")
    rows = []
    if snapshot.get("canonical_name"):
        rows.extend(
            [
                ("Country", snapshot.get("country")),
                ("Sector", snapshot.get("sector")),
                ("Status", snapshot.get("status")),
                ("Registration identifier", snapshot.get("registration_identifier")),
            ]
        )
    if snapshot.get("title") and snapshot.get("reference_number") is not None:
        rows.extend(
            [
                ("Reference", snapshot.get("reference_number")),
                ("Issuing organization", snapshot.get("issuing_organization_name")),
                ("Status", snapshot.get("status")),
                ("Publication date", snapshot.get("publication_date")),
                ("Source", snapshot.get("source_name")),
            ]
        )
    if snapshot.get("evidence_type"):
        rows.extend(
            [
                ("Evidence type", snapshot.get("evidence_type")),
                ("Source", snapshot.get("source_name")),
                ("Document", snapshot.get("source_document_title")),
                ("Retrieved", snapshot.get("retrieved_at")),
            ]
        )
    if snapshot.get("category") and snapshot.get("detection_reason"):
        rows.extend(
            [
                ("Category", snapshot.get("category")),
                ("Status", snapshot.get("status")),
                ("Field", snapshot.get("field_name")),
                ("Detected", snapshot.get("first_detected_at")),
                ("Detection reason", snapshot.get("detection_reason")),
            ]
        )
    if rows:
        parts.append("<dl>")
        for key, value in rows:
            parts.append(f"<dt>{_html_escape(key)}</dt><dd>{_html_escape(value) if value not in (None, '') else 'Not recorded'}</dd>")
        parts.append("</dl>")
    if snapshot.get("excerpt"):
        parts.append(f"<blockquote>{_html_escape(snapshot.get('excerpt'))}</blockquote>")
    for evidence in snapshot.get("evidence", []) or []:
        parts.append(
            "<p class='evidence'>"
            f"<strong>{_html_escape(evidence.get('side', '').upper())}</strong> "
            f"{_html_escape(evidence.get('value'))} — {_html_escape(evidence.get('source_name'))}"
            "</p>"
        )
    return "".join(parts)


def export_report(
    db: Session, workspace_id: uuid.UUID, report_id: uuid.UUID, *, actor: User
) -> ReportExportResponse:
    detail = get_report(db, workspace_id, report_id)
    body: list[str] = []
    body.append(f"<h1>{_html_escape(detail.title)}</h1>")
    body.append(
        "<p class='meta'>"
        f"Status: {_html_escape(detail.status.value)} · Created: {_html_escape(detail.created_at.isoformat())} · "
        f"Updated: {_html_escape(detail.updated_at.isoformat())} · Analyst: {_html_escape(detail.created_by_name or 'Not recorded')}"
        "</p>"
    )
    for section in detail.sections:
        body.append(f"<section><h2>{_html_escape(section.title)}</h2>")
        body.append(f"<p class='section-note'>{_html_escape(section.note)}</p>")
        for item in section.items:
            if section.kind == "selected_items":
                body.append(_render_item_html(item))
            elif section.kind == "source_references":
                body.append(
                    "<p class='source'>"
                    f"{_html_escape(item.get('label'))} — {_html_escape(item.get('source_name') or 'Source not recorded')}"
                    f" — {_html_escape(item.get('source_url') or 'No stored URL')}"
                    f" — retrieved {_html_escape(item.get('retrieved_at') or 'not recorded')}"
                    "</p>"
                )
            elif section.kind == "limitations":
                body.append(f"<p>{_html_escape(item.get('limitation'))}</p>")
            else:
                for key, value in item.items():
                    if value is None:
                        continue
                    if isinstance(value, list):
                        value = ", ".join(str(entry) for entry in value)
                    body.append(f"<p><strong>{_html_escape(key.replace('_', ' ').title())}:</strong> {_html_escape(value)}</p>")
        body.append("</section>")

    content = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{_html_escape(detail.title)}</title>
<style>
  body {{ font-family: Georgia, 'Times New Roman', serif; color: #282136; margin: 32px auto; max-width: 820px; line-height: 1.55; }}
  h1 {{ font-size: 26px; margin-bottom: 4px; }}
  h2 {{ font-size: 17px; margin-top: 28px; border-bottom: 1px solid #dcd0f2; padding-bottom: 4px; }}
  h3 {{ font-size: 14px; margin-bottom: 2px; }}
  .meta, .section-note, .note, .source {{ font-size: 11px; color: #716a7d; }}
  dt {{ font-size: 10px; text-transform: uppercase; letter-spacing: .06em; color: #716a7d; margin-top: 6px; }}
  dd {{ margin: 0 0 4px; font-size: 12.5px; }}
  blockquote {{ margin: 8px 0; padding: 8px 12px; border-left: 3px solid #8b65c9; background: #f7f5fc; font-size: 12.5px; }}
  .evidence {{ font-size: 12px; }}
  @media print {{ body {{ margin: 0; }} section {{ page-break-inside: avoid; }} }}
</style>
</head>
<body>
{''.join(body)}
</body>
</html>"""
    safe_name = "".join(character if character.isalnum() or character in "-_ " else "_" for character in detail.title).strip()
    filename = f"{safe_name or 'verityra-report'}.html"
    record_audit(
        db,
        action="report.exported",
        entity_type="research_report",
        entity_id=detail.id,
        summary=f"Research report exported: {detail.title}",
        details={"report_id": str(detail.id), "format": "html"},
        workspace_id=workspace_id,
        actor_user_id=actor.id,
    )
    db.commit()
    return ReportExportResponse(
        report_id=detail.id,
        file_name=filename,
        media_type="text/html",
        content=content,
        generated_at=datetime.now(timezone.utc),
    )


__all__ = [
    "LIMITATIONS",
    "create_report",
    "export_report",
    "get_report",
    "list_reports",
    "update_report",
]
