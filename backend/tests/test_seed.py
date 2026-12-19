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
