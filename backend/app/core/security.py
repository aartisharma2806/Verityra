"""Password hashing, opaque token helpers and access-token signing.

Passwords are hashed with Argon2id (the default of ``argon2-cffi``). Refresh,
reset and verification tokens are random opaque values. Only their SHA-256
digest is stored, so a database reader cannot reuse them.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings

# Argon2id with explicit, documented cost parameters.
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)

# Verified against when the account does not exist, so the response time does
# not reveal whether an email is registered.
_DUMMY_PASSWORD_HASH = _password_hasher.hash(secrets.token_urlsafe(32))

ACCESS_TOKEN_TYPE = "access"


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Check a password. A missing hash still costs one verification."""
    candidate = password_hash if password_hash else _DUMMY_PASSWORD_HASH
    try:
        return _password_hasher.verify(candidate, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def new_opaque_token() -> str:
    """A 256-bit URL-safe random token for sessions, resets and verification."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(*, user_id: str, session_id: str, settings: Settings) -> tuple[str, int]:
    """Return a signed short-lived access token and its lifetime in seconds."""
    lifetime_seconds = settings.auth_access_token_minutes * 60
    issued_at = utc_now()
    claims = {
        "sub": user_id,
        "sid": session_id,
        "typ": ACCESS_TOKEN_TYPE,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(issued_at.timestamp()),
        "exp": int((issued_at + timedelta(seconds=lifetime_seconds)).timestamp()),
    }
    token = jwt.encode(claims, settings.auth_secret, algorithm="HS256")
    return token, lifetime_seconds


def decode_access_token(token: str, settings: Settings) -> dict:
    """Decode and validate an access token. Raises ``jwt.PyJWTError``."""
    claims = jwt.decode(
        token,
        settings.auth_secret,
        algorithms=["HS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["sub", "sid", "typ", "exp", "iat"]},
    )
    if claims.get("typ") != ACCESS_TOKEN_TYPE:
        raise jwt.InvalidTokenError("Unexpected token type.")
    return claims
