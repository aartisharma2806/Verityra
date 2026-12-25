"""Deterministic discrepancy detection and human review workflow tests."""

from __future__ import annotations

import csv
import io
import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.discrepancy import (
    DiscrepancyEvidence,
    DiscrepancyRecord,
    DiscrepancyReview,
)
from app.models.evidence import SourceRecord, SourceType
from app.models.user import User
from tests.conftest import organization_workspace_id

BASE = "/api/v1/discrepancies"
ORG_BASE = "/api/v1/organizations"
PROCUREMENT_BASE = "/api/v1/procurement"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _create_org(auth_client, name: str, **overrides) -> dict:
    payload = {
        "canonical_name": name,
        "registration_identifier": f"DISC-{uuid.uuid4().hex[:10].upper()}",
        "country": "Netherlands",
        "sector": "Testing",
    }
    payload.update(overrides)
    response = auth_client.post(ORG_BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _add_record(
    db_session: Session,
    organization_id: str,
    *,
    source_name: str,
    source_type: SourceType = SourceType.REGISTRY,
    extracted_fields: dict | None,
    excerpt: str = "Sample record for demonstration only. Not from a real source.",
    source_url: str | None = None,
    external_reference: str | None = None,
) -> SourceRecord:
    record = SourceRecord(
        workspace_id=organization_workspace_id(db_session, organization_id),
        organization_id=uuid.UUID(organization_id),
        source_name=source_name,
        source_type=source_type,
        external_reference=external_reference or f"REF-{uuid.uuid4().hex[:8]}",
        source_url=source_url,
        excerpt=excerpt,
        extracted_fields=extracted_fields,
    )
    db_session.add(record)
    db_session.commit()
    return record


def _create_reviewer(db_session: Session) -> User:
    user = User(email=f"reviewer-{uuid.uuid4().hex[:8]}@example.org", full_name="Review Ops")
    db_session.add(user)
    db_session.commit()
    return user


def _accounting_org(auth_client, db_session: Session, *, name: str) -> tuple[dict, dict[str, SourceRecord]]:
    org = _create_org(auth_client, name)
    first = _add_record(
        db_session,
        org["id"],
        source_name="Registry extract",
        external_reference="DISC-A-1",
        extracted_fields={
            "legal_name": f"{name} B.V.",
            "registration_identifier": "NL-KVK-11111111",
            "address": "12 Meridiaanweg, Rotterdam",
            "website": "https://example.org/accounting",
        },
    )
    second = _add_record(
        db_session,
        org["id"],
        source_name="Official gazette",
        source_type=SourceType.GAZETTE,
        external_reference="DISC-B-1",
        extracted_fields={
            "legal_name": f"{name} N.V.",
            "registration_identifier": "NL-KVK-22222222",
            "address": "14 Meridiaanweg, Rotterdam",
            "website": "https://example.net/accounting",
        },
    )
    return org, {"a": first, "b": second}


def _detect(auth_client, **params):
    response = auth_client.post(f"{BASE}/detect", json=params or None)
    assert response.status_code == 200, response.text
    return response.json()


def _csv_text(rows: list[dict]) -> str:
    headers = [
        "title",
        "reference_number",
        "source_identifier",
        "issuing_organization_name",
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


def test_detection_empty_database(auth_client):
    result = _detect(auth_client)
    assert result["created"] == 0
    assert result["unchanged"] == 0
    assert result["rules"]
    assert result["notes"]
    assert any("not a confirmed fact" in note.lower() for note in result["notes"])
    assert auth_client.get(f"{BASE}/summary").json()["counts"]["total"] == 0


def test_detection_creates_explainable_findings_with_side_by_side_evidence(auth_client, db_session: Session):
    org, records = _accounting_org(auth_client, db_session, name="Explainable Comparison Org")
    result = _detect(auth_client, organization_id=org["id"])
    assert result["scanned_organizations"] == 1
    assert result["created"] == 4
    assert result["findings_by_category"] == {
        "organization_name_inconsistency": 1,
        "organization_identifier_conflict": 1,
        "organization_address_inconsistency": 1,
        "organization_website_inconsistency": 1,
    }

    listing = auth_client.get(BASE, params={"organization_id": org["id"], "page_size": 50}).json()
    assert listing["total"] == 4
    fields = {item["field_name"]: item for item in listing["items"]}
    assert set(fields) == {"legal_name", "registration_identifier", "address", "website"}
    assert fields["registration_identifier"]["severity"] == "high"
    assert fields["address"]["severity"] == "medium"
    assert fields["legal_name"]["severity"] == "low"

    finding = auth_client.get(f"{BASE}/{fields['legal_name']['id']}").json()
    assert finding["status"] == "pending"
    assert finding["rule_version"] == "rules_v1"
    assert finding["detection_reason"]
    assert "does not decide which value is correct" in finding["detection_reason"]
    assert "fraud" not in finding["detection_reason"].lower()
    assert "probability" not in finding["detection_reason"].lower()
    assert finding["status_note"]
    assert finding["allowed_actions"] == ["investigate", "confirm", "reject", "defer", "note"]

    sides = {item["side"]: item for item in finding["evidence"]}
    assert set(sides) == {"a", "b"}
    assert sides["a"]["value_text"].endswith("B.V.")
    assert sides["b"]["value_text"].endswith("N.V.")
    assert sides["a"]["source_record_id"] == str(records["a"].id)
    assert sides["b"]["source_record_id"] == str(records["b"].id)
    assert sides["a"]["source_name"] == "Registry extract"
    assert sides["a"]["excerpt"] == "Sample record for demonstration only. Not from a real source."
    assert sides["a"]["retrieved_at"] is None
    assert sides["a"]["source_url"] is None

    summary = auth_client.get(f"{BASE}/summary").json()
    assert summary["counts"]["total"] == 4
    assert summary["counts"]["pending"] == 4
    assert summary["by_severity"] == {"high": 1, "medium": 1, "low": 2}

    audit_rows = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "discrepancies.detected")
    ).all()
    assert len(audit_rows) == 1


def test_normalized_equal_values_do_not_create_findings(auth_client, db_session: Session):
    org = _create_org(auth_client, "Normalized Comparison Org")
    _add_record(
        db_session,
        org["id"],
        source_name="Registry extract",
        extracted_fields={"registration_identifier": "AB-123.45", "legal_name": "Normal Co B.V."},
    )
    _add_record(
        db_session,
        org["id"],
        source_name="Gazette",
        source_type=SourceType.GAZETTE,
        extracted_fields={"registration_identifier": "ab 123 45", "legal_name": "normal co bv"},
    )
    result = _detect(auth_client, organization_id=org["id"])
    assert result["created"] == 0


def test_repeated_detection_keeps_findings_and_increments_detection_count(auth_client, db_session: Session):
    org, _records = _accounting_org(auth_client, db_session, name="Repeat Detection Org")
    first = _detect(auth_client, organization_id=org["id"])
    assert first["created"] == 4
    second = _detect(auth_client, organization_id=org["id"])
    assert second["created"] == 0
    assert second["unchanged"] == 4
    assert second["superseded"] == 0
    assert second["updated"] == 0
    assert db_session.scalar(select(func.count()).select_from(DiscrepancyRecord)) == 4
    assert db_session.scalar(select(func.count()).select_from(DiscrepancyEvidence)) == 8

    listing = auth_client.get(BASE, params={"organization_id": org["id"]}).json()
    assert all(item["detection_count"] == 2 for item in listing["items"])
    assert all(item["first_detected_at"] <= item["last_detected_at"] for item in listing["items"])


def test_changed_value_supersedes_old_finding_and_blocks_old_review(auth_client, db_session: Session):
    _create_reviewer(db_session)
    org = _create_org(auth_client, "Supersede Org")
    first = _add_record(
        db_session,
        org["id"],
        source_name="Registry extract",
        extracted_fields={"legal_name": "Supersede Org B.V."},
    )
    _add_record(
        db_session,
        org["id"],
        source_name="Gazette",
        source_type=SourceType.GAZETTE,
        extracted_fields={"legal_name": "Supersede Org N.V."},
    )
    _detect(auth_client, organization_id=org["id"])
    old = auth_client.get(BASE, params={"organization_id": org["id"]}).json()["items"][0]

    first.extracted_fields = {"legal_name": "Supersede Org Holdings B.V."}
    db_session.commit()
    result = _detect(auth_client, organization_id=org["id"])
    assert result["created"] == 0
    assert result["superseded"] == 1

    active = auth_client.get(BASE, params={"organization_id": org["id"]}).json()
    assert active["total"] == 1
    new_id = active["items"][0]["id"]
    assert new_id != old["id"]

    old_detail = auth_client.get(f"{BASE}/{old['id']}").json()
    assert old_detail["superseded_by_id"] == new_id
    assert old_detail["superseded_by"] == new_id

    review_old = auth_client.post(f"{BASE}/{old['id']}/investigate", json={"review_notes": "Too late"})
    assert review_old.status_code == 409
    assert "superseded" in review_old.json()["detail"].lower()

    all_rows = auth_client.get(BASE, params={"organization_id": org["id"], "include_superseded": "true"}).json()
    assert all_rows["total"] == 2
    assert auth_client.get(f"{BASE}/summary").json()["superseded"] == 1


def test_review_workflow_transitions_history_and_audit(auth_client, db_session: Session):
    current_user = auth_client.get("/api/v1/auth/me").json()
    org, _records = _accounting_org(auth_client, db_session, name="Workflow Org")
    _detect(auth_client, organization_id=org["id"])
    finding = auth_client.get(BASE, params={"organization_id": org["id"], "category": "organization_name_inconsistency"}).json()["items"][0]
    finding_id = finding["id"]

    investigate = auth_client.post(
        f"{BASE}/{finding_id}/investigate",
        json={"review_notes": "Checking the registry filing."},
    )
    assert investigate.status_code == 200, investigate.text
    body = investigate.json()
    assert body["status"] == "investigating"
    assert body["review_history"][0]["decision"] == "investigate"
    assert body["review_history"][0]["from_status"] == "pending"
    assert body["review_history"][0]["to_status"] == "investigating"
    assert body["review_history"][0]["reviewer_id"] == current_user["id"]
    assert body["review_history"][0]["reviewer_name"] == current_user["full_name"]
    assert body["review_history"][0]["review_notes"] == "Checking the registry filing."
    assert "resolve" not in body["allowed_actions"]
    assert "confirm" in body["allowed_actions"]

    duplicate = auth_client.post(f"{BASE}/{finding_id}/investigate", json={"review_notes": "Again"})
    assert duplicate.status_code == 409

    confirm = auth_client.post(f"{BASE}/{finding_id}/confirm", json={"review_notes": "Values differ."})
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["status"] == "confirmed"
    assert set(confirm.json()["allowed_actions"]) == {"resolve", "note"}

    reject_after_confirm = auth_client.post(f"{BASE}/{finding_id}/reject")
    assert reject_after_confirm.status_code == 409

    resolve = auth_client.post(f"{BASE}/{finding_id}/resolve", json={"review_notes": "Source corrected."})
    assert resolve.status_code == 200, resolve.text
    resolved = resolve.json()
    assert resolved["status"] == "resolved"
    assert resolved["allowed_actions"] == ["note"]
    assert [entry["decision"] for entry in resolved["review_history"]] == [
        "resolve",
        "confirm",
        "investigate",
    ]

    repeat = auth_client.post(f"{BASE}/{finding_id}/resolve", json={"review_notes": "Again"})
    assert repeat.status_code == 409

    note = auth_client.post(f"{BASE}/{finding_id}/notes", json={"review_notes": "Kept for the audit record."})
    assert note.status_code == 200, note.text
    assert note.json()["status"] == "resolved"
    assert note.json()["review_history"][0]["decision"] == "note"
    assert note.json()["review_history"][0]["from_status"] == "resolved"
    assert note.json()["review_history"][0]["to_status"] == "resolved"

    history = auth_client.get(f"{BASE}/{finding_id}/history").json()
    assert len(history) == 4
    assert history[0]["decision"] == "note"
    assert history[-1]["decision"] == "investigate"

    stored_reviews = db_session.scalar(
        select(func.count())
        .select_from(DiscrepancyReview)
        .where(DiscrepancyReview.discrepancy_id == uuid.UUID(finding_id))
    )
    assert stored_reviews == 4
    actions = {
        row.action
        for row in db_session.scalars(
            select(AuditLog).where(AuditLog.entity_id == uuid.UUID(finding_id))
        ).all()
    }
    assert {
        "discrepancy.investigate",
        "discrepancy.confirm",
        "discrepancy.resolve",
        "discrepancy.note",
    } <= actions


def test_reject_and_defer_paths(auth_client, db_session: Session):
    _create_reviewer(db_session)
    org, _records = _accounting_org(auth_client, db_session, name="Reject Defer Org")
    _detect(auth_client, organization_id=org["id"])
    items = auth_client.get(BASE, params={"organization_id": org["id"]}).json()["items"]
    reject_id = next(item["id"] for item in items if item["field_name"] == "address")
    defer_id = next(item["id"] for item in items if item["field_name"] == "website")

    rejected = auth_client.post(f"{BASE}/{reject_id}/reject", json={"review_notes": "Known formatting difference."})
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert auth_client.post(f"{BASE}/{reject_id}/investigate").status_code == 409
    assert auth_client.post(f"{BASE}/{reject_id}/confirm").status_code == 409
    assert auth_client.post(f"{BASE}/{reject_id}/reject").status_code == 409
    assert auth_client.post(f"{BASE}/{reject_id}/notes", json={"review_notes": "Archived."}).status_code == 200

    deferred = auth_client.post(f"{BASE}/{defer_id}/defer", json={"review_notes": "Waiting for a reply."})
    assert deferred.status_code == 200, deferred.text
    assert deferred.json()["status"] == "deferred"
    assert set(deferred.json()["allowed_actions"]) == {"investigate", "confirm", "reject", "note"}
    investigating = auth_client.post(f"{BASE}/{defer_id}/investigate", json={"review_notes": "Reopened."})
    assert investigating.status_code == 200
    assert investigating.json()["status"] == "investigating"
    confirmed = auth_client.post(f"{BASE}/{defer_id}/confirm", json={"review_notes": "Confirmed."})
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    summary = auth_client.get(f"{BASE}/summary").json()["counts"]
    assert summary["rejected"] == 1
    assert summary["confirmed"] == 1
    assert summary["pending"] == 2


def test_procurement_field_change_detection_and_duplicate_prevention(auth_client, db_session: Session):
    first_csv = _csv_text(
        [
            {
                "title": "Discrepancy change notice",
                "reference_number": "DISC-REF-1",
                "source_identifier": "DISC-SRC-1",
                "notice_status": "open",
                "estimated_value": "100.00",
                "currency": "EUR",
            }
        ]
    )
    auth_client.post(f"{PROCUREMENT_BASE}/imports/csv", json={"csv_text": first_csv, "source_name": "CSV source"})
    notice = auth_client.get(f"{PROCUREMENT_BASE}/notices", params={"q": "Discrepancy change notice"}).json()["items"][0]

    second_csv = _csv_text(
        [
            {
                "title": "Discrepancy change notice",
                "reference_number": "DISC-REF-1",
                "source_identifier": "DISC-SRC-1",
                "notice_status": "awarded",
                "estimated_value": "150.00",
                "currency": "EUR",
            }
        ]
    )
    auth_client.post(f"{PROCUREMENT_BASE}/imports/csv", json={"csv_text": second_csv, "source_name": "CSV source"})

    result = _detect(auth_client, notice_id=notice["id"])
    assert result["scanned_notices"] == 1
    assert result["findings_by_category"].get("procurement_field_change", 0) >= 2
    created = result["created"]

    findings = auth_client.get(BASE, params={"notice_id": notice["id"], "category": "procurement_field_change"}).json()
    assert findings["total"] == created
    changed_fields = {item["field_name"] for item in findings["items"]}
    assert {"estimated_value", "notice_status"} <= changed_fields

    estimated = next(item for item in findings["items"] if item["field_name"] == "estimated_value")
    detail = auth_client.get(f"{BASE}/{estimated['id']}").json()
    assert detail["notice"]["id"] == notice["id"]
    assert detail["entity_type"] == "procurement_notice"
    assert detail["organization"] is None
    assert detail["severity"] == "high"
    assert "stored versions" in detail["detection_reason"]
    sides = {item["side"]: item for item in detail["evidence"]}
    assert sides["a"]["value_text"] == "100.00"
    assert sides["b"]["value_text"] == "150.00"
    assert sides["a"]["notice_version_id"] is not None
    assert sides["b"]["notice_version_id"] is not None
    assert sides["a"]["notice_version_id"] != sides["b"]["notice_version_id"]

    repeat = _detect(auth_client, notice_id=notice["id"])
    assert repeat["created"] == 0
    assert repeat["unchanged"] == created

    notice_filter = auth_client.get(BASE, params={"notice_id": notice["id"]}).json()
    assert all(item["notice"]["id"] == notice["id"] for item in notice_filter["items"])


def test_list_filters_search_sort_and_pagination(auth_client, db_session: Session):
    org, _records = _accounting_org(auth_client, db_session, name="Filter Findings Org")
    _detect(auth_client, organization_id=org["id"])
    items = auth_client.get(BASE, params={"organization_id": org["id"]}).json()["items"]

    by_category = auth_client.get(
        BASE, params={"organization_id": org["id"], "category": "organization_identifier_conflict"}
    ).json()
    assert by_category["total"] == 1
    assert by_category["items"][0]["field_name"] == "registration_identifier"

    by_severity = auth_client.get(BASE, params={"organization_id": org["id"], "severity": "high"}).json()
    assert by_severity["total"] == 1

    by_status = auth_client.get(BASE, params={"organization_id": org["id"], "status": "pending"}).json()
    assert by_status["total"] == 4
    assert auth_client.get(BASE, params={"organization_id": org["id"], "status": "resolved"}).json()["total"] == 0

    search = auth_client.get(BASE, params={"q": "registration", "organization_id": org["id"]}).json()
    assert search["total"] >= 1

    search_org = auth_client.get(BASE, params={"q": "Filter Findings Org"}).json()
    assert search_org["total"] == 4

    sorted_asc = auth_client.get(
        BASE, params={"organization_id": org["id"], "sort": "severity", "order": "asc"}
    ).json()
    severities = [item["severity"] for item in sorted_asc["items"]]
    assert severities == sorted(severities)

    page_one = auth_client.get(BASE, params={"organization_id": org["id"], "page": 1, "page_size": 2}).json()
    page_two = auth_client.get(BASE, params={"organization_id": org["id"], "page": 2, "page_size": 2}).json()
    assert page_one["pages"] == 2
    assert page_one["has_next"] is True
    assert page_two["has_previous"] is True
    assert len(page_one["items"]) == 2
    assert len(page_two["items"]) == 2
    assert {item["id"] for item in page_one["items"]}.isdisjoint(
        {item["id"] for item in page_two["items"]}
    )

    summary = auth_client.get(f"{BASE}/summary").json()
    assert summary["counts"]["total"] == 4
    assert summary["by_category"]["organization_address_inconsistency"] == 1
    assert len(items) == 4


def test_discrepancy_validation_and_errors(auth_client, db_session: Session):
    _create_reviewer(db_session)
    org, _records = _accounting_org(auth_client, db_session, name="Validation Findings Org")
    _detect(auth_client, organization_id=org["id"])
    finding_id = auth_client.get(BASE, params={"organization_id": org["id"]}).json()["items"][0]["id"]

    assert auth_client.get(f"{BASE}/{MISSING_ID}").status_code == 404
    assert auth_client.get(f"{BASE}/{MISSING_ID}/history").status_code == 404
    assert auth_client.post(f"{BASE}/{MISSING_ID}/confirm").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid").status_code == 422
    assert auth_client.post(f"{BASE}/detect", json={"organization_id": "not-a-uuid"}).status_code == 422
    assert auth_client.post(f"{BASE}/{finding_id}/confirm", json={"review_notes": "x" * 4001}).status_code == 422
    assert auth_client.post(f"{BASE}/{finding_id}/confirm", json={"review_notes": "  "}).status_code == 200

    unknown_reviewer = auth_client.post(
        f"{BASE}/{finding_id}/notes",
        json={"review_notes": "Unknown reviewer", "reviewer_id": MISSING_ID},
    )
    assert unknown_reviewer.status_code == 403
    assert auth_client.post(f"{BASE}/{org['id']}/confirm").status_code == 404
    assert auth_client.get(BASE, params={"sort": "bogus"}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 0}).status_code == 422


def test_review_rejects_another_users_id(auth_client, db_session: Session):
    other = _create_reviewer(db_session)
    org, _records = _accounting_org(auth_client, db_session, name="Impersonation Org")
    _detect(auth_client, organization_id=org["id"])
    finding_id = auth_client.get(BASE, params={"organization_id": org["id"]}).json()["items"][0]["id"]

    response = auth_client.post(
        f"{BASE}/{finding_id}/confirm",
        json={"review_notes": "Attempted impersonation.", "reviewer_id": str(other.id)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only record reviews as your own account."
    detail = auth_client.get(f"{BASE}/{finding_id}").json()
    assert detail["status"] == "pending"
    assert detail["review_history"] == []
