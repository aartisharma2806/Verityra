"""evidence explorer, discrepancy detection and research reports

Revision ID: 9c1f2a7b4d30
Revises: 250b78e5c5ad
Create Date: 2026-12-21 10:20:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '9c1f2a7b4d30'
down_revision: str | None = '250b78e5c5ad'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Structured per-source values used by the comparison rules. Original
    # excerpts and source metadata stay unchanged.
    op.add_column(
        'source_records',
        sa.Column('extracted_fields', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )

    op.create_table(
        'discrepancy_records',
        sa.Column('category', sa.Enum('organization_name_inconsistency', 'organization_identifier_conflict', 'organization_address_inconsistency', 'organization_country_inconsistency', 'organization_website_inconsistency', 'procurement_field_change', name='discrepancy_category', native_enum=False, create_constraint=True, length=40), nullable=False),
        sa.Column('entity_type', sa.Enum('organization', 'procurement_notice', name='discrepancy_entity_type', native_enum=False, create_constraint=True, length=30), nullable=False),
        sa.Column('organization_id', sa.Uuid(), nullable=True),
        sa.Column('notice_id', sa.Uuid(), nullable=True),
        sa.Column('field_name', sa.String(length=80), nullable=False),
        sa.Column('severity', sa.Enum('low', 'medium', 'high', name='discrepancy_severity', native_enum=False, create_constraint=True, length=20), server_default=sa.text("'low'"), nullable=False),
        sa.Column('status', sa.Enum('pending', 'investigating', 'confirmed', 'rejected', 'deferred', 'resolved', name='discrepancy_status', native_enum=False, create_constraint=True, length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('detection_reason', sa.Text(), nullable=False),
        sa.Column('rule_version', sa.String(length=40), server_default=sa.text("'rules_v1'"), nullable=False),
        sa.Column('match_key', sa.String(length=64), nullable=False),
        sa.Column('fingerprint', sa.String(length=64), nullable=False),
        sa.Column('current_values', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('detection_count', sa.Integer(), server_default=sa.text('1'), nullable=False),
        sa.Column('first_detected_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_detected_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('superseded_by_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(organization_id IS NOT NULL AND notice_id IS NULL) OR (organization_id IS NULL AND notice_id IS NOT NULL)", name='ck_discrepancies_one_entity'),
        sa.CheckConstraint("btrim(detection_reason) <> ''", name='ck_discrepancies_reason_not_blank'),
        sa.CheckConstraint("btrim(summary) <> ''", name='ck_discrepancies_summary_not_blank'),
        sa.ForeignKeyConstraint(['notice_id'], ['procurement_notices.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['organization_id'], ['organizations.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['superseded_by_id'], ['discrepancy_records.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('fingerprint'),
    )
    op.create_index(op.f('ix_discrepancy_records_category'), 'discrepancy_records', ['category'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_entity_type'), 'discrepancy_records', ['entity_type'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_field_name'), 'discrepancy_records', ['field_name'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_first_detected_at'), 'discrepancy_records', ['first_detected_at'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_match_key'), 'discrepancy_records', ['match_key'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_notice_id'), 'discrepancy_records', ['notice_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_organization_id'), 'discrepancy_records', ['organization_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_severity'), 'discrepancy_records', ['severity'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_status'), 'discrepancy_records', ['status'], unique=False)
    op.create_index(op.f('ix_discrepancy_records_superseded_by_id'), 'discrepancy_records', ['superseded_by_id'], unique=False)
    op.create_index('ix_discrepancies_entity_field', 'discrepancy_records', ['entity_type', 'field_name'], unique=False)
    op.create_index('ix_discrepancies_match_key_status', 'discrepancy_records', ['match_key', 'status'], unique=False)
    op.create_index('ix_discrepancies_status_category', 'discrepancy_records', ['status', 'category'], unique=False)

    op.create_table(
        'discrepancy_evidence',
        sa.Column('discrepancy_id', sa.Uuid(), nullable=False),
        sa.Column('side', sa.String(length=10), nullable=False),
        sa.Column('source_record_id', sa.Uuid(), nullable=True),
        sa.Column('notice_version_id', sa.Uuid(), nullable=True),
        sa.Column('source_document_id', sa.Uuid(), nullable=True),
        sa.Column('evidence_key', sa.String(length=160), nullable=False),
        sa.Column('source_name', sa.String(length=200), nullable=False),
        sa.Column('value_text', sa.Text(), nullable=False),
        sa.Column('excerpt', sa.Text(), nullable=True),
        sa.Column('source_url', sa.String(length=1000), nullable=True),
        sa.Column('source_identifier', sa.String(length=200), nullable=True),
        sa.Column('retrieved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint("side IN ('a', 'b')", name='ck_discrepancy_evidence_side'),
        sa.CheckConstraint("btrim(source_name) <> ''", name='ck_discrepancy_evidence_source_not_blank'),
        sa.CheckConstraint("btrim(value_text) <> ''", name='ck_discrepancy_evidence_value_not_blank'),
        sa.CheckConstraint("source_url IS NULL OR source_url LIKE 'http://%' OR source_url LIKE 'https://%'", name='ck_discrepancy_evidence_url_scheme'),
        sa.ForeignKeyConstraint(['discrepancy_id'], ['discrepancy_records.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['notice_version_id'], ['procurement_notice_versions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['source_document_id'], ['source_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['source_record_id'], ['source_records.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('discrepancy_id', 'evidence_key', name='uq_discrepancy_evidence_key'),
    )
    op.create_index(op.f('ix_discrepancy_evidence_discrepancy_id'), 'discrepancy_evidence', ['discrepancy_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_evidence_notice_version_id'), 'discrepancy_evidence', ['notice_version_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_evidence_source_document_id'), 'discrepancy_evidence', ['source_document_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_evidence_source_record_id'), 'discrepancy_evidence', ['source_record_id'], unique=False)
    op.create_index('ix_discrepancy_evidence_discrepancy_side', 'discrepancy_evidence', ['discrepancy_id', 'side'], unique=False)

    op.create_table(
        'discrepancy_reviews',
        sa.Column('discrepancy_id', sa.Uuid(), nullable=False),
        sa.Column('reviewer_id', sa.Uuid(), nullable=False),
        sa.Column('decision', sa.Enum('investigate', 'confirm', 'reject', 'defer', 'resolve', 'note', name='discrepancy_review_decision', native_enum=False, create_constraint=True, length=20), nullable=False),
        sa.Column('from_status', sa.Enum('pending', 'investigating', 'confirmed', 'rejected', 'deferred', 'resolved', name='discrepancy_previous_status', native_enum=False, create_constraint=True, length=20), nullable=True),
        sa.Column('to_status', sa.Enum('pending', 'investigating', 'confirmed', 'rejected', 'deferred', 'resolved', name='discrepancy_status', native_enum=False, create_constraint=True, length=20), nullable=False),
        sa.Column('review_notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint("review_notes IS NULL OR btrim(review_notes) <> ''", name='ck_discrepancy_reviews_notes_not_blank'),
        sa.ForeignKeyConstraint(['discrepancy_id'], ['discrepancy_records.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['reviewer_id'], ['users.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_discrepancy_reviews_created_at'), 'discrepancy_reviews', ['created_at'], unique=False)
    op.create_index(op.f('ix_discrepancy_reviews_discrepancy_id'), 'discrepancy_reviews', ['discrepancy_id'], unique=False)
    op.create_index(op.f('ix_discrepancy_reviews_reviewer_id'), 'discrepancy_reviews', ['reviewer_id'], unique=False)
    op.create_index('ix_discrepancy_reviews_discrepancy_created', 'discrepancy_reviews', ['discrepancy_id', 'created_at'], unique=False)

    op.create_table(
        'research_reports',
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('analyst_observations', sa.Text(), nullable=True),
        sa.Column('findings', sa.Text(), nullable=True),
        sa.Column('status', sa.Enum('draft', 'in_review', 'final', name='report_status', native_enum=False, create_constraint=True, length=20), server_default=sa.text("'draft'"), nullable=False),
        sa.Column('created_by_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("btrim(title) <> ''", name='ck_research_reports_title_not_blank'),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_research_reports_created_by_id'), 'research_reports', ['created_by_id'], unique=False)
    op.create_index(op.f('ix_research_reports_status'), 'research_reports', ['status'], unique=False)
    op.create_index(op.f('ix_research_reports_title'), 'research_reports', ['title'], unique=False)
    op.create_index('ix_research_reports_status_updated', 'research_reports', ['status', 'updated_at'], unique=False)

    op.create_table(
        'research_report_items',
        sa.Column('report_id', sa.Uuid(), nullable=False),
        sa.Column('item_type', sa.Enum('organization', 'procurement_notice', 'evidence', 'discrepancy', name='report_item_type', native_enum=False, create_constraint=True, length=30), nullable=False),
        sa.Column('item_ref', sa.String(length=120), nullable=False),
        sa.Column('item_id', sa.Uuid(), nullable=True),
        sa.Column('label', sa.String(length=400), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('position', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint("btrim(item_ref) <> ''", name='ck_report_items_ref_not_blank'),
        sa.CheckConstraint("btrim(label) <> ''", name='ck_report_items_label_not_blank'),
        sa.ForeignKeyConstraint(['report_id'], ['research_reports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('report_id', 'item_type', 'item_ref', name='uq_report_items_type_ref'),
    )
    op.create_index(op.f('ix_research_report_items_item_type'), 'research_report_items', ['item_type'], unique=False)
    op.create_index(op.f('ix_research_report_items_report_id'), 'research_report_items', ['report_id'], unique=False)
    op.create_index('ix_report_items_report_position', 'research_report_items', ['report_id', 'position'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_report_items_report_position', table_name='research_report_items')
    op.drop_index(op.f('ix_research_report_items_report_id'), table_name='research_report_items')
    op.drop_index(op.f('ix_research_report_items_item_type'), table_name='research_report_items')
    op.drop_table('research_report_items')
    op.drop_index('ix_research_reports_status_updated', table_name='research_reports')
    op.drop_index(op.f('ix_research_reports_title'), table_name='research_reports')
    op.drop_index(op.f('ix_research_reports_status'), table_name='research_reports')
    op.drop_index(op.f('ix_research_reports_created_by_id'), table_name='research_reports')
    op.drop_table('research_reports')
    op.drop_index('ix_discrepancy_reviews_discrepancy_created', table_name='discrepancy_reviews')
    op.drop_index(op.f('ix_discrepancy_reviews_reviewer_id'), table_name='discrepancy_reviews')
    op.drop_index(op.f('ix_discrepancy_reviews_discrepancy_id'), table_name='discrepancy_reviews')
    op.drop_index(op.f('ix_discrepancy_reviews_created_at'), table_name='discrepancy_reviews')
    op.drop_table('discrepancy_reviews')
    op.drop_index('ix_discrepancy_evidence_discrepancy_side', table_name='discrepancy_evidence')
    op.drop_index(op.f('ix_discrepancy_evidence_source_record_id'), table_name='discrepancy_evidence')
    op.drop_index(op.f('ix_discrepancy_evidence_source_document_id'), table_name='discrepancy_evidence')
    op.drop_index(op.f('ix_discrepancy_evidence_notice_version_id'), table_name='discrepancy_evidence')
    op.drop_index(op.f('ix_discrepancy_evidence_discrepancy_id'), table_name='discrepancy_evidence')
    op.drop_table('discrepancy_evidence')
    op.drop_index('ix_discrepancies_status_category', table_name='discrepancy_records')
    op.drop_index('ix_discrepancies_match_key_status', table_name='discrepancy_records')
    op.drop_index('ix_discrepancies_entity_field', table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_superseded_by_id'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_status'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_severity'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_organization_id'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_notice_id'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_match_key'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_first_detected_at'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_field_name'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_entity_type'), table_name='discrepancy_records')
    op.drop_index(op.f('ix_discrepancy_records_category'), table_name='discrepancy_records')
    op.drop_table('discrepancy_records')

    op.drop_column('source_records', 'extracted_fields')
