"""workspace isolation and role-based authorization

Adds a required ``workspace_id`` to all 21 business tables, backfills existing
M1-M6 data into the ``verityra-research`` workspace, and adds composite
foreign keys and workspace-scoped uniqueness constraints.

Revision ID: d8e2a6c4f1b3
Revises: b7f4c2e91a60
Create Date: 2026-12-25 12:00:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd8e2a6c4f1b3'
down_revision: str | None = 'b7f4c2e91a60'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUSINESS_TABLES = [
    'organizations',
    'organization_aliases',
    'source_documents',
    'source_records',
    'entity_candidates',
    'entity_reviews',
    'relationships',
    'relationship_evidence',
    'relationship_reviews',
    'procurement_notices',
    'procurement_notice_versions',
    'procurement_notice_events',
    'procurement_notice_organizations',
    'procurement_notice_match_reviews',
    'procurement_import_jobs',
    'procurement_import_errors',
    'discrepancy_records',
    'discrepancy_evidence',
    'discrepancy_reviews',
    'research_reports',
    'research_report_items',
]

PARENT_TABLES = [
    'organizations',
    'source_documents',
    'source_records',
    'entity_candidates',
    'relationships',
    'procurement_notices',
    'procurement_notice_versions',
    'procurement_notice_organizations',
    'procurement_import_jobs',
    'discrepancy_records',
    'research_reports',
]

# Existing single-column foreign keys that are replaced by workspace-aware keys.
OLD_FOREIGN_KEYS = {
    'organization_aliases': ['organization_aliases_organization_id_fkey', 'organization_aliases_source_document_id_fkey'],
    'source_records': ['source_records_organization_id_fkey', 'source_records_source_document_id_fkey'],
    'entity_candidates': ['entity_candidates_organization_a_id_fkey', 'entity_candidates_organization_b_id_fkey'],
    'entity_reviews': ['entity_reviews_candidate_id_fkey'],
    'relationships': ['relationships_source_organization_id_fkey', 'relationships_target_organization_id_fkey'],
    'relationship_evidence': [
        'relationship_evidence_relationship_id_fkey',
        'relationship_evidence_source_record_id_fkey',
        'relationship_evidence_source_document_id_fkey',
    ],
    'relationship_reviews': ['relationship_reviews_relationship_id_fkey'],
    'procurement_notices': ['procurement_notices_source_document_id_fkey'],
    'procurement_notice_versions': [
        'procurement_notice_versions_notice_id_fkey',
        'procurement_notice_versions_import_job_id_fkey',
        'procurement_notice_versions_source_document_id_fkey',
    ],
    'procurement_notice_events': [
        'procurement_notice_events_notice_id_fkey',
        'procurement_notice_events_version_id_fkey',
    ],
    'procurement_notice_organizations': [
        'procurement_notice_organizations_notice_id_fkey',
        'procurement_notice_organizations_organization_id_fkey',
        'procurement_notice_organizations_source_record_id_fkey',
    ],
    'procurement_notice_match_reviews': ['procurement_notice_match_reviews_link_id_fkey'],
    'procurement_import_errors': ['procurement_import_errors_job_id_fkey'],
    'discrepancy_records': [
        'discrepancy_records_organization_id_fkey',
        'discrepancy_records_notice_id_fkey',
        'discrepancy_records_superseded_by_id_fkey',
    ],
    'discrepancy_evidence': [
        'discrepancy_evidence_discrepancy_id_fkey',
        'discrepancy_evidence_notice_version_id_fkey',
        'discrepancy_evidence_source_document_id_fkey',
        'discrepancy_evidence_source_record_id_fkey',
    ],
    'discrepancy_reviews': ['discrepancy_reviews_discrepancy_id_fkey'],
    'research_report_items': ['research_report_items_report_id_fkey'],
}

# Composite foreign keys: (constraint name, columns, referred table, referred columns, ondelete)
COMPOSITE_FOREIGN_KEYS = [
    ('organization_aliases', 'fk_organization_aliases_organization_workspace', ['organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'CASCADE'),
    ('organization_aliases', 'fk_organization_aliases_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('source_records', 'fk_source_records_organization_workspace', ['organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'CASCADE'),
    ('source_records', 'fk_source_records_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('entity_candidates', 'fk_entity_candidates_org_a_workspace', ['organization_a_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('entity_candidates', 'fk_entity_candidates_org_b_workspace', ['organization_b_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('entity_reviews', 'fk_entity_reviews_candidate_workspace', ['candidate_id', 'workspace_id'], 'entity_candidates', ['id', 'workspace_id'], 'RESTRICT'),
    ('relationships', 'fk_relationships_source_org_workspace', ['source_organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('relationships', 'fk_relationships_target_org_workspace', ['target_organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('relationship_evidence', 'fk_relationship_evidence_relationship_workspace', ['relationship_id', 'workspace_id'], 'relationships', ['id', 'workspace_id'], 'RESTRICT'),
    ('relationship_evidence', 'fk_relationship_evidence_record_workspace', ['source_record_id', 'workspace_id'], 'source_records', ['id', 'workspace_id'], 'RESTRICT'),
    ('relationship_evidence', 'fk_relationship_evidence_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('relationship_reviews', 'fk_relationship_reviews_relationship_workspace', ['relationship_id', 'workspace_id'], 'relationships', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_notices', 'fk_procurement_notices_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('procurement_notice_versions', 'fk_procurement_versions_notice_workspace', ['notice_id', 'workspace_id'], 'procurement_notices', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_notice_versions', 'fk_procurement_versions_job_workspace', ['import_job_id', 'workspace_id'], 'procurement_import_jobs', ['id', 'workspace_id'], 'SET NULL (import_job_id)'),
    ('procurement_notice_versions', 'fk_procurement_versions_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('procurement_notice_events', 'fk_procurement_events_notice_workspace', ['notice_id', 'workspace_id'], 'procurement_notices', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_notice_events', 'fk_procurement_events_version_workspace', ['version_id', 'workspace_id'], 'procurement_notice_versions', ['id', 'workspace_id'], 'SET NULL (version_id)'),
    ('procurement_notice_organizations', 'fk_procurement_links_notice_workspace', ['notice_id', 'workspace_id'], 'procurement_notices', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_notice_organizations', 'fk_procurement_links_organization_workspace', ['organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_notice_organizations', 'fk_procurement_links_record_workspace', ['source_record_id', 'workspace_id'], 'source_records', ['id', 'workspace_id'], 'SET NULL (source_record_id)'),
    ('procurement_notice_match_reviews', 'fk_procurement_reviews_link_workspace', ['link_id', 'workspace_id'], 'procurement_notice_organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('procurement_import_errors', 'fk_procurement_import_errors_job_workspace', ['job_id', 'workspace_id'], 'procurement_import_jobs', ['id', 'workspace_id'], 'CASCADE'),
    ('discrepancy_records', 'fk_discrepancy_records_organization_workspace', ['organization_id', 'workspace_id'], 'organizations', ['id', 'workspace_id'], 'RESTRICT'),
    ('discrepancy_records', 'fk_discrepancy_records_notice_workspace', ['notice_id', 'workspace_id'], 'procurement_notices', ['id', 'workspace_id'], 'RESTRICT'),
    ('discrepancy_records', 'fk_discrepancy_records_superseded_workspace', ['superseded_by_id', 'workspace_id'], 'discrepancy_records', ['id', 'workspace_id'], 'SET NULL (superseded_by_id)'),
    ('discrepancy_evidence', 'fk_discrepancy_evidence_discrepancy_workspace', ['discrepancy_id', 'workspace_id'], 'discrepancy_records', ['id', 'workspace_id'], 'RESTRICT'),
    ('discrepancy_evidence', 'fk_discrepancy_evidence_record_workspace', ['source_record_id', 'workspace_id'], 'source_records', ['id', 'workspace_id'], 'SET NULL (source_record_id)'),
    ('discrepancy_evidence', 'fk_discrepancy_evidence_version_workspace', ['notice_version_id', 'workspace_id'], 'procurement_notice_versions', ['id', 'workspace_id'], 'SET NULL (notice_version_id)'),
    ('discrepancy_evidence', 'fk_discrepancy_evidence_document_workspace', ['source_document_id', 'workspace_id'], 'source_documents', ['id', 'workspace_id'], 'SET NULL (source_document_id)'),
    ('discrepancy_reviews', 'fk_discrepancy_reviews_discrepancy_workspace', ['discrepancy_id', 'workspace_id'], 'discrepancy_records', ['id', 'workspace_id'], 'RESTRICT'),
    ('research_report_items', 'fk_research_report_items_report_workspace', ['report_id', 'workspace_id'], 'research_reports', ['id', 'workspace_id'], 'CASCADE'),
]

OLD_FOREIGN_KEY_DEFINITIONS = {
    'organization_aliases_organization_id_fkey': ('organization_aliases', 'organization_id', 'organizations', 'id', 'CASCADE'),
    'organization_aliases_source_document_id_fkey': ('organization_aliases', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'source_records_organization_id_fkey': ('source_records', 'organization_id', 'organizations', 'id', 'CASCADE'),
    'source_records_source_document_id_fkey': ('source_records', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'entity_candidates_organization_a_id_fkey': ('entity_candidates', 'organization_a_id', 'organizations', 'id', 'RESTRICT'),
    'entity_candidates_organization_b_id_fkey': ('entity_candidates', 'organization_b_id', 'organizations', 'id', 'RESTRICT'),
    'entity_reviews_candidate_id_fkey': ('entity_reviews', 'candidate_id', 'entity_candidates', 'id', 'RESTRICT'),
    'relationships_source_organization_id_fkey': ('relationships', 'source_organization_id', 'organizations', 'id', 'RESTRICT'),
    'relationships_target_organization_id_fkey': ('relationships', 'target_organization_id', 'organizations', 'id', 'RESTRICT'),
    'relationship_evidence_relationship_id_fkey': ('relationship_evidence', 'relationship_id', 'relationships', 'id', 'RESTRICT'),
    'relationship_evidence_source_record_id_fkey': ('relationship_evidence', 'source_record_id', 'source_records', 'id', 'RESTRICT'),
    'relationship_evidence_source_document_id_fkey': ('relationship_evidence', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'relationship_reviews_relationship_id_fkey': ('relationship_reviews', 'relationship_id', 'relationships', 'id', 'RESTRICT'),
    'procurement_notices_source_document_id_fkey': ('procurement_notices', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'procurement_notice_versions_notice_id_fkey': ('procurement_notice_versions', 'notice_id', 'procurement_notices', 'id', 'RESTRICT'),
    'procurement_notice_versions_import_job_id_fkey': ('procurement_notice_versions', 'import_job_id', 'procurement_import_jobs', 'id', 'SET NULL'),
    'procurement_notice_versions_source_document_id_fkey': ('procurement_notice_versions', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'procurement_notice_events_notice_id_fkey': ('procurement_notice_events', 'notice_id', 'procurement_notices', 'id', 'RESTRICT'),
    'procurement_notice_events_version_id_fkey': ('procurement_notice_events', 'version_id', 'procurement_notice_versions', 'id', 'SET NULL'),
    'procurement_notice_organizations_notice_id_fkey': ('procurement_notice_organizations', 'notice_id', 'procurement_notices', 'id', 'RESTRICT'),
    'procurement_notice_organizations_organization_id_fkey': ('procurement_notice_organizations', 'organization_id', 'organizations', 'id', 'RESTRICT'),
    'procurement_notice_organizations_source_record_id_fkey': ('procurement_notice_organizations', 'source_record_id', 'source_records', 'id', 'SET NULL'),
    'procurement_notice_match_reviews_link_id_fkey': ('procurement_notice_match_reviews', 'link_id', 'procurement_notice_organizations', 'id', 'RESTRICT'),
    'procurement_import_errors_job_id_fkey': ('procurement_import_errors', 'job_id', 'procurement_import_jobs', 'id', 'CASCADE'),
    'discrepancy_records_organization_id_fkey': ('discrepancy_records', 'organization_id', 'organizations', 'id', 'RESTRICT'),
    'discrepancy_records_notice_id_fkey': ('discrepancy_records', 'notice_id', 'procurement_notices', 'id', 'RESTRICT'),
    'discrepancy_records_superseded_by_id_fkey': ('discrepancy_records', 'superseded_by_id', 'discrepancy_records', 'id', 'SET NULL'),
    'discrepancy_evidence_discrepancy_id_fkey': ('discrepancy_evidence', 'discrepancy_id', 'discrepancy_records', 'id', 'RESTRICT'),
    'discrepancy_evidence_notice_version_id_fkey': ('discrepancy_evidence', 'notice_version_id', 'procurement_notice_versions', 'id', 'SET NULL'),
    'discrepancy_evidence_source_document_id_fkey': ('discrepancy_evidence', 'source_document_id', 'source_documents', 'id', 'SET NULL'),
    'discrepancy_evidence_source_record_id_fkey': ('discrepancy_evidence', 'source_record_id', 'source_records', 'id', 'SET NULL'),
    'discrepancy_reviews_discrepancy_id_fkey': ('discrepancy_reviews', 'discrepancy_id', 'discrepancy_records', 'id', 'RESTRICT'),
    'research_report_items_report_id_fkey': ('research_report_items', 'report_id', 'research_reports', 'id', 'CASCADE'),
}

SCOPED_UNIQUE_CONSTRAINTS = [
    ('organizations', 'organizations_registration_identifier_key'),
    ('discrepancy_records', 'discrepancy_records_fingerprint_key'),
    ('entity_candidates', 'uq_entity_candidates_pair'),
    ('relationships', 'uq_relationships_source_target_type'),
    ('procurement_notices', 'uq_procurement_notices_source_key'),
]

NEW_UNIQUE_CONSTRAINTS = [
    ('organizations', 'uq_organizations_workspace_identifier', ['workspace_id', 'registration_identifier']),
    ('discrepancy_records', 'uq_discrepancy_records_workspace_fingerprint', ['workspace_id', 'fingerprint']),
    ('entity_candidates', 'uq_entity_candidates_pair', ['workspace_id', 'organization_a_id', 'organization_b_id']),
    ('relationships', 'uq_relationships_source_target_type', ['workspace_id', 'source_organization_id', 'target_organization_id', 'relationship_type']),
    ('procurement_notices', 'uq_procurement_notices_source_key', ['workspace_id', 'source_name', 'dedupe_key']),
]

NEW_INDEXES = [
    ('ix_organizations_workspace_name', 'organizations', ['workspace_id', 'canonical_name']),
    ('ix_organizations_workspace_country', 'organizations', ['workspace_id', 'country']),
    ('ix_organizations_workspace_sector', 'organizations', ['workspace_id', 'sector']),
    ('ix_organizations_workspace_status', 'organizations', ['workspace_id', 'status']),
    ('ix_source_documents_workspace_created', 'source_documents', ['workspace_id', 'created_at']),
    ('ix_source_records_workspace_organization_created', 'source_records', ['workspace_id', 'organization_id', 'created_at']),
    ('ix_organization_aliases_workspace_org', 'organization_aliases', ['workspace_id', 'organization_id']),
    ('ix_entity_candidates_workspace_status_score', 'entity_candidates', ['workspace_id', 'review_status', 'match_score']),
    ('ix_entity_reviews_workspace_candidate_created', 'entity_reviews', ['workspace_id', 'candidate_id', 'created_at']),
    ('ix_relationships_workspace_status_type', 'relationships', ['workspace_id', 'status', 'relationship_type']),
    ('ix_relationships_workspace_source', 'relationships', ['workspace_id', 'source_organization_id']),
    ('ix_relationships_workspace_target', 'relationships', ['workspace_id', 'target_organization_id']),
    ('ix_relationship_evidence_workspace_relationship_created', 'relationship_evidence', ['workspace_id', 'relationship_id', 'created_at']),
    ('ix_relationship_reviews_workspace_relationship_created', 'relationship_reviews', ['workspace_id', 'relationship_id', 'created_at']),
    ('ix_procurement_notices_workspace_status_deadline', 'procurement_notices', ['workspace_id', 'notice_status', 'submission_deadline']),
    ('ix_procurement_notices_workspace_first_seen', 'procurement_notices', ['workspace_id', 'first_seen_at']),
    ('ix_procurement_versions_workspace_notice_created', 'procurement_notice_versions', ['workspace_id', 'notice_id', 'created_at']),
    ('ix_procurement_events_workspace_notice_created', 'procurement_notice_events', ['workspace_id', 'notice_id', 'created_at']),
    ('ix_procurement_links_workspace_org_status', 'procurement_notice_organizations', ['workspace_id', 'organization_id', 'match_status']),
    ('ix_procurement_links_workspace_notice', 'procurement_notice_organizations', ['workspace_id', 'notice_id']),
    ('ix_procurement_match_reviews_workspace_link_created', 'procurement_notice_match_reviews', ['workspace_id', 'link_id', 'created_at']),
    ('ix_procurement_imports_workspace_status_created', 'procurement_import_jobs', ['workspace_id', 'status', 'created_at']),
    ('ix_procurement_import_errors_workspace_job_row', 'procurement_import_errors', ['workspace_id', 'job_id', 'row_number']),
    ('ix_discrepancies_workspace_status_category', 'discrepancy_records', ['workspace_id', 'status', 'category']),
    ('ix_discrepancies_workspace_entity_field', 'discrepancy_records', ['workspace_id', 'entity_type', 'field_name']),
    ('ix_discrepancies_workspace_match_key_status', 'discrepancy_records', ['workspace_id', 'match_key', 'status']),
    ('ix_discrepancy_evidence_workspace_discrepancy_side', 'discrepancy_evidence', ['workspace_id', 'discrepancy_id', 'side']),
    ('ix_discrepancy_reviews_workspace_discrepancy_created', 'discrepancy_reviews', ['workspace_id', 'discrepancy_id', 'created_at']),
    ('ix_research_reports_workspace_status_updated', 'research_reports', ['workspace_id', 'status', 'updated_at']),
    ('ix_research_reports_workspace_title', 'research_reports', ['workspace_id', 'title']),
    ('ix_research_report_items_workspace_report_position', 'research_report_items', ['workspace_id', 'report_id', 'position']),
]


def _add_composite_fk(table: str, name: str, columns: list[str], ref_table: str, ref_columns: list[str], ondelete: str) -> None:
    local = ", ".join(f'"{column}"' for column in columns)
    remote = ", ".join(f'"{column}"' for column in ref_columns)
    op.execute(
        f'ALTER TABLE "{table}" ADD CONSTRAINT "{name}" FOREIGN KEY ({local}) '
        f'REFERENCES "{ref_table}" ({remote}) ON DELETE {ondelete}'
    )


def upgrade() -> None:
    bind = op.get_bind()

    for table in BUSINESS_TABLES:
        op.add_column(table, sa.Column('workspace_id', sa.Uuid(), nullable=True))
        op.create_index(f'ix_{table}_workspace_id', table, ['workspace_id'], unique=False)

    row_count = 0
    for table in BUSINESS_TABLES:
        row_count += int(bind.execute(sa.text(f'SELECT count(*) FROM "{table}"')).scalar_one() or 0)

    workspace_id = bind.execute(
        sa.text("SELECT id FROM workspaces WHERE slug = 'verityra-research'")
    ).scalar_one_or_none()
    if row_count and workspace_id is None:
        raise RuntimeError(
            'Cannot backfill business data: the verityra-research workspace does not exist.'
        )
    if workspace_id is not None:
        for table in BUSINESS_TABLES:
            bind.execute(
                sa.text(f'UPDATE "{table}" SET workspace_id = :workspace_id WHERE workspace_id IS NULL'),
                {'workspace_id': workspace_id},
            )

    for table in BUSINESS_TABLES:
        op.alter_column(table, 'workspace_id', existing_type=sa.Uuid(), nullable=False)
        op.create_foreign_key(
            f'{table}_workspace_id_fkey',
            table,
            'workspaces',
            ['workspace_id'],
            ['id'],
            ondelete='RESTRICT',
        )

    for table in PARENT_TABLES:
        op.create_unique_constraint(f'uq_{table}_id_workspace', table, ['id', 'workspace_id'])

    for fks in OLD_FOREIGN_KEYS.values():
        for name in fks:
            definition = OLD_FOREIGN_KEY_DEFINITIONS[name]
            op.drop_constraint(definition[0] + '_' + name if False else name, definition[0], type_='foreignkey')

    for table, name, columns, ref_table, ref_columns, ondelete in COMPOSITE_FOREIGN_KEYS:
        _add_composite_fk(table, name, columns, ref_table, ref_columns, ondelete)

    for table, name in SCOPED_UNIQUE_CONSTRAINTS:
        op.drop_constraint(name, table, type_='unique')
    for table, name, columns in NEW_UNIQUE_CONSTRAINTS:
        op.create_unique_constraint(name, table, columns)

    for name, table, columns in NEW_INDEXES:
        op.create_index(name, table, columns, unique=False)


def downgrade() -> None:
    for name, table, _columns in reversed(NEW_INDEXES):
        op.drop_index(name, table_name=table)

    for table, name, _columns in reversed(NEW_UNIQUE_CONSTRAINTS):
        op.drop_constraint(name, table, type_='unique')
    op.create_unique_constraint(
        'organizations_registration_identifier_key', 'organizations', ['registration_identifier']
    )
    op.create_unique_constraint(
        'discrepancy_records_fingerprint_key', 'discrepancy_records', ['fingerprint']
    )
    op.create_unique_constraint(
        'uq_entity_candidates_pair', 'entity_candidates', ['organization_a_id', 'organization_b_id']
    )
    op.create_unique_constraint(
        'uq_relationships_source_target_type',
        'relationships',
        ['source_organization_id', 'target_organization_id', 'relationship_type'],
    )
    op.create_unique_constraint(
        'uq_procurement_notices_source_key',
        'procurement_notices',
        ['source_name', 'dedupe_key'],
    )

    for table, name, _columns, _ref_table, _ref_columns, _ondelete in reversed(COMPOSITE_FOREIGN_KEYS):
        op.drop_constraint(name, table, type_='foreignkey')

    for fks in OLD_FOREIGN_KEYS.values():
        for name in fks:
            table, column, ref_table, ref_column, ondelete = OLD_FOREIGN_KEY_DEFINITIONS[name]
            op.create_foreign_key(name, table, ref_table, [column], [ref_column], ondelete=ondelete)

    for table in reversed(PARENT_TABLES):
        op.drop_constraint(f'uq_{table}_id_workspace', table, type_='unique')

    for table in reversed(BUSINESS_TABLES):
        op.drop_constraint(f'{table}_workspace_id_fkey', table, type_='foreignkey')
        op.drop_index(f'ix_{table}_workspace_id', table_name=table)
        op.drop_column(table, 'workspace_id')
