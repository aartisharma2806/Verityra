# Verityra Database Schema

## Current state (Milestone 6)

PostgreSQL 17 stores the Milestone 6 schema (25 tables). Alembic manages it with five migrations:

| Revision | File | Change |
| --- | --- | --- |
| `7427a960f3d2` | `backend/alembic/versions/7427a960f3d2_initial_schema.py` | Initial 8 tables |
| `c4d4cdb02514` | `backend/alembic/versions/c4d4cdb02514_entity_resolution.py` | Adds `entity_candidates`, `entity_reviews` and the nullable column `organizations.address` |
| `e84ef9d3c635` | `backend/alembic/versions/e84ef9d3c635_relationship_graph.py` | Adds `relationships`, `relationship_evidence` and `relationship_reviews` |
| `250b78e5c5ad` | `backend/alembic/versions/250b78e5c5ad_procurement_intelligence.py` | Adds `procurement_notices`, `procurement_notice_versions`, `procurement_notice_events`, `procurement_notice_organizations`, `procurement_notice_match_reviews`, `procurement_import_jobs` and `procurement_import_errors` |
| `9c1f2a7b4d30` | `backend/alembic/versions/9c1f2a7b4d30_evidence_explorer_discrepancies_reports.py` | Adds `discrepancy_records`, `discrepancy_evidence`, `discrepancy_reviews`, `research_reports`, `research_report_items` and the nullable column `source_records.extracted_fields` |

All five migrations only add tables or nullable columns. None changes or deletes existing organization, source, candidate, relationship, procurement or review data. The Milestone 6 downgrade drops only its five tables and the `source_records.extracted_fields` column. The Evidence Explorer adds no table; it reads existing provenance tables. The seed, not the migration, backfills demo `extracted_fields` values on existing demo records.

Local connection: `postgresql+psycopg://verityra:change-me-local-only@127.0.0.1:5434/verityra` (Docker Compose service `db`, container `verityra-db`). The URL comes from `DATABASE_URL`. Tests use a separate `verityra_test` database.

Run migrations from `backend/`:

```bash
./.venv/Scripts/alembic.exe upgrade head
./.venv/Scripts/alembic.exe downgrade base   # drops all tables
```

## Conventions

- Primary keys are UUID unless noted. The database generates them with `gen_random_uuid()`.
- Every table except the append-only history tables (`audit_logs`, `entity_reviews`, `relationship_evidence`, `relationship_reviews`, `discrepancy_evidence`, `discrepancy_reviews`) and `research_report_items` has `created_at` and `updated_at` (`timestamptz`, default `now()`). Those tables have `created_at` only.
- Enum-like columns are stored as `VARCHAR` with a `CHECK` constraint (`native_enum=False`) and a server default.
- Text fields that must hold content have a `CHECK` constraint that rejects blank values.
- URL columns accept only `http://` or `https://` values, or `NULL`. The seed stores no URLs because demo records have no real source.
- `updated_at` is set by the ORM on update; the database default applies on insert.

## Tables

### `organizations`

Global canonical organization records. Not scoped to a workspace yet.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `canonical_name` | varchar(255) | no | | Indexed |
| `registration_identifier` | varchar(100) | yes | | Unique |
| `identifier_type` | varchar(100) | yes | | For example "Company number" |
| `country` | varchar(100) | no | | Indexed |
| `sector` | varchar(120) | yes | | Indexed |
| `address` | varchar(500) | yes | | Added in `c4d4cdb02514`. Optional; shown on the profile page and used by address agreement |
| `website` | varchar(500) | yes | | |
| `description` | text | yes | | |
| `status` | varchar(30) | no | `'active'` | `active`, `under_review`, `inactive`. Indexed |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_organizations_name_not_blank`: `btrim(canonical_name) <> ''`
- `ck_organizations_country_not_blank`: `btrim(country) <> ''`
- `ck_organizations_identifier_not_blank`: identifier is null or not blank
- `ck_organizations_website_scheme`: website is null or starts with `http://` or `https://`
- Unique constraint on `registration_identifier`
- Check constraint on `status` values

Indexes: `ix_organizations_canonical_name`, `ix_organizations_country`, `ix_organizations_sector`, `ix_organizations_status`.

### `organization_aliases`

Other names for an organization.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `organization_id` | uuid | no | | FK → `organizations.id`, `ON DELETE CASCADE`, indexed |
| `alias` | varchar(255) | no | | |
| `alias_type` | varchar(30) | no | `'other'` | `legal_name`, `trading_name`, `former_name`, `translation`, `abbreviation`, `other` |
| `source_document_id` | uuid | yes | | FK → `source_documents.id`, `ON DELETE SET NULL`, indexed |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_organization_aliases_alias_not_blank`: `btrim(alias) <> ''`
- Unique constraint `uq_organization_aliases_org_alias` on (`organization_id`, `alias`)
- Check constraint on `alias_type` values

### `source_documents`

Documents that back source records.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `title` | varchar(400) | no | | |
| `source_name` | varchar(200) | no | | |
| `document_type` | varchar(30) | no | `'other'` | `registry_filing`, `procurement_notice`, `gazette_notice`, `award_notice`, `other` |
| `url` | varchar(1000) | yes | | Must be http/https or null |
| `publication_date` | date | yes | | |
| `retrieved_at` | timestamptz | yes | | |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_source_documents_title_not_blank`: `btrim(title) <> ''`
- `ck_source_documents_source_name_not_blank`: `btrim(source_name) <> ''`
- `ck_source_documents_url_scheme`: url is null or starts with `http://` or `https://`
- Check constraint on `document_type` values

### `source_records`

Provenance rows attached to an organization. Each row keeps source name, type, reference, optional URL, retrieval time, excerpt and optional link to a source document.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `organization_id` | uuid | no | | FK → `organizations.id`, `ON DELETE CASCADE`, indexed |
| `source_document_id` | uuid | yes | | FK → `source_documents.id`, `ON DELETE SET NULL`, indexed |
| `source_name` | varchar(200) | no | | |
| `source_type` | varchar(30) | no | `'other'` | `registry`, `procurement`, `gazette`, `award`, `manual`, `other` |
| `external_reference` | varchar(150) | yes | | |
| `source_url` | varchar(1000) | yes | | Must be http/https or null |
| `retrieved_at` | timestamptz | yes | | |
| `excerpt` | text | yes | | Stored source text; never rewritten |
| `extracted_fields` | jsonb | yes | | Added in `9c1f2a7b4d30`. Derived per-source values used for side-by-side discrepancy comparison (for example `legal_name`, `registration_identifier`, `address`, `country`, `website`). Null means no structured values were extracted. Original excerpts and metadata stay unchanged |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_source_records_source_name_not_blank`: `btrim(source_name) <> ''`
- `ck_source_records_source_url_scheme`: source_url is null or starts with `http://` or `https://`
- Check constraint on `source_type` values

Indexes: `ix_source_records_organization_id`, `ix_source_records_source_document_id`, `ix_source_records_organization_created` on (`organization_id`, `created_at`).

### `entity_candidates`

Potential duplicate pairs of organizations with their score, explanation and review status. Candidates never merge organization rows.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `organization_a_id` | uuid | no | | FK → `organizations.id`, `ON DELETE RESTRICT`, indexed |
| `organization_b_id` | uuid | no | | FK → `organizations.id`, `ON DELETE RESTRICT`, indexed |
| `match_score` | numeric(5,2) | no | | 0–100 heuristic rule score, not a probability |
| `match_explanation` | text | no | | Plain-language explanation |
| `matching_signals` | jsonb | no | | Signals, weights, contributions, conflicts, missing fields, name comparison, blocking reasons |
| `review_status` | varchar(30) | no | `'pending'` | `pending`, `accepted`, `rejected`, `deferred`. Indexed |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `uq_entity_candidates_pair`: unique (`organization_a_id`, `organization_b_id`)
- `ck_entity_candidates_distinct_orgs`: `organization_a_id <> organization_b_id`
- `ck_entity_candidates_ordered_pair`: `organization_a_id < organization_b_id` — each pair has one fixed order, so a reversed duplicate cannot be stored
- `ck_entity_candidates_score_range`: `match_score >= 0 AND match_score <= 100`
- `ck_entity_candidates_explanation_not_blank`: `btrim(match_explanation) <> ''`
- Check constraint on `review_status` values

Indexes: `ix_entity_candidates_organization_a_id`, `ix_entity_candidates_organization_b_id`, `ix_entity_candidates_review_status`, `ix_entity_candidates_status_score` on (`review_status`, `match_score`).

`ON DELETE RESTRICT` protects review history: an organization that appears in a candidate pair cannot be deleted.

### `entity_reviews`

Append-only reviewer decisions on candidates.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `candidate_id` | uuid | no | | FK → `entity_candidates.id`, `ON DELETE RESTRICT`, indexed |
| `reviewer_id` | uuid | no | | FK → `users.id`, `ON DELETE RESTRICT`, indexed |
| `decision` | varchar(20) | no | | `accept`, `reject`, `defer` |
| `review_notes` | text | yes | | Optional; blank values are stored as null |
| `created_at` | timestamptz | no | `now()` | Indexed. Set by the service with an application timestamp |

Constraints:

- `ck_entity_reviews_notes_not_blank`: `review_notes IS NULL OR btrim(review_notes) <> ''`
- Check constraint on `decision` values

Indexes: `ix_entity_reviews_candidate_id`, `ix_entity_reviews_reviewer_id`, `ix_entity_reviews_created_at`, `ix_entity_reviews_candidate_created` on (`candidate_id`, `created_at`).

Rows are only inserted. The candidate's `review_status` is updated in the same transaction as the new review row.

### `relationships`

Documented links between two organizations. Status starts as proposed and changes only through the review workflow. Added in `e84ef9d3c635`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `source_organization_id` | uuid | no | | FK → `organizations.id`, `ON DELETE RESTRICT`, indexed |
| `target_organization_id` | uuid | no | | FK → `organizations.id`, `ON DELETE RESTRICT`, indexed |
| `relationship_type` | varchar(30) | no | | `parent_organization`, `subsidiary`, `ownership`, `director_leadership`, `shared_address`, `procurement_supplier`, `other`. Indexed |
| `description` | text | no | | Documented scope of the link; must not be blank |
| `status` | varchar(20) | no | `'proposed'` | `proposed`, `verified`, `rejected`. Indexed |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `uq_relationships_source_target_type`: unique (`source_organization_id`, `target_organization_id`, `relationship_type`) — prevents duplicate relationships of the same type between the same pair
- `ck_relationships_distinct_orgs`: `source_organization_id <> target_organization_id` — blocks self-links
- `ck_relationships_shared_address_ordered`: shared-address rows must have `source_organization_id < target_organization_id` — one canonical order for the only undirected type
- `ck_relationships_description_not_blank`: `btrim(description) <> ''`
- Check constraint on `relationship_type` values
- Check constraint on `status` values

Indexes: `ix_relationships_source_organization_id`, `ix_relationships_target_organization_id`, `ix_relationships_relationship_type`, `ix_relationships_status`, `ix_relationships_status_type` on (`status`, `relationship_type`).

Only `shared_address` is undirected. All other types are directed from source to target. A relationship can be proposed or verified only with at least one row in `relationship_evidence` (enforced by the service, not by a database constraint, because evidence is inserted in the same transaction).

### `relationship_evidence`

Append-only provenance rows supporting one relationship. Added in `e84ef9d3c635`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `relationship_id` | uuid | no | | FK → `relationships.id`, `ON DELETE RESTRICT`, indexed |
| `source_record_id` | uuid | no | | FK → `source_records.id`, `ON DELETE RESTRICT`, indexed. Must belong to the source or target organization |
| `source_document_id` | uuid | yes | | FK → `source_documents.id`, `ON DELETE SET NULL`, indexed. Copied from the source record |
| `evidence_excerpt` | text | no | | Stored excerpt; copied from the record when not supplied |
| `source_url` | varchar(1000) | yes | | http/https or null; copied from the record or document when not supplied; never invented |
| `retrieved_at` | timestamptz | yes | | Copied from the record or document when not supplied |
| `claim_supported` | text | no | | Plain-language claim this evidence supports |
| `created_at` | timestamptz | no | `now()` | Indexed. Set by the service with an application timestamp for deterministic order |

Constraints:

- `uq_relationship_evidence_relationship_record`: unique (`relationship_id`, `source_record_id`) — a source record can be attached only once to a relationship
- `ck_relationship_evidence_excerpt_not_blank`: `btrim(evidence_excerpt) <> ''`
- `ck_relationship_evidence_claim_not_blank`: `btrim(claim_supported) <> ''`
- `ck_relationship_evidence_source_url_scheme`: `source_url` is null or starts with `http://` or `https://`

Indexes: `ix_relationship_evidence_relationship_id`, `ix_relationship_evidence_source_record_id`, `ix_relationship_evidence_source_document_id`, `ix_relationship_evidence_created_at`, `ix_relationship_evidence_relationship_created` on (`relationship_id`, `created_at`).

### `relationship_reviews`

Append-only review history for a relationship. Added in `e84ef9d3c635`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `relationship_id` | uuid | no | | FK → `relationships.id`, `ON DELETE RESTRICT`, indexed |
| `reviewer_id` | uuid | no | | FK → `users.id`, `ON DELETE RESTRICT`, indexed |
| `decision` | varchar(30) | no | | `submit_for_review`, `verify`, `reject` |
| `review_notes` | text | yes | | Optional; blank values are stored as null |
| `created_at` | timestamptz | no | `now()` | Indexed. Set by the service with an application timestamp |

Constraints:

- `ck_relationship_reviews_notes_not_blank`: `review_notes IS NULL OR btrim(review_notes) <> ''`
- Check constraint on `decision` values

Indexes: `ix_relationship_reviews_relationship_id`, `ix_relationship_reviews_reviewer_id`, `ix_relationship_reviews_created_at`, `ix_relationship_reviews_relationship_created` on (`relationship_id`, `created_at`).

Rows are only inserted. The relationship's `status` changes and the new review row is inserted in the same transaction as the action. `verify` and `reject` are final; a final relationship accepts no more review rows.

### `discrepancy_records`

One explainable finding for an organization or a procurement notice. Added in `9c1f2a7b4d30`. A finding is a comparison of stored values, not proof of misconduct.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `category` | varchar(40) | no | | `organization_name_inconsistency`, `organization_identifier_conflict`, `organization_address_inconsistency`, `organization_country_inconsistency`, `organization_website_inconsistency`, `procurement_field_change`. Indexed |
| `entity_type` | varchar(30) | no | | `organization` or `procurement_notice`. Indexed |
| `organization_id` | uuid | yes | | FK → `organizations.id`, `ON DELETE RESTRICT`, indexed |
| `notice_id` | uuid | yes | | FK → `procurement_notices.id`, `ON DELETE RESTRICT`, indexed. Exactly one of `organization_id` or `notice_id` must be set |
| `field_name` | varchar(80) | no | | Compared field (for example `legal_name`, `submission_deadline`) |
| `severity` | varchar(20) | no | `'low'` | `low`, `medium`, `high`. Indexed |
| `status` | varchar(20) | no | `'pending'` | `pending`, `investigating`, `confirmed`, `rejected`, `deferred`, `resolved`. Indexed |
| `summary` | text | no | | Plain-language finding summary |
| `detection_reason` | text | no | | Explainable rule explanation; no confidence score |
| `rule_version` | varchar(40) | no | `'rules_v1'` | Detection rule version |
| `match_key` | varchar(64) | no | | Stable hash for entity, category/field and extra event basis. Indexed |
| `fingerprint` | varchar(64) | no | | Unique hash of match key and compared values; prevents duplicate findings |
| `current_values` | jsonb | no | | Current compared values as `{ "a": ..., "b": ... }` |
| `detection_count` | integer | no | `1` | Incremented when the same fingerprint is detected again |
| `first_detected_at` | timestamptz | no | `now()` | Indexed |
| `last_detected_at` | timestamptz | no | `now()` | Updated on every repeated detection |
| `superseded_by_id` | uuid | yes | | FK → `discrepancy_records.id`, `ON DELETE SET NULL`, indexed. Set when a newer finding replaces this one |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `uq_discrepancy_records_fingerprint` / unique constraint on `fingerprint`
- `ck_discrepancies_summary_not_blank`: `btrim(summary) <> ''`
- `ck_discrepancies_reason_not_blank`: `btrim(detection_reason) <> ''`
- `ck_discrepancies_one_entity`: `(organization_id IS NOT NULL AND notice_id IS NULL) OR (organization_id IS NULL AND notice_id IS NOT NULL)`
- Check constraints on `category`, `entity_type`, `severity` and `status` values

Indexes: single-column indexes on `category`, `entity_type`, `organization_id`, `notice_id`, `field_name`, `severity`, `status`, `first_detected_at`, `match_key`, `superseded_by_id`; composite indexes `ix_discrepancies_status_category` (`status`, `category`), `ix_discrepancies_entity_field` (`entity_type`, `field_name`) and `ix_discrepancies_match_key_status` (`match_key`, `status`).

Repeated detection with the same `fingerprint` updates `last_detected_at` and `detection_count`. A new value under the same `match_key` creates a new record and sets the previous active record's `superseded_by_id`. Superseded findings remain stored and cannot be reviewed.

### `discrepancy_evidence`

Append-only provenance for each side of a finding. Added in `9c1f2a7b4d30`. A row points to a stored source record or a stored notice version; original records are never copied over or deleted.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `discrepancy_id` | uuid | no | | FK → `discrepancy_records.id`, `ON DELETE RESTRICT`, indexed |
| `side` | varchar(10) | no | | `a` or `b` |
| `source_record_id` | uuid | yes | | FK → `source_records.id`, `ON DELETE SET NULL`, indexed |
| `notice_version_id` | uuid | yes | | FK → `procurement_notice_versions.id`, `ON DELETE SET NULL`, indexed |
| `source_document_id` | uuid | yes | | FK → `source_documents.id`, `ON DELETE SET NULL`, indexed |
| `evidence_key` | varchar(160) | no | | Stable key within the finding (for example `record:<uuid>` or `version:<uuid>:old`) |
| `source_name` | varchar(200) | no | | Stored source name |
| `value_text` | text | no | | Compared value shown on that side |
| `excerpt` | text | yes | | Stored excerpt or version change summary; null when unavailable |
| `source_url` | varchar(1000) | yes | | http/https or null; only a stored URL, never invented |
| `source_identifier` | varchar(200) | yes | | Stored reference or notice source identifier |
| `retrieved_at` | timestamptz | yes | | Stored retrieval time; null when unavailable |
| `created_at` | timestamptz | no | `now()` | |

Constraints:

- `uq_discrepancy_evidence_key`: unique (`discrepancy_id`, `evidence_key`)
- `ck_discrepancy_evidence_side`: `side IN ('a', 'b')`
- `ck_discrepancy_evidence_source_not_blank`: `btrim(source_name) <> ''`
- `ck_discrepancy_evidence_value_not_blank`: `btrim(value_text) <> ''`
- `ck_discrepancy_evidence_url_scheme`: `source_url` is null or starts with `http://` or `https://`

Indexes: `ix_discrepancy_evidence_discrepancy_id`, `ix_discrepancy_evidence_notice_version_id`, `ix_discrepancy_evidence_source_document_id`, `ix_discrepancy_evidence_source_record_id`, and composite `ix_discrepancy_evidence_discrepancy_side` (`discrepancy_id`, `side`).

### `discrepancy_reviews`

Append-only human review history for a finding. Added in `9c1f2a7b4d30`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `discrepancy_id` | uuid | no | | FK → `discrepancy_records.id`, `ON DELETE RESTRICT`, indexed |
| `reviewer_id` | uuid | no | | FK → `users.id`, `ON DELETE RESTRICT`, indexed |
| `decision` | varchar(20) | no | | `investigate`, `confirm`, `reject`, `defer`, `resolve`, `note` |
| `from_status` | varchar(20) | yes | | Status before the action |
| `to_status` | varchar(20) | no | | Status after the action |
| `review_notes` | text | yes | | Optional; blank values are stored as null |
| `created_at` | timestamptz | no | `now()` | Indexed. Set by the service with an application timestamp |

Constraints:

- `ck_discrepancy_reviews_notes_not_blank`: `review_notes IS NULL OR btrim(review_notes) <> ''`
- Check constraints on `decision`, `from_status` and `to_status` values

Indexes: `ix_discrepancy_reviews_discrepancy_id`, `ix_discrepancy_reviews_reviewer_id`, `ix_discrepancy_reviews_created_at`, and composite `ix_discrepancy_reviews_discrepancy_created` (`discrepancy_id`, `created_at`).

Rows are only inserted. The finding's `status` changes and the new review row is inserted in the same transaction with a row lock on the finding. Rejected and resolved findings accept notes only.

### `research_reports`

Analyst-authored research reports. Added in `9c1f2a7b4d30`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `title` | varchar(300) | no | | Indexed |
| `description` | text | yes | | Analyst text |
| `analyst_observations` | text | yes | | Analyst text, separate from source facts |
| `findings` | text | yes | | Analyst text, separate from system comparisons |
| `status` | varchar(20) | no | `'draft'` | `draft`, `in_review`, `final`. Indexed |
| `created_by_id` | uuid | yes | | FK → `users.id`, `ON DELETE SET NULL`, indexed. Uses the seeded reviewer resolver when available |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_research_reports_title_not_blank`: `btrim(title) <> ''`
- Check constraint on `status` values

Indexes: `ix_research_reports_title`, `ix_research_reports_status`, `ix_research_reports_created_by_id`, composite `ix_research_reports_status_updated` (`status`, `updated_at`).

Deleting a report cascades to its report items. There is no report delete endpoint.

### `research_report_items`

Selected items in a report with a point-in-time snapshot. Added in `9c1f2a7b4d30`.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `report_id` | uuid | no | | FK → `research_reports.id`, `ON DELETE CASCADE`, indexed |
| `item_type` | varchar(30) | no | | `organization`, `procurement_notice`, `evidence`, `discrepancy`. Indexed |
| `item_ref` | varchar(120) | no | | UUID for record-backed items, or Evidence Explorer composite ID `type:uuid` for evidence |
| `item_id` | uuid | yes | | Optional UUID of the selected record; null for composite evidence IDs |
| `label` | varchar(400) | no | | Label captured when the item was selected |
| `note` | text | yes | | Analyst note for this item |
| `snapshot` | jsonb | no | | Key facts captured at selection time, so later source changes do not silently rewrite the report |
| `position` | integer | no | `0` | Display order in the report |
| `created_at` | timestamptz | no | `now()` | |

Constraints:

- `uq_report_items_type_ref`: unique (`report_id`, `item_type`, `item_ref`)
- `ck_report_items_ref_not_blank`: `btrim(item_ref) <> ''`
- `ck_report_items_label_not_blank`: `btrim(label) <> ''`
- Check constraint on `item_type` values

Indexes: `ix_research_report_items_report_id`, `ix_research_report_items_item_type`, and composite `ix_report_items_report_position` (`report_id`, `position`).

When report items are updated, old rows are deleted and flushed before replacements are inserted so the unique constraint is not hit when an existing item is kept or reordered.

### `users`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `email` | varchar(320) | no | | Unique |
| `full_name` | varchar(200) | no | | |
| `is_active` | boolean | no | `true` | |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_users_full_name_not_blank`: `btrim(full_name) <> ''`
- `ck_users_email_format`: `position('@' in email) > 1`

Users have no credentials yet. Authentication is planned.

### `workspaces`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `name` | varchar(200) | no | | |
| `slug` | varchar(100) | no | | Unique |
| `description` | text | yes | | |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- `ck_workspaces_name_not_blank`: `btrim(name) <> ''`
- `ck_workspaces_slug_not_blank`: `btrim(slug) <> ''`

### `workspace_members`

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | uuid | no | generated | Primary key |
| `workspace_id` | uuid | no | | FK → `workspaces.id`, `ON DELETE CASCADE`, indexed |
| `user_id` | uuid | no | | FK → `users.id`, `ON DELETE CASCADE`, indexed |
| `role` | varchar(20) | no | `'analyst'` | `admin`, `analyst`, `reviewer` |
| `created_at`, `updated_at` | timestamptz | no | `now()` | |

Constraints:

- Unique constraint `uq_workspace_members_workspace_user` on (`workspace_id`, `user_id`)
- Check constraint on `role` values

### `audit_logs`

Append-only record of important actions.

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | bigint | no | identity | Primary key |
| `workspace_id` | uuid | yes | | FK → `workspaces.id`, `ON DELETE SET NULL`, indexed |
| `actor_user_id` | uuid | yes | | FK → `users.id`, `ON DELETE SET NULL`, indexed |
| `action` | varchar(100) | no | | Indexed |
| `entity_type` | varchar(60) | no | | |
| `entity_id` | uuid | yes | | |
| `summary` | text | yes | | |
| `details` | jsonb | yes | | Structured change data |
| `created_at` | timestamptz | no | `now()` | Indexed |

Constraints:

- `ck_audit_logs_action_not_blank`: `btrim(action) <> ''`
- `ck_audit_logs_entity_type_not_blank`: `btrim(entity_type) <> ''`

Composite index: `ix_audit_logs_entity` on (`entity_type`, `entity_id`).

Because authentication is not built yet, organization, relationship, procurement and detection audit rows use the first demo workspace (`verityra-research`) as a temporary fallback and leave `actor_user_id` null. Entity review, relationship review, discrepancy review and report creation/update/export audit rows set `actor_user_id` to the resolved reviewer or report creator (Idris Bello in demo data). Records written today:

- `organization.created`
- `organization.updated` — `details.changed_fields` holds `{from, to}` per changed field
- `demo_data.seeded`
- `entity_candidates.generated`
- `entity_candidate.accept`, `entity_candidate.reject`, `entity_candidate.defer`
- `relationship.created`
- `relationship.evidence_added`
- `relationship.submitted_for_review`, `relationship.verified`, `relationship.rejected`
- `procurement.notice_created`, `procurement.notice_updated`
- `procurement.import_completed`
- `procurement.match_confirmed`, `procurement.match_rejected`
- `discrepancies.detected` — `details` holds created, superseded, unchanged counts, rule version and findings by category
- `discrepancy.investigate`, `discrepancy.confirm`, `discrepancy.reject`, `discrepancy.defer`, `discrepancy.resolve`, `discrepancy.note`
- `report.created`, `report.updated` (with `changed_fields`), `report.exported` (format `html`)

## Seed data

`python -m app.seed` (from `backend/`) is idempotent. It uses deterministic UUIDs (uuid5, namespace `2f4b2c1e-9a3d-4c8e-8b6a-5d1e7c9f3a20`) and creates:

- 12 fictional organizations with 16 aliases and 24 source records (plus 24 matching `source_documents`). Two organizations are near-duplicates of existing records so entity resolution has demo candidates: `Dunmore Transit Engineering Ltd` (different identifier, Dublin address) and `Halden Data Collective AB` (no identifier, Stockholm address).
- 2 workspaces: `verityra-research`, `procurement-watch`.
- 3 users: Maya Chen (analyst), Idris Bello (reviewer), Sofia Marin (admin).
- 5 memberships.

All source names end with `(demo)`, every excerpt says "Sample record for demonstration only. Not from a real source.", and all URL columns are null. Five seeded source records (Aurelia Civic Systems `DEMO-01-01`, `DEMO-01-02`, `DEMO-01-03` and Briarwood Public Works Ltd `DEMO-02-01`, `DEMO-02-02`) also carry derived `extracted_fields` values. The seed backfills those fields on existing demo records when empty and leaves excerpts, URLs and retrieval times unchanged.

Seeding does not create candidates, relationships, procurement notices, discrepancies or reports.

- Generate entity candidates with `POST /api/v1/entity-candidates/generate` or the **Find candidates** button.
- Run discrepancy detection with `POST /api/v1/discrepancies/detect` or **Run detection**. On a fresh seeded database this creates 3 organization findings: Aurelia legal name inconsistency, Aurelia address inconsistency and Briarwood registration identifier conflict. Procurement field-change findings appear only when stored notice versions have a changed field.
- Create reports with `POST /api/v1/reports` or the Research Reports page.

The local development database used for Milestone 6 QA also contains records created through real API and browser checks. These are not part of the seed: entity candidates (2) and reviews (2); 10 relationships (7 proposed, 2 verified, 1 rejected) with 12 evidence rows and 5 review rows; 11 QA-created source records and 25 QA source documents; 25 procurement notices with 26 versions, 47 events, 11 organization links, 6 match reviews, 24 import jobs and 46 import errors; 7 discrepancy findings with 15 evidence rows and 12 review decisions; and 6 QA-created research reports with 18 items. The Milestone 6 QA inventory records the exact IDs and which records came from QA.

## Authentication (Milestone 7.1)

Implemented tables:

- `users`: added `password_hash` (nullable Argon2id hash), `email_verified_at`, `last_login_at`. Existing seeded users have no password and cannot sign in.
- `auth_sessions`: server-side session rows with `user_id`, `refresh_token_hash` (SHA-256, unique), `expires_at`, `revoked_at`, `last_used_at`, `user_agent`, `ip_address`. Cascade delete on user removal.
- `email_verification_tokens`: single-use token hashes with expiry and `used_at`.
- `password_reset_tokens`: single-use token hashes with expiry and `used_at`.

Planned for later milestones:

- **Live verification and monitoring:** source verification status, content checksums and live-check records if live sources are added in future.
- **Report options:** report versioning or PDF export need no schema today; no table exists yet.
- **Audit log viewer:** no new table; a read API/UI over the existing append-only `audit_logs` table.

## Standing rules

- Every stored fact keeps provenance: source name, source URL, retrieval time and excerpt.
- Never store a fabricated source URL, excerpt or retrieval time.
- Every proposed or verified relationship points to one or more stored source records. A relationship without supporting evidence must never be marked verified.
- Shared-address and procurement links never imply ownership or control.
- Reviewer decisions are append-only and keep the reviewer identity and timestamp. This applies to entity, relationship and discrepancy reviews.
- A discrepancy finding is an explainable comparison of stored values, not proof of wrongdoing. Missing values are reported as unavailable and are never invented.
- Original source records, notice versions, excerpts and review history are preserved. Superseded findings remain stored; detection never deletes them.
- Report items keep point-in-time snapshots; source references list only stored metadata and URLs.
- Workspace data will be isolated by workspace identifier once authentication exists.
- Entity review never merges or deletes organization records.
