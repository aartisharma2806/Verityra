"""Application settings loaded from environment variables and .env files.

Values come from the process environment first, then ``backend/.env`` and the
repository root ``.env``. Never commit real credentials.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Verityra"
    database_url: str

    cors_origins: str = "http://127.0.0.1:5180,http://localhost:5180"
    api_host: str = "127.0.0.1"
    api_port: int = 8010

    default_page_size: int = 20
    max_page_size: int = 100

    # Authentication. Shared deployments must set JWT_SECRET; development uses
    # a fixed local value. Tokens are signed with HS256.
    jwt_secret: str = ""
    jwt_issuer: str = "verityra-api"
    jwt_audience: str = "verityra-web"
    auth_access_token_minutes: int = 15
    auth_refresh_token_days: int = 7
    auth_password_reset_minutes: int = 30
    auth_email_verification_hours: int = 24
    auth_require_email_verification: bool = False
    auth_cookie_name: str = "verityra_refresh"
    auth_cookie_secure: bool = False
    auth_email_provider: str = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    frontend_base_url: str = "http://127.0.0.1:5180"

    # Entity resolution scoring. Weights are transparent rule weights, not probabilities.
    match_threshold: int = 55
    match_weight_name: float = 50.0
    match_weight_identifier: float = 25.0
    match_weight_country: float = 15.0
    match_weight_address: float = 10.0
    match_weight_sector: float = 5.0
    match_weight_website: float = 5.0
    identifier_conflict_penalty: float = 20.0
    match_max_block_size: int = 100

    # Relationship graph. Types listed here are accepted by the API; all initial
    # types are enabled by default. Depth limits graph expansion queries.
    relationship_enabled_types: str = (
        "parent_organization,subsidiary,ownership,director_leadership,"
        "shared_address,procurement_supplier,other"
    )
    relationship_graph_default_depth: int = 1
    relationship_graph_max_depth: int = 3

    # Procurement intelligence. Match scores are rule scores, not probabilities.
    procurement_match_threshold: int = 55
    procurement_csv_max_rows: int = 500
    procurement_new_window_days: int = 7
    procurement_closing_soon_days: int = 7
    procurement_recently_closed_days: int = 30

    @property
    def auth_secret(self) -> str:
        """Signing key. Development gets a fixed local value, nothing more."""
        secret = self.jwt_secret.strip()
        if secret:
            return secret
        if self.app_env.strip().lower() in {"production", "staging"}:
            raise RuntimeError(
                "JWT_SECRET must be set when APP_ENV is production or staging."
            )
        return "dev-only-insecure-jwt-secret-change-me"

    def validate_runtime_security(self) -> None:
        """Reject unsafe auth settings before serving production traffic."""
        if self.app_env.strip().lower() not in {"production", "staging"}:
            return

        secret = self.jwt_secret.strip()
        weak_secrets = {
            "",
            "change-me-local-only",
            "dev-only-insecure-jwt-secret-change-me",
            "changeme",
            "change-me",
            "secret",
            "password",
        }
        lowered = secret.lower()
        weak_markers = ("secret", "password", "changeme", "change-me", "default", "local-only", "dev-only")
        if (
            len(secret) < 32
            or len(set(secret)) < 10
            or lowered in weak_secrets
            or any(marker in lowered for marker in weak_markers)
        ):
            raise RuntimeError(
                "JWT_SECRET must be a strong value of at least 32 characters in production."
            )
        if not self.auth_cookie_secure:
            raise RuntimeError("AUTH_COOKIE_SECURE must be true in production.")
        if not self.auth_require_email_verification:
            raise RuntimeError(
                "AUTH_REQUIRE_EMAIL_VERIFICATION must be true in production."
            )
        provider = self.auth_email_provider.strip().lower()
        if provider in {"", "console"}:
            raise RuntimeError(
                "AUTH_EMAIL_PROVIDER must be a real email provider in production. "
                "The console sender is not allowed."
            )
        if provider != "smtp":
            raise RuntimeError(
                "Unsupported AUTH_EMAIL_PROVIDER. Set it to smtp and configure the SMTP settings."
            )
        if not self.smtp_host.strip() or not self.smtp_from_email.strip():
            raise RuntimeError(
                "SMTP_HOST and SMTP_FROM_EMAIL must be set in production."
            )

    @property
    def relationship_enabled_type_list(self) -> list[str]:
        return [item.strip() for item in self.relationship_enabled_types.split(",") if item.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
