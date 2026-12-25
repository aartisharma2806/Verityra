# Verityra

Verityra is an evidence-provenance and public supplier intelligence platform for research analysts. It links organizations, public procurement notices, review decisions and source evidence, and it keeps a traceable source for every claim.

> **Milestone 6 status:** adds the Evidence Explorer, explainable discrepancy detection and review workflow, and research reports with HTML export. The backend (version 0.7.1) stores findings, review decisions and report snapshots in PostgreSQL through a versioned API. The frontend has Evidence Explorer and detail pages, Discrepancy Management and detail pages, and Research Reports and detail pages. Procurement Intelligence (Milestone 5) is also implemented. Authentication (M7.1) is implemented: sign-in, sessions, protected API routes and email verification/password reset (development console sender).

## Stack

| Part | Technology | Local address |
| --- | --- | --- |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS 4, Radix UI, Recharts, d3-force (graph layout) | http://127.0.0.1:5180 |
| Backend | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2, Alembic | http://127.0.0.1:8010 |
| Database | PostgreSQL 17 via Docker Compose | 127.0.0.1:5434 |
| Cache (not used yet) | Redis 7 via Docker Compose | 127.0.0.1:6380 |

Port 5434 is used for PostgreSQL because another project on this machine already holds port 5433.

## Repository layout

```
.
├── frontend/                  React + TypeScript single-page app
│   ├── public/                Static files (favicon)
│   └── src/
│       ├── app/               Routes, navigation model, workspace state, fallback pages
│       ├── components/        Layout shell, UI primitives, charts, brand mark
│       ├── features/organizations/  API client, hooks, search page, profile page, pagination
│       ├── features/entity-review/  Entity Match Review page, confirm dialog, API, labels, types
│       ├── features/relationships/  Relationship Graph page, SVG canvas, panels, dialogs, API, labels, types
│       ├── features/procurement/    Procurement overview, notice search, notice detail, timeline, import, organization activity
│       ├── features/evidence/       Evidence Explorer, evidence detail, cards, API, labels, types
│       ├── features/discrepancies/  Discrepancy list, detail, review workflow, API, labels, types
│       ├── features/reports/        Research report list and detail, create/edit, HTML export, API, types
│       ├── features/overview/       Intelligence Overview page, cards and demo snapshot
│       ├── lib/               Small helpers (class merging, formatting)
│       └── styles/            tokens.css (single token source) and base.css
├── backend/
│   ├── alembic/               Migrations (initial schema, entity resolution, relationship graph, procurement, M6)
│   ├── app/
│   │   ├── api/               Versioned router, dependencies, routes
│   │   ├── core/              Settings and database session
│   │   ├── models/            SQLAlchemy models (25 tables)
│   │   ├── schemas/           Pydantic request and response models
│   │   ├── services/          Organizations, entity resolution, relationships, procurement, evidence explorer, discrepancies, reports, reviewers, audit
│   │   ├── main.py            FastAPI app, health checks, CORS
│   │   └── seed.py            Idempotent demo seed
│   └── tests/                 Pytest suite (121 tests)
├── qa/m6-screenshots/         Preserved Milestone 6 QA screenshots and exported report HTML
├── ARCHITECTURE.md, DESIGN_SYSTEM.md, DEVELOPMENT_ROADMAP.md, TESTING.md,
│   API_SPECIFICATION.md, DATABASE_SCHEMA.md
├── docker-compose.yml         PostgreSQL (5434) and Redis (6380)
├── .env.example               Environment template (placeholder values only)
└── .gitignore
```

## First-time setup

1. Copy the environment template and keep your own values in `.env` (gitignored):

   ```bash
   cp .env.example .env
   ```

2. Start PostgreSQL:

   ```bash
   docker compose up -d db
   ```

3. Install backend dependencies, apply migrations and seed demo data:

   ```bash
   cd backend
   python -m venv .venv
   ./.venv/Scripts/python.exe -m pip install -e ".[dev]"    # Windows (Git Bash)
   # source .venv/bin/activate && pip install -e ".[dev]"  # macOS / Linux
   ./.venv/Scripts/alembic.exe upgrade head
   ./.venv/Scripts/python.exe -m app.seed
   ```

4. Install frontend dependencies:

   ```bash
   cd frontend
   npm install
   ```

## Run the app

Backend (from `backend/`):

```bash
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Frontend (from `frontend/`):

```bash
npm run dev
```

Open http://127.0.0.1:5180. The root path redirects to `/overview`.

### Seeing data in each module

- **Entity Match Review** (`/entity-review`): select **Find candidates**, or call `POST http://127.0.0.1:8010/api/v1/entity-candidates/generate`. Seeding does not create candidates.
- **Relationship Graph** (`/relationships`): seeding does not create relationships. Create proposed relationships with **Add relationship** on the page or with `POST /api/v1/relationships`. Every new relationship needs at least one stored source record as evidence and starts as proposed.
- **Procurement** (`/procurement`): seeding does not create notices. Add a notice manually or import a CSV on `/procurement/import`; imported notices create versions, events and organization links.
- **Evidence Explorer** (`/evidence`): reads existing provenance records (source records, source documents, aliases, relationship evidence, notice versions, notice events and discrepancy findings). It does not copy evidence into a new table.
- **Discrepancy Management** (`/discrepancies`): select **Run detection** or call `POST /api/v1/discrepancies/detect`. Seeding does not create findings. On a fresh seeded database, detection creates 3 organization findings from the seeded demo extracted fields. Procurement field changes appear when stored notice versions contain a changed field.
- **Research Reports** (`/reports`): seeding does not create reports. Create a report in the UI or with `POST /api/v1/reports`; export it as self-contained HTML from the report detail page.

Checks:

```bash
curl http://127.0.0.1:8010/health
curl http://127.0.0.1:8010/health/ready
```

Interactive API docs: http://127.0.0.1:8010/api/docs

Frontend scripts:

| Command | Purpose |
| --- | --- |
| `npm run dev` | Vite dev server on 127.0.0.1:5180 |
| `npm run build` | Type check (`tsc --noEmit`) and production build |
| `npm run typecheck` | Type check only |
| `npm run preview` | Serve the production build on 127.0.0.1:5181 |

Backend tests (from `backend/`):

```bash
./.venv/Scripts/python.exe -m pytest
./.venv/Scripts/python.exe -m pytest -q
```

The tests create and migrate a separate `verityra_test` database on the same PostgreSQL server.

## Environment variables

`.env.example` lists shared settings and placeholder values. Never commit real secrets. The root `.env` is gitignored.

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy URL for PostgreSQL (default `postgresql+psycopg://verityra:change-me-local-only@127.0.0.1:5434/verityra`) |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Credentials for the Docker Compose database |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `VITE_API_BASE_URL` | Frontend API base URL (default `http://127.0.0.1:8010/api/v1`) |
| `TEST_DATABASE_URL` | Optional override for the test database URL |
| `MATCH_THRESHOLD` | Minimum score for a candidate pair (default `55`) |
| `MATCH_WEIGHT_NAME`, `MATCH_WEIGHT_IDENTIFIER`, `MATCH_WEIGHT_COUNTRY`, `MATCH_WEIGHT_ADDRESS`, `MATCH_WEIGHT_SECTOR`, `MATCH_WEIGHT_WEBSITE` | Transparent rule weights (defaults `50`, `25`, `15`, `10`, `5`, `5`) |
| `IDENTIFIER_CONFLICT_PENALTY` | Points subtracted when registration identifiers conflict (default `20`) |
| `MATCH_MAX_BLOCK_SIZE` | Blocks larger than this are skipped during candidate generation (default `100`) |
| `RELATIONSHIP_ENABLED_TYPES` | Comma-separated relationship types accepted by the API. Default: all seven initial types (`parent_organization,subsidiary,ownership,director_leadership,shared_address,procurement_supplier,other`) |
| `RELATIONSHIP_GRAPH_DEFAULT_DEPTH` | Default hops for graph expansion queries (default `1`) |
| `RELATIONSHIP_GRAPH_MAX_DEPTH` | Maximum allowed hops for graph expansion queries (default `3`) |
| `PROCUREMENT_MATCH_THRESHOLD` | Minimum rule score for a proposed notice-to-organization match (default `55`) |
| `PROCUREMENT_CSV_MAX_ROWS` | Maximum rows accepted in one CSV import (default `500`) |
| `PROCUREMENT_NEW_WINDOW_DAYS`, `PROCUREMENT_CLOSING_SOON_DAYS`, `PROCUREMENT_RECENTLY_CLOSED_DAYS` | Monitoring summary windows (defaults `7`, `7`, `30`) |

The Evidence Explorer per-type read cap (3,000 rows) and the discrepancy rule version (`rules_v1`) are constants in code, not environment settings.

## Demo data

Seeded records are fictional sample data. They are marked `(demo)` in their source names, their excerpts say "Sample record for demonstration only. Not from a real source.", and they carry no source URLs because no real source exists for them. The seed is idempotent and creates 12 organizations (24 source records and 24 source documents), 2 workspaces, 3 users and 5 memberships.

Two seeded organizations are near-duplicates of existing records so Entity Match Review has candidates:

- **Dunmore Transit Engineering Ltd** (identifier `IE-CRO-602915`, same country and sector as Dunmore Transit Engineering, different registration identifier).
- **Halden Data Collective AB** (no registration identifier, same country and sector as Halden Data Collective, Swedish address).

For Milestone 6, 5 seeded demo source records also carry derived `extracted_fields` values (Aurelia Civic Systems: legal name, address; Briarwood Public Works Ltd: legal name, registration identifier). `python -m app.seed` backfills these fields on existing demo records that have none and leaves original excerpts and metadata unchanged. Running detection on a fresh seeded database creates 3 organization findings: Aurelia legal name, Aurelia address and Briarwood registration identifier. A changed underlying value creates a new finding and marks the earlier one as superseded.

Overview figures, charts and activity are still demo data from `frontend/src/features/overview/overviewData.ts`. They do not come from the API.

Seeding does not create candidates, relationships, notices, discrepancies or reports. The local development database used for earlier checks contains additional demo/QA records created through the real API and UI checks (procurement notices and imports, 10 relationships, entity review decisions, Milestone 6 findings, reviews and reports). A fresh seeded database starts with empty candidates, relationships, procurement notices, discrepancies and reports until these are created through the UI or API. See `TESTING.md` and the Milestone 6 QA inventory for details.

In development only, the Overview page accepts two query parameters to show its non-ready states:

- `/overview?previewState=empty` shows the empty state.
- `/overview?previewState=error` shows the error state.

Production builds ignore these parameters.

## What works in Milestone 6

- Royal-purple design system from one token file (`frontend/src/styles/tokens.css`).
- Responsive app shell: collapsible sidebar, mobile navigation drawer, top bar, breadcrumb, global search (`Ctrl+K`).
- Backend health check `GET /health` and database readiness check `GET /health/ready` (API version `0.7.1`).
- Database schema with 25 tables, constraints, indexes and timestamps, managed by Alembic (latest migration `9c1f2a7b4d30`).
- **Organization Intelligence (M2):** organization API, search, directory and profile pages, aliases, source records and optional address.
- **Explainable Entity Resolution (M3):** name normalization, blocking-based candidate generation, transparent weighted rule score with signals, conflicts and missing information, Entity Match Review page with accept/reject/defer confirmation dialogs, notes and history. Review decisions never merge or delete organizations.
- **Relationship Intelligence Graph (M4):** relationship API and tables with evidence requirements, seven configurable types, review workflow (submit, verify, reject), interactive SVG graph page with search, filters, expansion, evidence panel, dialogs and history. Shared addresses and procurement links never imply ownership or control.
- **Procurement Intelligence (M5):** procurement notices, notice versions, append-only notice events, notice-to-organization match review, CSV preview/import and import errors; overview, notice search, notice detail, timeline, import/data sources and organization-linked procurement pages. Backend version at that milestone was `0.5.0`.
- **Evidence Explorer (M6):**
  - `GET /api/v1/evidence` unifies source records, source documents, organization aliases, relationship evidence, notice versions, notice events and discrepancy findings under one filterable, paginated list with composite IDs (`type:uuid`).
  - Search and filters for text, evidence type, source type, organization, procurement notice, date range and "only evidence linked to a discrepancy".
  - Summary cards for total evidence, source documents, organization-linked, notice-linked, discrepancy-linked and recently added items.
  - Evidence detail with stored original content, provenance metadata, missing-information warnings, related discrepancies, linked organization/notice and other related evidence.
  - Evidence is read from existing tables; it is not copied into a new table.
- **Explainable Discrepancy Detection and Review (M6):**
  - Deterministic `rules_v1` detection over stored source record `extracted_fields` (organization legal name, registration identifier, address, country, website) and append-only procurement notice `FIELD_CHANGED` events with stored notice versions.
  - Side-by-side Source A / Source B values, stored source metadata, excerpts, URLs (when stored), notice versions and rule explanation; no confidence score is reported.
  - Repeated detection with the same values does not create duplicates (it refreshes `last_detected_at` and `detection_count`); changed values create a new finding and mark the earlier one superseded.
  - Review workflow: pending → investigating, confirmed, rejected or deferred; deferred → investigating, confirmed or rejected; confirmed → resolved; rejected and resolved are final. Notes can be added at any stage. Duplicate actions and invalid transitions return 409. Rows are locked during decisions and all reviews are append-only.
  - Discrepancy list with search, category, status, severity and date filters and summary cards; detail page with comparison, detection reason, review actions, notes, history and status note.
  - Limit: only stored fields can be compared. Supplier identity mismatch and cross-entity notice conflicts are not detected.
- **Research Reports (M6):**
  - Create, list, search/filter, reopen and update reports (title, description, analyst observations, findings, status, selected items).
  - Four snapshotted item types: organization, procurement notice, evidence and discrepancy. Each item stores a snapshot of its label and key facts, so later source changes do not silently rewrite the report.
  - Report detail sections: description, executive summary, scope, organizations examined, relevant procurement notices, evidence reviewed, discrepancies identified, analyst observations, findings, source references and limitations and missing information.
  - Self-contained print-friendly **HTML** export (`POST /api/v1/reports/{id}/export`) with HTML escaping, stored source references and explicit limitations. No fabricated URLs or citations are added.
  - PDF export is **not** implemented.
- **Backend test suite:** 121 tests, including 24 permanent Milestone 6 tests (`tests/test_evidence.py`, `tests/test_discrepancies.py`, `tests/test_reports.py`, plus migration and seed assertions).
- **Milestone 6 QA:** 64 API integration checks and all six M6 browser routes passed; responsive checks at 1440, 1280, 1024, 768 and 390 px passed for all six pages. Screenshots are in `qa/m6-screenshots/`.

## Limitations

- **Workspace isolation and role-based authorization are not implemented.** Authentication protects every business endpoint, but business queries are still global. Registration creates a private, empty workspace and makes the new user its admin; this does not yet prevent access to records created in other workspaces. Workspace isolation arrives in M7.2.
- **Reviewer identity comes from the signed-in user.** Review endpoints reject a `reviewer_id` that does not match the authenticated account. Report creators also use the authenticated user.
- **Production email delivery requires SMTP configuration.** Development uses a console sender that logs verification and reset links. Production rejects the console sender and placeholder security settings at startup.
- **PDF export is not implemented.** HTML export is available.
- **Live source verification is not implemented.** Evidence is limited to stored records, imported files and stored URLs; URLs are not fetched or checked.
- **Large-dataset performance has not been validated.** The Evidence Explorer merges up to 3,000 rows per type in memory, sorts and paginates the merged list in the application, and the relationship graph loads all matching edges for demo-scale data.
- **Automated frontend tests are not implemented.** Frontend verification is TypeScript/build plus manual and browser-driven QA.
- No audit-log viewer UI. No editing or deleting of findings/evidence; append-only history is preserved.
- Redis is declared in Docker Compose but not used by the application.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — how the frontend, backend and database fit together.
- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) — colour, type, spacing, components and accessibility rules.
- [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — milestone plan and current status.
- [TESTING.md](TESTING.md) — what was checked and how to repeat the checks.
- [API_SPECIFICATION.md](API_SPECIFICATION.md) — endpoints, parameters, responses and error codes.
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — implemented tables, constraints and indexes.
