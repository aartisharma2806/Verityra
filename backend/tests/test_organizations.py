"""Organization Intelligence API tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from tests.conftest import organization_workspace_id

BASE = "/api/v1/organizations"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _identifier() -> str:
    return f"TEST-{uuid.uuid4().hex[:10].upper()}"


def _create(auth_client, **overrides) -> dict:
    payload = {
        "canonical_name": "Test Organization",
        "registration_identifier": _identifier(),
        "identifier_type": "Test register",
        "country": "Netherlands",
        "sector": "Testing",
    }
    payload.update(overrides)
    response = auth_client.post(BASE, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- create


def test_create_organization_persists_record_and_audit_log(auth_client, db_session: Session):
    payload = {
        "canonical_name": "  Nordhaven Grid Services  ",
        "registration_identifier": "NO-TEST-1001",
        "identifier_type": "Organization number",
        "country": "Norway",
        "sector": "Energy infrastructure",
        "website": "https://nordhaven.example.org",
        "description": "Test record used by the API tests.",
        "aliases": [
            {"alias": "Nordhaven Grid", "alias_type": "abbreviation"},
            {"alias": "Nordhaven Grid Services AS", "alias_type": "legal_name"},
        ],
    }
    response = auth_client.post(BASE, json=payload)
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["canonical_name"] == "Nordhaven Grid Services"
    assert body["registration_identifier"] == "NO-TEST-1001"
    assert body["status"] == "active"
    assert body["alias_count"] == 2
    assert body["source_count"] == 0
    assert body["created_at"] and body["updated_at"]
    uuid.UUID(body["id"])

    organization_id = uuid.UUID(body["id"])
    audit = db_session.scalar(
        select(AuditLog).where(AuditLog.entity_id == organization_id, AuditLog.action == "organization.created")
    )
    assert audit is not None
    assert audit.entity_type == "organization"
    assert audit.details == {"canonical_name": "Nordhaven Grid Services", "alias_count": 2}

    detail = auth_client.get(f"{BASE}/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["canonical_name"] == "Nordhaven Grid Services"

    aliases = auth_client.get(f"{BASE}/{body['id']}/aliases")
    assert aliases.status_code == 200
    assert aliases.json()["total"] == 2
    assert [item["alias"] for item in aliases.json()["items"]] == [
        "Nordhaven Grid",
        "Nordhaven Grid Services AS",
    ]


def test_create_organization_rejects_duplicate_identifier_case_insensitively(auth_client):
    _create(auth_client, registration_identifier="NL-KVK-777001")
    response = auth_client.post(
        BASE,
        json={
            "canonical_name": "Duplicate Identifier Org",
            "registration_identifier": "nl-kvk-777001",
            "country": "Netherlands",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "An organization with this registration identifier already exists."


def test_create_organization_requires_name_and_country(auth_client):
    for payload in (
        {"canonical_name": "   ", "country": "France"},
        {"country": "France"},
        {"canonical_name": "No Country"},
    ):
        response = auth_client.post(BASE, json=payload)
        assert response.status_code == 422, payload


def test_create_organization_validates_fields(auth_client):
    invalid_payloads = [
        {"canonical_name": "Bad Website", "country": "France", "website": "ftp://example.org"},
        {"canonical_name": "Bad Website", "country": "France", "website": "not-a-url"},
        {"canonical_name": "Bad Status", "country": "France", "status": "archived"},
        {"canonical_name": "x" * 256, "country": "France"},
        {"canonical_name": "Country Too Long", "country": "y" * 101},
        {
            "canonical_name": "Duplicate Alias Payload",
            "country": "France",
            "aliases": [{"alias": "Same Name"}, {"alias": "same name"}],
        },
    ]
    for payload in invalid_payloads:
        response = auth_client.post(BASE, json=payload)
        assert response.status_code == 422, (payload, response.text)


# --------------------------------------------------------------------------- list


def test_list_organizations_paginates_and_sorts(auth_client):
    _create(auth_client, canonical_name="Gamma Works", country="Spain")
    _create(auth_client, canonical_name="Alpha Works", country="Spain")
    _create(auth_client, canonical_name="Beta Works", country="Spain")

    first_page = auth_client.get(BASE, params={"page_size": 2})
    assert first_page.status_code == 200
    body = first_page.json()
    assert body["total"] == 3
    assert body["pages"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 2
    assert body["has_next"] is True
    assert body["has_previous"] is False
    assert [item["canonical_name"] for item in body["items"]] == ["Alpha Works", "Beta Works"]

    second_page = auth_client.get(BASE, params={"page": 2, "page_size": 2}).json()
    assert [item["canonical_name"] for item in second_page["items"]] == ["Gamma Works"]
    assert second_page["has_next"] is False
    assert second_page["has_previous"] is True

    descending = auth_client.get(BASE, params={"order": "desc"}).json()
    assert [item["canonical_name"] for item in descending["items"]] == [
        "Gamma Works",
        "Beta Works",
        "Alpha Works",
    ]


def test_list_organizations_filters(auth_client):
    _create(auth_client, canonical_name="Filter One", country="Germany", sector="Analytics", status="active")
    _create(auth_client, canonical_name="Filter Two", country="Germany", sector="Transport", status="under_review")
    _create(auth_client, canonical_name="Filter Three", country="France", sector="Analytics", status="inactive")

    germany = auth_client.get(BASE, params={"country": "germany"}).json()
    assert germany["total"] == 2

    analytics = auth_client.get(BASE, params={"sector": "Analytics", "country": "France"}).json()
    assert [item["canonical_name"] for item in analytics["items"]] == ["Filter Three"]

    under_review = auth_client.get(BASE, params={"status": "under_review"}).json()
    assert [item["canonical_name"] for item in under_review["items"]] == ["Filter Two"]

    invalid_status = auth_client.get(BASE, params={"status": "archived"})
    assert invalid_status.status_code == 422


def test_list_organizations_validates_pagination(auth_client):
    assert auth_client.get(BASE, params={"page": 0}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 0}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 101}).status_code == 422


# --------------------------------------------------------------------------- search


def test_search_matches_name_alias_identifier_country_and_sector(auth_client):
    _create(
        auth_client,
        canonical_name="Meridian Municipal Services",
        registration_identifier="NL-KVK-551234",
        country="Netherlands",
        sector="Municipal services",
        aliases=[{"alias": "Meridian Civic Group", "alias_type": "trading_name"}],
    )
    _create(
        auth_client,
        canonical_name="Oakhollow Analytics",
        registration_identifier="DE-HRB-998877",
        country="Germany",
        sector="Data and analytics",
    )

    by_name = auth_client.get(f"{BASE}/search", params={"q": "meridian"}).json()
    assert by_name["total"] == 1
    assert by_name["items"][0]["matched_on"] == "name"
    assert by_name["items"][0]["matched_alias"] is None

    by_alias = auth_client.get(f"{BASE}/search", params={"q": "civic group"}).json()
    assert by_alias["total"] == 1
    assert by_alias["items"][0]["matched_on"] == "alias"
    assert by_alias["items"][0]["matched_alias"] == "Meridian Civic Group"
    assert by_alias["items"][0]["canonical_name"] == "Meridian Municipal Services"

    by_identifier = auth_client.get(f"{BASE}/search", params={"q": "dehrb998877"}).json()
    assert by_identifier["total"] == 1
    assert by_identifier["items"][0]["canonical_name"] == "Oakhollow Analytics"
    assert by_identifier["items"][0]["matched_on"] == "identifier"

    by_country = auth_client.get(f"{BASE}/search", params={"q": "netherlands"}).json()
    assert [item["canonical_name"] for item in by_country["items"]] == ["Meridian Municipal Services"]
    assert by_country["items"][0]["matched_on"] == "country"

    by_sector = auth_client.get(f"{BASE}/search", params={"q": "transport"}).json()
    assert by_sector["total"] == 0

    by_two_tokens = auth_client.get(f"{BASE}/search", params={"q": "oakhollow germany"}).json()
    assert by_two_tokens["total"] == 1


def test_search_ranks_name_prefix_before_other_matches(auth_client):
    _create(auth_client, canonical_name="Bramble Analytics", country="Ireland", sector="Analytics")
    _create(auth_client, canonical_name="Vantage Group", country="Ireland", sector="Analytics", aliases=[{"alias": "Bramble Analytics Holdings"}])
    _create(auth_client, canonical_name="Cedar Works", country="Ireland", sector="Analytics")

    results = auth_client.get(f"{BASE}/search", params={"q": "bramble"}).json()
    names = [item["canonical_name"] for item in results["items"]]
    assert names[0] == "Bramble Analytics"
    assert "Vantage Group" in names


def test_search_filters_and_pagination(auth_client):
    for index in range(3):
        _create(auth_client, canonical_name=f"Searchable Org {index}", country="Norway", status="active")
    _create(auth_client, canonical_name="Searchable Other", country="Sweden", status="active")

    norway = auth_client.get(f"{BASE}/search", params={"q": "searchable", "country": "Norway"}).json()
    assert norway["total"] == 3

    page = auth_client.get(f"{BASE}/search", params={"q": "searchable", "page_size": 2}).json()
    assert len(page["items"]) == 2
    assert page["total"] == 4
    assert page["has_next"] is True


def test_search_requires_query_and_escapes_wildcards(auth_client):
    _create(auth_client, canonical_name="Escape Check Org")
    assert auth_client.get(f"{BASE}/search").status_code == 422
    assert auth_client.get(f"{BASE}/search", params={"q": "   "}).status_code == 422

    for wildcard in ("%", "_", "%%", "Escape%Org"):
        response = auth_client.get(f"{BASE}/search", params={"q": wildcard})
        assert response.status_code == 200
        assert response.json()["total"] == 0, wildcard

    assert auth_client.get(f"{BASE}/search", params={"q": "nothing-matches-this"}).json() == {
        "items": [],
        "page": 1,
        "page_size": 20,
        "total": 0,
        "pages": 0,
        "has_next": False,
        "has_previous": False,
    }


# --------------------------------------------------------------------------- detail


def test_get_organization_detail_and_errors(auth_client):
    created = _create(auth_client, canonical_name="Detail Check Org", aliases=[{"alias": "Detail Check"}])

    detail = auth_client.get(f"{BASE}/{created['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["canonical_name"] == "Detail Check Org"
    assert body["alias_count"] == 1
    assert body["source_count"] == 0

    missing = auth_client.get(f"{BASE}/{MISSING_ID}")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Organization not found"

    invalid_uuid = auth_client.get(f"{BASE}/not-a-uuid")
    assert invalid_uuid.status_code == 422


# --------------------------------------------------------------------------- update


def test_update_organization_partial_fields_and_audit(auth_client, db_session: Session):
    created = _create(
        auth_client,
        canonical_name="Before Update",
        country="Belgium",
        sector="Old sector",
        website="https://before.example.org",
    )

    response = auth_client.patch(
        f"{BASE}/{created['id']}",
        json={"canonical_name": "After Update", "sector": "New sector", "website": None},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["canonical_name"] == "After Update"
    assert body["sector"] == "New sector"
    assert body["website"] is None
    assert body["country"] == "Belgium"
    assert body["updated_at"] >= created["updated_at"]

    organization_id = uuid.UUID(created["id"])
    audit = db_session.scalar(
        select(AuditLog).where(AuditLog.entity_id == organization_id, AuditLog.action == "organization.updated")
    )
    assert audit is not None
    changed = audit.details["changed_fields"]
    assert set(changed) == {"canonical_name", "sector", "website"}
    assert changed["canonical_name"] == {"from": "Before Update", "to": "After Update"}
    assert changed["website"] == {"from": "https://before.example.org", "to": None}

    detail = auth_client.get(f"{BASE}/{created['id']}").json()
    assert detail["canonical_name"] == "After Update"


def test_update_organization_validation_and_errors(auth_client):
    first = _create(auth_client, registration_identifier="REG-FIRST-01")
    second = _create(auth_client, registration_identifier="REG-SECOND-02")

    assert auth_client.patch(f"{BASE}/{first['id']}", json={}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"canonical_name": None}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"canonical_name": "  "}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"country": None}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"status": None}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"status": "archived"}).status_code == 422
    assert auth_client.patch(f"{BASE}/{first['id']}", json={"website": "javascript:alert(1)"}).status_code == 422

    conflict = auth_client.patch(f"{BASE}/{first['id']}", json={"registration_identifier": "reg-second-02"})
    assert conflict.status_code == 409

    missing = auth_client.patch(f"{BASE}/{MISSING_ID}", json={"canonical_name": "No Such Org"})
    assert missing.status_code == 404

    assert auth_client.patch(f"{BASE}/not-a-uuid", json={"canonical_name": "Bad Id"}).status_code == 422
    assert auth_client.get(f"{BASE}/{second['id']}").json()["registration_identifier"] == "REG-SECOND-02"


def test_update_organization_can_clear_optional_fields_and_change_status(auth_client):
    created = _create(
        auth_client,
        sector="Temporary sector",
        identifier_type="Temporary register",
        description="Temporary description",
        aliases=[{"alias": "Temp Alias"}],
    )
    response = auth_client.patch(
        f"{BASE}/{created['id']}",
        json={
            "registration_identifier": None,
            "identifier_type": None,
            "sector": None,
            "description": None,
            "status": "under_review",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["registration_identifier"] is None
    assert body["identifier_type"] is None
    assert body["sector"] is None
    assert body["description"] is None
    assert body["status"] == "under_review"
    assert body["alias_count"] == 1


# --------------------------------------------------------------------------- aliases


def test_list_aliases_errors(auth_client):
    assert auth_client.get(f"{BASE}/{MISSING_ID}/aliases").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid/aliases").status_code == 422


# --------------------------------------------------------------------------- source records


def _add_source_records(db_session: Session, organization_id: str) -> None:
    org_id = uuid.UUID(organization_id)
    workspace_id = organization_workspace_id(db_session, organization_id)
    document = SourceDocument(
        workspace_id=workspace_id,
        title="Registry filing 2026",
        source_name="Test Registry",
        document_type=DocumentType.REGISTRY_FILING,
        url="https://registry.example.org/filings/1",
        publication_date=datetime(2026, 1, 15, tzinfo=timezone.utc).date(),
        retrieved_at=datetime(2026, 1, 16, 9, 30, tzinfo=timezone.utc),
    )
    db_session.add(document)
    db_session.flush()
    db_session.add_all(
        [
            SourceRecord(
                workspace_id=workspace_id,
                organization_id=org_id,
                source_document_id=document.id,
                source_name="Test Registry",
                source_type=SourceType.REGISTRY,
                external_reference="FILING-001",
                source_url="https://registry.example.org/filings/1",
                retrieved_at=datetime(2026, 1, 16, 9, 30, tzinfo=timezone.utc),
                excerpt="Registration details for the test organization.",
            ),
            SourceRecord(
                workspace_id=workspace_id,
                organization_id=org_id,
                source_name="Procurement notices portal",
                source_type=SourceType.PROCUREMENT,
                external_reference="NOTICE-2026-7",
                retrieved_at=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                excerpt="Notice reference for the test organization.",
            ),
        ]
    )
    db_session.commit()


def test_list_source_records_with_pagination_and_filter(auth_client, db_session: Session):
    created = _create(auth_client, canonical_name="Sourced Organization")
    _add_source_records(db_session, created["id"])

    response = auth_client.get(f"{BASE}/{created['id']}/source-records")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["pages"] == 1
    assert body["has_next"] is False
    sources = {item["source_name"] for item in body["items"]}
    assert sources == {"Test Registry", "Procurement notices portal"}

    registry_item = next(item for item in body["items"] if item["source_type"] == "registry")
    assert registry_item["source_url"] == "https://registry.example.org/filings/1"
    assert registry_item["excerpt"] == "Registration details for the test organization."
    assert registry_item["source_document"]["title"] == "Registry filing 2026"
    assert registry_item["source_document"]["url"] == "https://registry.example.org/filings/1"

    filtered = auth_client.get(f"{BASE}/{created['id']}/source-records", params={"source_type": "procurement"}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["external_reference"] == "NOTICE-2026-7"
    assert filtered["items"][0]["source_url"] is None
    assert filtered["items"][0]["source_document"] is None

    paged = auth_client.get(f"{BASE}/{created['id']}/source-records", params={"page_size": 1}).json()
    assert len(paged["items"]) == 1
    assert paged["pages"] == 2
    assert paged["has_next"] is True

    invalid_type = auth_client.get(f"{BASE}/{created['id']}/source-records", params={"source_type": "rumour"})
    assert invalid_type.status_code == 422


def test_list_source_records_for_missing_organization(auth_client):
    assert auth_client.get(f"{BASE}/{MISSING_ID}/source-records").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid/source-records").status_code == 422


def test_organization_detail_reports_counts(auth_client, db_session: Session):
    created = _create(auth_client, canonical_name="Count Check Org", aliases=[{"alias": "Count Alias"}])
    _add_source_records(db_session, created["id"])

    body = auth_client.get(f"{BASE}/{created['id']}").json()
    assert body["alias_count"] == 1
    assert body["source_count"] == 2

    listing = auth_client.get(BASE).json()
    item = next(entry for entry in listing["items"] if entry["id"] == created["id"])
    assert item["alias_count"] == 1
    assert item["source_count"] == 2


def test_audit_logs_are_appended_for_create_and_update(auth_client, db_session: Session):
    created = _create(auth_client, canonical_name="Audit Count Org")
    auth_client.patch(f"{BASE}/{created['id']}", json={"sector": "Audit sector"})
    org_id = uuid.UUID(created["id"])
    total = db_session.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.entity_id == org_id))
    assert total == 2
