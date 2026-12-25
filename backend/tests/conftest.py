"""Pytest fixtures: a dedicated migrated test database and per-test rollback.

Tests use ``<database>_test`` derived from DATABASE_URL (or TEST_DATABASE_URL).
Each test runs inside an outer transaction that is rolled back, so tests stay
isolated even though the application code commits.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Generator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.database import get_db
from app.main import app
from app.services.email import EmailMessage, get_email_sender

BACKEND_DIR = Path(__file__).resolve().parents[1]

BUSINESS_PREFIXES = (
    "/api/v1/organizations",
    "/api/v1/entity-candidates",
    "/api/v1/relationships",
    "/api/v1/procurement",
    "/api/v1/evidence",
    "/api/v1/discrepancies",
    "/api/v1/reports",
)


class WorkspaceTestClient(TestClient):
    """Test client that maps legacy business paths to the active workspace.

    Existing M1-M6 tests keep their path constants. The request still goes to
    the real workspace-scoped route and authentication is never bypassed.
    """

    workspace_id: uuid.UUID | None = None

    def request(self, method, url, *args, **kwargs):
        if self.workspace_id is not None and isinstance(url, str):
            for prefix in BUSINESS_PREFIXES:
                if url == prefix or url.startswith(prefix + "/") or url.startswith(prefix + "?"):
                    url = f"/api/v1/workspaces/{self.workspace_id}{url[len('/api/v1'):]}"
                    break
        return super().request(method, url, *args, **kwargs)


def _resolve_test_database_url() -> str:
    override = os.getenv("TEST_DATABASE_URL")
    if override:
        return override
    url = make_url(get_settings().database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.attributes["sqlalchemy_url"] = database_url
    return config


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url_str = _resolve_test_database_url()
    url = make_url(url_str)
    assert url.database and url.database.endswith("_test"), "Tests only run against a database ending in _test."
    connection_args = {
        "host": url.host,
        "port": url.port or 5432,
        "user": url.username,
        "password": url.password,
    }
    try:
        with psycopg.connect(dbname=url.database, **connection_args):
            pass
    except psycopg.OperationalError:
        with psycopg.connect(dbname="postgres", autocommit=True, **connection_args) as admin:
            with admin.cursor() as cursor:
                cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (url.database,))
                if cursor.fetchone() is None:
                    cursor.execute(f'CREATE DATABASE "{url.database}"')
    return url_str


@pytest.fixture(scope="session")
def migrated_engine(test_database_url: str) -> Generator[Engine, None, None]:
    """Apply migrations from scratch on the test database for this session."""
    config = alembic_config(test_database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    engine = create_engine(test_database_url, poolclass=NullPool)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def connection(migrated_engine: Engine) -> Generator:
    connection = migrated_engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()


@pytest.fixture()
def session_factory(connection) -> sessionmaker[Session]:
    return sessionmaker(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
        autoflush=False,
    )


@pytest.fixture()
def db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


class RecordingEmailSender:
    """Test double for the email sender. Keeps the raw token for flow tests."""

    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.messages.append(message)

    def last_token(self, kind: str) -> str:
        for message in reversed(self.messages):
            if message.kind == kind:
                return message.token
        raise AssertionError(f"No {kind} message was recorded.")


@pytest.fixture()
def email_outbox() -> RecordingEmailSender:
    return RecordingEmailSender()


@pytest.fixture()
def client(
    session_factory: sessionmaker[Session], email_outbox: RecordingEmailSender
) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_email_sender] = lambda: email_outbox
    with WorkspaceTestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def organization_workspace_id(db_session: Session, organization_id: str | uuid.UUID) -> uuid.UUID:
    from app.models.organization import Organization

    organization = db_session.get(Organization, uuid.UUID(str(organization_id)))
    assert organization is not None
    return organization.workspace_id


TEST_PASSWORD = "Verityra-Test-Password-1"
TEST_USER_NAME = "Test Analyst"


@pytest.fixture()
def auth_client(client: TestClient) -> TestClient:
    """A client signed in as a real registered user. No auth bypass is used."""
    email = f"analyst-{uuid.uuid4().hex[:12]}@example.org"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": TEST_USER_NAME, "password": TEST_PASSWORD},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    client.headers.update({"Authorization": f"Bearer {body['access_token']}"})
    client.workspace_id = uuid.UUID(body["user"]["memberships"][0]["workspace_id"])
    return client
