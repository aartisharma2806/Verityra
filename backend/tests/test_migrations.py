"""Migrations and schema shape."""

from __future__ import annotations

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url

from tests.conftest import alembic_config

EXPECTED_TABLES = {
    "alembic_version",
    "users",
    "workspaces",
    "workspace_members",
    "organizations",
    "organization_aliases",
    "source_documents",
    "source_records",
    "audit_logs",
    "entity_candidates",
    "entity_reviews",
    "relationships",
    "relationship_evidence",
    "relationship_reviews",
    "procurement_notices",
    "procurement_notice_versions",
    "procurement_notice_events",
    "procurement_notice_organizations",
    "procurement_notice_match_reviews",
    "procurement_import_jobs",
    "procurement_import_errors",
    "discrepancy_records",
    "discrepancy_evidence",
    "discrepancy_reviews",
    "research_reports",
    "research_report_items",
    "auth_sessions",
    "email_verification_tokens",
    "password_reset_tokens",
}


def test_expected_tables_exist(migrated_engine):
    with migrated_engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
    assert EXPECTED_TABLES <= tables


def test_database_is_at_alembic_head(migrated_engine):
    script = ScriptDirectory.from_config(alembic_config("postgresql+psycopg://unused"))
    head = script.get_current_head()
    with migrated_engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revision == head


def test_m6_columns_constraints_and_foreign_keys(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        source_columns = {column["name"] for column in inspector.get_columns("source_records")}
        discrepancy_checks = {
            item["name"] for item in inspector.get_check_constraints("discrepancy_records")
        }
        evidence_checks = {
            item["name"] for item in inspector.get_check_constraints("discrepancy_evidence")
        }
        review_checks = {
            item["name"] for item in inspector.get_check_constraints("discrepancy_reviews")
        }
        evidence_uniques = inspector.get_unique_constraints("discrepancy_evidence")
        report_item_uniques = inspector.get_unique_constraints("research_report_items")
        discrepancy_fks = inspector.get_foreign_keys("discrepancy_records")
        item_fks = inspector.get_foreign_keys("research_report_items")

    assert "extracted_fields" in source_columns
    assert "ck_discrepancies_one_entity" in discrepancy_checks
    assert "ck_discrepancies_summary_not_blank" in discrepancy_checks
    assert "ck_discrepancies_reason_not_blank" in discrepancy_checks
    assert "ck_discrepancy_evidence_side" in evidence_checks
    assert "ck_discrepancy_evidence_url_scheme" in evidence_checks
    assert "ck_discrepancy_reviews_notes_not_blank" in review_checks
    assert any(
        constraint["column_names"] == ["discrepancy_id", "evidence_key"]
        for constraint in evidence_uniques
    )
    assert any(
        constraint["column_names"] == ["report_id", "item_type", "item_ref"]
        for constraint in report_item_uniques
    )
    discrepancy_fk_map = {fk["constrained_columns"][0]: fk for fk in discrepancy_fks}
    assert discrepancy_fk_map["organization_id"]["referred_table"] == "organizations"
    assert discrepancy_fk_map["organization_id"]["options"].get("ondelete") == "RESTRICT"
    assert discrepancy_fk_map["notice_id"]["options"].get("ondelete") == "RESTRICT"
    item_fk_map = {fk["constrained_columns"][0]: fk for fk in item_fks}
    assert item_fk_map["report_id"]["referred_table"] == "research_reports"
    assert item_fk_map["report_id"]["options"].get("ondelete") == "CASCADE"


def test_organization_constraints_and_indexes(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        unique_constraints = inspector.get_unique_constraints("organizations")
        check_constraints = {item["name"] for item in inspector.get_check_constraints("organizations")}
        indexes = {index["name"] for index in inspector.get_indexes("organizations")}

    assert any(
        constraint["column_names"] == ["workspace_id", "registration_identifier"]
        for constraint in unique_constraints
    )
    assert "ix_organizations_workspace_id" in indexes
    assert "ck_organizations_name_not_blank" in check_constraints
    assert "ck_organizations_website_scheme" in check_constraints
    assert "ix_organizations_canonical_name" in indexes
    assert "ix_organizations_country" in indexes
    assert "ix_organizations_sector" in indexes
    assert "ix_organizations_status" in indexes


def test_foreign_keys_and_alias_constraints(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        source_record_fks = inspector.get_foreign_keys("source_records")
        alias_uniques = inspector.get_unique_constraints("organization_aliases")
        member_uniques = inspector.get_unique_constraints("workspace_members")
        audit_fks = inspector.get_foreign_keys("audit_logs")

    source_fks = {
        tuple(fk["constrained_columns"]): fk for fk in source_record_fks
    }
    assert ("workspace_id",) in source_fks
    org_fk = source_fks[("organization_id", "workspace_id")]
    assert org_fk["referred_table"] == "organizations"
    assert org_fk["referred_columns"] == ["id", "workspace_id"]
    assert org_fk["options"].get("ondelete") == "CASCADE"
    document_fk = source_fks[("source_document_id", "workspace_id")]
    assert document_fk["referred_table"] == "source_documents"
    assert document_fk["options"].get("ondelete", "").startswith("SET NULL")

    assert any(
        constraint["column_names"] == ["organization_id", "alias"] for constraint in alias_uniques
    )
    assert any(
        constraint["column_names"] == ["workspace_id", "user_id"] for constraint in member_uniques
    )
    assert {fk["constrained_columns"][0] for fk in audit_fks} == {"workspace_id", "actor_user_id"}


def test_relationship_constraints_and_foreign_keys(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        relationship_checks = {
            item["name"] for item in inspector.get_check_constraints("relationships")
        }
        relationship_uniques = inspector.get_unique_constraints("relationships")
        relationship_fks = inspector.get_foreign_keys("relationships")
        evidence_checks = {
            item["name"] for item in inspector.get_check_constraints("relationship_evidence")
        }
        evidence_uniques = inspector.get_unique_constraints("relationship_evidence")
        evidence_fks = inspector.get_foreign_keys("relationship_evidence")
        review_fks = inspector.get_foreign_keys("relationship_reviews")
        review_checks = {
            item["name"] for item in inspector.get_check_constraints("relationship_reviews")
        }

    assert "ck_relationships_distinct_orgs" in relationship_checks
    assert "ck_relationships_shared_address_ordered" in relationship_checks
    assert "ck_relationships_description_not_blank" in relationship_checks
    assert any(
        constraint["column_names"]
        == [
            "workspace_id",
            "source_organization_id",
            "target_organization_id",
            "relationship_type",
        ]
        for constraint in relationship_uniques
    )
    relationship_fk_map = {
        tuple(fk["constrained_columns"]): fk for fk in relationship_fks
    }
    assert relationship_fk_map[("source_organization_id", "workspace_id")]["referred_columns"] == [
        "id",
        "workspace_id",
    ]
    assert all(fk["options"].get("ondelete") == "RESTRICT" for fk in relationship_fks)

    assert "ck_relationship_evidence_source_url_scheme" in evidence_checks
    assert "ck_relationship_evidence_excerpt_not_blank" in evidence_checks
    assert "ck_relationship_evidence_claim_not_blank" in evidence_checks
    assert any(
        constraint["column_names"] == ["relationship_id", "source_record_id"]
        for constraint in evidence_uniques
    )
    evidence_fk_map = {
        tuple(fk["constrained_columns"]): fk for fk in evidence_fks
    }
    assert evidence_fk_map[("relationship_id", "workspace_id")]["referred_table"] == "relationships"
    assert evidence_fk_map[("relationship_id", "workspace_id")]["options"].get("ondelete") == "RESTRICT"
    assert evidence_fk_map[("source_record_id", "workspace_id")]["options"].get("ondelete") == "RESTRICT"
    assert evidence_fk_map[("source_document_id", "workspace_id")]["options"].get("ondelete", "").startswith("SET NULL")

    assert "ck_relationship_reviews_notes_not_blank" in review_checks
    review_fk_map = {tuple(fk["constrained_columns"]): fk for fk in review_fks}
    assert review_fk_map[("relationship_id", "workspace_id")]["referred_table"] == "relationships"
    assert review_fk_map[("reviewer_id",)]["referred_table"] == "users"
    assert all(fk["options"].get("ondelete") == "RESTRICT" for fk in review_fks)


def test_auth_columns_tables_and_constraints(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        session_columns = {column["name"] for column in inspector.get_columns("auth_sessions")}
        session_uniques = inspector.get_unique_constraints("auth_sessions")
        session_fks = inspector.get_foreign_keys("auth_sessions")
        session_checks = {
            item["name"] for item in inspector.get_check_constraints("auth_sessions")
        }
        verification_checks = {
            item["name"] for item in inspector.get_check_constraints("email_verification_tokens")
        }
        reset_checks = {
            item["name"] for item in inspector.get_check_constraints("password_reset_tokens")
        }

    assert {"password_hash", "email_verified_at", "last_login_at"} <= user_columns
    assert {"refresh_token_hash", "expires_at", "revoked_at", "last_used_at"} <= session_columns
    assert any(
        constraint["column_names"] == ["refresh_token_hash"] for constraint in session_uniques
    )
    assert session_fks[0]["referred_table"] == "users"
    assert session_fks[0]["options"].get("ondelete") == "CASCADE"
    assert "ck_auth_sessions_hash_length" in session_checks
    assert "ck_email_verification_hash_length" in verification_checks
    assert "ck_password_reset_hash_length" in reset_checks


def test_auth_migration_upgrade_and_downgrade_round_trip(test_database_url):
    """Apply the full chain, step back one revision, and apply it again."""
    url = make_url(test_database_url)
    scratch_name = f"{url.database}_auth_roundtrip"
    connection_args = {
        "host": url.host,
        "port": url.port or 5432,
        "user": url.username,
        "password": url.password,
    }
    import psycopg

    admin = psycopg.connect(dbname="postgres", autocommit=True, **connection_args)
    try:
        with admin.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (scratch_name,))
            if cursor.fetchone() is not None:
                cursor.execute(f'DROP DATABASE "{scratch_name}"')
            cursor.execute(f'CREATE DATABASE "{scratch_name}"')
    finally:
        admin.close()

    scratch_url = url.set(database=scratch_name).render_as_string(hide_password=False)
    config = alembic_config(scratch_url)
    engine: Engine = create_engine(scratch_url)
    try:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert "auth_sessions" in inspect(connection).get_table_names()
            assert "password_hash" in {
                column["name"] for column in inspect(connection).get_columns("users")
            }

        command.downgrade(config, "9c1f2a7b4d30")
        with engine.connect() as connection:
            inspector = inspect(connection)
            assert "auth_sessions" not in inspector.get_table_names()
            assert "password_hash" not in {
                column["name"] for column in inspector.get_columns("users")
            }

        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert "password_reset_tokens" in inspect(connection).get_table_names()
    finally:
        engine.dispose()
        admin = psycopg.connect(dbname="postgres", autocommit=True, **connection_args)
        try:
            with admin.cursor() as cursor:
                cursor.execute(f'DROP DATABASE IF EXISTS "{scratch_name}" WITH (FORCE)')
        finally:
            admin.close()
