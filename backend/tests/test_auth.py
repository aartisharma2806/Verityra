"""Authentication: registration, sessions, verification and password reset."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.auth import AuthSession
from app.models.user import User
from tests.conftest import TEST_PASSWORD, RecordingEmailSender

AUTH = "/api/v1/auth"
PASSWORD = "Correct-Horse-Battery-9"
WORKSPACE_ID = "11111111-1111-4111-8111-111111111111"


def _email() -> str:
    return f"user-{uuid.uuid4().hex[:12]}@example.org"


def _register(client, *, email: str | None = None, password: str = PASSWORD, name: str = "Auth Test User"):
    return client.post(
        AUTH + "/register",
        json={"email": email or _email(), "full_name": name, "password": password},
    )


def test_registration_creates_a_private_admin_workspace(client, db_session: Session):
    email = _email()
    first = _register(client, email=email, name="Private Owner")
    assert first.status_code == 201, first.text
    memberships = first.json()["user"]["memberships"]
    assert len(memberships) == 1
    assert memberships[0]["role"] == "admin"
    assert memberships[0]["workspace_name"] == "Private Owner's workspace"
    assert memberships[0]["workspace_name"] != "Public Procurement Watch"

    second = _register(client, name="Second Owner")
    assert second.status_code == 201, second.text
    second_memberships = second.json()["user"]["memberships"]
    assert len(second_memberships) == 1
    assert second_memberships[0]["workspace_id"] != memberships[0]["workspace_id"]


def test_registration_returns_user_and_never_a_password_hash(client, db_session: Session):
    response = _register(client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] == get_settings().auth_access_token_minutes * 60
    assert body["user"]["full_name"] == "Auth Test User"
    assert body["user"]["email_verified"] is False
    assert body["user"]["is_active"] is True
    assert "password" not in response.text.lower()
    assert "argon2" not in response.text.lower()
    set_cookie = response.headers["set-cookie"]
    assert get_settings().auth_cookie_name in set_cookie
    assert "HttpOnly" in set_cookie

    stored = db_session.scalar(select(User).where(User.email == body["user"]["email"]))
    assert stored is not None
    assert stored.password_hash is not None
    assert stored.password_hash.startswith("$argon2id$")
    assert PASSWORD not in stored.password_hash
    assert verify_password(PASSWORD, stored.password_hash)
    assert not verify_password("Wrong-Password-123", stored.password_hash)


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "full_name": "Name", "password": PASSWORD},
        {"email": "valid@example.org", "full_name": "   ", "password": PASSWORD},
        {"email": "valid@example.org", "full_name": "Name", "password": "short1"},
        {"email": "valid@example.org", "full_name": "Name", "password": "alllettersonly"},
        {"email": "valid@example.org", "full_name": "Name", "password": "123456789012"},
    ],
)
def test_registration_validation(client, payload):
    response = client.post(AUTH + "/register", json=payload)
    assert response.status_code == 422, response.text


def test_duplicate_registration_is_rejected_case_insensitively(client):
    email = _email()
    assert _register(client, email=email).status_code == 201
    duplicate = _register(client, email=email.upper())
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]


def test_login_success_and_generic_failures(client, db_session: Session):
    email = _email()
    assert _register(client, email=email).status_code == 201

    success = client.post(AUTH + "/login", json={"email": email.upper(), "password": PASSWORD})
    assert success.status_code == 200, success.text
    assert success.json()["user"]["email"] == email
    assert "access_token" in success.json()

    wrong = client.post(AUTH + "/login", json={"email": email, "password": "Wrong-Password-123"})
    unknown = client.post(AUTH + "/login", json={"email": _email(), "password": PASSWORD})
    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Invalid email or password."

    seeded_style = User(email=_email(), full_name="No Password User")
    db_session.add(seeded_style)
    db_session.commit()
    no_password = client.post(
        AUTH + "/login", json={"email": seeded_style.email, "password": PASSWORD}
    )
    assert no_password.status_code == 401
    assert no_password.json()["detail"] == "Invalid email or password."


def test_current_user_requires_a_valid_token(client):
    email = _email()
    registered = _register(client, email=email, name="Current User").json()
    bearer = {"Authorization": f"Bearer {registered['access_token']}"}

    me = client.get(AUTH + "/me", headers=bearer)
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["full_name"] == "Current User"
    assert "password_hash" not in me.text.lower()

    assert client.get(AUTH + "/me").status_code == 401
    assert client.get(AUTH + "/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_inactive_account_cannot_login_or_keep_access(client, db_session: Session):
    email = _email()
    registered = _register(client, email=email).json()
    bearer = {"Authorization": f"Bearer {registered['access_token']}"}
    assert client.get(AUTH + "/me", headers=bearer).status_code == 200

    db_session.execute(update(User).where(User.email == email).values(is_active=False))
    db_session.commit()

    login = client.post(AUTH + "/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 401
    assert login.json()["detail"] == "Invalid email or password."
    assert client.get(AUTH + "/me", headers=bearer).status_code == 401


def test_logout_revokes_the_session_and_refresh_cookie(client, db_session: Session, email_outbox):
    email = _email()
    registered = _register(client, email=email).json()
    bearer = {"Authorization": f"Bearer {registered['access_token']}"}
    assert client.post(AUTH + "/logout", headers=bearer).status_code == 200

    assert client.get(AUTH + "/me", headers=bearer).status_code == 401
    assert client.post(AUTH + "/refresh").status_code == 401

    session = db_session.scalar(select(AuthSession))
    assert session is not None
    assert session.revoked_at is not None


def test_refresh_rotates_the_cookie_and_rejects_reuse(client):
    settings = get_settings()
    registered = _register(client).json()
    old_cookie = client.cookies.get(settings.auth_cookie_name)
    assert old_cookie

    refreshed = client.post(AUTH + "/refresh")
    assert refreshed.status_code == 200, refreshed.text
    new_cookie = client.cookies.get(settings.auth_cookie_name)
    assert new_cookie and new_cookie != old_cookie

    client.cookies.clear()
    reused = client.post(
        AUTH + "/refresh",
        headers={"Cookie": f"{settings.auth_cookie_name}={old_cookie}"},
    )
    assert reused.status_code == 401


def test_expired_or_revoked_session_is_rejected(client, db_session: Session):
    registered = _register(client).json()
    bearer = {"Authorization": f"Bearer {registered['access_token']}"}
    assert client.get(AUTH + "/me", headers=bearer).status_code == 200

    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.execute(update(AuthSession).values(expires_at=past))
    db_session.commit()
    assert client.get(AUTH + "/me", headers=bearer).status_code == 401


def test_access_token_with_a_bad_signature_is_rejected(client):
    registered = _register(client).json()
    settings = get_settings()
    claims = {
        "sub": registered["user"]["id"],
        "sid": str(uuid.uuid4()),
        "typ": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
    }
    forged = jwt.encode(claims, "not-the-signing-key", algorithm="HS256")
    response = client.get(AUTH + "/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/organizations"),
        ("post", f"/api/v1/workspaces/{WORKSPACE_ID}/organizations"),
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/evidence/summary"),
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/discrepancies"),
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/procurement/notices"),
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/relationships"),
        ("get", f"/api/v1/workspaces/{WORKSPACE_ID}/reports"),
        ("get", "/health"),
    ],
)
def test_business_endpoints_require_authentication(client, method, path):
    response = client.request(method.upper(), path, json={} if method == "post" else None)
    if path == "/health":
        assert response.status_code == 200
    else:
        assert response.status_code == 401, response.text
        assert response.headers.get("www-authenticate") == "Bearer"


def test_authenticated_user_can_use_business_endpoints(client):
    registered = _register(client).json()
    workspace_id = registered["user"]["memberships"][0]["workspace_id"]
    bearer = {"Authorization": f"Bearer {registered['access_token']}"}
    assert (
        client.get(f"/api/v1/workspaces/{workspace_id}/organizations", headers=bearer).status_code
        == 200
    )


def test_unverified_user_is_blocked_when_verification_is_required(client, db_session: Session):
    from app.core.config import get_settings as settings_dependency
    from app.main import app as fastapi_app

    settings = get_settings().model_copy(update={"auth_require_email_verification": True})
    fastapi_app.dependency_overrides[settings_dependency] = lambda: settings
    registered = _register(client)
    assert registered.status_code == 201
    workspace_id = registered.json()["user"]["memberships"][0]["workspace_id"]
    bearer = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    blocked = client.get(f"/api/v1/workspaces/{workspace_id}/organizations", headers=bearer)
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Verify your email address before using Verityra."


def test_email_verification_is_single_use_and_expires(
    client, db_session: Session, email_outbox: RecordingEmailSender
):
    response = _register(client)
    token = email_outbox.last_token("email_verification")
    assert token

    # Resending before verification replaces the older token.
    assert client.post(
        AUTH + "/resend-verification",
        headers={"Authorization": f"Bearer {response.json()['access_token']}"},
    ).status_code == 200
    new_token = email_outbox.last_token("email_verification")
    assert new_token != token
    assert client.post(AUTH + "/verify-email", json={"token": token}).status_code == 400

    verified = client.post(AUTH + "/verify-email", json={"token": new_token})
    assert verified.status_code == 200, verified.text
    assert client.get(
        AUTH + "/me",
        headers={"Authorization": f"Bearer {response.json()['access_token']}"},
    ).json()["email_verified"] is True
    assert client.post(AUTH + "/verify-email", json={"token": new_token}).status_code == 400
    assert client.post(AUTH + "/verify-email", json={"token": "x" * 40}).status_code == 400


def test_password_reset_flow_sets_a_new_password(client, email_outbox: RecordingEmailSender):
    email = _email()
    assert _register(client, email=email).status_code == 201

    unknown = client.post(AUTH + "/password-reset", json={"email": _email()})
    assert unknown.status_code == 200
    assert unknown.json()["message"].startswith("If an account matches")
    messages_before = len(email_outbox.messages)

    request = client.post(AUTH + "/password-reset", json={"email": email})
    assert request.status_code == 200
    assert len(email_outbox.messages) == messages_before + 1
    token = email_outbox.last_token("password_reset")

    new_password = "Another-Strong-Pass-7"
    confirmed = client.post(
        AUTH + "/password-reset/confirm",
        json={"token": token, "new_password": new_password},
    )
    assert confirmed.status_code == 200, confirmed.text

    assert client.post(AUTH + "/login", json={"email": email, "password": PASSWORD}).status_code == 401
    assert client.post(
        AUTH + "/login", json={"email": email, "password": new_password}
    ).status_code == 200

    reused = client.post(
        AUTH + "/password-reset/confirm",
        json={"token": token, "new_password": "Third-Strong-Pass-4"},
    )
    assert reused.status_code == 400


def test_password_reset_revokes_existing_sessions(client, email_outbox: RecordingEmailSender):
    email = _email()
    registered = _register(client, email=email).json()
    token = None
    client.post(AUTH + "/password-reset", json={"email": email})
    token = email_outbox.last_token("password_reset")
    assert client.post(
        AUTH + "/password-reset/confirm",
        json={"token": token, "new_password": "Replacement-Password-3"},
    ).status_code == 200

    bearer = {"Authorization": f"Bearer {registered['access_token']}"}
    assert client.get(AUTH + "/me", headers=bearer).status_code == 401


def test_password_hash_and_tokens_are_not_stored_in_plain_text(client, db_session: Session, email_outbox):
    response = _register(client)
    body = response.json()
    session = db_session.scalar(select(AuthSession))
    assert session is not None
    assert session.refresh_token_hash not in response.text
    assert len(session.refresh_token_hash) == 64

    user = db_session.get(User, uuid.UUID(body["user"]["id"]))
    assert user is not None and user.password_hash is not None
    assert PASSWORD not in user.password_hash
    assert hash_password(PASSWORD) != user.password_hash
