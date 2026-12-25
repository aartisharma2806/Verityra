"""M7.2 workspace isolation, role authorization and attribution tests."""

from __future__ import annotations

import csv
import io
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.discrepancy import DiscrepancyReview
from app.models.entity_resolution import EntityCandidate, EntityReview
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import Organization, OrganizationAlias
from app.models.procurement import ProcurementNoticeMatchReview
from app.models.relationship import (
    Relationship,
    RelationshipEvidence,
    RelationshipReview,
    RelationshipType,
)
from app.models.reports import ReportItemType, ResearchReport, ResearchReportItem
from app.models.user import User

AUTH = "/api/v1/auth"
PASSWORD = "Correct-Horse-Battery-9"
CSV_HEADERS = [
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


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _ws(ws: str, path: str = "") -> str:
    return f"/api/v1/workspaces/{ws}{path}"


def _register(client, name: str) -> dict:
    email = f"{name.lower().replace(' ', '-')}-{uuid.uuid4().hex[:8]}@example.org"
    response = client.post(
        AUTH + "/register",
        json={"email": email, "full_name": name, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "email": email,
        "token": body["access_token"],
        "user_id": body["user"]["id"],
        "workspace_id": body["user"]["memberships"][0]["workspace_id"],
    }


def _add_member(client, workspace_id: str, admin_token: str, email: str, role: str) -> None:
    response = client.post(
        _ws(workspace_id, "/members"),
        headers=_h(admin_token),
        json={"email": email, "role": role},
    )
    assert response.status_code == 201, response.text


def _csv_text(rows: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_HEADERS)
    writer.writeheader()
    for row in rows:
        writer.writerow({header: row.get(header, "") for header in CSV_HEADERS})
    return buffer.getvalue()


def _build_world(client, db_session: Session) -> dict:
    """Two workspaces, each with Admin/Analyst/Reviewer, and three shared users.

    u_admin:    Admin in A, Analyst in B
    u_analyst:  Analyst in A, Reviewer in B
    u_reviewer: Reviewer in A, Admin in B
    """
    u_admin = _register(client, "Admin A")
    u_reviewer = _register(client, "Reviewer B")
    u_analyst = _register(client, "Analyst Dual")
    ws_a = u_admin["workspace_id"]
    ws_b = u_reviewer["workspace_id"]
    ws_c = u_analyst["workspace_id"]  # private workspace, u_admin/u_reviewer are not members

    _add_member(client, ws_a, u_admin["token"], u_analyst["email"], "analyst")
    _add_member(client, ws_a, u_admin["token"], u_reviewer["email"], "reviewer")
    _add_member(client, ws_b, u_reviewer["token"], u_admin["email"], "analyst")
    _add_member(client, ws_b, u_reviewer["token"], u_analyst["email"], "reviewer")

    resources_a = _seed_workspace(
        client, db_session, ws_a, u_admin["token"], "ALPHA"
    )
    resources_b = _seed_workspace(
        client, db_session, ws_b, u_reviewer["token"], "BRAVO"
    )
    return {
        "ws_a": ws_a,
        "ws_b": ws_b,
        "ws_c": ws_c,
        "admin_a": u_admin,       # Admin in A, Analyst in B
        "analyst": u_analyst,     # Analyst in A, Reviewer in B
        "reviewer_b": u_reviewer, # Reviewer in A, Admin in B
        "a": resources_a,
        "b": resources_b,
        "db": db_session,
    }


def _seed_workspace(client, db_session: Session, ws: str, writer_token: str, label: str) -> dict:
    headers = _h(writer_token)

    org1_resp = client.post(
        _ws(ws, "/organizations"),
        headers=headers,
        json={
            "canonical_name": f"{label} Analytics Group",
            "registration_identifier": f"NO-{label}-778899",
            "identifier_type": "Test register",
            "country": "Norway",
            "sector": "Testing",
            "aliases": [{"alias": f"{label} Trading Name", "alias_type": "trading_name"}],
        },
    )
    assert org1_resp.status_code == 201, org1_resp.text
    org1 = org1_resp.json()

    # Similar name plus normalized matching identifier; the second row is created
    # directly so the workspace-scoped unique constraint accepts the variant spelling.
    org2 = Organization(
        workspace_id=uuid.UUID(ws),
        canonical_name=f"{label} Data Collective",
        registration_identifier=f"no {label.lower()} 778899",
        identifier_type="Test register",
        country="Norway",
        sector="Testing",
    )
    db_session.add(org2)
    db_session.commit()

    alias_id = client.get(_ws(ws, f"/organizations/{org1['id']}/aliases"), headers=headers).json()[
        "items"
    ][0]["id"]

    document = SourceDocument(
        workspace_id=uuid.UUID(ws),
        title=f"{label} registry filing",
        source_name="Registry extract",
        document_type=DocumentType.REGISTRY_FILING,
        url=f"https://example.org/{label.lower()}/registry",
    )
    db_session.add(document)
    db_session.flush()
    record_one = SourceRecord(
        workspace_id=uuid.UUID(ws),
        organization_id=uuid.UUID(org1["id"]),
        source_document_id=document.id,
        source_name="Registry extract",
        source_type=SourceType.REGISTRY,
        external_reference=f"{label}-SRC-1",
        source_url=f"https://example.org/{label.lower()}/registry",
        excerpt="Stored registry excerpt for workspace isolation tests.",
        extracted_fields={
            "legal_name": f"{label} Analytics Group B.V.",
            "address": "1 Example Lane, Oslo",
        },
    )
    record_two = SourceRecord(
        workspace_id=uuid.UUID(ws),
        organization_id=uuid.UUID(org1["id"]),
        source_name="Official gazette",
        source_type=SourceType.GAZETTE,
        external_reference=f"{label}-SRC-2",
        excerpt="Stored gazette excerpt for workspace isolation tests.",
        extracted_fields={
            "legal_name": f"{label} Analytics Group N.V.",
            "address": "1 Example Lane, Oslo",
        },
    )
    db_session.add_all([record_one, record_two])
    db_session.commit()

    generated = client.post(_ws(ws, "/entity-candidates/generate"), headers=headers, json={})
    assert generated.status_code == 200, generated.text
    assert generated.json()["candidates_created"] == 1
    candidate = client.get(_ws(ws, "/entity-candidates"), headers=headers).json()["items"][0]

    relationship_resp = client.post(
        _ws(ws, "/relationships"),
        headers=headers,
        json={
            "source_organization_id": org1["id"],
            "target_organization_id": str(org2.id),
            "relationship_type": "ownership",
            "description": "Documented ownership link for workspace tests.",
            "evidence": [
                {
                    "source_record_id": str(record_one.id),
                    "claim_supported": "The registry filing states common ownership.",
                }
            ],
        },
    )
    assert relationship_resp.status_code == 201, relationship_resp.text
    relationship_id = relationship_resp.json()["id"]
    relationship = client.get(_ws(ws, f"/relationships/{relationship_id}"), headers=headers).json()
    assert relationship["evidence_count"] == 1
    assert client.post(
        _ws(ws, f"/relationships/{relationship_id}/submit"),
        headers=headers,
        json={"review_notes": "Ready for review."},
    ).status_code == 200

    csv_text = _csv_text(
        [
            {
                "title": f"{label} Imported notice",
                "reference_number": f"{label}-REF-1",
                "source_identifier": f"{label}-IMP-1",
                "issuing_organization_name": org1["canonical_name"],
                "supplier_names": org1["canonical_name"],
                "category": "Services",
                "estimated_value": "100.00",
                "currency": "EUR",
                "publication_date": "2026-01-10",
                "submission_deadline": "2026-12-31",
                "notice_status": "open",
                "source_url": f"https://example.org/{label.lower()}/notice",
            },
            {
                "title": f"{label} Rejected row",
                "reference_number": f"{label}-REF-2",
                "source_identifier": f"{label}-IMP-2",
                "estimated_value": "not-a-number",
                "currency": "EUR",
            },
        ]
    )
    imported = client.post(
        _ws(ws, "/procurement/imports/csv"),
        headers=headers,
        json={"csv_text": csv_text, "source_name": f"{label} CSV source", "file_name": "qa.csv"},
    )
    assert imported.status_code == 201, imported.text
    job_id = imported.json()["job"]["id"]
    job_errors = client.get(_ws(ws, f"/procurement/imports/{job_id}/errors"), headers=headers)
    assert job_errors.status_code == 200
    assert len(job_errors.json()) >= 1

    notices = client.get(
        _ws(ws, "/procurement/notices"),
        headers=headers,
        params={"q": f"{label} Imported notice"},
    ).json()
    assert notices["total"] == 1
    notice_id = notices["items"][0]["id"]
    notice_detail = client.get(_ws(ws, f"/procurement/notices/{notice_id}"), headers=headers).json()
    assert notice_detail["pending_match_count"] >= 1
    link = next(
        item for item in notice_detail["organization_links"] if item["match_status"] == "proposed"
    )
    versions = client.get(_ws(ws, f"/procurement/notices/{notice_id}/versions"), headers=headers).json()
    events = client.get(_ws(ws, f"/procurement/notices/{notice_id}/events"), headers=headers).json()
    assert versions["total"] >= 1
    assert events["total"] >= 1

    detected = client.post(
        _ws(ws, "/discrepancies/detect"),
        headers=headers,
        json={"organization_id": org1["id"]},
    )
    assert detected.status_code == 200, detected.text
    discrepancies = client.get(
        _ws(ws, "/discrepancies"),
        headers=headers,
        params={"organization_id": org1["id"], "category": "organization_name_inconsistency"},
    ).json()
    assert discrepancies["total"] >= 1
    discrepancy_id = discrepancies["items"][0]["id"]

    report_resp = client.post(
        _ws(ws, "/reports"),
        headers=headers,
        json={
            "title": f"{label} workspace report",
            "description": "Report for workspace isolation tests.",
            "items": [
                {"item_type": "organization", "item_ref": org1["id"], "note": "Subject."},
                {"item_type": "procurement_notice", "item_ref": notice_id},
                {"item_type": "evidence", "item_ref": f"source_record:{record_one.id}"},
                {"item_type": "discrepancy", "item_ref": discrepancy_id},
            ],
        },
    )
    assert report_resp.status_code == 201, report_resp.text
    report = report_resp.json()
    assert len(report["items"]) == 4

    return {
        "org1": org1,
        "org2_id": str(org2.id),
        "alias_id": alias_id,
        "document_id": str(document.id),
        "record_one": str(record_one.id),
        "record_two": str(record_two.id),
        "candidate_id": candidate["id"],
        "relationship_id": relationship_id,
        "relationship_evidence_id": relationship["evidence"][0]["id"],
        "notice_id": notice_id,
        "link_id": link["id"],
        "job_id": job_id,
        "version_id": versions["items"][0]["id"],
        "event_id": events["items"][0]["id"],
        "discrepancy_id": discrepancy_id,
        "report_id": report["id"],
    }


# --------------------------------------------------------------------------- workspace resolution


def test_workspace_resolution_requires_fresh_membership_and_returns_404(client, db_session: Session):
    world = _build_world(client, db_session)
    a = world["admin_a"]

    # Existing memberships and workspace listing only expose the caller's own workspaces.
    listing = client.get("/api/v1/workspaces", headers=_h(a["token"]))
    assert listing.status_code == 200
    ids = {item["id"] for item in listing.json()["items"]}
    assert {world["ws_a"], world["ws_b"]} <= ids
    assert world["ws_c"] not in ids
    roles = {item["id"]: item["role"] for item in listing.json()["items"]}
    assert roles[world["ws_a"]] == "admin" and roles[world["ws_b"]] == "analyst"

    # Nonexistent workspace and a workspace where the caller is not a member both return 404.
    missing = str(uuid.uuid4())
    assert client.get(_ws(missing, "/organizations"), headers=_h(a["token"])).status_code == 404
    assert client.get(_ws(world["ws_c"], "/organizations"), headers=_h(a["token"])).status_code == 404
    assert client.get(_ws(world["ws_c"]), headers=_h(a["token"])).status_code == 404
    assert client.get(_ws(missing), headers=_h(a["token"])).status_code == 404
    assert client.get(f"/api/v1/workspaces/{missing}/members", headers=_h(a["token"])).status_code == 404

    # Workspace list counts and summary endpoints are scoped to the workspace.
    assert client.get(_ws(world["ws_a"], "/organizations"), headers=_h(a["token"])).json()["total"] == 2
    assert client.get(_ws(world["ws_b"], "/organizations"), headers=_h(a["token"])).json()["total"] == 2
    assert client.get(_ws(world["ws_a"], "/procurement/monitoring/summary"), headers=_h(a["token"])).json()["total_notices"] == 1
    assert client.get(_ws(world["ws_b"], "/procurement/monitoring/summary"), headers=_h(a["token"])).json()["total_notices"] == 1


def test_removed_member_loses_access_on_next_request(client, db_session: Session):
    world = _build_world(client, db_session)
    ws_a = world["ws_a"]
    analyst = world["analyst"]
    admin = world["admin_a"]

    assert client.get(_ws(ws_a, "/organizations"), headers=_h(analyst["token"])).status_code == 200
    removed = client.delete(
        _ws(ws_a, f"/members/{analyst['user_id']}"), headers=_h(admin["token"])
    )
    assert removed.status_code == 200, removed.text
    assert client.get(_ws(ws_a, "/organizations"), headers=_h(analyst["token"])).status_code == 404
    assert client.get(_ws(ws_a, "/evidence/summary"), headers=_h(analyst["token"])).status_code == 404
    # Membership in the other workspace is unaffected.
    assert client.get(_ws(world["ws_b"], "/organizations"), headers=_h(analyst["token"])).status_code == 200
    # The removed member no longer sees workspace A in /workspaces.
    listing = client.get("/api/v1/workspaces", headers=_h(analyst["token"])).json()["items"]
    assert ws_a not in {item["id"] for item in listing}


def test_role_change_takes_effect_on_next_request(client, db_session: Session):
    world = _build_world(client, db_session)
    ws_b = world["ws_b"]
    admin_b = world["reviewer_b"]
    member = world["admin_a"]  # Analyst in B

    # As an Analyst in B, org creation is allowed but review decisions are not.
    created = client.post(
        _ws(ws_b, "/organizations"),
        headers=_h(member["token"]),
        json={"canonical_name": "Role Change Org", "country": "Norway"},
    )
    assert created.status_code == 201, created.text
    candidate = world["b"]["candidate_id"]
    denied = client.post(
        _ws(ws_b, f"/entity-candidates/{candidate}/accept"),
        headers=_h(member["token"]),
        json={},
    )
    assert denied.status_code == 403

    changed = client.patch(
        _ws(ws_b, f"/members/{member['user_id']}"),
        headers=_h(admin_b["token"]),
        json={"role": "reviewer"},
    )
    assert changed.status_code == 200, changed.text

    # Next request with the same token: review is allowed and data edit is denied.
    allowed_review = client.post(
        _ws(ws_b, f"/entity-candidates/{candidate}/accept"),
        headers=_h(member["token"]),
        json={"review_notes": "Reviewed after promotion."},
    )
    assert allowed_review.status_code == 200, allowed_review.text
    denied_write = client.post(
        _ws(ws_b, "/organizations"),
        headers=_h(member["token"]),
        json={"canonical_name": "Should Be Denied", "country": "Norway"},
    )
    assert denied_write.status_code == 403


# --------------------------------------------------------------------------- role matrix


def test_role_permission_matrix_and_denied_requests_have_no_side_effects(client, db_session: Session):
    world = _build_world(client, db_session)
    ws = world["ws_a"]
    a = world["a"]
    admin = world["admin_a"]     # Admin in A
    analyst = world["analyst"]   # Analyst in A
    reviewer = world["reviewer_b"]  # Reviewer in A

    audit_count = lambda: db_session.scalar(select(func.count()).select_from(AuditLog))
    candidate_count = lambda: db_session.scalar(select(func.count()).select_from(EntityReview))
    discrepancy_reviews = lambda: db_session.scalar(select(func.count()).select_from(DiscrepancyReview))
    relationship_reviews = lambda: db_session.scalar(select(func.count()).select_from(RelationshipReview))
    match_reviews = lambda: db_session.scalar(select(func.count()).select_from(ProcurementNoticeMatchReview))

    # Prepare one pending data item for each review workflow as an Analyst/Admin.
    pending_rel = client.post(
        _ws(ws, "/relationships"),
        headers=_h(analyst["token"]),
        json={
            "source_organization_id": a["org1"]["id"],
            "target_organization_id": a["org2_id"],
            "relationship_type": "procurement_supplier",
            "description": "Pending supplier link for role tests.",
            "evidence": [
                {
                    "source_record_id": a["record_two"],
                    "claim_supported": "The gazette names the supplier.",
                }
            ],
        },
    )
    assert pending_rel.status_code == 201, pending_rel.text
    pending_rel_id = pending_rel.json()["id"]
    assert client.post(
        _ws(ws, f"/relationships/{pending_rel_id}/submit"),
        headers=_h(analyst["token"]),
        json={"review_notes": "Ready for review."},
    ).status_code == 200

    read_paths = [
        "/organizations",
        "/evidence/summary",
        "/entity-candidates",
        "/relationships",
        "/relationships/graph",
        "/discrepancies",
        "/procurement/notices",
        "/reports",
    ]
    for user in (admin, analyst, reviewer):
        for path in read_paths:
            response = client.get(_ws(ws, path), headers=_h(user["token"]))
            assert response.status_code == 200, (path, response.text)

    # Export is available to all workspace members, including Reviewers.
    for user in (admin, analyst, reviewer):
        export = client.post(
            _ws(ws, f"/reports/{a['report_id']}/export"), headers=_h(user["token"])
        )
        assert export.status_code == 200, (user["email"], export.text)

    # Analyst data operations are allowed.
    org_create = {
        "canonical_name": "Analyst Created Org",
        "registration_identifier": f"ANA-{uuid.uuid4().hex[:8]}",
        "country": "Norway",
    }
    created = client.post(_ws(ws, "/organizations"), headers=_h(analyst["token"]), json=org_create)
    assert created.status_code == 201, created.text
    created_id = created.json()["id"]
    assert client.patch(
        _ws(ws, f"/organizations/{created_id}"),
        headers=_h(analyst["token"]),
        json={"canonical_name": "Analyst Updated Org"},
    ).status_code == 200
    assert client.post(
        _ws(ws, "/entity-candidates/generate"), headers=_h(analyst["token"]), json={}
    ).status_code == 200
    assert client.post(
        _ws(ws, "/discrepancies/detect"), headers=_h(analyst["token"]), json={}
    ).status_code == 200
    assert client.post(
        _ws(ws, "/procurement/imports/csv/preview"),
        headers=_h(analyst["token"]),
        json={"csv_text": _csv_text([{"title": "Analyst preview"}]), "source_name": "Preview"},
    ).status_code == 200
    assert client.post(
        _ws(ws, "/procurement/imports/csv"),
        headers=_h(analyst["token"]),
        json={"csv_text": _csv_text([{"title": "Analyst import"}]), "source_name": "Import"},
    ).status_code == 201
    report = client.post(
        _ws(ws, "/reports"),
        headers=_h(analyst["token"]),
        json={"title": "Analyst report", "items": [{"item_type": "organization", "item_ref": created_id}]},
    )
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]
    assert client.patch(
        _ws(ws, f"/reports/{report_id}"),
        headers=_h(analyst["token"]),
        json={"findings": "Analyst finding."},
    ).status_code == 200

    # Reviewer data operations are denied.
    reviewer_denied_writes = [
        ("post", "/organizations", {"canonical_name": "Reviewer Org", "country": "Norway"}),
        ("patch", f"/organizations/{a['org1']['id']}", {"canonical_name": "Reviewer Edit"}),
        ("post", "/procurement/imports/csv/preview", {"csv_text": _csv_text([{"title": "x"}]), "source_name": "Preview"}),
        ("post", "/procurement/imports/csv", {"csv_text": _csv_text([{"title": "x"}]), "source_name": "Import"}),
        ("post", "/entity-candidates/generate", {}),
        ("post", "/discrepancies/detect", {}),
        (
            "post",
            "/relationships",
            {
                "source_organization_id": a["org1"]["id"],
                "target_organization_id": a["org2_id"],
                "relationship_type": "ownership",
                "description": "Reviewer should not create this.",
                "evidence": [{"source_record_id": a["record_two"], "claim_supported": "x"}],
            },
        ),
        ("post", f"/relationships/{pending_rel_id}/evidence", {"source_record_id": a["record_one"], "claim_supported": "x"}),
        ("post", f"/relationships/{pending_rel_id}/submit", {}),
        ("post", "/reports", {"title": "Reviewer report"}),
        ("patch", f"/reports/{a['report_id']}", {"findings": "Reviewer edit."}),
    ]
    before_audit = audit_count()
    before_candidates = candidate_count()
    before_disc = discrepancy_reviews()
    before_rel = relationship_reviews()
    before_match = match_reviews()
    for method, path, payload in reviewer_denied_writes:
        response = client.request(method, _ws(ws, path), headers=_h(reviewer["token"]), json=payload)
        assert response.status_code == 403, (method, path, response.text)

    # Analyst review decisions and membership management are denied.
    analyst_denied = [
        ("post", f"/entity-candidates/{a['candidate_id']}/accept", {}),
        ("post", f"/discrepancies/{a['discrepancy_id']}/confirm", {}),
        ("post", f"/relationships/{pending_rel_id}/verify", {}),
        ("post", f"/relationships/{a['relationship_id']}/reject", {}),
        ("post", f"/procurement/notices/{a['notice_id']}/links/{a['link_id']}/review", {"decision": "confirm"}),
        ("get", "/members", None),
        ("post", "/members", {"email": "nobody@example.org", "role": "analyst"}),
        ("patch", f"/members/{analyst['user_id']}", {"role": "admin"}),
        ("delete", f"/members/{analyst['user_id']}", None),
    ]
    for method, path, payload in analyst_denied:
        kwargs = {"headers": _h(analyst["token"])}
        if payload is not None:
            kwargs["json"] = payload
        response = client.request(method, _ws(ws, path), **kwargs)
        assert response.status_code == 403, (method, path, response.text)

    # Denied requests created no review records, audit events or other writes.
    assert audit_count() == before_audit
    assert candidate_count() == before_candidates
    assert discrepancy_reviews() == before_disc
    assert relationship_reviews() == before_rel
    assert match_reviews() == before_match
    assert db_session.scalar(select(func.count()).select_from(Organization).where(Organization.workspace_id == uuid.UUID(ws))) == 3
    assert db_session.scalar(select(func.count()).select_from(Relationship).where(Relationship.workspace_id == uuid.UUID(ws))) == 2
    assert db_session.scalar(select(func.count()).select_from(ResearchReport).where(ResearchReport.workspace_id == uuid.UUID(ws))) == 2
    candidate_after = client.get(_ws(ws, f"/entity-candidates/{a['candidate_id']}"), headers=_h(admin["token"])).json()
    assert candidate_after["review_status"] == "pending"
    discrepancy_after = client.get(_ws(ws, f"/discrepancies/{a['discrepancy_id']}"), headers=_h(admin["token"])).json()
    assert discrepancy_after["status"] == "pending"
    rel_after = client.get(_ws(ws, f"/relationships/{pending_rel_id}"), headers=_h(admin["token"])).json()
    assert rel_after["status"] == "proposed"
    notice_after = client.get(_ws(ws, f"/procurement/notices/{a['notice_id']}"), headers=_h(admin["token"])).json()
    assert next(l for l in notice_after["organization_links"] if l["id"] == a["link_id"])["match_status"] == "proposed"

    # Create review targets for the Admin checks: a candidate row, a second
    # discrepancy and a second proposed match link. Reviewer checks use the
    # seeded pending candidate/discrepancy/relationship/link.
    extra_org_one = Organization(
        workspace_id=uuid.UUID(ws),
        canonical_name="Role Pair One",
        registration_identifier=f"ROLE-PAIR-{uuid.uuid4().hex[:6]}",
        country="Norway",
    )
    extra_org_two = Organization(
        workspace_id=uuid.UUID(ws),
        canonical_name="Role Pair Two",
        registration_identifier=f"ROLE-PAIR-{uuid.uuid4().hex[:6]}",
        country="Norway",
    )
    db_session.add_all([extra_org_one, extra_org_two])
    db_session.commit()
    pair = sorted([extra_org_one.id, extra_org_two.id])
    admin_candidate = EntityCandidate(
        workspace_id=uuid.UUID(ws),
        organization_a_id=pair[0],
        organization_b_id=pair[1],
        match_score=80,
        match_explanation="Candidate prepared for Admin review permission check.",
        matching_signals={},
    )
    db_session.add(admin_candidate)
    extra_records = [
        SourceRecord(
            workspace_id=uuid.UUID(ws),
            organization_id=uuid.UUID(a["org2_id"]),
            source_name="Registry extract",
            source_type=SourceType.REGISTRY,
            external_reference=f"ROLE-DISC-{index}",
            excerpt="Role test record.",
            extracted_fields={"legal_name": f"Role Org {suffix}", "address": "1 Role Street"},
        )
        for index, suffix in enumerate(("B.V.", "N.V."), start=1)
    ]
    db_session.add_all(extra_records)
    db_session.commit()
    assert client.post(
        _ws(ws, "/discrepancies/detect"),
        headers=_h(admin["token"]),
        json={"organization_id": a["org2_id"]},
    ).status_code == 200
    admin_discrepancy = client.get(
        _ws(ws, "/discrepancies"),
        headers=_h(admin["token"]),
        params={"organization_id": a["org2_id"]},
    ).json()["items"][0]["id"]

    admin_notice_import = client.post(
        _ws(ws, "/procurement/imports/csv"),
        headers=_h(analyst["token"]),
        json={
            "csv_text": _csv_text(
                [
                    {
                        "title": "Admin Review Notice",
                        "reference_number": f"ADMIN-REV-{uuid.uuid4().hex[:6]}",
                        "source_identifier": f"ADMIN-REV-{uuid.uuid4().hex[:6]}",
                        "issuing_organization_name": a["org1"]["canonical_name"],
                        "supplier_names": a["org1"]["canonical_name"],
                        "category": "Services",
                    }
                ]
            ),
            "source_name": "Admin review CSV",
        },
    )
    assert admin_notice_import.status_code == 201, admin_notice_import.text
    admin_notices = client.get(
        _ws(ws, "/procurement/notices"),
        headers=_h(admin["token"]),
        params={"q": "Admin Review Notice"},
    ).json()["items"]
    assert admin_notices
    admin_notice_id = admin_notices[0]["id"]
    admin_notice_detail = client.get(
        _ws(ws, f"/procurement/notices/{admin_notice_id}"), headers=_h(admin["token"])
    ).json()
    admin_link = next(
        item
        for item in admin_notice_detail["organization_links"]
        if item["match_status"] == "proposed"
    )

    # Reviewer review decisions are allowed.
    reviewer_accept = client.post(
        _ws(ws, f"/entity-candidates/{a['candidate_id']}/accept"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Accepted by reviewer."},
    )
    assert reviewer_accept.status_code == 200, reviewer_accept.text
    reviewer_discrepancy = client.post(
        _ws(ws, f"/discrepancies/{a['discrepancy_id']}/confirm"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Confirmed by reviewer."},
    )
    assert reviewer_discrepancy.status_code == 200, reviewer_discrepancy.text
    reviewer_relationship = client.post(
        _ws(ws, f"/relationships/{a['relationship_id']}/verify"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Verified by reviewer."},
    )
    assert reviewer_relationship.status_code == 200, reviewer_relationship.text
    reviewer_match = client.post(
        _ws(ws, f"/procurement/notices/{a['notice_id']}/links/{a['link_id']}/review"),
        headers=_h(reviewer["token"]),
        json={"decision": "confirm", "review_notes": "Confirmed by reviewer."},
    )
    assert reviewer_match.status_code == 200, reviewer_match.text

    # Admin review decisions are allowed.
    admin_accept = client.post(
        _ws(ws, f"/entity-candidates/{admin_candidate.id}/accept"),
        headers=_h(admin["token"]),
        json={"review_notes": "Accepted by admin."},
    )
    assert admin_accept.status_code == 200, admin_accept.text
    admin_confirm = client.post(
        _ws(ws, f"/discrepancies/{admin_discrepancy}/confirm"),
        headers=_h(admin["token"]),
        json={"review_notes": "Confirmed by admin."},
    )
    assert admin_confirm.status_code == 200, admin_confirm.text
    admin_relationship = client.post(
        _ws(ws, f"/relationships/{pending_rel_id}/verify"),
        headers=_h(admin["token"]),
        json={"review_notes": "Verified by admin."},
    )
    assert admin_relationship.status_code == 200, admin_relationship.text
    admin_match = client.post(
        _ws(ws, f"/procurement/notices/{admin_notice_id}/links/{admin_link['id']}/review"),
        headers=_h(admin["token"]),
        json={"decision": "confirm", "review_notes": "Confirmed by admin."},
    )
    assert admin_match.status_code == 200, admin_match.text

    # Admin membership management: add, change role, remove.
    extra = _register(client, "Extra Member")
    added = client.post(
        _ws(ws, "/members"),
        headers=_h(admin["token"]),
        json={"email": extra["email"], "role": "analyst"},
    )
    assert added.status_code == 201, added.text
    updated = client.patch(
        _ws(ws, f"/members/{extra['user_id']}"),
        headers=_h(admin["token"]),
        json={"role": "reviewer"},
    )
    assert updated.status_code == 200 and updated.json()["role"] == "reviewer"
    removed = client.delete(
        _ws(ws, f"/members/{extra['user_id']}"), headers=_h(admin["token"])
    )
    assert removed.status_code == 200


def test_last_admin_protection_and_self_elevation_blocked(client, db_session: Session):
    world = _build_world(client, db_session)

    # Workspace A has one Admin (u_admin); workspace B has one Admin (u_reviewer).
    for ws, admin_user in ((world["ws_a"], world["admin_a"]), (world["ws_b"], world["reviewer_b"])):
        demote = client.patch(
            _ws(ws, f"/members/{admin_user['user_id']}"),
            headers=_h(admin_user["token"]),
            json={"role": "analyst"},
        )
        assert demote.status_code == 409, demote.text
        remove = client.delete(
            _ws(ws, f"/members/{admin_user['user_id']}"), headers=_h(admin_user["token"])
        )
        assert remove.status_code == 409, remove.text
        # Still an admin, still has access.
        assert client.get(_ws(ws, "/members"), headers=_h(admin_user["token"])).status_code == 200

    # Non-admins cannot elevate themselves or others.
    attempts = [
        (world["ws_a"], world["analyst"], "admin"),       # Analyst in A
        (world["ws_a"], world["reviewer_b"], "admin"),    # Reviewer in A
        (world["ws_b"], world["admin_a"], "admin"),       # Analyst in B
        (world["ws_b"], world["analyst"], "admin"),       # Reviewer in B
    ]
    for ws, user, role in attempts:
        response = client.patch(
            _ws(ws, f"/members/{user['user_id']}"),
            headers=_h(user["token"]),
            json={"role": role},
        )
        assert response.status_code == 403, (ws, user["email"], response.text)
        add = client.post(
            _ws(ws, "/members"),
            headers=_h(user["token"]),
            json={"email": user["email"], "role": "admin"},
        )
        assert add.status_code == 403, add.text

    # Last admin can be demoted only after another admin exists.
    extra = _register(client, "Second Admin")
    _add_member(client, world["ws_a"], world["admin_a"]["token"], extra["email"], "admin")
    assert client.patch(
        _ws(world["ws_a"], f"/members/{world['admin_a']['user_id']}"),
        headers=_h(world["admin_a"]["token"]),
        json={"role": "analyst"},
    ).status_code == 200
    # Self-demotion took effect immediately: member management is now forbidden.
    assert client.get(_ws(world["ws_a"], "/members"), headers=_h(world["admin_a"]["token"])).status_code == 403
    # The remaining admin is protected from removal.
    assert client.delete(
        _ws(world["ws_a"], f"/members/{extra['user_id']}"), headers=_h(extra["token"])
    ).status_code == 409


# --------------------------------------------------------------------------- cross-workspace isolation


def test_cross_workspace_isolation_for_all_resources_and_nested_evidence(client, db_session: Session):
    world = _build_world(client, db_session)
    ws_a = world["ws_a"]
    a, b = world["a"], world["b"]
    # u_admin is Admin in A and Analyst in B; u_analyst is Analyst in A and Reviewer in B.
    admin_a = world["admin_a"]
    reviewer_b = world["analyst"]

    # Lists and counts in A never include B's rows.
    for path, foreign_id, own_id in (
        ("/organizations", b["org1"]["id"], a["org1"]["id"]),
        ("/entity-candidates", b["candidate_id"], a["candidate_id"]),
        ("/relationships", b["relationship_id"], a["relationship_id"]),
        ("/procurement/notices", b["notice_id"], a["notice_id"]),
        ("/discrepancies", b["discrepancy_id"], a["discrepancy_id"]),
        ("/reports", b["report_id"], a["report_id"]),
    ):
        items = client.get(_ws(ws_a, path), headers=_h(admin_a["token"])).json()["items"]
        ids = {item["id"] for item in items}
        assert foreign_id not in ids, path
        assert own_id in ids, path
    evidence_a = client.get(_ws(ws_a, "/evidence"), headers=_h(admin_a["token"]), params={"page_size": 100}).json()
    evidence_a_ids = {item["id"] for item in evidence_a["items"]}
    assert f"source_record:{a['record_one']}" in evidence_a_ids
    assert all(b["record_one"] not in item_id for item_id in evidence_a_ids)
    assert client.get(
        _ws(ws_a, "/procurement/notices"), headers=_h(admin_a["token"]), params={"q": "BRAVO"}
    ).json()["total"] == 0
    assert client.get(
        _ws(ws_a, "/organizations/search"), headers=_h(admin_a["token"]), params={"q": "BRAVO"}
    ).json()["total"] == 0

    # Cross-workspace UUID substitution on reads and data writes returns 404.
    cross_reads = [
        f"/organizations/{b['org1']['id']}",
        f"/organizations/{b['org1']['id']}/aliases",
        f"/organizations/{b['org1']['id']}/source-records",
        f"/organizations/{b['org1']['id']}/relationships",
        f"/organizations/{b['org1']['id']}/procurement-notices",
        f"/entity-candidates/{b['candidate_id']}",
        f"/entity-candidates/{b['candidate_id']}/explanation",
        f"/relationships/{b['relationship_id']}",
        f"/relationships/{b['relationship_id']}/reviews",
        f"/procurement/notices/{b['notice_id']}",
        f"/procurement/notices/{b['notice_id']}/versions",
        f"/procurement/notices/{b['notice_id']}/history",
        f"/procurement/notices/{b['notice_id']}/events",
        f"/procurement/imports/{b['job_id']}",
        f"/procurement/imports/{b['job_id']}/errors",
        f"/discrepancies/{b['discrepancy_id']}",
        f"/discrepancies/{b['discrepancy_id']}/history",
        f"/reports/{b['report_id']}",
    ]
    for path in cross_reads:
        response = client.get(_ws(ws_a, path), headers=_h(admin_a["token"]))
        assert response.status_code == 404, (path, response.text)

    # Nested evidence of every kind cannot be fetched through workspace A.
    evidence_ids = [
        f"source_record:{b['record_one']}",
        f"source_document:{b['document_id']}",
        f"organization_alias:{b['alias_id']}",
        f"relationship_evidence:{b['relationship_evidence_id']}",
        f"notice_version:{b['version_id']}",
        f"notice_event:{b['event_id']}",
        f"discrepancy:{b['discrepancy_id']}",
    ]
    for evidence_id in evidence_ids:
        response = client.get(_ws(ws_a, f"/evidence/{evidence_id}"), headers=_h(admin_a["token"]))
        assert response.status_code == 404, (evidence_id, response.text)
        own = client.get(_ws(ws_a, f"/evidence/{evidence_id}"), headers=_h(reviewer_b["token"]))
        assert own.status_code == 404

    # Cross-workspace writes, updates and review decisions return 404 when the role is allowed.
    cross_writes = [
        ("patch", f"/organizations/{b['org1']['id']}", {"canonical_name": "Hijacked"}),
        ("post", f"/entity-candidates/{b['candidate_id']}/accept", {}),
        ("post", f"/entity-candidates/{b['candidate_id']}/reject", {}),
        ("post", f"/entity-candidates/{b['candidate_id']}/defer", {}),
        ("post", f"/relationships/{b['relationship_id']}/verify", {}),
        ("post", f"/relationships/{b['relationship_id']}/reject", {}),
        ("post", f"/relationships/{b['relationship_id']}/submit", {}),
        (
            "post",
            f"/relationships/{b['relationship_id']}/evidence",
            {"source_record_id": a["record_one"], "claim_supported": "Cross-workspace attempt."},
        ),
        (
            "post",
            "/relationships",
            {
                "source_organization_id": b["org1"]["id"],
                "target_organization_id": a["org1"]["id"],
                "relationship_type": "ownership",
                "description": "Cross workspace relationship must fail.",
                "evidence": [{"source_record_id": a["record_one"], "claim_supported": "x"}],
            },
        ),
        (
            "post",
            f"/procurement/notices/{b['notice_id']}/links/{b['link_id']}/review",
            {"decision": "confirm"},
        ),
        ("post", f"/discrepancies/{b['discrepancy_id']}/confirm", {"review_notes": "Cross"}),
        ("post", f"/discrepancies/{b['discrepancy_id']}/reject", {"review_notes": "Cross"}),
        ("post", f"/discrepancies/{b['discrepancy_id']}/notes", {"review_notes": "Cross"}),
        ("patch", f"/reports/{b['report_id']}", {"findings": "Cross-workspace edit."}),
        ("post", f"/reports/{b['report_id']}/export", {}),
    ]
    for method, path, payload in cross_writes:
        response = client.request(
            method.upper(), _ws(ws_a, path), headers=_h(admin_a["token"]), json=payload
        )
        assert response.status_code == 404, (method, path, response.text)

    # Opposite direction: a Reviewer in B (u_analyst) gets 404 for A review resources.
    for path, payload in (
        (f"/entity-candidates/{a['candidate_id']}/accept", {}),
        (f"/discrepancies/{a['discrepancy_id']}/confirm", {"review_notes": "Cross"}),
        (f"/relationships/{a['relationship_id']}/verify", {}),
        (f"/procurement/notices/{a['notice_id']}/links/{a['link_id']}/review", {"decision": "confirm"}),
    ):
        response = client.post(_ws(world["ws_b"], path), headers=_h(reviewer_b["token"]), json=payload)
        assert response.status_code == 404, (path, response.text)

    # B's data remained unchanged by all denied cross-workspace calls.
    b_org = client.get(_ws(world["ws_b"], f"/organizations/{b['org1']['id']}"), headers=_h(reviewer_b["token"])).json()
    assert b_org["canonical_name"] == b["org1"]["canonical_name"]
    b_candidate = client.get(_ws(world["ws_b"], f"/entity-candidates/{b['candidate_id']}"), headers=_h(reviewer_b["token"])).json()
    assert b_candidate["review_status"] == "pending"
    b_disc = client.get(_ws(world["ws_b"], f"/discrepancies/{b['discrepancy_id']}"), headers=_h(reviewer_b["token"])).json()
    assert b_disc["status"] == "pending"
    b_report = client.get(_ws(world["ws_b"], f"/reports/{b['report_id']}"), headers=_h(reviewer_b["token"])).json()
    assert b_report["findings"] != "Cross-workspace edit."
    b_notice = client.get(_ws(world["ws_b"], f"/procurement/notices/{b['notice_id']}"), headers=_h(reviewer_b["token"])).json()
    assert next(l for l in b_notice["organization_links"] if l["id"] == b["link_id"])["match_status"] == "proposed"


def test_composite_foreign_keys_reject_cross_workspace_child_records(client, db_session: Session):
    world = _build_world(client, db_session)
    ws_a = uuid.UUID(world["ws_a"])
    ws_b = uuid.UUID(world["ws_b"])
    a, b = world["a"], world["b"]

    def expect_integrity_error(row) -> None:
        db_session.add(row)
        try:
            db_session.commit()
            raise AssertionError(f"Cross-workspace row was accepted: {type(row).__name__}")
        except IntegrityError:
            db_session.rollback()

    expect_integrity_error(
        SourceRecord(
            workspace_id=ws_a,
            organization_id=uuid.UUID(b["org1"]["id"]),
            source_name="Cross workspace record",
            source_type=SourceType.REGISTRY,
            excerpt="Must be rejected.",
        )
    )
    expect_integrity_error(
        OrganizationAlias(
            workspace_id=ws_a,
            organization_id=uuid.UUID(b["org1"]["id"]),
            alias="Cross workspace alias",
        )
    )
    expect_integrity_error(
        Relationship(
            workspace_id=ws_a,
            source_organization_id=uuid.UUID(b["org1"]["id"]),
            target_organization_id=uuid.UUID(a["org1"]["id"]),
            relationship_type=RelationshipType.OWNERSHIP,
            description="Cross workspace relationship.",
        )
    )
    # Ordered pair is valid but both organizations belong to B while workspace_id is A.
    b_orgs = sorted([b["org1"]["id"], b["org2_id"]])
    expect_integrity_error(
        EntityCandidate(
            workspace_id=ws_a,
            organization_a_id=uuid.UUID(b_orgs[0]),
            organization_b_id=uuid.UUID(b_orgs[1]),
            match_score=50,
            match_explanation="Cross workspace candidate.",
            matching_signals={},
        )
    )
    expect_integrity_error(
        RelationshipEvidence(
            workspace_id=ws_a,
            relationship_id=uuid.UUID(a["relationship_id"]),
            source_record_id=uuid.UUID(b["record_one"]),
            evidence_excerpt="Cross workspace evidence.",
            claim_supported="Must be rejected.",
        )
    )
    expect_integrity_error(
        ResearchReportItem(
            workspace_id=ws_a,
            report_id=uuid.UUID(b["report_id"]),
            item_type=ReportItemType.ORGANIZATION,
            item_ref=b["org1"]["id"],
            item_id=uuid.UUID(b["org1"]["id"]),
            label="Cross workspace report item",
            snapshot={},
        )
    )
    expect_integrity_error(
        ProcurementNoticeMatchReview(
            workspace_id=ws_a,
            link_id=uuid.UUID(b["link_id"]),
            reviewer_id=uuid.UUID(world["reviewer_b"]["user_id"]),
            decision="confirm",
        )
    )

    # The parent rows still exist untouched in their own workspace.
    assert db_session.get(Organization, uuid.UUID(b["org1"]["id"])) is not None
    assert db_session.get(Relationship, uuid.UUID(a["relationship_id"])) is not None


# --------------------------------------------------------------------------- audit and attribution


def test_audit_and_review_attribution_use_authenticated_actor(client, db_session: Session):
    world = _build_world(client, db_session)
    ws_a = uuid.UUID(world["ws_a"])
    ws_b = uuid.UUID(world["ws_b"])
    a = world["a"]
    admin = world["admin_a"]
    reviewer = world["reviewer_b"]
    reviewer_id = uuid.UUID(reviewer["user_id"])

    def audit_row(action: str, workspace_id: uuid.UUID, entity_id: str | None = None) -> AuditLog:
        query = select(AuditLog).where(
            AuditLog.action == action,
            AuditLog.workspace_id == workspace_id,
        )
        if entity_id is not None:
            query = query.where(AuditLog.entity_id == uuid.UUID(entity_id))
        rows = db_session.scalars(query.order_by(AuditLog.created_at.desc())).all()
        assert rows, (action, workspace_id)
        return rows[0]

    def count(model) -> int:
        return int(db_session.scalar(select(func.count()).select_from(model)) or 0)

    # Organization creation audit attribution reflects the acting user and workspace.
    org_log = audit_row("organization.created", ws_a, a["org1"]["id"])
    assert org_log.actor_user_id == uuid.UUID(admin["user_id"])
    org_log_b = audit_row("organization.created", ws_b, world["b"]["org1"]["id"])
    assert org_log_b.actor_user_id == uuid.UUID(world["reviewer_b"]["user_id"])
    assert org_log.id != org_log_b.id

    # Client-supplied reviewer IDs for another user are rejected and create no rows/audit.
    other_user = admin["user_id"]
    before = {
        "audit": count(AuditLog),
        "discrepancy": count(DiscrepancyReview),
        "candidate": count(EntityReview),
        "relationship": count(RelationshipReview),
        "match": count(ProcurementNoticeMatchReview),
    }
    impersonation_attempts = [
        (f"/discrepancies/{a['discrepancy_id']}/confirm", {"reviewer_id": other_user}),
        (f"/entity-candidates/{a['candidate_id']}/accept", {"reviewer_id": other_user}),
        (f"/relationships/{a['relationship_id']}/verify", {"reviewer_id": other_user}),
        (
            f"/procurement/notices/{a['notice_id']}/links/{a['link_id']}/review",
            {"decision": "confirm", "reviewer_id": other_user},
        ),
    ]
    for path, payload in impersonation_attempts:
        response = client.post(_ws(world["ws_a"], path), headers=_h(reviewer["token"]), json=payload)
        assert response.status_code == 403, (path, response.text)
    assert count(AuditLog) == before["audit"]
    assert count(DiscrepancyReview) == before["discrepancy"]
    assert count(EntityReview) == before["candidate"]
    assert count(RelationshipReview) == before["relationship"]
    assert count(ProcurementNoticeMatchReview) == before["match"]
    assert client.get(_ws(world["ws_a"], f"/discrepancies/{a['discrepancy_id']}"), headers=_h(reviewer["token"])).json()["status"] == "pending"

    # Review records and audit events use the authenticated reviewer.
    discrepancy = client.post(
        _ws(world["ws_a"], f"/discrepancies/{a['discrepancy_id']}/confirm"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Attribution check."},
    )
    assert discrepancy.status_code == 200, discrepancy.text
    assert discrepancy.json()["review_history"][0]["reviewer_id"] == str(reviewer_id)
    discrepancy_audit = audit_row("discrepancy.confirm", ws_a, a["discrepancy_id"])
    assert discrepancy_audit.actor_user_id == reviewer_id
    assert discrepancy_audit.workspace_id == ws_a

    candidate = client.post(
        _ws(world["ws_a"], f"/entity-candidates/{a['candidate_id']}/accept"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Attribution check."},
    )
    assert candidate.status_code == 200, candidate.text
    candidate_review = db_session.scalars(
        select(EntityReview).where(EntityReview.candidate_id == uuid.UUID(a["candidate_id"]))
    ).first()
    assert candidate_review is not None and candidate_review.reviewer_id == reviewer_id
    candidate_audit = audit_row("entity_candidate.accept", ws_a, a["candidate_id"])
    assert candidate_audit.actor_user_id == reviewer_id

    rel = client.post(
        _ws(world["ws_a"], f"/relationships/{a['relationship_id']}/verify"),
        headers=_h(reviewer["token"]),
        json={"review_notes": "Attribution check."},
    )
    assert rel.status_code == 200, rel.text
    rel_review = db_session.scalars(
        select(RelationshipReview)
        .where(RelationshipReview.relationship_id == uuid.UUID(a["relationship_id"]))
        .order_by(RelationshipReview.created_at.desc())
    ).first()
    assert rel_review is not None and rel_review.reviewer_id == reviewer_id
    rel_audit = audit_row("relationship.verified", ws_a, a["relationship_id"])
    assert rel_audit.actor_user_id == reviewer_id

    match = client.post(
        _ws(world["ws_a"], f"/procurement/notices/{a['notice_id']}/links/{a['link_id']}/review"),
        headers=_h(reviewer["token"]),
        json={"decision": "confirm", "review_notes": "Attribution check."},
    )
    assert match.status_code == 200, match.text
    assert match.json()["review"]["reviewer_id"] == str(reviewer_id)
    match_review = db_session.scalars(
        select(ProcurementNoticeMatchReview).where(
            ProcurementNoticeMatchReview.link_id == uuid.UUID(a["link_id"])
        )
    ).first()
    assert match_review is not None and match_review.reviewer_id == reviewer_id
    match_audit = audit_row("procurement.match_confirmed", ws_a, a["link_id"])
    assert match_audit.actor_user_id == reviewer_id

    export = client.post(
        _ws(world["ws_a"], f"/reports/{a['report_id']}/export"), headers=_h(reviewer["token"])
    )
    assert export.status_code == 200, export.text
    export_audit = audit_row("report.exported", ws_a, a["report_id"])
    assert export_audit.actor_user_id == reviewer_id

    # Review/export actions attributed to the reviewer landed in workspace A,
    # not workspace B. (The reviewer is also Admin in B and seeded B earlier.)
    review_actions = [
        "discrepancy.confirm",
        "entity_candidate.accept",
        "relationship.verified",
        "procurement.match_confirmed",
        "report.exported",
    ]
    assert db_session.scalar(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.actor_user_id == reviewer_id,
            AuditLog.workspace_id == ws_b,
            AuditLog.action.in_(review_actions),
        )
    ) == 0
    for action in review_actions:
        assert db_session.scalar(
            select(func.count()).select_from(AuditLog).where(
                AuditLog.action == action,
                AuditLog.workspace_id == ws_a,
                AuditLog.actor_user_id == reviewer_id,
            )
        ) == 1, action
