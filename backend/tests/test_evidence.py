"""Evidence Explorer API tests.

The explorer is a read view over provenance records stored by M1-M6, so these
tests create organizations, source records, source documents and notices and
check search, filters, pagination, provenance and missing-information output.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import AliasType, OrganizationAlias
from tests.conftest import organization_workspace_id

BASE = "/api/v1/evidence"
ORG_BASE = "/api/v1/organizations"
PROCUREMENT_BASE = "/api/v1/procurement"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _create_org(auth_client, name: str, **overrides) -> dict:
    payload = {
        "canonical_name": name,
        "registration_identifier": f"EVID-{uuid.uuid4().hex[:10].upper()}",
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
    source_name: str = "Registry extract",
    source_type: SourceType = SourceType.REGISTRY,
    excerpt: str | None = "Stored excerpt for the evidence test.",
    source_url: str | None = None,
    external_reference: str | None = "EVID-REF-1",
    with_document: bool = True,
    extracted_fields: dict | None = None,
    name_suffix: str = "",
) -> tuple[SourceDocument | None, SourceRecord]:
    workspace_id = organization_workspace_id(db_session, organization_id)
    document = None
    if with_document:
        document = SourceDocument(
            workspace_id=workspace_id,
            title=f"Registry filing — Evidence {name_suffix}",
            source_name=source_name,
            document_type=DocumentType.REGISTRY_FILING,
            url=source_url,
            publication_date=date(2026, 2, 1),
            retrieved_at=datetime.now(timezone.utc) - timedelta(days=2),
        )
        db_session.add(document)
        db_session.flush()
    record = SourceRecord(
        workspace_id=workspace_id,
        organization_id=uuid.UUID(organization_id),
        source_document_id=document.id if document is not None else None,
        source_name=source_name,
        source_type=source_type,
        external_reference=external_reference,
        source_url=source_url,
        retrieved_at=datetime.now(timezone.utc) - timedelta(days=2),
        excerpt=excerpt,
        extracted_fields=extracted_fields,
    )
    db_session.add(record)
    db_session.commit()
    return document, record


def test_evidence_summary_empty_database(auth_client):
    response = auth_client.get(f"{BASE}/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["total_evidence"] == 0
    assert body["counts_by_type"]["source_records"] == 0
    assert body["counts_by_type"]["discrepancies"] == 0
    assert body["notes"]
    assert "verification status is not tracked" in " ".join(body["notes"]).lower()


def test_evidence_list_filters_search_and_pagination(auth_client, db_session: Session):
    org = _create_org(auth_client, "Pagination Evidence Org")
    other_org = _create_org(auth_client, "Other Evidence Org")
    _add_record(
        db_session,
        org["id"],
        source_name="Registry extract",
        external_reference="EVID-UNIQUE-ALPHA",
        excerpt="Alpha excerpt about harbour maintenance.",
        source_url="https://example.org/alpha",
        name_suffix="alpha",
    )
    _add_record(
        db_session,
        org["id"],
        source_name="Gazette",
        source_type=SourceType.GAZETTE,
        external_reference="EVID-UNIQUE-BETA",
        excerpt="Beta excerpt about bridge inspection.",
        name_suffix="beta",
    )
    _add_record(
        db_session,
        other_org["id"],
        source_name="Registry extract",
        external_reference="EVID-OTHER-GAMMA",
        excerpt="Gamma excerpt.",
        name_suffix="gamma",
    )
    alias = OrganizationAlias(
        workspace_id=organization_workspace_id(db_session, org["id"]),
        organization_id=uuid.UUID(org["id"]),
        alias="Pagination Evidence Org Trading",
        alias_type=AliasType.TRADING_NAME,
    )
    db_session.add(alias)
    db_session.commit()

    page_one = auth_client.get(BASE, params={"page": 1, "page_size": 2})
    assert page_one.status_code == 200
    first = page_one.json()
    assert first["total"] >= 6
    assert len(first["items"]) == 2
    assert first["pages"] >= 3
    assert first["has_next"] is True
    assert first["has_previous"] is False
    second_page = auth_client.get(BASE, params={"page": 2, "page_size": 2}).json()
    assert second_page["page"] == 2
    assert second_page["has_previous"] is True
    assert {item["id"] for item in first["items"]} != {item["id"] for item in second_page["items"]}

    by_type = auth_client.get(BASE, params={"evidence_type": "source_record", "page_size": 50}).json()
    assert by_type["total"] == 3
    assert all(item["evidence_type"] == "source_record" for item in by_type["items"])

    alias_items = auth_client.get(BASE, params={"evidence_type": "organization_alias", "page_size": 50}).json()
    assert any(item["id"] == f"organization_alias:{alias.id}" for item in alias_items["items"])

    documents = auth_client.get(BASE, params={"evidence_type": "source_document"}).json()
    assert documents["total"] == 3

    search = auth_client.get(BASE, params={"q": "EVID-UNIQUE-BETA"}).json()
    assert search["total"] == 1
    assert search["items"][0]["evidence_type"] == "source_record"
    assert search["items"][0]["source"]["external_reference"] == "EVID-UNIQUE-BETA"

    org_filter = auth_client.get(BASE, params={"organization_id": org["id"]}).json()
    assert org_filter["total"] >= 4
    assert all(item["organization"] and item["organization"]["id"] == org["id"] for item in org_filter["items"])

    source_type = auth_client.get(BASE, params={"evidence_type": "source_record", "source_type": "gazette"}).json()
    assert source_type["total"] == 1
    assert source_type["items"][0]["excerpt"] == "Beta excerpt about bridge inspection."

    future = (date.today() + timedelta(days=30)).isoformat()
    date_filtered = auth_client.get(BASE, params={"date_from": future}).json()
    assert date_filtered["total"] == 0

    no_findings = auth_client.get(BASE, params={"has_discrepancy": "false"}).json()
    assert no_findings["total"] >= 6
    with_findings = auth_client.get(BASE, params={"has_discrepancy": "true"}).json()
    assert with_findings["total"] == 0


def test_evidence_detail_provenance_and_missing_information(auth_client, db_session: Session):
    org = _create_org(auth_client, "Provenance Evidence Org")
    _document, full_record = _add_record(
        db_session,
        org["id"],
        excerpt="Full stored excerpt.",
        source_url="https://example.org/full",
        external_reference="EVID-FULL-1",
        name_suffix="full",
    )
    _document_s, sparse_record = _add_record(
        db_session,
        org["id"],
        source_name="Manual note",
        source_type=SourceType.MANUAL,
        excerpt=None,
        source_url=None,
        external_reference=None,
        with_document=False,
        name_suffix="sparse",
    )

    full = auth_client.get(f"{BASE}/source_record:{full_record.id}").json()
    assert full["content_available"] is True
    assert full["original_content"] == "Full stored excerpt."
    assert full["content_unavailable_reason"] is None
    assert full["source"]["source_url"] == "https://example.org/full"
    assert full["source"]["source_document_title"] == "Registry filing — Evidence full"
    assert full["organization"]["canonical_name"] == "Provenance Evidence Org"
    assert full["missing_information"] == []
    assert full["provenance_note"]
    assert any(item["id"] == f"source_record:{sparse_record.id}" for item in full["related_evidence"])

    sparse = auth_client.get(f"{BASE}/source_record:{sparse_record.id}").json()
    assert sparse["content_available"] is False
    assert sparse["original_content"] is None
    assert sparse["content_unavailable_reason"]
    assert sparse["source"]["source_url"] is None
    assert sparse["source"]["source_document_title"] is None
    assert "Source URL is not stored." in sparse["missing_information"]
    assert "No source excerpt is stored." in sparse["missing_information"]
    assert "No source document is linked." in sparse["missing_information"]
    assert "No external source identifier is stored." in sparse["missing_information"]

    document_detail = auth_client.get(f"{BASE}/source_document:{full['source']['source_document_id']}").json()
    assert document_detail["evidence_type"] == "source_document"
    assert document_detail["notice"] is None


def test_evidence_detail_for_notice_version_and_event(auth_client):
    org = _create_org(auth_client, "Notice Evidence Org")
    created = auth_client.post(
        f"{PROCUREMENT_BASE}/notices",
        json={
            "title": "Harbour dredging notice",
            "reference_number": "REF-EVID-1",
            "source_name": "Manual entry",
            "issuing_organization_id": org["id"],
            "issuing_organization_name": org["canonical_name"],
            "source_url": "https://example.org/notices/ref-evid-1",
            "notice_status": "open",
        },
    )
    assert created.status_code == 201, created.text
    notice = created.json()

    versions = auth_client.get(
        BASE, params={"evidence_type": "notice_version", "notice_id": notice["id"]}
    ).json()
    assert versions["total"] == 1
    version_item = versions["items"][0]
    version_detail = auth_client.get(f"{BASE}/{version_item['id']}").json()
    assert version_detail["notice"]["id"] == notice["id"]
    assert version_detail["notice"]["reference_number"] == "REF-EVID-1"
    assert len(version_detail["version_history"]) == 1
    assert version_detail["version_history"][0]["content_hash"]

    events = auth_client.get(BASE, params={"evidence_type": "notice_event", "notice_id": notice["id"]}).json()
    assert events["total"] >= 1
    event_detail = auth_client.get(f"{BASE}/{events['items'][0]['id']}").json()
    assert event_detail["evidence_type"] == "notice_event"
    assert event_detail["notice"]["id"] == notice["id"]


def test_evidence_links_to_discrepancies_after_detection(auth_client, db_session: Session):
    org = _create_org(auth_client, "Linked Finding Evidence Org")
    _doc_a, record_a = _add_record(
        db_session,
        org["id"],
        source_name="Registry extract",
        external_reference="EVID-CONFLICT-A",
        extracted_fields={"legal_name": "Linked Finding Evidence B.V."},
        name_suffix="a",
    )
    _doc_b, record_b = _add_record(
        db_session,
        org["id"],
        source_name="Official gazette",
        source_type=SourceType.GAZETTE,
        external_reference="EVID-CONFLICT-B",
        extracted_fields={"legal_name": "Linked Finding Evidence N.V."},
        name_suffix="b",
    )
    detection = auth_client.post("/api/v1/discrepancies/detect", json={"organization_id": org["id"]})
    assert detection.status_code == 200, detection.text
    assert detection.json()["created"] == 1

    linked = auth_client.get(BASE, params={"has_discrepancy": "true", "organization_id": org["id"]}).json()
    linked_ids = {item["id"] for item in linked["items"]}
    assert f"source_record:{record_a.id}" in linked_ids
    assert f"source_record:{record_b.id}" in linked_ids
    discrepancy_items = [
        item for item in linked["items"] if item["evidence_type"] == "discrepancy"
    ]
    assert len(discrepancy_items) == 1
    detail_id = discrepancy_items[0]["id"]

    record_detail = auth_client.get(f"{BASE}/source_record:{record_a.id}").json()
    assert len(record_detail["related_discrepancies"]) == 1
    assert record_detail["related_discrepancies"][0]["field_name"] == "legal_name"
    assert record_detail["related_discrepancies"][0]["status"] == "pending"

    discrepancy_detail = auth_client.get(f"{BASE}/{detail_id}").json()
    assert discrepancy_detail["evidence_type"] == "discrepancy"
    assert discrepancy_detail["has_discrepancy"] is True

    summary = auth_client.get(f"{BASE}/summary").json()
    assert summary["counts_by_type"]["discrepancies"] == 1
    assert summary["discrepancy_linked"] >= 3


def test_evidence_detail_errors_and_validation(auth_client, db_session: Session):
    org = _create_org(auth_client, "Error Evidence Org")
    _doc, record = _add_record(db_session, org["id"], name_suffix="err")

    for evidence_id in (
        f"source_record:{MISSING_ID}",
        f"source_document:{MISSING_ID}",
        f"organization_alias:{MISSING_ID}",
        f"relationship_evidence:{MISSING_ID}",
        f"notice_version:{MISSING_ID}",
        f"notice_event:{MISSING_ID}",
        f"discrepancy:{MISSING_ID}",
        "source_record:not-a-uuid",
        "unknown_type:1234",
        "no-colon-value",
    ):
        response = auth_client.get(f"{BASE}/{evidence_id}")
        assert response.status_code == 404, (evidence_id, response.text)

    assert auth_client.get(BASE, params={"evidence_type": "bogus"}).status_code == 422
    assert auth_client.get(BASE, params={"page": 0}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 1000}).status_code == 422
    assert auth_client.get(BASE, params={"organization_id": "not-a-uuid"}).status_code == 422
    assert auth_client.get(BASE, params={"date_from": "not-a-date"}).status_code == 422

    valid = auth_client.get(f"{BASE}/source_record:{record.id}")
    assert valid.status_code == 200
