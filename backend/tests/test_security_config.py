"""Production security configuration validation tests."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.main import create_app
from app.services.email import ConsoleEmailSender, SmtpEmailSender, build_sender

STRONG_SECRET = "T7v!pQ2mL9xR4kZ8nW3sB6cF1hJ5yD0u"


def _prod_settings(**overrides) -> Settings:
    values = {
        "app_env": "production",
        "database_url": "postgresql+psycopg://user:pass@127.0.0.1:5432/verityra",
        "jwt_secret": STRONG_SECRET,
        "auth_cookie_secure": True,
        "auth_require_email_verification": True,
        "auth_email_provider": "smtp",
        "smtp_host": "smtp.example.test",
        "smtp_from_email": "no-reply@example.test",
    }
    values.update(overrides)
    return Settings(**values)


def test_development_settings_remain_usable():
    settings = Settings(
        app_env="development",
        database_url="postgresql+psycopg://user:pass@127.0.0.1:5432/verityra",
    )
    settings.validate_runtime_security()
    assert isinstance(build_sender(settings), ConsoleEmailSender)


def test_valid_production_settings_pass():
    settings = _prod_settings()
    settings.validate_runtime_security()
    assert isinstance(build_sender(settings), SmtpEmailSender)


@pytest.mark.parametrize(
    "secret",
    ["", "short", "change-me-local-only", "dev-only-insecure-jwt-secret-change-me"],
)
def test_production_rejects_missing_default_or_weak_jwt_secret(secret: str):
    with pytest.raises(RuntimeError) as exc:
        _prod_settings(jwt_secret=secret).validate_runtime_security()
    assert "JWT_SECRET" in str(exc.value)
    if secret:
        assert secret not in str(exc.value)


def test_production_requires_secure_cookie():
    with pytest.raises(RuntimeError, match="AUTH_COOKIE_SECURE"):
        _prod_settings(auth_cookie_secure=False).validate_runtime_security()


def test_production_requires_email_verification():
    with pytest.raises(RuntimeError, match="AUTH_REQUIRE_EMAIL_VERIFICATION"):
        _prod_settings(auth_require_email_verification=False).validate_runtime_security()


@pytest.mark.parametrize("provider", ["", "console"])
def test_production_rejects_console_email_provider(provider: str):
    with pytest.raises(RuntimeError, match="AUTH_EMAIL_PROVIDER"):
        _prod_settings(auth_email_provider=provider).validate_runtime_security()


def test_production_requires_smtp_host_and_sender():
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        _prod_settings(smtp_host="").validate_runtime_security()
    with pytest.raises(RuntimeError, match="SMTP_FROM_EMAIL"):
        _prod_settings(smtp_from_email="").validate_runtime_security()


def test_build_sender_blocks_console_in_production():
    with pytest.raises(RuntimeError, match="console email sender"):
        build_sender(_prod_settings(auth_email_provider="console"))


def test_create_app_rejects_unsafe_production_settings(monkeypatch):
    import app.main as main_module

    monkeypatch.setattr(
        main_module,
        "get_settings",
        lambda: _prod_settings(auth_cookie_secure=False),
    )
    with pytest.raises(RuntimeError, match="AUTH_COOKIE_SECURE"):
        create_app()


def test_secret_values_are_not_exposed_in_validation_errors():
    secret = "weak-secret-value-should-not-leak"
    with pytest.raises(RuntimeError) as exc:
        _prod_settings(jwt_secret=secret).validate_runtime_security()
    assert secret not in str(exc.value)
