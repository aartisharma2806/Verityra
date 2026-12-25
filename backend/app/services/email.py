"""Email delivery for verification and password reset messages.

Development uses a console sender that writes the message to the backend log.
Production must use a real SMTP provider; the console sender and placeholder
settings are rejected at startup. Implement another ``EmailSender`` if a
different provider is needed.
"""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage as MimeEmailMessage
from typing import Protocol

from app.core.config import Settings, get_settings

logger = logging.getLogger("verityra.email")


class EmailNotConfigured(RuntimeError):
    """Raised when no email provider can deliver a message."""


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str
    kind: str
    token: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class ConsoleEmailSender:
    """Development-only sender: writes the message to the backend log."""

    def send(self, message: EmailMessage) -> None:
        logger.info(
            "Development email (%s) to %s: %s\n%s",
            message.kind,
            message.to,
            message.subject,
            message.body,
        )


class SmtpEmailSender:
    """Send email through a configured SMTP provider."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, message: EmailMessage) -> None:
        settings = self._settings
        mime = MimeEmailMessage()
        mime["From"] = settings.smtp_from_email
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
                if settings.smtp_use_tls:
                    smtp.starttls()
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(mime)
        except (OSError, smtplib.SMTPException) as exc:
            raise EmailNotConfigured(
                "Email delivery failed. Check the provider settings."
            ) from exc


class UnconfiguredEmailSender:
    def send(self, message: EmailMessage) -> None:
        raise EmailNotConfigured(
            "Email delivery is not configured. Set an email provider before using "
            f"the {message.kind} flow."
        )


def build_sender(settings: Settings) -> EmailSender:
    env = settings.app_env.strip().lower()
    provider = settings.auth_email_provider.strip().lower()
    if provider == "smtp":
        if not settings.smtp_host.strip() or not settings.smtp_from_email.strip():
            return UnconfiguredEmailSender()
        return SmtpEmailSender(settings)
    if env in {"production", "staging"}:
        raise RuntimeError(
            "The development console email sender is not allowed in production."
        )
    return ConsoleEmailSender()


_sender: EmailSender | None = None


def get_email_sender() -> EmailSender:
    global _sender
    if _sender is None:
        _sender = build_sender(get_settings())
    return _sender


def verification_message(*, to: str, token: str, settings: Settings) -> EmailMessage:
    link = f"{settings.frontend_base_url.rstrip('/')}/verify-email?token={token}"
    return EmailMessage(
        to=to,
        subject="Verify your Verityra email address",
        body=(
            "Confirm your email address to finish setting up Verityra.\n"
            f"Open this link within {settings.auth_email_verification_hours} hours:\n{link}\n"
            "If you did not create this account, ignore this message."
        ),
        kind="email_verification",
        token=token,
    )


def password_reset_message(*, to: str, token: str, settings: Settings) -> EmailMessage:
    link = f"{settings.frontend_base_url.rstrip('/')}/reset-password?token={token}"
    return EmailMessage(
        to=to,
        subject="Reset your Verityra password",
        body=(
            "A password reset was requested for your Verityra account.\n"
            f"Open this link within {settings.auth_password_reset_minutes} minutes:\n{link}\n"
            "If you did not request this, ignore this message. Your password stays unchanged."
        ),
        kind="password_reset",
        token=token,
    )
