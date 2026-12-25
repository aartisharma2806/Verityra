"""Authentication business logic: registration, sessions, reset and verification."""

from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    utc_now,
    verify_password,
)
from app.models.auth import AuthSession, EmailVerificationToken, PasswordResetToken
from app.models.user import User, Workspace, WorkspaceMember, WorkspaceRole
from app.services.email import EmailSender, password_reset_message, verification_message

GENERIC_LOGIN_ERROR = "Invalid email or password."
EXPIRED_SESSION_ERROR = "Your session has expired. Sign in again."
INVALID_VERIFICATION_ERROR = "This verification link is invalid or has expired."
INVALID_RESET_ERROR = "This reset link is invalid or has expired."


def _unauthorized(detail: str = GENERIC_LOGIN_ERROR) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def _load_with_memberships(db: Session, user_id: uuid.UUID) -> User | None:
    return db.scalar(
        select(User)
        .options(selectinload(User.memberships).selectinload(WorkspaceMember.workspace))
        .where(User.id == user_id)
    )


def register_user(db: Session, *, email: str, full_name: str, password: str) -> User:
    if find_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(email=email, full_name=full_name, password_hash=hash_password(password))
    db.add(user)
    db.flush()

    # Give each new account a private, empty workspace. Registration must not
    # attach new users to the shared demo workspace. Workspace isolation is not
    # enforced until M7.2, so business records remain globally accessible.
    workspace = Workspace(
        name=f"{user.full_name.strip()[:150]}'s workspace",
        slug=f"personal-{user.id.hex}",
        description="Personal workspace created during registration.",
    )
    db.add(workspace)
    db.flush()
    db.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user.id,
            role=WorkspaceRole.ADMIN,
        )
    )

    db.commit()
    refreshed = _load_with_memberships(db, user.id)
    assert refreshed is not None
    return refreshed


def authenticate(db: Session, *, email: str, password: str) -> User:
    user = find_user_by_email(db, email)
    password_ok = verify_password(password, user.password_hash if user else None)
    if user is None or not password_ok:
        raise _unauthorized()
    if not user.is_active:
        raise _unauthorized()
    return user


def create_session(
    db: Session,
    *,
    user: User,
    settings: Settings,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[AuthSession, str]:
    raw_token = new_opaque_token()
    now = utc_now()
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_token),
        expires_at=now + timedelta(days=settings.auth_refresh_token_days),
        last_used_at=now,
        user_agent=(user_agent or "")[:300] or None,
        ip_address=(ip_address or "")[:64] or None,
    )
    user.last_login_at = now
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, raw_token


def rotate_refresh_token(
    db: Session, *, raw_token: str, settings: Settings
) -> tuple[User, AuthSession, str]:
    session = db.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == hash_token(raw_token))
    )
    now = utc_now()
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise _unauthorized(EXPIRED_SESSION_ERROR)

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise _unauthorized(EXPIRED_SESSION_ERROR)

    new_raw = new_opaque_token()
    session.refresh_token_hash = hash_token(new_raw)
    session.last_used_at = now
    db.commit()
    db.refresh(session)
    return user, session, new_raw


def issue_access_token(user: User, session: AuthSession, settings: Settings) -> tuple[str, int]:
    return create_access_token(user_id=str(user.id), session_id=str(session.id), settings=settings)


def revoke_session(db: Session, session: AuthSession) -> None:
    if session.revoked_at is None:
        session.revoked_at = utc_now()
        db.commit()


def revoke_user_sessions(db: Session, user_id: uuid.UUID) -> None:
    now = utc_now()
    for session in db.scalars(
        select(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
    ).all():
        session.revoked_at = now


def send_verification_email(
    db: Session, *, user: User, settings: Settings, sender: EmailSender
) -> None:
    """Create a single-use verification token and deliver it."""
    now = utc_now()
    for existing in db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
        )
    ).all():
        existing.used_at = now

    raw_token = new_opaque_token()
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(hours=settings.auth_email_verification_hours),
        )
    )
    db.commit()
    sender.send(verification_message(to=user.email, token=raw_token, settings=settings))


def verify_email(db: Session, *, raw_token: str) -> User:
    now = utc_now()
    record = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_token(raw_token)
        )
    )
    if record is None or record.used_at is not None or record.expires_at <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_VERIFICATION_ERROR)

    user = db.get(User, record.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_VERIFICATION_ERROR)

    record.used_at = now
    user.email_verified_at = now
    for sibling in db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
        )
    ).all():
        sibling.used_at = now
    db.commit()
    db.refresh(user)
    return user


def create_password_reset_token(db: Session, *, email: str, settings: Settings, sender: EmailSender) -> User | None:
    """Create a reset token when the account is eligible. Never leaks existence."""
    user = find_user_by_email(db, email)
    if user is None or not user.is_active:
        return None

    now = utc_now()
    for existing in db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
    ).all():
        existing.used_at = now

    raw_token = new_opaque_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(minutes=settings.auth_password_reset_minutes),
        )
    )
    db.commit()
    sender.send(password_reset_message(to=user.email, token=raw_token, settings=settings))
    return user


def reset_password(db: Session, *, raw_token: str, new_password: str) -> None:
    now = utc_now()
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw_token))
    )
    if record is None or record.used_at is not None or record.expires_at <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_RESET_ERROR)

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_RESET_ERROR)

    record.used_at = now
    user.password_hash = hash_password(new_password)
    revoke_user_sessions(db, user.id)
    for sibling in db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
    ).all():
        sibling.used_at = now
    db.commit()
