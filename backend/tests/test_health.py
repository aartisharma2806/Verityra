"""Health checks and database connectivity."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session


def test_health_liveness(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "verityra-api"
    assert body["version"] == "0.7.2"


def test_health_ready_reports_database(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_database_connection(db_session: Session):
    assert db_session.execute(text("SELECT 1")).scalar_one() == 1
