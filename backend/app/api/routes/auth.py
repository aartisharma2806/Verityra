"""Authentication endpoints.

Public: registration, login, token refresh, email verification and password
reset. Authenticated: current user, logout and verification resend.
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, get_current_user
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    EmailVerificationConfirm,
    LoginRequest,
    MembershipRead,
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    RegistrationRequest,
    UserRead,
)
from app.services import auth as service
from app.services.email import EmailNotConfigured, EmailSender, get_email_sender

logger = logging.getLogger("verityra.auth")

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]


def _user_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        email_verified=user.email_verified_at is not None,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        memberships=[
            MembershipRead(
                workspace_id=membership.workspace_id,
                workspace_name=membership.workspace.name,
                role=membership.role.value,
            )
            for membership in user.memberships
        ],
    )


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    user_agent = request.headers.get("user-agent")
    ip_address = request.client.host if request.client else None
    return user_agent, ip_address


def _set_refresh_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        max_age=settings.auth_refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _start_session(
    db: Session,
    *,
    user: User,
    request: Request,
    response: Response,
    settings: Settings,
) -> AuthTokenResponse:
    user_agent, ip_address = _client_meta(request)
    session, raw_refresh = service.create_session(
        db,
        user=user,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    access_token, expires_in = service.issue_access_token(user, session, settings)
    _set_refresh_cookie(response, raw_refresh, settings)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=_user_read(user),
    )


def _send_verification(
    db: Session, *, user: User, settings: Settings, sender: EmailSender
) -> None:
    try:
        service.send_verification_email(db, user=user, settings=settings, sender=sender)
    except EmailNotConfigured:
        # Registration still succeeds. The message is only logged when a sender
        # exists; an operator must configure one to deliver it.
        logger.warning("Verification email for user %s was not delivered.", user.id)


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an account",
    responses={409: {"description": "Email already registered"}},
)
def register(
    payload: RegistrationRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    sender: EmailSenderDep,
) -> AuthTokenResponse:
    user = service.register_user(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
    )
    _send_verification(db, user=user, settings=settings, sender=sender)
    return _start_session(db, user=user, request=request, response=response, settings=settings)


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Sign in",
    responses={401: {"description": "Invalid email or password"}},
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
) -> AuthTokenResponse:
    user = service.authenticate(db, email=payload.email, password=payload.password)
    return _start_session(db, user=user, request=request, response=response, settings=settings)


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    summary="Exchange the refresh cookie for a new access token",
    responses={401: {"description": "Session expired or revoked"}},
)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
) -> AuthTokenResponse:
    raw_token = request.cookies.get(settings.auth_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=service.EXPIRED_SESSION_ERROR,
            headers={"WWW-Authenticate": "Bearer"},
        )
    user, session, new_refresh = service.rotate_refresh_token(
        db, raw_token=raw_token, settings=settings
    )
    access_token, expires_in = service.issue_access_token(user, session, settings)
    _set_refresh_cookie(response, new_refresh, settings)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=_user_read(user),
    )


@router.post("/logout", response_model=MessageResponse, summary="Sign out this session")
def logout(
    response: Response,
    context: Annotated[AuthContext, Depends(get_auth_context)],
    db: DbSession,
    settings: SettingsDep,
) -> MessageResponse:
    service.revoke_session(db, context.session)
    _clear_refresh_cookie(response, settings)
    return MessageResponse(message="Signed out.")


@router.get("/me", response_model=UserRead, summary="Current user")
def me(current_user: Annotated[User, Depends(get_current_user)]) -> UserRead:
    return _user_read(current_user)


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    summary="Confirm an email address with a single-use token",
)
def verify_email(payload: EmailVerificationConfirm, db: DbSession) -> MessageResponse:
    service.verify_email(db, raw_token=payload.token)
    return MessageResponse(message="Email address verified.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    summary="Send a new verification message",
)
def resend_verification(
    current_user: Annotated[User, Depends(get_current_user)],
    db: DbSession,
    settings: SettingsDep,
    sender: EmailSenderDep,
) -> MessageResponse:
    if current_user.email_verified_at is not None:
        return MessageResponse(message="This email address is already verified.")
    _send_verification(db, user=current_user, settings=settings, sender=sender)
    return MessageResponse(message="If verification is needed, a new message was sent.")


@router.post(
    "/password-reset",
    response_model=MessageResponse,
    summary="Request a password reset message",
)
def request_password_reset(
    payload: PasswordResetRequest,
    db: DbSession,
    settings: SettingsDep,
    sender: EmailSenderDep,
) -> MessageResponse:
    try:
        service.create_password_reset_token(
            db, email=payload.email, settings=settings, sender=sender
        )
    except EmailNotConfigured as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from None
    # The same answer is returned whether or not the account exists.
    return MessageResponse(
        message="If an account matches that email, a reset message has been sent."
    )


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
    summary="Set a new password with a single-use token",
)
def confirm_password_reset(payload: PasswordResetConfirm, db: DbSession) -> MessageResponse:
    service.reset_password(db, raw_token=payload.token, new_password=payload.new_password)
    return MessageResponse(message="Password updated. Sign in with the new password.")
