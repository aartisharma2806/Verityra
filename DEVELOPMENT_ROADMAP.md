# Verityra Development Roadmap

Verityra is built in phases. Each milestone leaves the app in a working state. Demo data stays clearly labelled until real sources replace it.

## Status at a glance

| Milestone | Scope | Status |
| --- | --- | --- |
| 1 | Project foundation, design system, app shell, Intelligence Overview | **Done** (Overview uses demo data) |
| 2 | Backend foundation, database schema, Organization Intelligence API, Organization Search and Profile pages | **Done** |
| 3 | Explainable Entity Resolution: name normalization, candidate generation with blocking, match scoring and explanations, entity_candidates and entity_reviews tables, review workflow (accept, reject, defer), Entity Match Review page | **Done** (no authentication yet; scores are rule scores, not calibrated probabilities) |
| 4 | Evidence Explorer and source ingestion | Planned |
| 5 | Relationship Graph | Planned |
| 6 | Procurement Notices and Notice Timeline | Planned |
| 7 | Discrepancy Management | Planned |
| 8 | Research Reports | Planned |
| 9 | Settings, workspace administration, authentication and roles, audit log | Planned |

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

## Milestones 4–9 (planned)

The planned scope for each module is shown on its preview page in the app and defined in `frontend/src/app/navigation.ts` (`MODULE_SPECS`):

- **Milestone 4:** Evidence Explorer and source ingestion: source documents, excerpts, retrieval times and linked claims.
- **Milestone 5:** Relationship Graph with evidence for every edge; no edge from name similarity alone.
- **Milestone 6:** Procurement Notices and Notice Timeline from recorded events, with "no record found" markers for missing stages.
- **Milestone 7:** Discrepancy Management with side-by-side source values and resolution rationale.
- **Milestone 8:** Research Reports with verified, candidate and unresolved labels and source references.
- **Milestone 9:** Settings, members, roles, authentication, permitted sources and append-only audit log.

## Standing principles

- Every factual field keeps its source name, URL, retrieval time and excerpt.
- Never create a source URL or excerpt without a real source.
- An entity candidate match is a signal for review, not a confirmed identity. A similarity score is not a probability unless it has been calibrated and evaluated.
- A discrepancy is an inconsistency between sources, not proof of wrongdoing.
- Demo data is labelled as demo data everywhere it appears.
