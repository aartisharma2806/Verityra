"""Relationship Intelligence Graph API tests: evidence, review workflow, graph data."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import Organization
from app.models.relationship import (
    Relationship,
    RelationshipEvidence,
    RelationshipReview,
    RelationshipStatus,
    RelationshipType,
)
from app.models.user import User
from tests.conftest import organization_workspace_id

BASE = "/api/v1/relationships"
ORGS = "/api/v1/organizations"
MISSING_ID = "00000000-0000-0000-0000-000000000000"
RETRIEVED_AT = datetime(2026, 2, 3, 9, 15, tzinfo=timezone.utc)


def _identifier() -> str:
    return f"TEST-REL-{uuid.uuid4().hex[:8].upper()}"


def _create_org(auth_client, name: str, **overrides) -> dict:
    payload = {
        "canonical_name": name,
        "registration_identifier": _identifier(),
        "identifier_type": "Test register",
        "country": "Norway",
    }
    payload.update(overrides)
    response = auth_client.post(ORGS, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _source_record(
    db_session: Session,
    organization_id: str,
    *,
    source_name: str = "Test Registry (demo)",
    excerpt: str | None = "Sample registry extract for relationship tests.",
    source_url: str | None = None,
    retrieved_at: datetime | None = RETRIEVED_AT,
    with_document: bool = True,
    document_url: str | None = None,
) -> SourceRecord:
    workspace_id = organization_workspace_id(db_session, organization_id)
    document_id = None
    if with_document:
        document = SourceDocument(
            workspace_id=workspace_id,
            title="Registry filing for relationship test",
            source_name=f"{source_name} document",
            document_type=DocumentType.REGISTRY_FILING,
            url=document_url,
            retrieved_at=retrieved_at,
        )
        db_session.add(document)
        db_session.flush()
        document_id = document.id
    record = SourceRecord(
        workspace_id=workspace_id,
        organization_id=uuid.UUID(organization_id),
        source_document_id=document_id,
        source_name=source_name,
        source_type=SourceType.REGISTRY,
        external_reference="TEST-EVIDENCE-001",
        source_url=source_url,
        retrieved_at=retrieved_at,
        excerpt=excerpt,
    )
    db_session.add(record)
    db_session.commit()
    return record


def _create_reviewer(db_session: Session, full_name: str = "Rita Reviewer") -> User:
    user = User(email=f"{uuid.uuid4().hex}@reviewer.test.invalid", full_name=full_name)
    db_session.add(user)
    db_session.commit()
    return user


def _evidence(record: SourceRecord, claim: str = "The filing states the two organizations share an address.", **overrides) -> dict:
    payload = {
        "source_record_id": str(record.id),
        "claim_supported": claim,
    }
    payload.update(overrides)
    return payload


def _create_relationship(
    auth_client,
    source_id: str,
    target_id: str,
    relationship_type: str,
    records: list[SourceRecord],
    *,
    description: str = "Documented link used by the relationship API tests.",
    extra_evidence: list[dict] | None = None,
):
    evidence = [_evidence(record) for record in records]
    if extra_evidence:
        evidence.extend(extra_evidence)
    return auth_client.post(
        BASE,
        json={
            "source_organization_id": source_id,
            "target_organization_id": target_id,
            "relationship_type": relationship_type,
            "description": description,
            "evidence": evidence,
        },
    )


# --------------------------------------------------------------------------- relationship types


def test_relationship_types_endpoint_lists_initial_types_and_cautions(auth_client):
    response = auth_client.get(f"{BASE}/types")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    values = [item["value"] for item in items]
    assert values == [
        "parent_organization",
        "subsidiary",
        "ownership",
        "director_leadership",
        "shared_address",
        "procurement_supplier",
        "other",
    ]
    by_value = {item["value"]: item for item in items}
    assert by_value["shared_address"]["directed"] is False
    assert by_value["ownership"]["directed"] is True
    assert by_value["parent_organization"]["directed"] is True
    for value in ("shared_address", "procurement_supplier"):
        caution = by_value[value]["caution"].lower()
        assert "ownership" in caution and "control" in caution
    for item in items:
        assert item["label"]
        assert item["description"]


# --------------------------------------------------------------------------- creation and evidence


def test_create_proposed_relationship_with_defaulted_evidence_and_audit(auth_client, db_session: Session):
    source = _create_org(auth_client, "Nordhaven Grid Services")
    target = _create_org(auth_client, "Aurora Billing Cooperative")
    record = _source_record(
        db_session,
        source["id"],
        source_url="https://registry.example.test/filing/101",
        excerpt="  Registry filing names Aurora Billing Cooperative as a parent.  ",
    )

    response = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": target["id"],
            "relationship_type": "parent_organization",
            "description":  "  Parent   link recorded in the 2026 filing.  ",
            "evidence": [{"source_record_id": str(record.id), "claim_supported": "  Parent organization link.  "}],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["status"] == "proposed"
    assert body["relationship_type"] == "parent_organization"
    assert body["directed"] is True
    assert body["description"] == "Parent link recorded in the 2026 filing."
    assert body["source_organization"]["id"] == source["id"]
    assert body["target_organization"]["id"] == target["id"]
    assert body["source_organization"]["canonical_name"] == "Nordhaven Grid Services"
    assert body["evidence_count"] == 1
    assert body["allowed_actions"] == ["submit_for_review", "verify", "reject"]
    assert "prove control" in body["type_caution"]
    assert body["review_history"] == []

    evidence = body["evidence"][0]
    assert evidence["source_record_id"] == str(record.id)
    assert evidence["source_document_id"] is not None
    assert evidence["source_document_title"] == "Registry filing for relationship test"
    assert evidence["source_name"] == "Test Registry (demo)"
    assert evidence["external_reference"] == "TEST-EVIDENCE-001"
    assert evidence["evidence_excerpt"] == "Registry filing names Aurora Billing Cooperative as a parent."
    assert evidence["source_url"] == "https://registry.example.test/filing/101"
    assert evidence["claim_supported"] == "Parent organization link."
    assert evidence["retrieved_at"].startswith("2026-02-03T09:15:00")

    relationship_id = uuid.UUID(body["id"])
    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == relationship_id,
            AuditLog.action == "relationship.created",
        )
    )
    assert audit is not None
    assert audit.entity_type == "relationship"
    assert audit.details["evidence_count"] == 1
    assert audit.details["status"] == "proposed"
    assert audit.details["relationship_type"] == "parent_organization"
    assert audit.details["evidence_source_record_ids"] == [str(record.id)]

    stored = db_session.scalar(select(Relationship).where(Relationship.id == relationship_id))
    assert stored is not None
    assert stored.status == RelationshipStatus.PROPOSED


def test_create_accepts_explicit_excerpt_url_and_retrieval_time(auth_client, db_session: Session):
    source = _create_org(auth_client, "Explicit Evidence Source")
    target = _create_org(auth_client, "Explicit Evidence Target")
    record = _source_record(db_session, source["id"], excerpt="Stored excerpt.", source_url=None)
    explicit_time = "2026-03-04T12:00:00+00:00"

    response = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": target["id"],
            "relationship_type": "ownership",
            "description": "Recorded minority stake.",
            "evidence": [
                {
                    "source_record_id": str(record.id),
                    "evidence_excerpt": "The filing records a 25 percent ownership interest.",
                    "source_url": "https://registry.example.test/filing/202",
                    "retrieved_at": explicit_time,
                    "claim_supported": "Ownership interest of 25 percent.",
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    evidence = response.json()["evidence"][0]
    assert evidence["evidence_excerpt"] == "The filing records a 25 percent ownership interest."
    assert evidence["source_url"] == "https://registry.example.test/filing/202"
    assert datetime.fromisoformat(evidence["retrieved_at"]) == datetime(
        2026, 3, 4, 12, 0, tzinfo=timezone.utc
    )


def test_create_never_invents_source_url_or_document(auth_client, db_session: Session):
    source = _create_org(auth_client, "No Document Source")
    target = _create_org(auth_client, "No Document Target")
    record = _source_record(
        db_session,
        source["id"],
        source_url=None,
        with_document=False,
        document_url=None,
    )
    response = _create_relationship(auth_client, source["id"], target["id"], "other", [record])
    assert response.status_code == 201, response.text
    evidence = response.json()["evidence"][0]
    assert evidence["source_document_id"] is None
    assert evidence["source_document_title"] is None
    assert evidence["source_url"] is None
    assert evidence["evidence_excerpt"] == "Sample registry extract for relationship tests."


def test_create_rejects_invalid_organization_ids_and_self_links(auth_client, db_session: Session):
    source = _create_org(auth_client, "Validation Source Org")
    target = _create_org(auth_client, "Validation Target Org")
    record = _source_record(db_session, source["id"])
    evidence = [_evidence(record)]

    missing_source = auth_client.post(
        BASE,
        json={
            "source_organization_id": MISSING_ID,
            "target_organization_id": target["id"],
            "relationship_type": "ownership",
            "description": "Missing source.",
            "evidence": evidence,
        },
    )
    assert missing_source.status_code == 404
    assert "Source organization not found" in missing_source.json()["detail"]

    missing_target = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": MISSING_ID,
            "relationship_type": "ownership",
            "description": "Missing target.",
            "evidence": evidence,
        },
    )
    assert missing_target.status_code == 404
    assert "Target organization not found" in missing_target.json()["detail"]

    self_link = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": source["id"],
            "relationship_type": "ownership",
            "description": "Self link.",
            "evidence": evidence,
        },
    )
    assert self_link.status_code == 422

    malformed = auth_client.post(
        BASE,
        json={
            "source_organization_id": "not-a-uuid",
            "target_organization_id": target["id"],
            "relationship_type": "ownership",
            "description": "Malformed id.",
            "evidence": evidence,
        },
    )
    assert malformed.status_code == 422


def test_create_validates_payload_fields(auth_client, db_session: Session):
    source = _create_org(auth_client, "Payload Source Org")
    target = _create_org(auth_client, "Payload Target Org")
    record = _source_record(db_session, source["id"])
    base = {
        "source_organization_id": source["id"],
        "target_organization_id": target["id"],
        "relationship_type": "ownership",
        "description": "Valid description.",
        "evidence": [_evidence(record)],
    }
    invalid_variants = [
        {**base, "relationship_type": "franchise"},
        {**base, "description": "   "},
        {**base, "description": "x" * 2001},
        {**base, "evidence": []},
        {**base, "evidence": [_evidence(record), _evidence(record)]},
        {**base, "evidence": [{"source_record_id": str(record.id), "claim_supported": " "}]},
        {**base, "evidence": [{"source_record_id": str(record.id)}]},
        {**base, "evidence": [{"source_record_id": str(record.id), "claim_supported": "Claim", "source_url": "ftp://example.test/file"}]},
        {**base, "evidence": [{"source_record_id": "not-a-uuid", "claim_supported": "Claim"}]},
    ]
    for payload in invalid_variants:
        response = auth_client.post(BASE, json=payload)
        assert response.status_code == 422, (payload, response.text)

    assert auth_client.get(BASE, params={"status": "archived"}).status_code == 422
    assert auth_client.get(BASE, params={"relationship_type": "franchise"}).status_code == 422
    assert auth_client.get(f"{BASE}/{MISSING_ID}").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid").status_code == 422
    assert auth_client.get(f"{BASE}/{MISSING_ID}/reviews").status_code == 404


def test_create_rejects_missing_unrelated_or_emptily_excerpted_source_record(auth_client, db_session: Session):
    source = _create_org(auth_client, "Evidence Scope Source")
    target = _create_org(auth_client, "Evidence Scope Target")
    third = _create_org(auth_client, "Evidence Scope Third Party")
    third_record = _source_record(db_session, third["id"])

    unrelated = _create_relationship(auth_client, source["id"], target["id"], "ownership", [third_record])
    assert unrelated.status_code == 422
    assert "source or target organization" in unrelated.json()["detail"]

    missing_record = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": target["id"],
            "relationship_type": "ownership",
            "description": "Missing record.",
            "evidence": [
                {"source_record_id": MISSING_ID, "evidence_excerpt": "Excerpt", "claim_supported": "Claim"}
            ],
        },
    )
    assert missing_record.status_code == 404
    assert "Source record not found" in missing_record.json()["detail"]

    empty_record = _source_record(db_session, source["id"], excerpt=None)
    no_excerpt = _create_relationship(auth_client, source["id"], target["id"], "ownership", [empty_record])
    assert no_excerpt.status_code == 422
    assert "evidence excerpt is required" in no_excerpt.json()["detail"]

    # The failed attempts did not leave partial rows behind.
    assert auth_client.get(BASE).json()["total"] == 0
    assert db_session.scalar(select(func.count()).select_from(Relationship)) == 0
    assert db_session.scalar(select(func.count()).select_from(RelationshipEvidence)) == 0


# --------------------------------------------------------------------------- duplicates and constraints


def test_duplicate_relationship_prevention(auth_client, db_session: Session):
    source = _create_org(auth_client, "Duplicate Guard Source")
    target = _create_org(auth_client, "Duplicate Guard Target")
    record = _source_record(db_session, source["id"])

    first = _create_relationship(auth_client, source["id"], target["id"], "ownership", [record])
    assert first.status_code == 201, first.text

    duplicate = _create_relationship(auth_client, source["id"], target["id"], "ownership", [record])
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]

    # A different relationship type between the same organizations is allowed.
    other_type = _create_relationship(auth_client, source["id"], target["id"], "procurement_supplier", [record])
    assert other_type.status_code == 201, other_type.text

    # A reversed directed relationship is a separate record.
    reversed_directed = _create_relationship(auth_client, target["id"], source["id"], "ownership", [record])
    assert reversed_directed.status_code == 201, reversed_directed.text

    # Shared addresses are symmetric: the pair is stored in a fixed order.
    first_shared = _create_relationship(auth_client, target["id"], source["id"], "shared_address", [record])
    assert first_shared.status_code == 201, first_shared.text
    shared_body = first_shared.json()
    assert shared_body["directed"] is False
    assert str(shared_body["source_organization"]["id"]) < str(shared_body["target_organization"]["id"])

    reversed_shared = _create_relationship(auth_client, source["id"], target["id"], "shared_address", [record])
    assert reversed_shared.status_code == 409

    stored_relationships = db_session.scalars(select(Relationship)).all()
    assert len(stored_relationships) == 4
    shared_rows = [row for row in stored_relationships if row.relationship_type == RelationshipType.SHARED_ADDRESS]
    assert len(shared_rows) == 1
    assert str(shared_rows[0].source_organization_id) < str(shared_rows[0].target_organization_id)


def test_database_constraints_block_duplicates_self_links_and_reversed_shared_addresses(
    auth_client, db_session: Session
):
    source = _create_org(auth_client, "Constraint Source Org")
    target = _create_org(auth_client, "Constraint Target Org")
    source_id = uuid.UUID(source["id"])
    target_id = uuid.UUID(target["id"])
    low_id, high_id = (source_id, target_id) if str(source_id) < str(target_id) else (target_id, source_id)

    workspace_id = auth_client.workspace_id
    db_session.add(
        Relationship(
            workspace_id=workspace_id,
            source_organization_id=source_id,
            target_organization_id=target_id,
            relationship_type=RelationshipType.OWNERSHIP,
            description="First row.",
        )
    )
    db_session.commit()

    def _expect_integrity_error(new_row: Relationship) -> None:
        db_session.add(new_row)
        try:
            db_session.commit()
            raise AssertionError("Constraint should have rejected this row")
        except IntegrityError:
            db_session.rollback()

    _expect_integrity_error(
        Relationship(
            workspace_id=workspace_id,
            source_organization_id=source_id,
            target_organization_id=target_id,
            relationship_type=RelationshipType.OWNERSHIP,
            description="Duplicate row.",
        )
    )
    _expect_integrity_error(
        Relationship(
            workspace_id=workspace_id,
            source_organization_id=source_id,
            target_organization_id=source_id,
            relationship_type=RelationshipType.OWNERSHIP,
            description="Self link row.",
        )
    )
    _expect_integrity_error(
        Relationship(
            workspace_id=workspace_id,
            source_organization_id=high_id,
            target_organization_id=low_id,
            relationship_type=RelationshipType.SHARED_ADDRESS,
            description="Reversed shared address row.",
        )
    )


# --------------------------------------------------------------------------- evidence attachment


def test_add_evidence_attachment_duplicate_and_status_rules(auth_client, db_session: Session):
    source = _create_org(auth_client, "Add Evidence Source")
    target = _create_org(auth_client, "Add Evidence Target")
    record_one = _source_record(db_session, source["id"], excerpt="First excerpt.")
    record_two = _source_record(
        db_session,
        target["id"],
        excerpt="Second excerpt.",
        source_url="https://registry.example.test/filing/303",
        source_name="Awards Register (demo)",
    )

    created = _create_relationship(auth_client, source["id"], target["id"], "procurement_supplier", [record_one])
    assert created.status_code == 201, created.text
    relationship_id = created.json()["id"]

    added = auth_client.post(
        f"{BASE}/{relationship_id}/evidence",
        json={"source_record_id": str(record_two.id), "claim_supported": "Award notice names the supplier."},
    )
    assert added.status_code == 201, added.text
    body = added.json()
    assert body["evidence_count"] == 2
    assert [item["evidence_excerpt"] for item in body["evidence"]] == ["First excerpt.", "Second excerpt."]
    second = body["evidence"][1]
    assert second["source_url"] == "https://registry.example.test/filing/303"
    assert second["source_document_id"] is not None
    assert "ownership" in body["type_caution"].lower()

    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == uuid.UUID(relationship_id),
            AuditLog.action == "relationship.evidence_added",
        )
    )
    assert audit is not None
    assert audit.details["source_record_id"] == str(record_two.id)
    assert audit.details["claim_supported"] == "Award notice names the supplier."
    assert audit.details["has_source_url"] is True

    duplicate = auth_client.post(
        f"{BASE}/{relationship_id}/evidence",
        json={"source_record_id": str(record_two.id), "claim_supported": "Repeated evidence."},
    )
    assert duplicate.status_code == 409
    assert "already attached" in duplicate.json()["detail"]

    missing = auth_client.post(
        f"{BASE}/{relationship_id}/evidence",
        json={"source_record_id": MISSING_ID, "claim_supported": "Missing record."},
    )
    assert missing.status_code == 404

    third = _create_org(auth_client, "Unrelated Evidence Org")
    unrelated_record = _source_record(db_session, third["id"])
    unrelated = auth_client.post(
        f"{BASE}/{relationship_id}/evidence",
        json={"source_record_id": str(unrelated_record.id), "claim_supported": "Unrelated record."},
    )
    assert unrelated.status_code == 422

    # Evidence cannot be added after a final decision.
    verified = auth_client.post(f"{BASE}/{relationship_id}/verify", json={})
    assert verified.status_code == 200, verified.text
    after_final = auth_client.post(
        f"{BASE}/{relationship_id}/evidence",
        json={"source_record_id": str(record_one.id), "claim_supported": "Late evidence."},
    )
    # record_one is already attached; even an unattached record is blocked by status.
    assert after_final.status_code == 409

    fourth = _create_org(auth_client, "Late Evidence Org")
    late_source = _create_org(auth_client, "Late Evidence Source")
    late_target = _create_org(auth_client, "Late Evidence Target")
    late_record = _source_record(db_session, late_source["id"])
    rejected = _create_relationship(auth_client, late_source["id"], late_target["id"], "other", [late_record])
    rejected_id = rejected.json()["id"]
    rejected_decision = auth_client.post(f"{BASE}/{rejected_id}/reject", json={})
    assert rejected_decision.status_code == 200
    second_record = _source_record(db_session, late_target["id"])
    late = auth_client.post(
        f"{BASE}/{rejected_id}/evidence",
        json={"source_record_id": str(second_record.id), "claim_supported": "Late evidence."},
    )
    assert late.status_code == 409
    assert "only be added while the relationship is proposed" in late.json()["detail"]
    assert fourth["id"]


# --------------------------------------------------------------------------- missing evidence and verification


def test_missing_evidence_blocks_creation_and_verification(auth_client, db_session: Session):
    source = _create_org(auth_client, "No Evidence Source")
    target = _create_org(auth_client, "No Evidence Target")
    missing_evidence = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": target["id"],
            "relationship_type": "ownership",
            "description": "No evidence attached.",
            "evidence": [],
        },
    )
    assert missing_evidence.status_code == 422

    # Even a row inserted without evidence (for example by an old import) cannot be verified
    # and must never report itself as verified.
    bare = Relationship(
        workspace_id=auth_client.workspace_id,
        source_organization_id=uuid.UUID(source["id"]),
        target_organization_id=uuid.UUID(target["id"]),
        relationship_type=RelationshipType.OWNERSHIP,
        description="Imported row without evidence.",
    )
    db_session.add(bare)
    db_session.commit()

    response = auth_client.post(f"{BASE}/{bare.id}/verify", json={})
    assert response.status_code == 409
    assert response.json()["detail"] == "A relationship cannot be verified without supporting evidence."

    detail = auth_client.get(f"{BASE}/{bare.id}").json()
    assert detail["status"] == "proposed"
    assert detail["evidence"] == []
    assert detail["evidence_count"] == 0
    verified = auth_client.get(BASE, params={"status": "verified"}).json()
    assert verified["total"] == 0
    graph_verified = auth_client.get(f"{BASE}/graph", params={"status": "verified"}).json()
    assert graph_verified["edges"] == []
    assert graph_verified["nodes"] == []

    # A create request cannot smuggle in a verified status.
    record = _source_record(db_session, source["id"])
    smuggled = auth_client.post(
        BASE,
        json={
            "source_organization_id": source["id"],
            "target_organization_id": target["id"],
            "relationship_type": "parent_organization",
            "description": "Smuggled status attempt.",
            "status": "verified",
            "evidence": [_evidence(record)],
        },
    )
    assert smuggled.status_code == 201, smuggled.text
    assert smuggled.json()["status"] == "proposed"


# --------------------------------------------------------------------------- review workflow


def test_submit_verify_reject_workflow_history_and_audit(auth_client, db_session: Session):
    current_user = auth_client.get("/api/v1/auth/me").json()
    source = _create_org(auth_client, "Workflow Source Org")
    target = _create_org(auth_client, "Workflow Target Org")
    record = _source_record(db_session, source["id"])
    created = _create_relationship(auth_client, source["id"], target["id"], "ownership", [record])
    assert created.status_code == 201, created.text
    relationship_id = created.json()["id"]

    submitted = auth_client.post(
        f"{BASE}/{relationship_id}/submit",
        json={"review_notes": "  Ready for verification.  "},
    )
    assert submitted.status_code == 200, submitted.text
    submitted_body = submitted.json()
    assert submitted_body["status"] == "proposed"
    assert submitted_body["allowed_actions"] == ["submit_for_review", "verify", "reject"]
    assert submitted_body["review_history"][0]["decision"] == "submit_for_review"
    assert submitted_body["review_history"][0]["review_notes"] == "Ready for verification."
    assert submitted_body["review_history"][0]["reviewer_id"] == current_user["id"]
    assert submitted_body["review_history"][0]["reviewer_name"] == current_user["full_name"]

    verified = auth_client.post(
        f"{BASE}/{relationship_id}/verify",
        json={
            "review_notes": "Registry confirms the ownership interest.",
        },
    )
    assert verified.status_code == 200, verified.text
    body = verified.json()
    assert body["status"] == "verified"
    assert body["allowed_actions"] == []
    assert [review["decision"] for review in body["review_history"]] == ["verify", "submit_for_review"]
    assert body["review_history"][0]["review_notes"] == "Registry confirms the ownership interest."
    assert body["review_history"][0]["reviewer_id"] == current_user["id"]
    assert body["review_history"][0]["created_at"]

    history = auth_client.get(f"{BASE}/{relationship_id}/reviews").json()
    assert history["total"] == 2
    assert [item["decision"] for item in history["items"]] == ["verify", "submit_for_review"]

    for action in ("submit", "verify", "reject"):
        conflict = auth_client.post(f"{BASE}/{relationship_id}/{action}", json={})
        assert conflict.status_code == 409, action
        assert "already verified" in conflict.json()["detail"]
    assert auth_client.get(f"{BASE}/{relationship_id}/reviews").json()["total"] == 2

    stored_audits = {
        audit.action: audit
        for audit in db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity_id == uuid.UUID(relationship_id),
                AuditLog.actor_user_id == uuid.UUID(current_user["id"]),
            )
        ).all()
    }
    assert "relationship.submitted_for_review" in stored_audits
    assert "relationship.verified" in stored_audits
    submitted_audit = stored_audits["relationship.submitted_for_review"]
    assert submitted_audit.details["decision"] == "submit_for_review"
    assert submitted_audit.details["status_to"] == "proposed"
    verified_audit = stored_audits["relationship.verified"]
    assert verified_audit.details["decision"] == "verify"
    assert verified_audit.details["status_from"] == "proposed"
    assert verified_audit.details["status_to"] == "verified"
    assert verified_audit.details["evidence_count"] == 1
    assert verified_audit.details["review_notes"] == "Registry confirms the ownership interest."

    # Rejected relationships keep their history and stay final.
    other_record = _source_record(db_session, target["id"])
    second = _create_relationship(auth_client, target["id"], source["id"], "ownership", [other_record])
    assert second.status_code == 201, second.text
    second_id = second.json()["id"]
    rejected = auth_client.post(
        f"{BASE}/{second_id}/reject",
        json={
            "review_notes": "Filing refers to a different company with a similar name.",
        },
    )
    assert rejected.status_code == 200, rejected.text
    rejected_body = rejected.json()
    assert rejected_body["status"] == "rejected"
    assert rejected_body["allowed_actions"] == []
    assert rejected_body["review_history"][0]["decision"] == "reject"
    assert rejected_body["review_history"][0]["reviewer_name"] == current_user["full_name"]
    assert auth_client.post(f"{BASE}/{second_id}/verify", json={}).status_code == 409
    assert auth_client.post(f"{BASE}/{second_id}/submit", json={}).status_code == 409
    rejection_audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.entity_id == uuid.UUID(second_id),
            AuditLog.action == "relationship.rejected",
        )
    )
    assert rejection_audit is not None
    assert rejection_audit.details["status_to"] == "rejected"
    assert rejection_audit.actor_user_id == uuid.UUID(current_user["id"])

    stored_review_count = db_session.scalar(
        select(func.count())
        .select_from(RelationshipReview)
        .where(RelationshipReview.relationship_id == uuid.UUID(relationship_id))
    )
    assert stored_review_count == 2


def test_review_validation_missing_reviewer_and_inactive_reviewer(auth_client, db_session: Session):
    source = _create_org(auth_client, "Reviewer Validation Source")
    target = _create_org(auth_client, "Reviewer Validation Target")
    record = _source_record(db_session, source["id"])
    created = _create_relationship(auth_client, source["id"], target["id"], "director_leadership", [record])
    relationship_id = created.json()["id"]

    assert auth_client.post(f"{BASE}/{MISSING_ID}/verify", json={}).status_code == 404
    assert auth_client.post(f"{BASE}/not-a-uuid/verify", json={}).status_code == 422
    assert auth_client.post(f"{BASE}/{relationship_id}/verify", json={"review_notes": "x" * 2001}).status_code == 422
    assert auth_client.post(f"{BASE}/{relationship_id}/verify", json={"reviewer_id": "not-a-uuid"}).status_code == 422
    assert auth_client.post(f"{BASE}/{relationship_id}/verify", json={"reviewer_id": MISSING_ID}).status_code == 403

    assert auth_client.get(f"{BASE}/{relationship_id}").json()["status"] == "proposed"
    assert auth_client.get(f"{BASE}/{relationship_id}").json()["review_history"] == []

    inactive = User(
        email=f"{uuid.uuid4().hex}@inactive.test.invalid",
        full_name="Inactive Reviewer",
        is_active=False,
    )
    db_session.add(inactive)
    db_session.commit()
    blocked = auth_client.post(f"{BASE}/{relationship_id}/verify", json={"reviewer_id": str(inactive.id)})
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "You can only record reviews as your own account."

    accepted = auth_client.post(f"{BASE}/{relationship_id}/verify", json={})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["review_history"][0]["review_notes"] is None

    # Without an explicit reviewer_id, the authenticated user is recorded.
    second_target = _create_org(auth_client, "Reviewer Default Target")
    second_record = _source_record(db_session, source["id"])
    second = _create_relationship(
        auth_client, source["id"], second_target["id"], "ownership", [second_record]
    )
    second_id = second.json()["id"]
    defaulted = auth_client.post(f"{BASE}/{second_id}/verify", json={})
    assert defaulted.status_code == 200, defaulted.text
    current_user = auth_client.get("/api/v1/auth/me").json()
    assert defaulted.json()["review_history"][0]["reviewer_id"] == current_user["id"]


def test_relationship_review_rejects_another_users_id(auth_client, db_session: Session):
    other = _create_reviewer(db_session)
    source = _create_org(auth_client, "Impersonation Source")
    target = _create_org(auth_client, "Impersonation Target")
    record = _source_record(db_session, source["id"])
    created = _create_relationship(auth_client, source["id"], target["id"], "ownership", [record])
    relationship_id = created.json()["id"]

    response = auth_client.post(
        f"{BASE}/{relationship_id}/verify",
        json={"review_notes": "Attempted impersonation.", "reviewer_id": str(other.id)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only record reviews as your own account."
    detail = auth_client.get(f"{BASE}/{relationship_id}").json()
    assert detail["status"] == "proposed"
    assert detail["review_history"] == []


# --------------------------------------------------------------------------- listing, detail, organization views


def test_list_detail_organization_relationships_summary_and_pagination(auth_client, db_session: Session):
    first = _create_org(auth_client, "Alpha Relationship Org")
    second = _create_org(auth_client, "Beta Relationship Org")
    third = _create_org(auth_client, "Gamma Relationship Org")
    record_first = _source_record(db_session, first["id"])
    record_second = _source_record(db_session, second["id"])
    record_third = _source_record(db_session, third["id"])

    one = _create_relationship(auth_client, first["id"], second["id"], "ownership", [record_first])
    two = _create_relationship(auth_client, second["id"], third["id"], "shared_address", [record_second])
    three = _create_relationship(auth_client, first["id"], third["id"], "subsidiary", [record_third])
    assert one.status_code == two.status_code == three.status_code == 201

    listing = auth_client.get(BASE).json()
    assert listing["total"] == 3
    assert len(listing["items"]) == 3
    assert listing["items"][0]["evidence_count"] == 1

    page_one = auth_client.get(BASE, params={"page_size": 2}).json()
    assert page_one["total"] == 3
    assert page_one["pages"] == 2
    assert page_one["page_size"] == 2
    assert len(page_one["items"]) == 2
    assert page_one["has_next"] is True
    page_two = auth_client.get(BASE, params={"page": 2, "page_size": 2}).json()
    assert len(page_two["items"]) == 1
    assert page_two["has_previous"] is True
    assert listing["items"][0]["id"] == page_one["items"][0]["id"]
    assert page_two["items"][0]["id"] == listing["items"][-1]["id"]
    assert auth_client.get(BASE, params={"page": 0}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 101}).status_code == 422

    by_status = auth_client.get(BASE, params={"status": "proposed"}).json()
    assert by_status["total"] == 3
    assert auth_client.get(BASE, params={"status": "verified"}).json()["total"] == 0

    by_type = auth_client.get(BASE, params={"relationship_type": "ownership"}).json()
    assert by_type["total"] == 1
    assert by_type["items"][0]["id"] == one.json()["id"]

    by_org_via_list = auth_client.get(BASE, params={"organization_id": second["id"]}).json()
    assert by_org_via_list["total"] == 2
    assert {item["id"] for item in by_org_via_list["items"]} == {one.json()["id"], two.json()["id"]}

    org_relationships = auth_client.get(f"{ORGS}/{second['id']}/relationships").json()
    assert org_relationships["total"] == 2
    assert {item["id"] for item in org_relationships["items"]} == {one.json()["id"], two.json()["id"]}
    filtered_org = auth_client.get(
        f"{ORGS}/{second['id']}/relationships", params={"relationship_type": "shared_address"}
    ).json()
    assert filtered_org["total"] == 1
    assert filtered_org["items"][0]["id"] == two.json()["id"]
    assert auth_client.get(f"{ORGS}/{MISSING_ID}/relationships").status_code == 404
    assert auth_client.get(f"{ORGS}/not-a-uuid/relationships").status_code == 422

    detail = auth_client.get(f"{BASE}/{two.json()['id']}").json()
    assert detail["relationship_type"] == "shared_address"
    assert detail["directed"] is False
    assert detail["description"] == "Documented link used by the relationship API tests."
    assert "does not prove ownership or control" in detail["type_caution"].lower()
    assert {detail["source_organization"]["id"], detail["target_organization"]["id"]} == {
        second["id"],
        third["id"],
    }
    # Shared addresses are stored in a fixed order so reversed duplicates cannot exist.
    assert str(detail["source_organization"]["id"]) < str(detail["target_organization"]["id"])
    assert len(detail["evidence"]) == 1

    summary = auth_client.get(f"{BASE}/summary").json()
    assert summary == {
        "total": 3,
        "proposed": 3,
        "verified": 0,
        "rejected": 0,
        "evidence_total": 3,
    }


# --------------------------------------------------------------------------- graph retrieval


def test_graph_retrieval_filters_verified_separation_and_expansion(auth_client, db_session: Session):
    org_a = _create_org(auth_client, "Graph Org A", sector="Rail")
    org_b = _create_org(auth_client, "Graph Org B", sector="Logistics")
    org_c = _create_org(auth_client, "Graph Org C", sector="Data")
    isolated = _create_org(auth_client, "Graph Isolated Org")
    record_a = _source_record(db_session, org_a["id"])
    record_b = _source_record(db_session, org_b["id"])
    record_c = _source_record(db_session, org_c["id"])

    ab = _create_relationship(auth_client, org_a["id"], org_b["id"], "ownership", [record_a])
    bc = _create_relationship(auth_client, org_b["id"], org_c["id"], "shared_address", [record_b])
    ca = _create_relationship(auth_client, org_c["id"], org_a["id"], "subsidiary", [record_c])
    assert ab.status_code == bc.status_code == ca.status_code == 201
    ab_body, bc_body, ca_body = ab.json(), bc.json(), ca.json()

    verified_bc = auth_client.post(f"{BASE}/{bc_body['id']}/verify", json={})
    assert verified_bc.status_code == 200, verified_bc.text
    rejected_ca = auth_client.post(
        f"{BASE}/{ca_body['id']}/reject",
        json={"review_notes": "The gazette entry belongs to another company."},
    )
    assert rejected_ca.status_code == 200, rejected_ca.text

    overview = auth_client.get(f"{BASE}/graph").json()
    assert overview["node_count"] == 3
    assert overview["edge_count"] == 3
    node_ids = {node["id"] for node in overview["nodes"]}
    assert node_ids == {org_a["id"], org_b["id"], org_c["id"]}
    assert isolated["id"] not in node_ids
    assert overview["focus_organization_id"] is None
    assert overview["depth"] == 0
    nodes_by_id = {node["id"]: node for node in overview["nodes"]}
    assert nodes_by_id[org_a["id"]]["canonical_name"] == "Graph Org A"
    assert nodes_by_id[org_a["id"]]["country"] == "Norway"
    assert nodes_by_id[org_a["id"]]["sector"] == "Rail"
    assert nodes_by_id[org_a["id"]]["registration_identifier"] == org_a["registration_identifier"]

    edges_by_id = {edge["id"]: edge for edge in overview["edges"]}
    assert edges_by_id[ab_body["id"]]["status"] == "proposed"
    assert edges_by_id[ab_body["id"]]["directed"] is True
    assert edges_by_id[ab_body["id"]]["evidence_count"] == 1
    assert edges_by_id[ab_body["id"]]["source_organization_id"] == org_a["id"]
    assert edges_by_id[ab_body["id"]]["target_organization_id"] == org_b["id"]
    assert edges_by_id[bc_body["id"]]["status"] == "verified"
    assert edges_by_id[bc_body["id"]]["relationship_type"] == "shared_address"
    assert edges_by_id[bc_body["id"]]["directed"] is False
    assert edges_by_id[ca_body["id"]]["status"] == "rejected"

    # Status filters keep unverified relationships out of verified results.
    verified_only = auth_client.get(f"{BASE}/graph", params={"status": "verified"}).json()
    assert verified_only["edge_count"] == 1
    assert verified_only["edges"][0]["id"] == bc_body["id"]
    assert {node["id"] for node in verified_only["nodes"]} == {org_b["id"], org_c["id"]}

    proposed_only = auth_client.get(f"{BASE}/graph", params={"status": "proposed"}).json()
    assert [edge["id"] for edge in proposed_only["edges"]] == [ab_body["id"]]
    assert {node["id"] for node in proposed_only["nodes"]} == {org_a["id"], org_b["id"]}

    rejected_only = auth_client.get(f"{BASE}/graph", params={"status": "rejected"}).json()
    assert [edge["id"] for edge in rejected_only["edges"]] == [ca_body["id"]]

    type_only = auth_client.get(f"{BASE}/graph", params={"relationship_type": "ownership"}).json()
    assert [edge["id"] for edge in type_only["edges"]] == [ab_body["id"]]

    # Expansion from a selected organization walks one hop by default.
    focus_a = auth_client.get(f"{BASE}/graph", params={"organization_id": org_a["id"]}).json()
    assert focus_a["focus_organization_id"] == org_a["id"]
    assert focus_a["depth"] == 1
    assert {node["id"] for node in focus_a["nodes"]} == {org_a["id"], org_b["id"], org_c["id"]}
    assert {edge["id"] for edge in focus_a["edges"]} == {ab_body["id"], ca_body["id"]}

    chain_test = auth_client.get(
        f"{BASE}/graph",
        params={"organization_id": org_b["id"], "depth": 1, "status": "proposed"},
    ).json()
    assert [edge["id"] for edge in chain_test["edges"]] == [ab_body["id"]]
    assert {node["id"] for node in chain_test["nodes"]} == {org_a["id"], org_b["id"]}

    deep = auth_client.get(
        f"{BASE}/graph",
        params={"organization_id": org_b["id"], "depth": 2},
    ).json()
    assert {edge["id"] for edge in deep["edges"]} == {ab_body["id"], bc_body["id"], ca_body["id"]}

    isolated_graph = auth_client.get(f"{BASE}/graph", params={"organization_id": isolated["id"]}).json()
    assert isolated_graph["node_count"] == 1
    assert isolated_graph["edge_count"] == 0
    assert isolated_graph["nodes"][0]["id"] == isolated["id"]

    assert auth_client.get(f"{BASE}/graph", params={"organization_id": MISSING_ID}).status_code == 404
    assert auth_client.get(f"{BASE}/graph", params={"organization_id": "not-a-uuid"}).status_code == 422
    assert auth_client.get(f"{BASE}/graph", params={"depth": 0}).status_code == 422
    assert auth_client.get(f"{BASE}/graph", params={"depth": 4}).status_code == 422
    assert auth_client.get(f"{BASE}/graph", params={"status": "draft"}).status_code == 422
    assert auth_client.get(f"{BASE}/graph", params={"relationship_type": "franchise"}).status_code == 422

    # Verified count reflects only the verified relationship.
    stats = auth_client.get(f"{BASE}/summary").json()
    assert stats == {"total": 3, "proposed": 1, "verified": 1, "rejected": 1, "evidence_total": 3}
    assert db_session.scalar(select(func.count()).select_from(Organization)) == 4
