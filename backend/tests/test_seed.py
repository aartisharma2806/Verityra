"""Demo seed: idempotent, fictional, and without invented source URLs."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.evidence import SourceDocument, SourceRecord
from app.models.organization import Organization, OrganizationAlias
from app.models.user import User, Workspace, WorkspaceMember
from app.seed import seed_database


def test_seed_is_idempotent(db_session: Session):
    first = seed_database(db_session)
    assert first == (12, 0)

    second = seed_database(db_session)
    assert second == (0, 12)

    assert db_session.scalar(select(func.count()).select_from(Organization)) == 12
    assert db_session.scalar(select(func.count()).select_from(OrganizationAlias)) > 10
    assert db_session.scalar(select(func.count()).select_from(Workspace)) == 2
    assert db_session.scalar(select(func.count()).select_from(User)) == 3
    assert db_session.scalar(select(func.count()).select_from(WorkspaceMember)) == 5


def test_seed_populates_extracted_fields_for_demo_discrepancies(db_session: Session):
    seed_database(db_session)
    records = db_session.scalars(
        select(SourceRecord).where(SourceRecord.extracted_fields.is_not(None))
    ).all()
    assert len(records) >= 5
    assert all("source_url" not in (record.extracted_fields or {}) for record in records)
    legal_names = {
        (record.extracted_fields or {}).get("legal_name")
        for record in records
        if record.external_reference.startswith("DEMO-01-")
    }
    assert "Aurelia Civic Systems B.V." in legal_names
    assert "Aurelia Civic Systems N.V." in legal_names
    identifiers = {
        (record.extracted_fields or {}).get("registration_identifier")
        for record in records
        if record.external_reference.startswith("DEMO-02-")
    }
    assert len(identifiers) == 2


def test_seed_does_not_invent_source_urls(db_session: Session):
    seed_database(db_session)
    record_urls = db_session.scalar(
        select(func.count()).select_from(SourceRecord).where(SourceRecord.source_url.is_not(None))
    )
    document_urls = db_session.scalar(
        select(func.count()).select_from(SourceDocument).where(SourceDocument.url.is_not(None))
    )
    assert record_urls == 0
    assert document_urls == 0
