"""Migrations and schema shape."""

from __future__ import annotations

from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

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


def test_organization_constraints_and_indexes(migrated_engine):
    with migrated_engine.connect() as connection:
        inspector = inspect(connection)
        unique_constraints = inspector.get_unique_constraints("organizations")
        check_constraints = {item["name"] for item in inspector.get_check_constraints("organizations")}
        indexes = {index["name"] for index in inspector.get_indexes("organizations")}

    assert any(
        constraint["column_names"] == ["registration_identifier"] for constraint in unique_constraints
    )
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

    source_fk_map = {fk["constrained_columns"][0]: fk for fk in source_record_fks}
    assert source_fk_map["organization_id"]["referred_table"] == "organizations"
    assert source_fk_map["organization_id"]["options"].get("ondelete") == "CASCADE"
    assert source_fk_map["source_document_id"]["referred_table"] == "source_documents"
    assert source_fk_map["source_document_id"]["options"].get("ondelete") == "SET NULL"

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
        == ["source_organization_id", "target_organization_id", "relationship_type"]
        for constraint in relationship_uniques
    )
    assert all(fk["options"].get("ondelete") == "RESTRICT" for fk in relationship_fks)

    assert "ck_relationship_evidence_source_url_scheme" in evidence_checks
    assert "ck_relationship_evidence_excerpt_not_blank" in evidence_checks
    assert "ck_relationship_evidence_claim_not_blank" in evidence_checks
    assert any(
        constraint["column_names"] == ["relationship_id", "source_record_id"]
        for constraint in evidence_uniques
    )
    evidence_fk_map = {fk["constrained_columns"][0]: fk for fk in evidence_fks}
    assert evidence_fk_map["relationship_id"]["referred_table"] == "relationships"
    assert evidence_fk_map["relationship_id"]["options"].get("ondelete") == "RESTRICT"
    assert evidence_fk_map["source_record_id"]["options"].get("ondelete") == "RESTRICT"
    assert evidence_fk_map["source_document_id"]["options"].get("ondelete") == "SET NULL"

    assert "ck_relationship_reviews_notes_not_blank" in review_checks
    review_fk_map = {fk["constrained_columns"][0]: fk for fk in review_fks}
    assert review_fk_map["relationship_id"]["referred_table"] == "relationships"
    assert review_fk_map["reviewer_id"]["referred_table"] == "users"
    assert all(fk["options"].get("ondelete") == "RESTRICT" for fk in review_fks)
