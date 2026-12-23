# Verityra Development Roadmap

Verityra is built in phases. Each milestone leaves the app in a working state. Demo data stays clearly labelled until real sources replace it.

## Status at a glance

| Milestone | Scope | Status |
| --- | --- | --- |
| 1 | Project foundation, design system, app shell, Intelligence Overview | **Done** (Overview uses demo data) |
| 2 | Backend foundation, database schema, Organization Intelligence API, Organization Search and Profile pages | **Done** |
| 3 | Explainable Entity Resolution: name normalization, candidate generation with blocking, match scoring and explanations, entity_candidates and entity_reviews tables, review workflow (accept, reject, defer), Entity Match Review page | **Done** (no authentication yet; scores are rule scores, not calibrated probabilities) |
| 4 | Relationship Intelligence Graph: relationships, relationship_evidence, relationship_reviews, configurable types, evidence requirements, relationship APIs, interactive graph page | **Done** (no authentication yet; demo relationships created through the API/UI, not seed; SVG layout for demo-scale graphs) |
| 5 | Procurement Intelligence and Notice Monitoring: notices, versions, events, timeline, CSV import, organization match review | **Done** (manual entry and CSV imports only; no live source sync; QA demo notices remain in the development database) |
| 6 | Evidence Explorer, Explainable Discrepancy Management and Research Reports (with HTML export) | **Done** (no authentication; reviewer identity falls back to seeded Idris Bello; HTML export only, no PDF; live source verification not implemented; Evidence Explorer merges up to 3,000 rows per type in memory; large-dataset performance not validated; no automated frontend tests) |
| 7 | Settings, workspace administration, authentication and roles, audit log viewer | Planned |

## Milestone 1 — Foundation and Overview (done)

Delivered:

- Single repository with `frontend/` and `backend/`.
- Design tokens in `frontend/src/styles/tokens.css` and base styles.
- Responsive app shell: collapsible desktop sidebar, mobile drawer, top bar, global search, notifications, profile menu, workspace switcher.
- Intelligence Overview page with demo data: five KPI cards, charts, recent evidence updates, research activity and open discrepancies.
- Loading, empty and error states on the Overview; 404 page; planned-module preview pages.
- FastAPI service with `GET /health`, CORS and API docs.

## Milestone 2 — Backend foundation and Organization Intelligence (done)

Delivered:

- PostgreSQL 17 on port 5434 with SQLAlchemy 2, psycopg 3 and Alembic. Migration `7427a960f3d2` creates 8 tables.
- Idempotent demo seed with fictional organizations, workspaces, users and memberships. Demo source records carry `(demo)` names, a fixed demo excerpt and no source URLs.
- Organization Intelligence API under `/api/v1/organizations`: create, list, search, detail, update, aliases and source records, with validation, pagination, filters and 404/409/422 handling.
- Organization Search, Directory and Profile pages connected to the API, with filters, pagination, URL sync, loading, empty, error and not-found states.
- Global search dialog reads organizations from the API.
- 29 backend tests and documentation.

## Milestone 3 — Explainable Entity Resolution (done)

Delivered:

- **Name normalization** service (`backend/app/services/name_normalization.py`) for organization names, identifiers, countries, addresses and websites. Handles case, whitespace, punctuation, legal suffixes, common abbreviations and Unicode while preserving original names and meaningful words or digits.
- **Candidate generation with blocking** in `backend/app/services/entity_candidates.py`. Only organizations sharing a blocking key (name prefix, name token or compact identifier) are compared; oversized blocks are skipped.
- **Explainable scoring** (`backend/app/services/entity_matching.py`) with six signals (name, identifier, country, address, sector, website), configurable weights, renormalization when data is missing, a penalty for conflicting registration identifiers, conflicts, missing-information lists, blocking reasons and a plain-language explanation.
- **Database:** migration `c4d4cdb02514` adds `entity_candidates` (unique ordered pair, score range check, JSON explanation, review status), `entity_reviews` (append-only decisions with reviewer, notes and timestamp) and the optional `organizations.address` column. Reversed pairs and self pairs are rejected by constraints. Foreign keys use `ON DELETE RESTRICT` to protect review history.
- **Review workflow:** Accept, Reject and Defer with reviewer identity, timestamp, optional notes, row locking and single-transaction writes. Final decisions cannot be changed; a deferred candidate can still be accepted or rejected. Accepting never merges, renames or deletes organization records. Every decision writes an audit row.
- **API** under `/api/v1/entity-candidates`: generate, list (status, minimum score, sort, pagination), summary, detail, explanation, review history, accept, reject and defer.
- **Entity Match Review page** (`/entity-review`): summary cards, status/minimum-score/sort filters, candidate list, side-by-side comparison with original and normalized names, identifiers, country, address, aliases, signaled conflicts and missing information, explanation, review actions with confirmation dialogs and notes, review history, and loading, empty, error and success states.
- **Demo data:** two fictional near-duplicate organizations added to the seed (Dunmore Transit Engineering Ltd and Halden Data Collective AB). Running candidate generation on the seeded database creates 2 candidates: one with a conflicting identifier and penalty (53.68) and one with missing fields (100.0).
- 63 backend tests (34 new for normalization, scoring, generation, persistence and review workflow).

Not in Milestone 3:

- No authentication or roles. Decision requests optionally accept `reviewer_id`; without it the API uses the first active reviewer, or the first active user (the seeded reviewer Idris Bello in demo data).
- No automatic re-scoring of existing candidate pairs when an organization changes. Regeneration keeps existing pairs and their explanations unchanged.
- No merging by design. Accepted candidates keep both organization records; a merge workflow is not part of this milestone.
- No calibration of the match score. It is a transparent rule score on a 0–100 scale and is labelled as not a probability.
- No evidence-source comparison inside the score beyond stored organization attributes.
- No frontend automated tests.
- The Overview still uses demo data.
- The profile menu still marks sign-out as planned.
- Redis is not used by the app yet.

## Milestone 4 — Relationship Intelligence Graph (done)

Delivered:

- **Database:** migration `e84ef9d3c635` adds `relationships`, `relationship_evidence` and `relationship_reviews`. Duplicate `(source, target, type)` links are blocked by a unique constraint, self-links by a check constraint, and undirected shared-address links are stored in canonical UUID order. Foreign keys use `ON DELETE RESTRICT` for relationship endpoints, source records, relationships and reviewers (`source_document_id` uses `SET NULL`), protecting history. Existing data is unchanged.
- **Configurable types:** seven initial types (`parent_organization`, `subsidiary`, `ownership`, `director_leadership`, `shared_address`, `procurement_supplier`, `other`) with labels, direction, descriptions and cautions. `RELATIONSHIP_ENABLED_TYPES` restricts the accepted types. Shared addresses and procurement links never imply ownership or control.
- **Evidence requirements:** every new proposed relationship requires at least one stored source record belonging to the source or target organization. Evidence stores source record, document when available, excerpt, optional URL, retrieval timestamp and the claim supported. Excerpts, URLs and retrieval times default from stored records and are never fabricated. Evidence can be added while proposed; duplicates return 409. Verification without stored evidence returns 409.
- **Review workflow:** proposed relationships can be submitted for review (history/audit only; stays proposed), verified or rejected. Verified and rejected are final and return 409 on further actions. Actions run in one transaction with a row lock and write review history and audit rows (`relationship.created`, `relationship.evidence_added`, `relationship.submitted_for_review`, `relationship.verified`, `relationship.rejected`). Reviewer resolution is shared with entity reviews; authentication is still not built.
- **API:** under `/api/v1/relationships`: types, summary, create, list, detail, graph, add evidence, submit, verify, reject and review history; plus `/api/v1/organizations/{organization_id}/relationships`. Filters, pagination, validation and 404/409/422 handling are included. Backend version is 0.4.0.
- **Graph data:** overview returns all matching edges and their endpoint organizations; a focus `organization_id` performs a breadth-first walk up to `depth` hops (default 1, max 3), includes the focus node even when isolated, and supports status/type filters.
- **Frontend Relationship Graph page** (`/relationships`): token-styled SVG graph rendered with a custom component and `d3-force` (the only graph dependency added). Interactive nodes and directed/undirected edges with distinct verified (solid green), proposed (dashed amber) and rejected (dotted rose) styles; zoom, pan, node drag, fit and reset; organization search to add nodes; relationship type and status filters synced to the URL; expansion from the selected organization; organization details panel; relationship evidence panel; Add relationship, Add evidence and review decision dialogs; review history; empty, loading and error states.
- **Tests and QA:** 16 new backend tests in `tests/test_relationships.py`; full suite 79 passed. Typecheck and production build passed; live API and browser checks covered interactions, responsive layouts at 1440/1280/1024/768/390, entity review and organization page regressions, and console errors (none).
- **Docs:** all project documentation updated for Milestone 4.

## Milestone 5 — Procurement Intelligence and Notice Monitoring (done)

- **Database:** migration `250b78e5c5ad` adds `procurement_notices`, `procurement_notice_versions`, `procurement_notice_events`, `procurement_notice_organizations`, `procurement_notice_match_reviews`, `procurement_import_jobs` and `procurement_import_errors`. Per-field provenance is stored as JSONB on the notice.
- **API:** `/api/v1/procurement` endpoints for notices, versions, history, events, timeline, monitoring summary, sources, imports and match review; plus `/api/v1/organizations/{id}/procurement-notices`. Backend version is 0.5.0.
- **Frontend:** Procurement Overview, Notice Search, Notice Detail, Notice Timeline, Import and Data Sources, and Organization-linked Procurement Activity pages.
- **Tests:** 18 new backend tests in `tests/test_procurement.py`; full suite 97 passed.

Not in Milestone 4 or 5:

- No authentication or roles. Review actions are recorded under the seeded reviewer account (Idris Bello in demo data) or an explicit validated `reviewer_id` supplied to the API.
- No live procurement source synchronisation. Notices come from manual entry or CSV upload; source capabilities report `live_sync: false`.
- No relationship edit or delete workflow; final review decisions cannot be changed and there is no admin override.
- No audit log viewer UI yet.
- No large-graph optimisation: the graph endpoint returns all matching edges, and the SVG force layout is intended for demo-scale graphs.
- No frontend automated tests. The mobile 390 px graph is readable via zoom/pan controls, but fitting all demo nodes on a 308 px canvas makes labels very small.
- No shared-address relationship exists in the local demo data (the undirected rendering is covered by automated tests and type metadata, not by a browser screenshot).

## Milestone 6 — Evidence Explorer, Discrepancy Management and Research Reports (done)

Delivered:

- **Database:** migration `9c1f2a7b4d30` adds `discrepancy_records`, `discrepancy_evidence`, `discrepancy_reviews`, `research_reports` and `research_report_items`, plus the nullable `source_records.extracted_fields` JSONB column. Foreign keys protect source history (`RESTRICT` for findings/reviews, `SET NULL` for source links, `CASCADE` for report items). Existing rows are unchanged. The Evidence Explorer adds no table.
- **Evidence Explorer:** read-only API under `/api/v1/evidence` (list, summary, detail) over seven existing provenance record types: `source_record`, `source_document`, `organization_alias`, `relationship_evidence`, `notice_version`, `notice_event` and `discrepancy`. Composite IDs use `type:uuid`. List supports text search, evidence type, source type, organization, notice, date range and `has_discrepancy`, with pagination. Detail shows stored original content, provenance metadata, explicit missing-information labels, related discrepancies and other related evidence. Each type is capped at 3,000 rows and merged in memory. Frontend `/evidence` and `/evidence/:evidenceId` pages include summary cards, filter-aware empty state, pagination and error states.
- **Explainable discrepancy detection:** deterministic `rules_v1` compares stored `source_records.extracted_fields` values across an organization's source records (legal name, registration identifier, address, country, website) and reads append-only procurement notice `FIELD_CHANGED` events with stored notice versions. Findings keep `match_key`, unique `fingerprint`, compared values, rule explanation, severity, and side A/B evidence linked to source records or notice versions (excerpt, stored URL, identifier, retrieval time, document). Repeated detection with the same values does not duplicate; a changed value creates a new finding and marks the earlier one superseded. No confidence score or misconduct claim is produced. Supplier identity mismatch and cross-entity notice conflicts are not detected because no comparable stored fields exist.
- **Discrepancy review workflow:** `pending`, `investigating`, `confirmed`, `rejected`, `deferred` and `resolved` states with `investigate`, `confirm`, `reject`, `defer`, `resolve` and `note` decisions. Confirmed can be resolved; rejected and resolved accept notes only; deferred can be investigated, confirmed or rejected. Rows are locked, reviews are append-only, invalid/duplicate actions return 409, and history and audit rows are recorded (`discrepancies.detected`, `discrepancy.*`). Frontend `/discrepancies` and `/discrepancies/:discrepancyId` pages provide summary cards, Run detection, repeat-detection banner, filters, side-by-side comparison, review actions with confirmation dialog, notes, history and error/empty states.
- **Research reports:** API under `/api/v1/reports` (list, create, detail, update, HTML export). Reports store analyst text separately from snapshots of four item types: organization, procurement notice, evidence and discrepancy (up to 200 items). Sections are built on read (executive summary, scope, organizations, notices, evidence, discrepancies, observations, findings, source references, limitations). Every source reference uses stored metadata only. Frontend `/reports` and `/reports/:reportId` pages provide the create form with all item types, report list search/filter, detail view, Edit details form, status selector, Items list, Export HTML download, and loading/empty/error states. HTML export is self-contained and escaped; **PDF export is not implemented**.
- **Seed:** 5 demo source records receive deterministic `extracted_fields`; the seed backfills existing demo records without changing original excerpts, URLs or retrieval times. Seeding still does not create findings or reports. Running detection on a fresh seeded database creates 3 organization findings.
- **Tests and QA:** 24 new permanent backend tests (`test_evidence.py` 6, `test_discrepancies.py` 10, `test_reports.py` 6, migration +1, seed +1); full suite **121 passed**. API integration **64/64 checks** passed. All six M6 browser routes passed; responsive checks passed for 6 pages × 5 widths (1440, 1280, 1024, 768, 390); M1–M5 regression passed on 12 routes; typecheck and production build passed. QA screenshots are in `qa/m6-screenshots/`.
- **Documentation:** README, architecture, API specification, database schema, testing and roadmap updated for Milestone 6.

Not in Milestone 6:

- **Authentication and role-based authorization are not implemented.** Reviewer identity falls back to the seeded reviewer Idris Bello; report creator uses the same resolver.
- **PDF export is not implemented.** HTML export is available.
- **Live source verification is not implemented.** Stored URLs are not fetched or checked; source verification status and content checksums are not tracked.
- **Large-dataset performance has not been validated.** The Evidence Explorer merges up to 3,000 rows per type in memory; the relationship graph loads all matching edges for demo-scale data.
- **Automated frontend tests are not implemented.** Frontend verification uses TypeScript/build plus browser-driven and manual QA.
- No report delete/versioning, no audit-log viewer UI, and no admin override for final findings. No notification or scheduled detection job; detection runs on demand.
- Country and website organization rules have no seeded demo examples and were not exercised in browser QA.
- QA-created findings, review decisions, reports and audit rows remain in the development database until an approved cleanup is run.

## Milestone 7+ (planned)

The planned scope is shown on pending preview pages in the app and defined in `frontend/src/app/navigation.ts` (`MODULE_SPECS`):

- **Milestone 7 — Settings, workspace administration, authentication and roles:** sign-in, sessions, role checks (analyst, reviewer, admin), workspace-scoped access, real actor identity on audit rows and reviews, permitted sources, member management and an append-only audit log viewer.
- **Later work:** live external source connections and verification, PDF report export, report versioning/deletion, database-backed Evidence Explorer for large datasets, relationship graph scaling, scheduled monitoring jobs, and automated frontend tests.

## Standing principles

- Every factual field keeps its source name, URL, retrieval time and excerpt.
- Never create a source URL or excerpt without a real source.
- An entity candidate match is a signal for review, not a confirmed identity. A similarity score is not a probability unless it has been calibrated and evaluated.
- A relationship is a documented link, not proof of control. Shared addresses and procurement or supplier links never imply ownership or control.
- A relationship without stored evidence must never be shown as verified, and proposed leads must never be presented as verified facts.
- A discrepancy is an inconsistency between sources, not proof of wrongdoing.
- Demo data is labelled as demo data everywhere it appears.
