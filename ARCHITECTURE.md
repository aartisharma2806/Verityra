# Verityra Architecture

This document describes what exists today (Milestone 5) and the intended shape of later milestones. Planned parts are marked **planned** and are not implemented yet.

## Current state (Milestone 5)

```
Browser
  │  http://127.0.0.1:5180  (Vite dev server)
  ▼
Frontend SPA (React 19 + TypeScript + Vite 8 + Tailwind CSS 4)
  │  fetch() → http://127.0.0.1:8010/api/v1
  │    • organization pages and search dialog
  │    • Entity Match Review page
  │    • Relationship Graph page (SVG + d3-force)
  │  static demo snapshot (Overview only)
  ▼
Backend (FastAPI, http://127.0.0.1:8010, version 0.5.0)
  ├── GET /health, GET /health/ready
  ├── /api/v1/organizations          (create, list, search, detail, update, aliases, source records, relationships)
  ├── /api/v1/entity-candidates      (generate, list, summary, detail, explanation, reviews, accept, reject, defer)
  └── /api/v1/relationships          (types, summary, create, list, detail, graph, evidence, submit, verify, reject, reviews)
  │  Services: organizations, name normalization, explainable match scoring, entity candidates, reviewers, relationships, audit
  │  SQLAlchemy 2 + psycopg 3
  ▼
PostgreSQL 17 (Docker Compose, 127.0.0.1:5434), schema managed by Alembic
  ├── migration 7427a960f3d2: initial schema (8 tables)
  ├── migration c4d4cdb02514: entity resolution (entity_candidates, entity_reviews, organizations.address)
  └── migration e84ef9d3c635: relationship graph (relationships, relationship_evidence, relationship_reviews)
  └── migration 250b78e5c5ad: procurement intelligence (procurement_notices, versions, events, organizations, match reviews, import jobs, import errors)
```

Redis 7 (port 6380) is declared in `docker-compose.yml` but not used by the app yet.

## Frontend

Location: `frontend/`

### Entry and providers

`src/main.tsx` loads fonts, `styles/tokens.css`, `styles/base.css` and renders `App`.

`src/app/App.tsx` wraps the routes in:

1. `WorkspaceProvider` (`src/app/workspace.tsx`) — the selected demo workspace and workspace list, saved in `localStorage` (`verityra.demo.workspace`).
2. Radix `Tooltip.Provider`.
3. `BrowserRouter`.

### Routes

| Path | Element |
| --- | --- |
| `/` | Redirect to `/overview` |
| `/overview` | `OverviewPage` (demo data, unchanged from Milestone 1) |
| `/organizations` | `OrganizationSearchPage` in directory mode (no search term; list from API) |
| `/organizations/search` | `OrganizationSearchPage` in search mode (search term from `?q=`) |
| `/organizations/:organizationId` | `OrganizationProfilePage` (profile, aliases and source records from API) |
| `/entity-review` | `EntityReviewPage` (candidate list, explanations and reviewer actions from API) |
| `/relationships` | `RelationshipGraphPage` (interactive evidence-backed organization graph from API) |
| Other navigation paths (`/procurement/notices`, `/procurement/timeline`, `/evidence`, `/discrepancies`, `/reports`, `/settings`) | `PendingModulePage` with the spec from `MODULE_SPECS` |
| `*` | `NotFoundPage` |

Navigation structure and module specs live in `src/app/navigation.ts`. One helper, `isNavItemActive`, decides which navigation item is current.

### Layout shell

`src/components/layout/AppShell.tsx` holds the fixed desktop sidebar (`Sidebar.tsx`), the mobile drawer (`MobileSidebar.tsx`, Radix Dialog), the sticky top bar (`Topbar.tsx`), the global search dialog (`SearchDialog.tsx`), the notifications menu (`NotificationMenu.tsx`), the profile menu (`ProfileMenu.tsx`), the skip link, the `<Outlet />` area and the footer.

The sidebar shows a "Demo environment" note, and the footer says that Overview figures are demo data while organization and review records load from the API.

`SearchDialog` fetches suggestions from `GET /api/v1/organizations/search` as the user types. Pressing Enter opens the top result's profile page.

### Organization feature

`src/features/organizations/`:

- `api.ts` — typed fetch client and the shared `apiRequest` helper. Builds the base URL from `VITE_API_BASE_URL` (default `http://127.0.0.1:8010/api/v1`). Maps network failures, 404 and 5xx responses to readable messages in `ApiError`.
- `hooks.ts` — `useApiQuery` (request cancellation, loading, error and reload state) and `useDebouncedValue`.
- `types.ts` — TypeScript types for organizations, aliases, source records and pages.
- `labels.ts` — display labels for statuses, alias types and source types, and shared field classes.
- `Pagination.tsx` — shared previous/next control with page count, reused by Entity Match Review.
- `OrganizationSearchPage.tsx` — directory and search mode, filters (country, sector, status), sorting, pagination (`PAGE_SIZE = 8`), URL query sync, loading skeleton, empty state, error state with "Try again".
- `OrganizationProfilePage.tsx` — header, details (including address when recorded), aliases, source records (`RECORDS_PAGE_SIZE = 3`), source-type filter, pagination, not-found view for unknown or malformed IDs, error state with retry.

### Entity Match Review feature

`src/features/entity-review/`:

- `types.ts` — candidate summary, candidate detail, organization comparison, signals, conflicts, review history and stats types.
- `api.ts` — list, summary, detail, generate and decision calls to `/api/v1/entity-candidates`.
- `labels.ts` — review status, decision, signal status labels and filter options.
- `ConfirmDecisionDialog.tsx` — Radix Dialog confirmation for accept, reject and defer. Holds the optional review notes field (up to 2000 characters) and shows request errors.
- `EntityReviewPage.tsx` — the `/entity-review` page:
  - Summary cards for total, pending, accepted, rejected and deferred candidates. Each card also sets the status filter.
  - Filters for review status, minimum score and sort order. Filters, page and selected candidate live in the URL query (`status`, `min_score`, `sort`, `page`, `candidate`).
  - Candidate list (6 per page, shared `Pagination`) with both organization names, score, status, identifier conflict badge and top matching signals. The first candidate is selected automatically when none is selected.
  - Candidate detail: score, "not a probability" note, conflicting identifier banner, side-by-side comparison of original and normalized names, identifiers, country, address, sector, website and aliases, explanation and blocking reasons, signal rows with weights and contributions, conflicts and missing information lists, reviewer action buttons, and review history.
  - Loading, empty, error and success states.

### Relationship Graph feature

`src/features/relationships/`:

- `types.ts` — relationship status, type, review decision, evidence, detail, graph node/edge and graph response types.
- `api.ts` — calls to `/api/v1/relationships` and `/api/v1/organizations/{id}/relationships`, using the shared `apiRequest` helper.
- `labels.ts` — display labels and badge tones for types, statuses and review decisions.
- `GraphCanvas.tsx` — custom token-styled SVG graph with a `d3-force` simulation (link, charge, center, collide and gentle x/y forces). Preserves node positions while the graph changes, supports wheel zoom around the pointer, background pan, node drag, zoom in/out and fit controls, hover/selection edge-type labels, arrow markers per status (solid verified, dashed proposed, dotted rejected), and a clean hover-only edge label layer. Node and edge groups are accessible buttons with `aria-label` and `aria-pressed`; Enter/Space selects nodes. Reduced-motion preferences skip the animation and run the simulation in ticks.
- `dialogs.tsx` — Radix dialogs: Add proposed relationship (organization selectors, type selector with caution text, description, required initial evidence with stored source records), Add evidence, and review decision confirmation (submit, verify, reject) with optional notes. Evidence inputs copy stored excerpts, URLs, documents and retrieval times; the UI never invents a source URL.
- `OrganizationPanel.tsx` — details panel for a selected organization (identifier, country, sector, address, Expand connections, full profile link, and relationships currently loaded in the graph).
- `RelationshipPanel.tsx` — evidence panel for a selected edge: type, status badge, direction/endpoints, description, type caution, explicit "proposed, not verified" note, supporting evidence rows with claim, excerpt, source, source document, record reference, retrieval time and stored URL or "No source URL recorded", review actions, and review history.
- `RelationshipGraphPage.tsx` — the `/relationships` page: header and Add relationship button, four status summary cards that also filter, organization search to add nodes, relationship type filter, Reset view, graph canvas, legend and explanatory notes, details/evidence panel, loading/error/empty states and a status banner. Filters live in the URL query (`status`, `type`). The page loads the overview graph, or focused expansion data from `GET /relationships/graph?organization_id=...`, and merges results into the current graph.

### Overview feature

`src/features/overview/` keeps the Milestone 1 demo data path:

- `OverviewPage.tsx` composes the page header, demo banner, KPI grid and card grid, and switches between skeleton, empty, error and ready states.
- `useOverviewData.ts` simulates a 450 ms load of the demo snapshot. In development only, it reads `?previewState=empty` or `?previewState=error`.
- `overviewData.ts` holds the typed demo snapshot. Every value is sample data.
- Cards: `KpiCard`, `ReviewQueueCard`, `EvidenceUpdatesCard`, `ResearchActivityCard`, `DiscrepanciesCard`, `OverviewSkeleton`.
- Charts in `src/components/charts/` use Recharts with animations off and colours from `chartTokens.ts`, which reads the CSS variables from `tokens.css`.

### Styling

- `src/styles/tokens.css` defines all design tokens in Tailwind CSS 4 `@theme`. The purple palette is unchanged since Milestone 1.
- `src/styles/base.css` holds element defaults, quiet scrollbars and short animation keyframes, with reduced-motion support.
- Components use Tailwind utilities backed by tokens. No raw colour values appear in components.

## Backend

Location: `backend/`

- `app/main.py` creates the FastAPI app (version 0.5.0) with CORS for the dev frontend origins and docs at `/api/docs` and `/api/openapi.json`.
- `GET /health` returns service status, name and version. It does not touch the database.
- `GET /health/ready` runs `SELECT 1` and returns 503 when the database is unavailable.
- `app/core/config.py` loads settings from the environment and from `backend/.env` then the repository root `.env`. `DATABASE_URL` is required. Match weights, threshold, identifier conflict penalty and block size limit are configurable here.
- `app/core/database.py` creates the SQLAlchemy engine and session factory and provides the `get_db` dependency.
- `app/api/router.py` mounts the versioned router at `/api/v1`.
- `app/api/routes/organizations.py`, `app/api/routes/entity_candidates.py` and `app/api/routes/relationships.py` define the endpoints.
- `app/models/` holds SQLAlchemy models for 13 tables, including `app/models/relationship.py`. See `DATABASE_SCHEMA.md`.
- `app/schemas/` holds Pydantic request and response models and the shared `PageResponse`.
- `app/services/organizations.py` holds organization queries, writes, search ranking, 404/409 errors and audit writes.
- `app/services/name_normalization.py` normalizes organization names, identifiers, countries, addresses and websites for comparison only.
- `app/services/entity_matching.py` is a pure scoring module: name comparison, weighted signals, conflicts, missing information, explanation text and blocking keys.
- `app/services/entity_candidates.py` generates candidates with blocking, stores explanations, lists candidates and records decisions in one transaction. Reviewer resolution is shared through `app/services/reviewers.py`.
- `app/services/reviewers.py` resolves the acting reviewer for both entity reviews and relationship reviews: an explicit `reviewer_id` is validated (unknown 404, inactive 409), otherwise the first active reviewer-role user is used, else the first active user, else 409.
- `app/services/relationship_types.py` holds the configurable relationship type metadata (label, direction, description, caution). Enabled types come from `RELATIONSHIP_ENABLED_TYPES`; disabled types are rejected with 422.
- `app/services/relationships.py` creates proposed relationships with evidence in one transaction, validates source records and evidence defaults, prevents duplicates, lists/detail/organization relationships, builds graph data, attaches evidence, records review actions with row locks and audit rows, and computes summary counts.
- `app/services/audit.py` writes append-only audit rows.
- `app/seed.py` inserts deterministic fictional demo data. `python -m app.seed` is idempotent. Seeding does not create relationships.
- `alembic/` holds the migration environment, the initial migration `7427a960f3d2`, the entity resolution migration `c4d4cdb02514`, the relationship graph migration `e84ef9d3c635` and the procurement migration `250b78e5c5ad`.

### Organization behavior

- Organizations are global canonical records. They are not scoped to a workspace yet because authentication does not exist.
- Audit rows attach to the first demo workspace (`verityra-research`) as a temporary fallback. `actor_user_id` is null for organization writes until authentication exists.
- Creating and updating an organization write audit rows (`organization.created`, `organization.updated` with `changed_fields`). Seeding writes `demo_data.seeded`.
- Search splits the query into tokens. Every token must match the name, an alias, the registration identifier, the country or the sector. Hyphens are ignored when matching identifiers. LIKE wildcards in the query are escaped.

### Entity resolution methodology

1. **Normalization** (`name_normalization.py`). Organization names are Unicode-normalized (NFKC, casefold, accent removal), folded letters such as `æ` to `ae`, and dotted single-letter legal forms (`B.V.`, `S.A.`) joined. Punctuation becomes spaces, `&` becomes `and`, common abbreviations are expanded (`intl` → `international`, `mgmt` → `management`, `svcs` → `services`, and others). Trailing legal form suffixes are removed (`Pvt Ltd`, `Private Limited`, `Ltd`, `Limited`, `GmbH`, `B.V.`, `PLC`, `AB`, and others), but at least one token always remains and digits are never removed. Original names are never changed in the database. Identifiers are compared as uppercase alphanumerics only. Addresses expand common street abbreviations; websites are compared by host without `www.`.
2. **Blocking** (`blocking_keys`). Each organization gets keys from its canonical name and aliases: first three characters of the normalized name, each normalized token of three or more characters (or digits), and the compact registration identifier. Only organizations that share a key are compared, so the system does not compare every pair. Blocks larger than `MATCH_MAX_BLOCK_SIZE` (100) are skipped and counted in the response.
3. **Name comparison**. Every name form of A (canonical name and aliases) is compared with every name form of B. Name similarity = 50% text similarity (`difflib.SequenceMatcher`) + 50% token Dice overlap. The best pair is reported with its shared and differing tokens.
4. **Signals**. Each pair gets six signals: name similarity, registration identifier, country, address, sector and website. Identifiers agree when their normalized forms match and are marked **conflict** when both exist and differ. Country agrees or differs. Address uses string and token similarity (agree ≥ 85%, partial ≥ 60%). Sector and website agree or differ when both are recorded.
5. **Score**. The score is a transparent weighted rule score on a 0–100 scale: name 50, identifier 25, country 15, address 10, sector 5, website 5. Signals with missing data are excluded and the remaining weights are renormalized, so missing data neither rewards nor punishes a pair. When registration identifiers conflict, `IDENTIFIER_CONFLICT_PENALTY` (20) points are subtracted. The score is **not** a calibrated probability, and the API and UI say so.
6. **Selection**. A pair becomes a candidate when the score is at least `MATCH_THRESHOLD` (55), or the identifiers agree, or name similarity is at least 0.6.
7. **Explanation**. Each candidate stores a JSON payload (`matching_signals`) with the weights, signals, contributions, conflicts, missing fields, name comparison, blocking reasons, method name and a plain-language `match_explanation`.
8. **Pairs**. Each pair is stored once in a fixed order (`organization_a_id < organization_b_id`). Reversed pairs are rejected by a database check constraint and duplicates by a unique constraint. Running generation again keeps existing candidates and their review status unchanged.

### Review workflow

- Decisions are **accept**, **reject** and **defer**. They are recorded in `entity_reviews` with the reviewer and an application timestamp, and the candidate's `review_status` changes in the same transaction.
- `pending` can move to `accepted`, `rejected` or `deferred`. `deferred` can move to `accepted` or `rejected`. `accepted` and `rejected` are final. A repeated or conflicting decision returns 409. The candidate row is locked with `SELECT ... FOR UPDATE` so concurrent requests cannot corrupt the history.
- Accepting a candidate marks it accepted and records the reviewer. It never merges, renames or deletes organization records. Candidates and reviews reference organizations and users with `ON DELETE RESTRICT`, so reviewed history is protected.
- Each decision writes an audit row: `entity_candidate.accept`, `entity_candidate.reject` or `entity_candidate.defer`, with the reviewer as `actor_user_id` and the candidate details in `details`. Generation writes `entity_candidates.generated`.
- **Reviewer identity**: authentication is not built yet. The decision request accepts an optional `reviewer_id` (validated; unknown is 404, inactive is 409). Without it, the service uses the first active user with the reviewer role, or the first active user. If no user exists, the request returns 409. When the first user comes from the seed, decisions are recorded as Idris Bello (seeded reviewer). This boundary is ready to be replaced by an authenticated user.

### Relationship graph behavior

- **Types and direction.** The seven initial types are `parent_organization`, `subsidiary`, `ownership`, `director_leadership`, `shared_address`, `procurement_supplier` and `other`. Only `shared_address` is undirected; all other types are directed. Shared-address links are stored in canonical UUID order so a reversed duplicate cannot be created. Caution text states that shared addresses, procurement links and leadership links do not prove ownership or control.
- **Creation.** A relationship starts as `proposed`; any client-supplied status is ignored. At least one evidence item is required by the schema and the API. The source record must exist and belong to the source or target organization, and the same source record cannot be attached twice. The evidence excerpt defaults to the stored record excerpt, the source URL defaults to the stored record URL or document URL, the retrieval timestamp defaults to the stored value, and the source document comes from the record. Explicit values are validated (excerpt not blank, URL http/https with host). Nothing is fabricated: when a stored record has no URL, the evidence URL stays null. Duplicate `(source, target, type)` relationships return 409, enforced by a unique constraint as well.
- **Evidence.** Evidence can be added only while a relationship is proposed. Adding evidence uses the same validation and defaults as creation and writes `relationship.evidence_added`.
- **Review workflow.** Proposed relationships can be submitted for review (recorded as a history action and audit row; status stays proposed), verified or rejected. Verification requires at least one stored evidence row (otherwise 409). Verified and rejected are final: any further action returns 409. Each action writes a `relationship_reviews` row and an audit row in the same transaction with a row lock. Proposed relationships expose `allowed_actions` `["submit_for_review", "verify", "reject"]`; final ones expose `[]`.
- **Audit actions.** `relationship.created`, `relationship.evidence_added`, `relationship.submitted_for_review`, `relationship.verified` and `relationship.rejected`. Review actions record the reviewer as `actor_user_id`.
- **Graph query.** Without a focus organization, `GET /relationships/graph` returns all edges matching the optional status/type filters plus their endpoint organizations; isolated organizations are excluded. With `organization_id`, it walks breadth-first up to `depth` hops (default `RELATIONSHIP_GRAPH_DEFAULT_DEPTH` 1, maximum `RELATIONSHIP_GRAPH_MAX_DEPTH` 3), ignoring edge direction for traversal, returns the matching edges and visited nodes, and includes the focus node even when it is isolated. Edge direction is reported from the relationship type. A missing focus organization returns 404.
- **Reviewer identity.** Authentication is not built yet. Review requests accept an optional `reviewer_id`; otherwise the shared reviewer resolver picks Idris Bello in the seeded data. Relationship UI dialogs state that actions are recorded under the seeded reviewer account.
- **Environment knobs.** `RELATIONSHIP_ENABLED_TYPES`, `RELATIONSHIP_GRAPH_DEFAULT_DEPTH` and `RELATIONSHIP_GRAPH_MAX_DEPTH` control enabled types and expansion depth without a schema change.

## Environment and ports

Ports are set to avoid other services on the development machine:

| Service | Host port |
| --- | --- |
| Frontend dev (Vite) | 5180 |
| Frontend preview | 5181 |
| Backend API | 8010 |
| PostgreSQL | 5434 |
| Redis | 6380 |

`.env.example` lists shared settings, database and Redis URLs, API host/port/CORS, JWT and cookie placeholders, and the frontend API base URL. Copy it to `.env` and replace placeholder secrets. Do not commit real secrets.

## Planned architecture (Milestones 5+)

The following is planned and not implemented yet.

- **Authentication and roles:** sign-in, sessions and role checks (analyst, reviewer, admin), workspace-scoped access, and real actor identity on audit rows, entity reviews and relationship reviews. The profile menu still uses local demo state and marks sign-out as planned.
- **Entity resolution upgrades:** re-scoring existing candidates when organizations change, reviewer queue assignment, and calibration of scores on labelled data before any probability is shown.
- **Relationship graph upgrades:** server-side pagination or clustering for large graphs, relationship editing or deletion workflows, and an audit log viewer. The current graph loads all matching edges for small demo datasets and renders them as SVG.
- **Procurement:** notices, issuing authorities, deadlines, status, source URL, last-checked time, linked organizations, award records and notice events for the timeline.
- **Evidence Explorer:** source documents, excerpts, retrieval times and content checksums.
- **Discrepancies:** field, organization, Source A value, Source B value, detection rule, severity, status and reviewer decision with rationale.
- **Reports:** report snapshots and findings labelled verified, candidate or unresolved, with evidence references.
- **Cache and jobs:** Redis for caching and background monitoring jobs.
- **Provenance rule:** every factual claim and every relationship edge must point to stored evidence. The system must never fabricate source URLs, excerpts or retrieval times.

## Documentation map

- `README.md` — setup and status
- `ARCHITECTURE.md` — this file
- `DATABASE_SCHEMA.md` — implemented tables and planned models
- `API_SPECIFICATION.md` — current and planned API
- `DEVELOPMENT_ROADMAP.md` — milestones
- `DESIGN_SYSTEM.md` — design tokens and components
- `TESTING.md` — checks and results
