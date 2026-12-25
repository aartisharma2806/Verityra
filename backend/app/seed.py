"""Seed sample data for local development.

The records created here are fictional sample data. They are marked as demo in
their source names and excerpts, and they carry no source URLs because no real
source exists for them.

Usage (from the ``backend`` folder)::

    ./.venv/Scripts/python.exe -m app.seed

The script is idempotent: records that already exist (by deterministic id) are
skipped.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.evidence import DocumentType, SourceDocument, SourceRecord, SourceType
from app.models.organization import AliasType, Organization, OrganizationAlias, OrganizationStatus
from app.models.user import User, Workspace, WorkspaceMember, WorkspaceRole
from app.services.audit import record_audit

DEMO_NAMESPACE = uuid.UUID("2f4b2c1e-9a3d-4c8e-8b6a-5d1e7c9f3a20")
DEMO_EXCERPT = "Sample record for demonstration only. Not from a real source."


def demo_id(kind: str, key: str) -> uuid.UUID:
    return uuid.uuid5(DEMO_NAMESPACE, f"verityra.demo:{kind}:{key}")


DEMO_WORKSPACES = [
    {
        "key": "verityra-research",
        "name": "Verityra Research",
        "slug": "verityra-research",
        "description": "Demo workspace for research analysts.",
    },
    {
        "key": "procurement-watch",
        "name": "Public Procurement Watch",
        "slug": "procurement-watch",
        "description": "Demo workspace for procurement monitoring.",
    },
]

DEMO_USERS = [
    {"key": "maya-chen", "email": "maya.chen@demo.verityra.invalid", "full_name": "Maya Chen"},
    {"key": "idris-bello", "email": "idris.bello@demo.verityra.invalid", "full_name": "Idris Bello"},
    {"key": "sofia-marin", "email": "sofia.marin@demo.verityra.invalid", "full_name": "Sofia Marin"},
]

DEMO_MEMBERSHIPS = [
    ("verityra-research", "maya-chen", WorkspaceRole.ANALYST),
    ("verityra-research", "idris-bello", WorkspaceRole.REVIEWER),
    ("verityra-research", "sofia-marin", WorkspaceRole.ADMIN),
    ("procurement-watch", "maya-chen", WorkspaceRole.ANALYST),
    ("procurement-watch", "sofia-marin", WorkspaceRole.ADMIN),
]

# Source name -> (source type, document type, title template)
SOURCE_TEMPLATES: dict[str, tuple[SourceType, DocumentType, str]] = {
    "Companies Registry extract": (
        SourceType.REGISTRY,
        DocumentType.REGISTRY_FILING,
        "Registry filing — {name}",
    ),
    "Procurement notices portal": (
        SourceType.PROCUREMENT,
        DocumentType.PROCUREMENT_NOTICE,
        "Procurement notice — {name}",
    ),
    "Official gazette": (
        SourceType.GAZETTE,
        DocumentType.GAZETTE_NOTICE,
        "Gazette notice — {name}",
    ),
    "Procurement awards register": (
        SourceType.AWARD,
        DocumentType.AWARD_NOTICE,
        "Award notice — {name}",
    ),
}

DEMO_ORGANIZATIONS = [
    {
        "key": "org-aurelia-civic",
        "canonical_name": "Aurelia Civic Systems",
        "registration_identifier": "NL-KVK-88412031",
        "identifier_type": "Chamber of Commerce",
        "country": "Netherlands",
        "sector": "Civic infrastructure",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [
            ("Aurelia Civic Systems B.V.", AliasType.LEGAL_NAME),
            ("Aurelia Civic NL", AliasType.TRADING_NAME),
        ],
        "sources": ["Companies Registry extract", "Official gazette", "Procurement notices portal"],
    },
    {
        "key": "org-briarwood-works",
        "canonical_name": "Briarwood Public Works Ltd",
        "registration_identifier": "UK-COH-11482093",
        "identifier_type": "Company number",
        "country": "United Kingdom",
        "sector": "Public works",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [
            ("Briarwood Public Works Limited", AliasType.LEGAL_NAME),
            ("Briarwood Works", AliasType.TRADING_NAME),
        ],
        "sources": ["Companies Registry extract", "Official gazette"],
    },
    {
        "key": "org-calder-finch",
        "canonical_name": "Calder & Finch Analytics",
        "registration_identifier": "DE-HRB-4471920",
        "identifier_type": "Commercial register",
        "country": "Germany",
        "sector": "Data and analytics",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Calder and Finch Analytics", AliasType.TRADING_NAME)],
        "sources": ["Companies Registry extract", "Official gazette", "Procurement notices portal"],
    },
    {
        "key": "org-dunmore-transit",
        "canonical_name": "Dunmore Transit Engineering",
        "registration_identifier": "IE-CRO-602914",
        "identifier_type": "Companies Registration Office",
        "country": "Ireland",
        "sector": "Transport engineering",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [
            ("Dunmore Rail Engineering Ltd", AliasType.LEGAL_NAME),
            ("Dunmore Transit", AliasType.ABBREVIATION),
        ],
        "sources": [
            "Companies Registry extract",
            "Procurement notices portal",
            "Procurement awards register",
            "Official gazette",
        ],
    },
    {
        "key": "org-eldermere-env",
        "canonical_name": "Eldermere Environmental Services",
        "registration_identifier": "NO-ORG-928441732",
        "identifier_type": "Organization number",
        "country": "Norway",
        "sector": "Environmental services",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Eldermere Environmental", AliasType.ABBREVIATION)],
        "sources": ["Companies Registry extract", "Procurement notices portal"],
    },
    {
        "key": "org-fenwick-harbour",
        "canonical_name": "Fenwick Harbour Logistics",
        "registration_identifier": "UK-COH-09884217",
        "identifier_type": "Company number",
        "country": "United Kingdom",
        "sector": "Port logistics",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [
            ("Fenwick Harbour Ltd", AliasType.LEGAL_NAME),
            ("Fenwick Logistics", AliasType.TRADING_NAME),
        ],
        "sources": ["Companies Registry extract", "Procurement notices portal"],
    },
    {
        "key": "org-glenrose-facilities",
        "canonical_name": "Glenrose Facilities Group",
        "registration_identifier": "FR-RCS-812459003",
        "identifier_type": "Trade register",
        "country": "France",
        "sector": "Facilities management",
        "status": OrganizationStatus.UNDER_REVIEW,
        "aliases": [("Glenrose Facilities", AliasType.ABBREVIATION)],
        "sources": ["Procurement awards register"],
    },
    {
        "key": "org-halden-data",
        "canonical_name": "Halden Data Collective",
        "registration_identifier": "SE-BOLAG-556812-4091",
        "identifier_type": "Registration number",
        "country": "Sweden",
        "sector": "Data services",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Halden Data", AliasType.ABBREVIATION)],
        "sources": ["Companies Registry extract", "Procurement notices portal"],
    },
    {
        "key": "org-iverna-bridge",
        "canonical_name": "Iverna Bridge Partners",
        "registration_identifier": "ES-RM-2148097",
        "identifier_type": "Mercantile register",
        "country": "Spain",
        "sector": "Civil engineering",
        "status": OrganizationStatus.INACTIVE,
        "aliases": [("Iverna Bridge", AliasType.ABBREVIATION)],
        "sources": ["Companies Registry extract", "Official gazette"],
    },
    {
        "key": "org-dunmore-transit-ie",
        "canonical_name": "Dunmore Transit Engineering Ltd",
        "registration_identifier": "IE-CRO-602915",
        "identifier_type": "Companies Registration Office",
        "country": "Ireland",
        "sector": "Transport engineering",
        "address": "14 Harbour Quay, Dublin",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Dunmore Transit Engineering", AliasType.ABBREVIATION)],
        "sources": ["Companies Registry extract"],
    },
    {
        "key": "org-halden-data-ab",
        "canonical_name": "Halden Data Collective AB",
        "registration_identifier": None,
        "identifier_type": None,
        "country": "Sweden",
        "sector": "Data services",
        "address": "5 Kungsgatan, Stockholm",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Halden Data Collective Sweden", AliasType.LEGAL_NAME)],
        "sources": ["Companies Registry extract"],
    },
    {
        "key": "org-jarrow-marine",
        "canonical_name": "Jarrow Marine Surveyors",
        "registration_identifier": "UK-COH-07743120",
        "identifier_type": "Company number",
        "country": "United Kingdom",
        "sector": "Marine surveying",
        "status": OrganizationStatus.ACTIVE,
        "aliases": [("Jarrow Marine", AliasType.ABBREVIATION)],
        "sources": ["Companies Registry extract"],
    },
]


# Structured values extracted from specific demo source records. A few values
# differ on purpose so the deterministic discrepancy rules have demo material.
# The original demo excerpts stay unchanged.
DEMO_EXTRACTED_FIELDS: dict[tuple[str, str], dict[str, str]] = {
    ("org-aurelia-civic", "Companies Registry extract"): {
        "legal_name": "Aurelia Civic Systems B.V.",
        "registration_identifier": "NL-KVK-88412031",
        "country": "Netherlands",
        "address": "12 Meridiaanweg, Rotterdam",
    },
    ("org-aurelia-civic", "Official gazette"): {
        "legal_name": "Aurelia Civic Systems N.V.",
        "registration_identifier": "NL-KVK-88412031",
        "country": "Netherlands",
    },
    ("org-aurelia-civic", "Procurement notices portal"): {
        "legal_name": "Aurelia Civic Systems B.V.",
        "address": "14 Meridiaanweg, Rotterdam",
    },
    ("org-briarwood-works", "Companies Registry extract"): {
        "legal_name": "Briarwood Public Works Limited",
        "registration_identifier": "UK-COH-11482093",
        "country": "United Kingdom",
    },
    ("org-briarwood-works", "Official gazette"): {
        "legal_name": "Briarwood Public Works Limited",
        "registration_identifier": "UK-COH-88482093",
        "country": "United Kingdom",
    },
}


def _seed_workspaces_and_users(db: Session) -> None:
    workspace_ids: dict[str, uuid.UUID] = {}
    for item in DEMO_WORKSPACES:
        workspace_id = demo_id("workspace", item["key"])
        workspace_ids[item["key"]] = workspace_id
        if db.get(Workspace, workspace_id) is None:
            db.add(
                Workspace(
                    id=workspace_id,
                    name=item["name"],
                    slug=item["slug"],
                    description=item["description"],
                )
            )

    user_ids: dict[str, uuid.UUID] = {}
    for item in DEMO_USERS:
        user_id = demo_id("user", item["key"])
        user_ids[item["key"]] = user_id
        if db.get(User, user_id) is None:
            db.add(User(id=user_id, email=item["email"], full_name=item["full_name"]))

    db.flush()

    for workspace_key, user_key, role in DEMO_MEMBERSHIPS:
        member_id = demo_id("membership", f"{workspace_key}:{user_key}")
        if db.get(WorkspaceMember, member_id) is None:
            db.add(
                WorkspaceMember(
                    id=member_id,
                    workspace_id=workspace_ids[workspace_key],
                    user_id=user_ids[user_key],
                    role=role,
                )
            )
    db.flush()


def _seed_organizations(db: Session) -> tuple[int, int]:
    created = 0
    skipped = 0
    now = datetime.now(timezone.utc)
    workspace_id = demo_id("workspace", "verityra-research")

    for org_index, item in enumerate(DEMO_ORGANIZATIONS):
        organization_id = demo_id("organization", item["key"])
        if db.get(Organization, organization_id) is not None:
            skipped += 1
            # Backfill structured values on demo records created before M6 so
            # existing demo workspaces get comparable values without a reset.
            for record_index, source_name in enumerate(item["sources"]):
                record = db.get(
                    SourceRecord, demo_id("source-record", f"{item['key']}:{record_index}")
                )
                extracted = DEMO_EXTRACTED_FIELDS.get((item["key"], source_name))
                if record is not None and extracted and record.extracted_fields is None:
                    record.extracted_fields = extracted
            continue

        organization = Organization(
            id=organization_id,
            workspace_id=workspace_id,
            canonical_name=item["canonical_name"],
            registration_identifier=item["registration_identifier"],
            identifier_type=item["identifier_type"],
            country=item["country"],
            sector=item["sector"],
            address=item.get("address"),
            description="Sample organization record for the Verityra demo workspace.",
            status=item["status"],
        )
        for alias_text, alias_type in item["aliases"]:
            organization.aliases.append(
                OrganizationAlias(
                    id=demo_id("alias", f"{item['key']}:{alias_text}"),
                    workspace_id=workspace_id,
                    alias=alias_text,
                    alias_type=alias_type,
                )
            )
        db.add(organization)

        for record_index, source_name in enumerate(item["sources"]):
            source_type, document_type, title_template = SOURCE_TEMPLATES[source_name]
            retrieved_at = now - timedelta(days=org_index * 3 + record_index + 1)
            document_id = demo_id("source-document", f"{item['key']}:{record_index}")
            db.add(
                SourceDocument(
                    id=document_id,
                    workspace_id=workspace_id,
                    title=title_template.format(name=item["canonical_name"]),
                    source_name=f"{source_name} (demo)",
                    document_type=document_type,
                    url=None,
                    publication_date=date(retrieved_at.year, retrieved_at.month, retrieved_at.day),
                    retrieved_at=retrieved_at,
                )
            )
            db.add(
                SourceRecord(
                    id=demo_id("source-record", f"{item['key']}:{record_index}"),
                    workspace_id=workspace_id,
                    organization_id=organization_id,
                    source_document_id=document_id,
                    source_name=f"{source_name} (demo)",
                    source_type=source_type,
                    external_reference=f"DEMO-{org_index + 1:02d}-{record_index + 1:02d}",
                    source_url=None,
                    retrieved_at=retrieved_at,
                    excerpt=DEMO_EXCERPT,
                    extracted_fields=DEMO_EXTRACTED_FIELDS.get((item["key"], source_name)),
                )
            )
        created += 1

    db.flush()
    if created > 0:
        record_audit(
            db,
            action="demo_data.seeded",
            entity_type="workspace",
            entity_id=workspace_id,
            summary="Seeded fictional demo organizations, workspaces and users.",
            details={"organizations_created": created},
            workspace_id=workspace_id,
        )
    db.commit()
    return created, skipped


def seed_database(db: Session) -> tuple[int, int]:
    """Seed demo data into the given session and return (created, skipped)."""
    _seed_workspaces_and_users(db)
    return _seed_organizations(db)


def seed() -> tuple[int, int]:
    with SessionLocal() as db:
        return seed_database(db)


if __name__ == "__main__":
    created, skipped = seed()
    print(f"Seed complete: {created} organizations created, {skipped} skipped (already present).")
