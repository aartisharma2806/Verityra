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
    def relationship_enabled_type_list(self) -> list[str]:
        return [item.strip() for item in self.relationship_enabled_types.split(",") if item.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
