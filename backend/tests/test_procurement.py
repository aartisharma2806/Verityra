"""Procurement Intelligence API tests."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.organization import Organization
from app.models.procurement import (
    ProcurementImportJob,
    ProcurementNotice,
    ProcurementNoticeEvent,
    ProcurementNoticeVersion,
)
from app.models.user import User

BASE = "/api/v1/procurement"
ORG_BASE = "/api/v1/organizations"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _identifier() -> str:
    return f"TEST-{uuid.uuid4().hex[:10].upper()}"


def _create_org(auth_client, **overrides) -> dict:
    payload = {
        "canonical_name": "Test Organization",
        "registration_identifier": _identifier(),
        "country": "Netherlands",
        "sector": "Testing",
    }
    payload.update(overrides)
    response = auth_client.post(ORG_BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _csv_text(rows: list[dict], headers=None) -> str:
    if headers is None:
        headers = [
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
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=headers)
    writer.writeheader()
    for row in rows:
        writer.writerow({header: row.get(header, "") for header in headers})
    return buffer.getvalue()


def test_source_capabilities_report_available_and_unavailable_sources(auth_client):
    response = auth_client.get(f"{BASE}/sources")
    assert response.status_code == 200
    body = response.json()
    keys = {item["key"]: item for item in body["items"]}
    assert keys["manual"]["status"] == "available"
    assert keys["csv"]["status"] == "available"
    assert keys["public-dataset"]["status"] == "not_configured"
    assert keys["public-dataset"]["live_sync"] is False
    assert "monitoring_note" in body


def test_monitoring_summary_empty_database(auth_client):
    response = auth_client.get(f"{BASE}/monitoring/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["total_notices"] == 0
    assert body["pending_matches"] == 0
    assert body["status_unknown"] == 0


def test_create_manual_notice_persists_provenance_and_audit(auth_client, db_session: Session):
    org = _create_org(auth_client, canonical_name="City of Example", country="Netherlands")
    payload = {
        "title": "Road resurfacing framework",
        "reference_number": "REF-1",
        "source_identifier": "SRC-1",
        "issuing_organization_name": "City of Example",
        "issuing_organization_id": org["id"],
        "category": "Works",
        "description": "Resurfacing works.",
        "estimated_value": "125000.00",
        "currency": "EUR",
        "publication_date": "2026-01-10",
        "submission_deadline": "2026-02-01T12:00:00Z",
        "notice_status": "open",
        "location": "Example City",
        "source_url": "https://example.org/notices/1",
        "source_name": "Manual entry",
    }
    response = auth_client.post(f"{BASE}/notices", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Road resurfacing framework"
    assert body["issuer_organization"]["canonical_name"] == "City of Example"
    assert body["pending_match_count"] == 0
    assert any(link["match_status"] == "confirmed" for link in body["organization_links"])

    detail = auth_client.get(f"{BASE}/notices/{body['id']}").json()
    fields = {item["field"]: item for item in detail["field_provenance"]}
    assert "title" in fields
    assert fields["title"]["source_name"] == "Manual entry"
    assert fields["title"]["value"] == "Road resurfacing framework"
    assert fields["estimated_value"]["value"] == "125000.00"

    notice_id = uuid.UUID(body["id"])
    audit = db_session.scalar(select(AuditLog).where(AuditLog.entity_id == notice_id, AuditLog.action == "procurement.notice_created"))
    assert audit is not None
    versions = db_session.scalar(select(func.count()).select_from(ProcurementNoticeVersion).where(ProcurementNoticeVersion.notice_id == notice_id))
    assert versions == 1


def test_list_notices_filters_and_sorts(auth_client):
    auth_client.post(
        f"{BASE}/notices",
        json={"title": "Alpha notice", "source_name": "Manual entry", "notice_status": "open", "category": "Works"},
    )
    auth_client.post(
        f"{BASE}/notices",
        json={"title": "Beta notice", "source_name": "Manual entry", "notice_status": "closed", "category": "Services"},
    )

    open_notices = auth_client.get(f"{BASE}/notices", params={"status": "open"}).json()
    assert open_notices["total"] == 1
    assert open_notices["items"][0]["title"] == "Alpha notice"

    search = auth_client.get(f"{BASE}/notices", params={"q": "beta"}).json()
    assert search["total"] == 1

    sorted_desc = auth_client.get(f"{BASE}/notices", params={"sort": "title", "order": "desc"}).json()
    assert [item["title"] for item in sorted_desc["items"]] == ["Beta notice", "Alpha notice"]


def test_csv_preview_reports_validation_actions_and_duplicates(auth_client):
    csv_text = _csv_text(
        [
            {
                "title": "Notice one",
                "reference_number": "REF-1",
                "source_identifier": "SRC-1",
                "issuing_organization_name": "City of Example",
                "estimated_value": "100.00",
                "currency": "EUR",
                "publication_date": "2026-01-01",
                "submission_deadline": "2026-02-01",
                "notice_status": "open",
                "source_url": "https://example.org/1",
            },
            {
                "title": "Notice two",
                "reference_number": "REF-2",
                "source_identifier": "SRC-2",
                "estimated_value": "bad",
                "currency": "EUR",
            },
            {
                "title": "Notice one duplicate",
                "reference_number": "REF-1",
                "source_identifier": "SRC-1",
            },
        ]
    )
    response = auth_client.post(f"{BASE}/imports/csv/preview", json={"csv_text": csv_text, "source_name": "CSV source"})
    assert response.status_code == 200
    body = response.json()
    assert body["total_rows"] == 3
    assert body["valid_rows"] == 1
    assert body["error_rows"] == 1
    assert body["duplicate_rows_in_file"] == 1
    assert body["new_notices"] == 1
    assert body["rows"][1]["issues"][0]["field"] == "estimated_value"
    assert any(issue["severity"] == "warning" for row in body["rows"] for issue in row["issues"])


def test_csv_import_creates_notices_and_import_job(auth_client, db_session: Session):
    csv_text = _csv_text(
        [
            {
                "title": "Imported notice",
                "reference_number": "REF-IMP",
                "source_identifier": "SRC-IMP",
                "issuing_organization_name": "City of Example",
                "category": "Works",
                "estimated_value": "500.00",
                "currency": "EUR",
                "publication_date": "2026-03-01",
                "submission_deadline": "2026-03-15",
                "notice_status": "open",
                "source_url": "https://example.org/imported",
            }
        ]
    )
    response = auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source", "file_name": "notices.csv"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created_notices"] == 1
    assert body["updated_notices"] == 0
    assert body["job"]["file_name"] == "notices.csv"

    job_id = body["job"]["id"]
    detail = auth_client.get(f"{BASE}/imports/{job_id}").json()
    assert detail["total_rows"] == 1
    errors = auth_client.get(f"{BASE}/imports/{job_id}/errors", params={"severity": "error"}).json()
    assert errors == []

    jobs = auth_client.get(f"{BASE}/imports").json()
    assert jobs["total"] >= 1


def test_csv_repeat_import_updates_changed_fields_and_keeps_missing_values(auth_client):
    first = _csv_text(
        [
            {
                "title": "Repeat notice",
                "reference_number": "REF-R",
                "source_identifier": "SRC-R",
                "issuing_organization_name": "City of Example",
                "category": "Works",
                "description": "Original description",
                "estimated_value": "100.00",
                "currency": "EUR",
                "publication_date": "2026-01-01",
                "submission_deadline": "2026-02-01",
                "notice_status": "open",
                "location": "City",
                "source_url": "https://example.org/r",
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": first, "source_name": "CSV source"})

    notices = auth_client.get(f"{BASE}/notices", params={"q": "Repeat notice"}).json()["items"]
    notice_id = notices[0]["id"]
    before = auth_client.get(f"{BASE}/notices/{notice_id}").json()

    second = _csv_text(
        [
            {
                "title": "Repeat notice",
                "reference_number": "REF-R",
                "source_identifier": "SRC-R",
                "issuing_organization_name": "City of Example",
                "category": "",
                "description": "",
                "estimated_value": "",
                "currency": "",
                "publication_date": "2026-01-01",
                "submission_deadline": "2026-02-01",
                "notice_status": "closed",
                "location": "",
                "source_url": "https://example.org/r",
            }
        ]
    )
    response = auth_client.post(f"{BASE}/imports/csv", json={"csv_text": second, "source_name": "CSV source"})
    assert response.status_code == 201
    body = response.json()
    assert body["updated_notices"] == 1

    after = auth_client.get(f"{BASE}/notices/{notice_id}").json()
    assert after["notice_status"] == "closed"
    assert after["category"] == before["category"]
    assert after["description"] == before["description"]
    assert after["estimated_value"] == before["estimated_value"]
    assert after["location"] == before["location"]

    versions = auth_client.get(f"{BASE}/notices/{notice_id}/versions").json()
    assert versions["total"] == 2


def test_change_detection_creates_field_changed_events(auth_client):
    first = _csv_text(
        [
            {
                "title": "Changing notice",
                "reference_number": "REF-C",
                "source_identifier": "SRC-C",
                "notice_status": "open",
                "estimated_value": "100.00",
                "currency": "EUR",
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": first, "source_name": "CSV source"})
    notice_id = auth_client.get(f"{BASE}/notices", params={"q": "Changing notice"}).json()["items"][0]["id"]

    second = _csv_text(
        [
            {
                "title": "Changing notice",
                "reference_number": "REF-C",
                "source_identifier": "SRC-C",
                "notice_status": "awarded",
                "estimated_value": "150.00",
                "currency": "EUR",
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": second, "source_name": "CSV source"})

    events = auth_client.get(f"{BASE}/notices/{notice_id}/events").json()["items"]
    event_types = [event["event_type"] for event in events]
    assert "field_changed" in event_types
    changed_fields = {event["field_name"] for event in events if event["event_type"] == "field_changed"}
    assert "notice_status" in changed_fields
    assert "estimated_value" in changed_fields

    history = auth_client.get(f"{BASE}/notices/{notice_id}/history").json()
    assert len(history["versions"]) == 2
    assert len(history["events"]) >= 3


def test_date_only_deadline_stores_end_of_day_with_warning(auth_client):
    csv_text = _csv_text(
        [
            {
                "title": "Deadline notice",
                "reference_number": "REF-D",
                "source_identifier": "SRC-D",
                "submission_deadline": "2026-04-10",
            }
        ]
    )
    preview = auth_client.post(f"{BASE}/imports/csv/preview", json={"csv_text": csv_text, "source_name": "CSV source"}).json()
    assert any(issue["field"] == "submission_deadline" and issue["severity"] == "warning" for issue in preview["issues"] + [issue for row in preview["rows"] for issue in row["issues"]])

    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    notice = auth_client.get(f"{BASE}/notices", params={"q": "Deadline notice"}).json()["items"][0]
    detail = auth_client.get(f"{BASE}/notices/{notice['id']}").json()
    assert "23:59:59" in detail["submission_deadline"]


def test_csv_import_rejects_missing_title_column(auth_client):
    response = auth_client.post(
        f"{BASE}/imports/csv",
        json={"csv_text": "reference_number\nREF-X\n", "source_name": "CSV source"},
    )
    assert response.status_code == 422


def test_csv_import_rejects_too_many_rows(auth_client):
    rows = [{"title": f"Notice {index}"} for index in range(501)]
    csv_text = _csv_text(rows)
    response = auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    assert response.status_code == 422


def test_duplicate_source_key_is_not_imported_twice(auth_client):
    csv_text = _csv_text(
        [
            {"title": "Dup notice", "reference_number": "REF-DUP", "source_identifier": "SRC-DUP"},
            {"title": "Dup notice again", "reference_number": "REF-DUP", "source_identifier": "SRC-DUP"},
        ]
    )
    response = auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    assert response.status_code == 201
    body = response.json()
    assert body["created_notices"] == 1
    assert body["created_notices"] == 1


def test_match_review_confirms_and_rejects_and_is_final(auth_client, db_session: Session):
    db_session.add(User(email="reviewer@example.org", full_name="Test Reviewer"))
    db_session.commit()
    org = _create_org(auth_client, canonical_name="Matched Organization")
    csv_text = _csv_text(
        [
            {
                "title": "Matched notice",
                "reference_number": "REF-M",
                "source_identifier": "SRC-M",
                "issuing_organization_name": org["canonical_name"],
                "supplier_names": org["canonical_name"],
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    notice = auth_client.get(f"{BASE}/notices", params={"q": "Matched notice"}).json()["items"][0]
    detail = auth_client.get(f"{BASE}/notices/{notice['id']}").json()
    assert detail["pending_match_count"] >= 1
    link = next(link for link in detail["organization_links"] if link["match_status"] == "proposed")

    confirm = auth_client.post(
        f"{BASE}/notices/{notice['id']}/links/{link['id']}/review",
        json={"decision": "confirm", "review_notes": "Confirmed by test"},
    )
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["link"]["match_status"] == "confirmed"

    repeat = auth_client.post(
        f"{BASE}/notices/{notice['id']}/links/{link['id']}/review",
        json={"decision": "reject"},
    )
    assert repeat.status_code == 409

    events = auth_client.get(f"{BASE}/notices/{notice['id']}/events").json()["items"]
    assert any(event["event_type"] == "match_reviewed" for event in events)


def test_organization_linked_procurement_activity(auth_client):
    org = _create_org(auth_client, canonical_name="Linked Organization")
    auth_client.post(
        f"{BASE}/notices",
        json={
            "title": "Linked notice",
            "source_name": "Manual entry",
            "issuing_organization_id": org["id"],
            "issuing_organization_name": org["canonical_name"],
        },
    )
    response = auth_client.get(f"/api/v1/organizations/{org['id']}/procurement-notices")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "Linked notice"

    missing = auth_client.get(f"/api/v1/organizations/{MISSING_ID}/procurement-notices")
    assert missing.status_code == 404


def test_global_timeline_and_notice_timeline(auth_client):
    auth_client.post(f"{BASE}/notices", json={"title": "Timeline notice", "source_name": "Manual entry"})
    notice = auth_client.get(f"{BASE}/notices", params={"q": "Timeline notice"}).json()["items"][0]

    global_timeline = auth_client.get(f"{BASE}/timeline").json()
    assert global_timeline["total"] >= 1

    filtered = auth_client.get(f"{BASE}/timeline", params={"notice_id": notice["id"]}).json()
    assert filtered["total"] >= 1
    assert all(item["notice_id"] == notice["id"] for item in filtered["items"])

    organization_events = auth_client.get(f"{BASE}/notices/{notice['id']}/events").json()
    assert organization_events["total"] >= 1


def test_notice_detail_and_versions_for_missing_notice(auth_client):
    assert auth_client.get(f"{BASE}/notices/{MISSING_ID}").status_code == 404
    assert auth_client.get(f"{BASE}/notices/{MISSING_ID}/versions").status_code == 404
    assert auth_client.get(f"{BASE}/notices/{MISSING_ID}/history").status_code == 404
    assert auth_client.get(f"{BASE}/notices/{MISSING_ID}/events").status_code == 404


def test_manual_duplicate_source_key_returns_conflict(auth_client):
    payload = {
        "title": "Manual dup",
        "source_name": "Manual entry",
        "source_identifier": "MAN-DUP",
    }
    first = auth_client.post(f"{BASE}/notices", json=payload)
    assert first.status_code == 201
    second = auth_client.post(f"{BASE}/notices", json=payload)
    assert second.status_code == 409


def test_match_review_reject_path(auth_client, db_session: Session):
    db_session.add(User(email="reviewer2@example.org", full_name="Test Reviewer Two"))
    db_session.commit()
    org = _create_org(auth_client, canonical_name="Reject Organization")
    csv_text = _csv_text(
        [
            {
                "title": "Reject notice",
                "reference_number": "REF-REJ",
                "source_identifier": "SRC-REJ",
                "issuing_organization_name": org["canonical_name"],
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    notice = auth_client.get(f"{BASE}/notices", params={"q": "Reject notice"}).json()["items"][0]
    detail = auth_client.get(f"{BASE}/notices/{notice['id']}").json()
    link = next(link for link in detail["organization_links"] if link["match_status"] == "proposed")
    response = auth_client.post(
        f"{BASE}/notices/{notice['id']}/links/{link['id']}/review",
        json={"decision": "reject", "review_notes": "Rejected by test"},
    )
    assert response.status_code == 200
    assert response.json()["link"]["match_status"] == "rejected"


def test_match_review_rejects_another_users_id(auth_client, db_session: Session):
    other = User(email="other-reviewer@example.org", full_name="Other Reviewer")
    db_session.add(other)
    db_session.commit()
    org = _create_org(auth_client, canonical_name="Impersonation Match Organization")
    csv_text = _csv_text(
        [
            {
                "title": "Impersonation notice",
                "reference_number": "REF-IMP",
                "source_identifier": "SRC-IMP",
                "issuing_organization_name": org["canonical_name"],
            }
        ]
    )
    auth_client.post(f"{BASE}/imports/csv", json={"csv_text": csv_text, "source_name": "CSV source"})
    notice = auth_client.get(f"{BASE}/notices", params={"q": "Impersonation notice"}).json()["items"][0]
    detail = auth_client.get(f"{BASE}/notices/{notice['id']}").json()
    link = next(link for link in detail["organization_links"] if link["match_status"] == "proposed")

    response = auth_client.post(
        f"{BASE}/notices/{notice['id']}/links/{link['id']}/review",
        json={"decision": "confirm", "reviewer_id": str(other.id)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only record reviews as your own account."
    refreshed = auth_client.get(f"{BASE}/notices/{notice['id']}").json()
    same_link = next(item for item in refreshed["organization_links"] if item["id"] == link["id"])
    assert same_link["match_status"] == "proposed"
