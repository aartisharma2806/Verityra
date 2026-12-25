"""Research report creation, composition, update and export tests."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.discrepancy import DiscrepancyRecord
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import Organization
from app.models.procurement import ProcurementNotice
from app.models.reports import ResearchReport, ResearchReportItem
from app.models.user import User

BASE = "/api/v1/reports"
ORG_BASE = "/api/v1/organizations"
PROCUREMENT_BASE = "/api/v1/procurement"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _create_org(auth_client, name: str, **overrides) -> dict:
    payload = {
        "canonical_name": name,
        "registration_identifier": f"RPT-{uuid.uuid4().hex[:10].upper()}",
        "country": "Netherlands",
        "sector": "Testing",
    }
    payload.update(overrides)
    response = auth_client.post(ORG_BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_reviewer(db_session: Session) -> User:
    user = User(email=f"report-analyst-{uuid.uuid4().hex[:8]}@example.org", full_name="Report Analyst")
    db_session.add(user)
    db_session.commit()
    return user


def _fixture(auth_client, db_session: Session) -> dict:
    _create_reviewer(db_session)
    org = _create_org(auth_client, "Report Fixture Org")
    notice_response = auth_client.post(
        f"{PROCUREMENT_BASE}/notices",
        json={
            "title": "Report fixture notice",
            "reference_number": "RPT-REF-1",
            "source_name": "Manual entry",
            "issuing_organization_id": org["id"],
            "issuing_organization_name": org["canonical_name"],
            "source_url": "https://example.org/notices/report-fixture",
            "notice_status": "open",
        },
    )
    assert notice_response.status_code == 201, notice_response.text
    notice = notice_response.json()
    workspace_id = auth_client.workspace_id
    document = SourceDocument(
        workspace_id=workspace_id,
        title="Registry filing — Report Fixture Org",
        source_name="Registry extract",
        document_type=DocumentType.REGISTRY_FILING,
        url="https://example.org/registry/report-fixture",
    )
    db_session.add(document)
    db_session.flush()
    record = SourceRecord(
        workspace_id=workspace_id,
        organization_id=uuid.UUID(org["id"]),
        source_document_id=document.id,
        source_name="Registry extract",
        source_type=SourceType.REGISTRY,
        external_reference="RPT-SRC-1",
        source_url="https://example.org/registry/report-fixture",
        excerpt="Stored excerpt: the registry lists Report Fixture Org B.V.",
        extracted_fields={"legal_name": "Report Fixture Org B.V.", "address": "1 Report Lane"},
    )
    db_session.add(record)
    db_session.commit()

    second = SourceRecord(
        workspace_id=workspace_id,
        organization_id=uuid.UUID(org["id"]),
        source_document_id=None,
        source_name="Official gazette",
        source_type=SourceType.GAZETTE,
        external_reference="RPT-SRC-2",
        source_url=None,
        excerpt="Stored excerpt: the gazette lists Report Fixture Org N.V.",
        extracted_fields={"legal_name": "Report Fixture Org N.V."},
    )
    db_session.add(second)
    db_session.commit()

    detection = auth_client.post("/api/v1/discrepancies/detect", json={"organization_id": org["id"]})
    assert detection.status_code == 200, detection.text
    discrepancy = auth_client.get(
        "/api/v1/discrepancies",
        params={"organization_id": org["id"], "category": "organization_name_inconsistency"},
    ).json()["items"][0]
    return {
        "org": org,
        "notice": notice,
        "record": record,
        "second_record": second,
        "document": document,
        "discrepancy": discrepancy,
        "evidence_id": f"source_record:{record.id}",
    }


def _create_full_report(auth_client, data: dict) -> dict:
    payload = {
        "title": "Report Fixture Org — source review",
        "description": "Review of stored records for Report Fixture Org.",
        "analyst_observations": "The stored sources list different legal name suffixes.",
        "findings": "The legal name differs between the registry and the gazette extract.",
        "status": "draft",
        "items": [
            {"item_type": "organization", "item_ref": data["org"]["id"], "note": "Subject organization."},
            {"item_type": "procurement_notice", "item_ref": data["notice"]["id"], "note": "Related notice."},
            {"item_type": "evidence", "item_ref": data["evidence_id"], "note": "Registry excerpt."},
            {
                "item_type": "discrepancy",
                "item_ref": data["discrepancy"]["id"],
                "note": "Name inconsistency under review.",
            },
        ],
    }
    response = auth_client.post(BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_report_with_all_item_types_and_source_references(auth_client, db_session: Session):
    data = _fixture(auth_client, db_session)
    report = _create_full_report(auth_client, data)

    assert report["title"] == "Report Fixture Org — source review"
    assert report["status"] == "draft"
    assert report["created_by_name"] == auth_client.get("/api/v1/auth/me").json()["full_name"]
    assert len(report["items"]) == 4
    assert [item["item_type"] for item in report["items"]] == [
        "organization",
        "procurement_notice",
        "evidence",
        "discrepancy",
    ]
    assert [item["position"] for item in report["items"]] == [0, 1, 2, 3]
    org_item = report["items"][0]
    assert org_item["item_id"] == data["org"]["id"]
    assert org_item["snapshot"]["canonical_name"] == "Report Fixture Org"
    assert org_item["note"] == "Subject organization."
    notice_item = report["items"][1]
    assert notice_item["snapshot"]["reference_number"] == "RPT-REF-1"
    assert notice_item["snapshot"]["source_url"] == "https://example.org/notices/report-fixture"
    evidence_item = report["items"][2]
    assert evidence_item["snapshot"]["excerpt"] == "Stored excerpt: the registry lists Report Fixture Org B.V."
    assert evidence_item["snapshot"]["source_url"] == "https://example.org/registry/report-fixture"
    discrepancy_item = report["items"][3]
    assert discrepancy_item["snapshot"]["category"] == "organization_name_inconsistency"
    assert len(discrepancy_item["snapshot"]["evidence"]) == 2

    section_keys = [section["key"] for section in report["sections"]]
    assert section_keys == [
        "summary",
        "scope",
        "organizations",
        "notices",
        "evidence",
        "discrepancies",
        "observations",
        "findings",
        "sources",
        "limitations",
    ]
    sections = {section["key"]: section for section in report["sections"]}
    assert sections["organizations"]["items"][0]["label"] == "Report Fixture Org"
    assert sections["notices"]["items"][0]["label"] == "Report fixture notice"
    assert sections["evidence"]["items"][0]["label"] == "Registry filing — Report Fixture Org"
    assert sections["discrepancies"]["items"][0]["label"] == data["discrepancy"]["summary"]
    assert sections["observations"]["items"][0]["observations"].startswith("The stored sources")
    assert sections["findings"]["items"][0]["findings"].startswith("The legal name differs")
    assert len(sections["limitations"]["items"]) == len(report["limitations"]) >= 4
    assert any("not implemented" in limitation.lower() for limitation in report["limitations"])

    references = report["source_references"]
    urls = {reference["source_url"] for reference in references}
    assert "https://example.org/registry/report-fixture" in urls
    assert "https://example.org/notices/report-fixture" in urls
    assert None in urls
    stored_urls = {
        data["record"].source_url,
        data["second_record"].source_url,
        data["notice"]["source_url"],
    }
    assert urls <= stored_urls
    evidence_reference = next(
        reference for reference in references if reference["label"] == "Registry filing — Report Fixture Org"
    )
    assert evidence_reference["source_name"] == "Registry extract"
    assert evidence_reference["value"] == "Stored excerpt: the registry lists Report Fixture Org B.V."

    stored = db_session.scalar(select(func.count()).select_from(ResearchReport))
    stored_items = db_session.scalar(select(func.count()).select_from(ResearchReportItem))
    assert stored == 1
    assert stored_items == 4
    audit = db_session.scalars(select(AuditLog).where(AuditLog.action == "report.created")).all()
    assert len(audit) == 1
    assert audit[0].entity_id == uuid.UUID(report["id"])


def test_get_list_filter_and_pagination_reports(auth_client, db_session: Session):
    data = _fixture(auth_client, db_session)
    first = _create_full_report(auth_client, data)
    second_response = auth_client.post(
        BASE,
        json={"title": "Second report", "description": "Second description", "status": "final"},
    )
    assert second_response.status_code == 201
    second = second_response.json()

    fetched = auth_client.get(f"{BASE}/{first['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == first["title"]

    listing = auth_client.get(BASE, params={"page_size": 50}).json()
    assert listing["total"] == 2
    assert {item["id"] for item in listing["items"]} == {first["id"], second["id"]}
    assert next(item for item in listing["items"] if item["id"] == first["id"])["item_count"] == 4
    assert next(item for item in listing["items"] if item["id"] == second["id"])["item_count"] == 0

    by_status = auth_client.get(BASE, params={"status": "final"}).json()
    assert by_status["total"] == 1
    assert by_status["items"][0]["id"] == second["id"]

    by_search = auth_client.get(BASE, params={"q": "Second description"}).json()
    assert by_search["total"] == 1

    page = auth_client.get(BASE, params={"page": 1, "page_size": 1}).json()
    assert page["pages"] == 2
    assert page["has_next"] is True
    assert len(page["items"]) == 1

    assert auth_client.get(BASE, params={"status": "bogus"}).status_code == 422
    assert auth_client.get(BASE, params={"page": 0}).status_code == 422


def test_update_report_changes_only_report_and_keeps_source_records(auth_client, db_session: Session):
    data = _fixture(auth_client, db_session)
    report = _create_full_report(auth_client, data)

    def counts() -> tuple[int, int, int, int, int]:
        return (
            db_session.scalar(select(func.count()).select_from(Organization)),
            db_session.scalar(select(func.count()).select_from(ProcurementNotice)),
            db_session.scalar(select(func.count()).select_from(SourceRecord)),
            db_session.scalar(select(func.count()).select_from(DiscrepancyRecord)),
            db_session.scalar(select(func.count()).select_from(ResearchReport)),
        )

    before_counts = counts()
    org_before = auth_client.get(f"{ORG_BASE}/{data['org']['id']}").json()
    notice_before = auth_client.get(f"{PROCUREMENT_BASE}/notices/{data['notice']['id']}").json()
    evidence_before = auth_client.get(f"/api/v1/evidence/summary").json()
    discrepancy_before = auth_client.get(f"/api/v1/discrepancies/{data['discrepancy']['id']}").json()

    update = auth_client.patch(
        f"{BASE}/{report['id']}",
        json={
            "title": "Updated report title",
            "description": "Updated description",
            "analyst_observations": "Updated observations",
            "findings": "Updated findings",
            "status": "final",
            "items": [
                {"item_type": "organization", "item_ref": data["org"]["id"], "note": "Kept."},
                {"item_type": "evidence", "item_ref": data["evidence_id"], "note": None},
            ],
        },
    )
    assert update.status_code == 200, update.text
    updated = update.json()
    assert updated["title"] == "Updated report title"
    assert updated["description"] == "Updated description"
    assert updated["analyst_observations"] == "Updated observations"
    assert updated["findings"] == "Updated findings"
    assert updated["status"] == "final"
    assert len(updated["items"]) == 2
    assert {item["item_type"] for item in updated["items"]} == {"organization", "evidence"}
    assert updated["items"][0]["position"] == 0
    assert updated["items"][1]["position"] == 1
    assert updated["items"][0]["note"] == "Kept."

    partial = auth_client.patch(f"{BASE}/{report['id']}", json={"description": None})
    assert partial.status_code == 200, partial.text
    assert partial.json()["description"] is None
    assert partial.json()["title"] == "Updated report title"
    assert partial.json()["status"] == "final"
    assert len(partial.json()["items"]) == 2

    reopened = auth_client.get(f"{BASE}/{report['id']}").json()
    assert reopened["title"] == "Updated report title"
    assert reopened["analyst_observations"] == "Updated observations"

    assert counts() == before_counts
    assert db_session.scalar(select(func.count()).select_from(ResearchReportItem)) == 2
    assert auth_client.get(f"{ORG_BASE}/{data['org']['id']}").json() == org_before
    assert auth_client.get(f"{PROCUREMENT_BASE}/notices/{data['notice']['id']}").json() == notice_before
    assert auth_client.get("/api/v1/evidence/summary").json()["counts_by_type"] == evidence_before["counts_by_type"]
    assert auth_client.get(f"/api/v1/discrepancies/{data['discrepancy']['id']}").json() == discrepancy_before

    audit_actions = [
        row.action
        for row in db_session.scalars(
            select(AuditLog).where(AuditLog.entity_id == uuid.UUID(report["id"]))
        ).all()
    ]
    assert audit_actions.count("report.updated") == 2
    assert "report.created" in audit_actions


def test_export_report_html_preserves_sources_and_escapes_text(auth_client, db_session: Session):
    data = _fixture(auth_client, db_session)
    report = _create_full_report(auth_client, data)

    response = auth_client.post(f"{BASE}/{report['id']}/export")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["report_id"] == report["id"]
    assert body["media_type"] == "text/html"
    assert body["file_name"].endswith(".html")
    content = body["content"]
    assert content.startswith("<!doctype html>")
    assert "<title>Report Fixture Org — source review</title>" in content
    assert "Status: draft" in content
    assert "Executive summary" in content
    assert "Organizations examined" in content
    assert "Relevant procurement notices" in content
    assert "Evidence reviewed" in content
    assert "Discrepancies identified" in content
    assert "Source references" in content
    assert "Limitations and missing information" in content
    assert "Report Fixture Org" in content
    assert "Report fixture notice" in content
    assert "RPT-REF-1" in content
    assert "Stored excerpt: the registry lists Report Fixture Org B.V." in content
    assert "https://example.org/registry/report-fixture" in content
    assert "No stored URL" in content
    assert "not a finding of misconduct" in content.lower()
    assert "@media print" in content
    assert "confidence" not in content.lower()
    assert "fraud" not in content.lower()
    assert "<script" not in content.lower()

    audit = db_session.scalars(select(AuditLog).where(AuditLog.action == "report.exported")).all()
    assert len(audit) == 1
    assert audit[0].entity_id == uuid.UUID(report["id"])


def test_export_escapes_unsafe_analyst_text(auth_client, db_session: Session):
    _create_reviewer(db_session)
    response = auth_client.post(
        BASE,
        json={
            "title": '<script>alert("x")</script> & report',
            "description": "<b>not bold</b>",
            "analyst_observations": "<img src=x onerror=alert(1)>",
        },
    )
    assert response.status_code == 201, response.text
    report = response.json()
    exported = auth_client.post(f"{BASE}/{report['id']}/export").json()
    content = exported["content"]
    assert "<script>alert" not in content
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; report" in content
    assert "<b>not bold</b>" not in content
    assert "&lt;b&gt;not bold&lt;/b&gt;" in content
    assert "<img src=x" not in content
    assert "<" not in exported["file_name"]
    assert ">" not in exported["file_name"]
    assert exported["file_name"].endswith(".html")


def test_report_validation_errors(auth_client, db_session: Session):
    data = _fixture(auth_client, db_session)
    report = _create_full_report(auth_client, data)

    assert auth_client.get(f"{BASE}/{MISSING_ID}").status_code == 404
    assert auth_client.patch(f"{BASE}/{MISSING_ID}", json={"title": "Missing"}).status_code == 404
    assert auth_client.post(f"{BASE}/{MISSING_ID}/export").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid").status_code == 422

    assert auth_client.post(BASE, json={"title": "   "}).status_code == 422
    assert auth_client.post(BASE, json={"title": "x" * 301}).status_code == 422
    assert auth_client.post(BASE, json={"title": "Bad status", "status": "published"}).status_code == 422
    assert auth_client.post(BASE, json={"title": "Too many items", "items": [{"item_type": "organization", "item_ref": data["org"]["id"]}] * 201}).status_code == 422

    missing_org = auth_client.post(
        BASE, json={"title": "Missing org", "items": [{"item_type": "organization", "item_ref": MISSING_ID}]}
    )
    assert missing_org.status_code == 404
    bad_org_ref = auth_client.post(
        BASE, json={"title": "Bad org ref", "items": [{"item_type": "organization", "item_ref": "not-a-uuid"}]}
    )
    assert bad_org_ref.status_code == 422
    missing_notice = auth_client.post(
        BASE, json={"title": "Missing notice", "items": [{"item_type": "procurement_notice", "item_ref": MISSING_ID}]}
    )
    assert missing_notice.status_code == 404
    missing_evidence = auth_client.post(
        BASE, json={"title": "Missing evidence", "items": [{"item_type": "evidence", "item_ref": f"source_record:{MISSING_ID}"}]}
    )
    assert missing_evidence.status_code == 404
    missing_discrepancy = auth_client.post(
        BASE, json={"title": "Missing discrepancy", "items": [{"item_type": "discrepancy", "item_ref": MISSING_ID}]}
    )
    assert missing_discrepancy.status_code == 404
    unknown_type = auth_client.post(
        BASE, json={"title": "Bad type", "items": [{"item_type": "relationship", "item_ref": "x"}]}
    )
    assert unknown_type.status_code == 422

    duplicate = auth_client.patch(
        f"{BASE}/{report['id']}",
        json={
            "items": [
                {"item_type": "organization", "item_ref": data["org"]["id"]},
                {"item_type": "organization", "item_ref": data["org"]["id"]},
            ]
        },
    )
    assert duplicate.status_code == 422
    assert auth_client.patch(f"{BASE}/{report['id']}", json={"title": None}).status_code == 422
    assert auth_client.patch(f"{BASE}/{report['id']}", json={"status": None}).status_code == 422
    assert auth_client.patch(f"{BASE}/{report['id']}", json={"title": "  "}).status_code == 422
    assert auth_client.patch(f"{BASE}/{report['id']}", json={"findings": "x" * 20001}).status_code == 422

    # Failed update must not change the stored report items.
    unchanged = auth_client.get(f"{BASE}/{report['id']}").json()
    assert len(unchanged["items"]) == 4
