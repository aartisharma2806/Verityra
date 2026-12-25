"""Entity Match Review API tests: generation, scoring explanations, review workflow."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.entity_resolution import EntityCandidate, EntityReview, ReviewStatus
from app.models.organization import Organization
from app.models.user import User

BASE = "/api/v1/entity-candidates"
ORGS = "/api/v1/organizations"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


def _identifier() -> str:
    return f"TEST-{uuid.uuid4().hex[:10].upper()}"


def _create_org(auth_client, **overrides) -> dict:
    payload = {
        "canonical_name": "Test Organization",
        "registration_identifier": _identifier(),
        "identifier_type": "Test register",
        "country": "Norway",
    }
    payload.update(overrides)
    response = auth_client.post(ORGS, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _create_reviewer(db_session: Session, full_name: str = "Rita Reviewer") -> User:
    user = User(email=f"{uuid.uuid4().hex}@reviewer.test.invalid", full_name=full_name)
    db_session.add(user)
    db_session.commit()
    return user


def _generate(auth_client) -> dict:
    response = auth_client.post(f"{BASE}/generate")
    assert response.status_code == 200, response.text
    return response.json()


# --------------------------------------------------------------------------- normalization exposure


def test_organization_address_round_trip(auth_client):
    created = _create_org(auth_client, canonical_name="Address Test Org", address="  12 High Street, Oslo  ")
    assert created["address"] == "12 High Street, Oslo"

    updated = auth_client.patch(f"{ORGS}/{created['id']}", json={"address": "14 High Street, Oslo"})
    assert updated.status_code == 200
    assert updated.json()["address"] == "14 High Street, Oslo"

    cleared = auth_client.patch(f"{ORGS}/{created['id']}", json={"address": None})
    assert cleared.status_code == 200
    assert cleared.json()["address"] is None

    too_long = auth_client.patch(f"{ORGS}/{created['id']}", json={"address": "x" * 501})
    assert too_long.status_code == 422


# --------------------------------------------------------------------------- candidate generation


def test_generate_creates_candidates_for_similar_names_only(auth_client):
    _create_org(auth_client, canonical_name="Nordhaven Grid Services", country="Norway")
    _create_org(auth_client, canonical_name="NORDHAVEN GRID SERVICES PRIVATE LIMITED", country="Norway")
    _create_org(auth_client, canonical_name="Fenwick Harbour Logistics", country="United Kingdom")

    first = _generate(auth_client)
    assert first["organizations_scanned"] == 3
    assert first["candidates_created"] == 1
    assert first["candidates_skipped_existing"] == 0
    assert first["pairs_evaluated"] < 3  # blocking avoids comparing every pair
    assert first["threshold"] == 55.0
    assert first["weights"]["name"] == 50.0

    listing = auth_client.get(BASE)
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 1
    candidate = body["items"][0]
    names = {candidate["organization_a"]["canonical_name"], candidate["organization_b"]["canonical_name"]}
    assert names == {"Nordhaven Grid Services", "NORDHAVEN GRID SERVICES PRIVATE LIMITED"}
    assert candidate["review_status"] == "pending"
    assert 0 <= candidate["match_score"] <= 100
    # The two records have different identifiers, so the conflict flag is set.
    assert candidate["identifier_conflict"] is True
    assert candidate["top_signals"]
    assert "Candidate generated because" in candidate["match_explanation"]
    assert candidate["organization_a"]["normalized_name"] == "nordhaven grid services"
    assert candidate["organization_b"]["normalized_name"] == "nordhaven grid services"

    second = _generate(auth_client)
    assert second["candidates_created"] == 0
    assert second["candidates_skipped_existing"] == 1
    assert auth_client.get(BASE).json()["total"] == 1


def test_generate_is_skipped_when_fewer_than_two_organizations(auth_client):
    _create_org(auth_client, canonical_name="Lonely Organization")
    result = _generate(auth_client)
    assert result["candidates_created"] == 0
    assert result["pairs_evaluated"] == 0


def test_reversed_duplicate_pair_is_rejected_by_database_constraint(auth_client, db_session: Session):
    _create_org(auth_client, canonical_name="Pair Guard Works", country="Norway")
    _create_org(auth_client, canonical_name="Pair Guard Works AS", country="Norway")
    assert _generate(auth_client)["candidates_created"] == 1

    candidate = db_session.scalars(select(EntityCandidate)).first()
    assert candidate is not None
    assert str(candidate.organization_a_id) < str(candidate.organization_b_id)

    reversed_candidate = EntityCandidate(
        workspace_id=candidate.workspace_id,
        organization_a_id=candidate.organization_b_id,
        organization_b_id=candidate.organization_a_id,
        match_score=50,
        match_explanation="Reversed duplicate attempt.",
        matching_signals={},
    )
    db_session.add(reversed_candidate)
    try:
        db_session.commit()
        raise AssertionError("Reversed pair should violate the ordered pair constraint")
    except IntegrityError:
        db_session.rollback()


def test_same_organization_pair_is_rejected_by_database_constraint(auth_client, db_session: Session):
    org = _create_org(auth_client, canonical_name="Self Pair Works")
    org_id = uuid.UUID(org["id"])
    db_session.add(
        EntityCandidate(
            workspace_id=auth_client.workspace_id,
            organization_a_id=org_id,
            organization_b_id=org_id,
            match_score=100,
            match_explanation="Self pair.",
            matching_signals={},
        )
    )
    try:
        db_session.commit()
        raise AssertionError("Self pair should violate the distinct organizations constraint")
    except IntegrityError:
        db_session.rollback()


def test_matching_identifier_is_surfaced_in_candidate(auth_client, db_session: Session):
    _create_org(auth_client, canonical_name="Halden Analytics Group", registration_identifier="NO-SAME-778899", country="Norway")
    other = Organization(
        workspace_id=auth_client.workspace_id,
        canonical_name="Haldane Data Collective",
        registration_identifier="no same 778899",
        country="Norway",
        status="active",
    )
    db_session.add(other)
    db_session.commit()

    body = _generate(auth_client)
    assert body["candidates_created"] == 1
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]
    detail = auth_client.get(f"{BASE}/{candidate_id}").json()
    identifier = next(signal for signal in detail["signals"] if signal["key"] == "identifier")
    assert identifier["status"] == "agree"
    assert detail["identifier_conflict"] is False
    assert "same registration identifier" in detail["match_explanation"]
    assert detail["blocking_reasons"]


def test_conflicting_identifier_is_highlighted_in_candidate(auth_client):
    _create_org(
        auth_client,
        canonical_name="Brightpath Rail Engineering",
        registration_identifier="NO-RAIL-111111",
        country="Norway",
        address="1 Station Road, Oslo",
        sector="Rail",
        website="https://brightpath.example.org",
    )
    _create_org(
        auth_client,
        canonical_name="Brightpath Rail Engineering Ltd",
        registration_identifier="NO-RAIL-222222",
        country="Norway",
    )

    assert _generate(auth_client)["candidates_created"] == 1
    item = auth_client.get(BASE).json()["items"][0]
    assert item["identifier_conflict"] is True

    detail = auth_client.get(f"{BASE}/{item['id']}").json()
    assert detail["identifier_conflict"] is True
    assert detail["identifier_conflict_penalty"] == 20.0
    identifier = next(signal for signal in detail["signals"] if signal["key"] == "identifier")
    assert identifier["status"] == "conflict"
    assert identifier["conflict"] is True
    assert any(conflict["key"] == "identifier" for conflict in detail["conflicts"])
    assert "Conflicting registration identifier" in detail["match_explanation"]
    assert detail["missing"]


def test_missing_attributes_are_reported_in_explanation(auth_client):
    _create_org(
        auth_client,
        canonical_name="Cedarline Facilities Group",
        registration_identifier=None,
        country="Norway",
        address=None,
    )
    _create_org(
        auth_client,
        canonical_name="Cedarline Facilities Group Ltd",
        registration_identifier="NO-FAC-555555",
        country="Norway",
        address=None,
    )
    assert _generate(auth_client)["candidates_created"] == 1
    item = auth_client.get(BASE).json()["items"][0]
    detail = auth_client.get(f"{BASE}/{item['id']}").json()
    assert "Registration identifier" in detail["missing"]
    assert "Address" in detail["missing"]
    identifier = next(signal for signal in detail["signals"] if signal["key"] == "identifier")
    assert identifier["status"] == "missing"
    assert identifier["value"] is None
    assert "Missing information" in detail["match_explanation"]


# --------------------------------------------------------------------------- listing and summary


def test_list_candidates_filters_paginates_and_sorts(auth_client):
    names = ["Aurora Grid Works", "Aurora Grid Work", "Aurora Grid Working"]
    for index, name in enumerate(names):
        _create_org(
            auth_client,
            canonical_name=name,
            registration_identifier=f"NO-SORT-{index:04d}",
            country="Norway",
        )
    _generate(auth_client)

    body = auth_client.get(BASE, params={"page_size": 2}).json()
    assert body["total"] >= 2
    assert len(body["items"]) == 2
    scores = [item["match_score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)

    ascending = auth_client.get(BASE, params={"order": "asc"}).json()
    asc_scores = [item["match_score"] for item in ascending["items"]]
    assert asc_scores == sorted(asc_scores)

    pending = auth_client.get(BASE, params={"status": "pending"}).json()
    assert pending["total"] == body["total"]
    assert auth_client.get(BASE, params={"status": "accepted"}).json()["total"] == 0
    assert auth_client.get(BASE, params={"status": "archived"}).status_code == 422
    assert auth_client.get(BASE, params={"min_score": 101}).status_code == 422
    assert auth_client.get(BASE, params={"page": 0}).status_code == 422
    assert auth_client.get(BASE, params={"page_size": 101}).status_code == 422

    high = auth_client.get(BASE, params={"min_score": 99}).json()
    assert all(item["match_score"] >= 99 for item in high["items"])


def test_summary_counts_candidates_by_status(auth_client, db_session: Session):
    for index in range(4):
        _create_org(
            auth_client,
            canonical_name=f"Summit Grid Services {index}",
            registration_identifier=f"NO-SUM-{index:04d}",
            country="Norway",
        )
    _generate(auth_client)
    items = auth_client.get(BASE, params={"page_size": 50}).json()["items"]
    assert len(items) >= 3

    auth_client.post(f"{BASE}/{items[0]['id']}/accept", json={})
    auth_client.post(f"{BASE}/{items[1]['id']}/reject", json={})
    auth_client.post(f"{BASE}/{items[2]['id']}/defer", json={})

    summary = auth_client.get(f"{BASE}/summary").json()
    assert summary["total"] == len(items)
    assert summary["pending"] == len(items) - 3
    assert summary["accepted"] == 1
    assert summary["rejected"] == 1
    assert summary["deferred"] == 1


# --------------------------------------------------------------------------- detail and explanation


def test_candidate_detail_and_explanation_endpoint(auth_client):
    _create_org(
        auth_client,
        canonical_name="Kestrel Harbour Services",
        country="Norway",
        aliases=[{"alias": "Kestrel Harbour", "alias_type": "trading_name"}],
        sector="Port services",
    )
    _create_org(
        auth_client,
        canonical_name="Kestrel Harbour Services Limited",
        country="Norway",
        address="5 Dock Road, Bergen",
    )
    _generate(auth_client)
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]

    detail = auth_client.get(f"{BASE}/{candidate_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["review_status"] == "pending"
    assert body["allowed_actions"] == ["accept", "reject", "defer"]
    assert body["review_history"] == []
    assert body["organization_a"]["normalized_name"] == "kestrel harbour services"
    assert body["organization_b"]["normalized_name"] == "kestrel harbour services"
    with_alias = next(
        org for org in (body["organization_a"], body["organization_b"]) if org["aliases"]
    )
    assert with_alias["aliases"][0]["alias"] == "Kestrel Harbour"
    assert with_alias["normalized_aliases"] == ["kestrel harbour"]
    assert body["name_comparison"]["score"] == 1.0
    assert body["weights"]["name"] == 50.0
    assert body["score_scale"].startswith("0-100 heuristic")
    assert body["method"] == "weighted_rule_score_v1"
    assert body["blocking_reasons"]

    explanation = auth_client.get(f"{BASE}/{candidate_id}/explanation")
    assert explanation.status_code == 200
    exp = explanation.json()
    assert exp["candidate_id"] == candidate_id
    assert exp["match_score"] == body["match_score"]
    assert exp["explanation"] == body["match_explanation"]
    assert len(exp["signals"]) == 6
    assert exp["conflicts"] == body["conflicts"]
    assert exp["missing"] == body["missing"]

    assert auth_client.get(f"{BASE}/{MISSING_ID}").status_code == 404
    assert auth_client.get(f"{BASE}/not-a-uuid").status_code == 422
    assert auth_client.get(f"{BASE}/{MISSING_ID}/explanation").status_code == 404
    assert auth_client.get(f"{BASE}/{MISSING_ID}/reviews").status_code == 404


# --------------------------------------------------------------------------- review workflow


def test_accept_records_decision_and_keeps_organizations(auth_client, db_session: Session):
    current_user = auth_client.get("/api/v1/auth/me").json()
    first = _create_org(
        auth_client,
        canonical_name="Lumen Transit Engineering",
        registration_identifier="IE-LUM-0001",
        country="Ireland",
    )
    second = _create_org(
        auth_client,
        canonical_name="Lumen Transit Engineering Ltd",
        registration_identifier="IE-LUM-0002",
        country="Ireland",
    )
    _generate(auth_client)
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]

    response = auth_client.post(
        f"{BASE}/{candidate_id}/accept",
        json={
            "review_notes": "  Same company; registration numbers differ after restructure.  ",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["review_status"] == "accepted"
    assert body["allowed_actions"] == []
    assert len(body["review_history"]) == 1
    review = body["review_history"][0]
    assert review["decision"] == "accept"
    assert review["review_notes"] == "Same company; registration numbers differ after restructure."
    assert review["reviewer_id"] == current_user["id"]
    assert review["reviewer_name"] == current_user["full_name"]
    assert review["created_at"]

    history = auth_client.get(f"{BASE}/{candidate_id}/reviews").json()
    assert history["total"] == 1
    assert history["items"][0]["id"] == review["id"]

    # Both organizations stay intact: no merge, no delete, no rename.
    for org in (first, second):
        check = auth_client.get(f"{ORGS}/{org['id']}")
        assert check.status_code == 200
        assert check.json()["canonical_name"] == org["canonical_name"]
        assert check.json()["registration_identifier"] == org["registration_identifier"]
    assert db_session.scalar(select(func.count()).select_from(Organization)) == 2

    db_session.expire_all()
    stored_review = db_session.scalars(select(EntityReview)).first()
    assert stored_review is not None
    assert stored_review.decision == "accept"
    assert stored_review.review_notes == "Same company; registration numbers differ after restructure."
    stored_audit = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "entity_candidate.accept")
    ).first()
    assert stored_audit is not None
    assert stored_audit.entity_id == uuid.UUID(candidate_id)
    assert stored_audit.actor_user_id == uuid.UUID(current_user["id"])
    assert stored_audit.details["decision"] == "accept"


def test_reject_preserves_explanation_and_blocks_new_decisions(auth_client):
    _create_org(auth_client, canonical_name="Oakfield Bridge Partners", country="Norway")
    _create_org(auth_client, canonical_name="Oakfield Bridge Partner Ltd", country="Norway")
    _generate(auth_client)
    item = auth_client.get(BASE).json()["items"][0]
    original_explanation = item["match_explanation"]

    response = auth_client.post(
        f"{BASE}/{item['id']}/reject",
        json={"review_notes": "Different companies."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["review_status"] == "rejected"
    assert body["match_explanation"] == original_explanation
    assert body["allowed_actions"] == []
    assert body["review_history"][0]["decision"] == "reject"

    for action in ("accept", "reject", "defer"):
        conflict = auth_client.post(f"{BASE}/{item['id']}/{action}", json={})
        assert conflict.status_code == 409, action
    assert auth_client.get(f"{BASE}/{item['id']}/reviews").json()["total"] == 1


def test_defer_allows_notes_and_later_decision(auth_client):
    current_user = auth_client.get("/api/v1/auth/me").json()
    _create_org(auth_client, canonical_name="Pinecrest Utility Group", country="Norway")
    _create_org(auth_client, canonical_name="Pinecrest Utility Group AS", country="Norway")
    _generate(auth_client)
    item = auth_client.get(BASE).json()["items"][0]

    deferred = auth_client.post(
        f"{BASE}/{item['id']}/defer",
        json={"review_notes": "Wait for the 2026 registry extract."},
    )
    assert deferred.status_code == 200, deferred.text
    body = deferred.json()
    assert body["review_status"] == "deferred"
    assert body["allowed_actions"] == ["accept", "reject"]
    assert body["review_history"][0]["decision"] == "defer"
    assert body["review_history"][0]["review_notes"] == "Wait for the 2026 registry extract."

    again = auth_client.post(f"{BASE}/{item['id']}/defer", json={})
    assert again.status_code == 409

    listed = auth_client.get(BASE, params={"status": "deferred"}).json()
    assert listed["total"] >= 1

    accepted = auth_client.post(
        f"{BASE}/{item['id']}/accept",
        json={"review_notes": "Registry confirms the match."},
    )
    assert accepted.status_code == 200, accepted.text
    final = accepted.json()
    assert final["review_status"] == "accepted"
    assert [review["decision"] for review in final["review_history"]] == ["accept", "defer"]
    assert [review["reviewer_name"] for review in final["review_history"]][0] == current_user["full_name"]

    conflict = auth_client.post(f"{BASE}/{item['id']}/reject", json={})
    assert conflict.status_code == 409
    history = auth_client.get(f"{BASE}/{item['id']}/reviews").json()
    assert history["total"] == 2


def test_review_validation_and_errors(auth_client, db_session: Session):
    _create_reviewer(db_session)
    _create_org(auth_client, canonical_name="Validation Works One", country="Norway")
    _create_org(auth_client, canonical_name="Validation Works One Ltd", country="Norway")
    _generate(auth_client)
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]

    assert auth_client.post(f"{BASE}/{MISSING_ID}/accept", json={}).status_code == 404
    assert auth_client.post(f"{BASE}/not-a-uuid/accept", json={}).status_code == 422
    assert auth_client.post(f"{BASE}/{candidate_id}/accept", json={"review_notes": "x" * 2001}).status_code == 422
    assert auth_client.post(f"{BASE}/{candidate_id}/accept", json={"reviewer_id": "not-a-uuid"}).status_code == 422
    assert auth_client.post(f"{BASE}/{candidate_id}/accept", json={"reviewer_id": MISSING_ID}).status_code == 403
    assert auth_client.post(f"{BASE}/{candidate_id}/accept", json={"unknown": "field"}).status_code == 200

    # Empty notes are stored as null.
    history = auth_client.get(f"{BASE}/{candidate_id}/reviews").json()
    assert history["items"][0]["review_notes"] is None


def test_decision_defaults_to_the_authenticated_reviewer(auth_client):
    _create_org(auth_client, canonical_name="Default Reviewer Works", country="Norway")
    _create_org(auth_client, canonical_name="Default Reviewer Works Ltd", country="Norway")
    _generate(auth_client)
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]
    current_user = auth_client.get("/api/v1/auth/me").json()

    response = auth_client.post(f"{BASE}/{candidate_id}/accept", json={})
    assert response.status_code == 200, response.text
    review = auth_client.get(f"{BASE}/{candidate_id}/reviews").json()["items"][0]
    assert review["reviewer_id"] == current_user["id"]
    assert review["reviewer_name"] == current_user["full_name"]


def test_candidate_review_rejects_another_users_id(auth_client, db_session: Session):
    other = _create_reviewer(db_session)
    _create_org(auth_client, canonical_name="Impersonation Works", country="Norway")
    _create_org(auth_client, canonical_name="Impersonation Works Ltd", country="Norway")
    _generate(auth_client)
    candidate_id = auth_client.get(BASE).json()["items"][0]["id"]

    response = auth_client.post(
        f"{BASE}/{candidate_id}/accept",
        json={"review_notes": "Attempted impersonation.", "reviewer_id": str(other.id)},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "You can only record reviews as your own account."
    detail = auth_client.get(f"{BASE}/{candidate_id}").json()
    assert detail["review_status"] == "pending"
    assert detail["review_history"] == []
