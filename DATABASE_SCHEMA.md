# Verityra Database Schema

## Current state (Milestone 5)

PostgreSQL 17 stores the Milestone 5 schema (20 tables). Alembic manages it with four migrations:

| Revision | File | Change |
| --- | --- | --- |
| `7427a960f3d2` | `backend/alembic/versions/7427a960f3d2_initial_schema.py` | Initial 8 tables |
| `c4d4cdb02514` | `backend/alembic/versions/c4d4cdb02514_entity_resolution.py` | Adds `entity_candidates`, `entity_reviews` and the nullable column `organizations.address` |
| `e84ef9d3c635` | `backend/alembic/versions/e84ef9d3c635_relationship_graph.py` | Adds `relationships`, `relationship_evidence` and `relationship_reviews` |
| `250b78e5c5ad` | `backend/alembic/versions/250b78e5c5ad_procurement_intelligence.py` | Adds `procurement_notices`, `procurement_notice_versions`, `procurement_notice_events`, `procurement_notice_organizations`, `procurement_notice_match_reviews`, `procurement_import_jobs` and `procurement_import_errors` |

All three migrations only add tables or one nullable column. None changes or deletes existing organization, source, candidate or review data. The relationship migration downgrade drops only its three tables.

Local connection: `postgresql+psycopg://verityra:change-me-local-only@127.0.0.1:5434/verityra` (Docker Compose service `db`, container `verityra-db`). The URL comes from `DATABASE_URL`. Tests use a separate `verityra_test` database.

Run migrations from `backend/`:

```bash
./.venv/Scripts/alembic.exe upgrade head
./.venv/Scripts/alembic.exe downgrade base   # drops all tables
```

## Conventions

- Primary keys are UUID unless noted. The database generates them with `gen_random_uuid()`.
- Every table except the append-only history tables `audit_logs`, `entity_reviews`, `relationship_evidence` and `relationship_reviews` has `created_at` and `updated_at` (`timestamptz`, default `now()`). Those four have `created_at` only.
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
| `excerpt` | text | yes | | |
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

Because authentication is not built yet, organization and relationship creation/evidence audit rows use the first demo workspace (`verityra-research`) as a temporary fallback and leave `actor_user_id` null. Entity review and relationship review audit rows set `actor_user_id` to the resolved reviewer. Records written today:

- `organization.created`
- `organization.updated` — `details.changed_fields` holds `{from, to}` per changed field
- `demo_data.seeded`
- `entity_candidates.generated`
- `entity_candidate.accept`, `entity_candidate.reject`, `entity_candidate.defer`
- `relationship.created`
- `relationship.evidence_added`
- `relationship.submitted_for_review`, `relationship.verified`, `relationship.rejected`

## Seed data

`python -m app.seed` (from `backend/`) is idempotent. It uses deterministic UUIDs (uuid5, namespace `2f4b2c1e-9a3d-4c8e-8b6a-5d1e7c9f3a20`) and creates:

- 12 fictional organizations with 1–2 aliases and 1–4 source records each. Two of them are near-duplicates of existing records so entity resolution has demo candidates: `Dunmore Transit Engineering Ltd` (different identifier, Dublin address) and `Halden Data Collective AB` (no identifier, Stockholm address).
- 2 workspaces: `verityra-research`, `procurement-watch`.
- 3 users: Maya Chen (analyst), Idris Bello (reviewer), Sofia Marin (admin).
- 5 memberships.

All source names end with `(demo)`, every excerpt says "Sample record for demonstration only. Not from a real source.", and all URL columns are null. Seeding does not create candidates; generate them with `POST /api/v1/entity-candidates/generate` or the **Find candidates** button on the Entity Match Review page.

Seeding also does not create relationships. The local development database used for the Milestone 4 checks contains 10 demo relationships created through the real API and the Add relationship dialog: 9 cover 11 organizations (7 proposed, 1 verified ownership, 1 rejected procurement link) and 1 links the previously isolated Jarrow Marine Surveyors to Fenwick Harbour Logistics (verified during UI checks); evidence total is 12. Every description and evidence claim is explicitly marked "Demo sample". A fresh seeded database has an empty `relationships` table.

## Planned data models (later milestones)

Not implemented. These areas are planned:

- **Procurement:** notices, issuing authorities, deadlines, status, source URL, last-checked time, linked organizations, award records and notice events.
- **Discrepancies:** field, organization, two source values, detection rule, severity, status and reviewer decision with rationale.
- **Reports:** report snapshots and findings labelled verified, candidate or unresolved, with evidence references.
- **Authentication:** user credentials, sessions and workspace-scoped access rules.

## Standing rules

- Every stored fact keeps provenance: source name, source URL, retrieval time and excerpt.
- Never store a fabricated source URL, excerpt or retrieval time.
- Every proposed or verified relationship points to one or more stored source records. A relationship without supporting evidence must never be marked verified.
- Shared-address and procurement links never imply ownership or control.
- Reviewer decisions are append-only and keep the reviewer identity and timestamp.
- Workspace data will be isolated by workspace identifier once authentication exists.
- Entity review never merges or deletes organization records.
