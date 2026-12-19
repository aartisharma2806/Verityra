# Verityra

Verityra is an evidence-provenance and public supplier intelligence platform for research analysts. It links organizations, public procurement notices, review decisions and source evidence, and it keeps a traceable source for every claim.

> **Milestone 4 status:** organization intelligence, explainable entity resolution and the Relationship Intelligence Graph. The backend stores organizations, aliases, source records, entity match candidates, reviewer decisions, relationships, relationship evidence and relationship reviews in PostgreSQL through a versioned API (0.4.0). The frontend Organization Search, Organization Profile, Entity Match Review and Relationship Graph pages load data from that API. The Intelligence Overview still shows clearly labelled demo data. All other modules open a "planned" preview page. Authentication and roles are not built yet.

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
│       ├── features/overview/ Intelligence Overview page, cards and demo snapshot
│       ├── lib/               Small helpers (class merging, formatting)
│       └── styles/            tokens.css (single token source) and base.css
├── backend/
│   ├── alembic/               Migrations (initial schema, entity resolution, relationship graph)
│   ├── app/
│   │   ├── api/               Versioned router, dependencies, routes
│   │   ├── core/              Settings and database session
│   │   ├── models/            SQLAlchemy models (13 tables)
│   │   ├── schemas/           Pydantic request and response models
│   │   ├── services/          Organizations, name normalization, match scoring, candidates, reviewers, relationships, audit
│   │   ├── main.py            FastAPI app, health checks, CORS
│   │   └── seed.py            Idempotent demo seed
│   └── tests/                 Pytest suite (79 tests)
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

To see entity match candidates, open **Entity Match Review** (`/entity-review`) and select **Find candidates**, or call `POST http://127.0.0.1:8010/api/v1/entity-candidates/generate`. Seeding does not create candidates by itself.

To explore relationships, open **Relationship Graph** (`/relationships`). Seeding does not create relationships; create proposed relationships with **Add relationship** on the page or with `POST http://127.0.0.1:8010/api/v1/relationships`. Every new relationship needs at least one stored source record as evidence and starts as proposed.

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

## Demo data

Seeded records are fictional sample data. They are marked `(demo)` in their source names, their excerpts say "Sample record for demonstration only. Not from a real source.", and they carry no source URLs because no real source exists for them. The seed is idempotent and creates 12 organizations, 2 workspaces, 3 users and 5 memberships.

Two seeded organizations are near-duplicates of existing records so Entity Match Review has candidates:

- **Dunmore Transit Engineering Ltd** (identifier `IE-CRO-602915`, same country and sector as Dunmore Transit Engineering, different registration identifier).
- **Halden Data Collective AB** (no registration identifier, same country and sector as Halden Data Collective, Swedish address).

Overview figures, charts and activity are still demo data from `frontend/src/features/overview/overviewData.ts`. They do not come from the API.

Seeding does not create relationships. The local development database used for the Milestone 4 checks contains 10 demo relationships (7 proposed, 2 verified, 1 rejected, 12 evidence rows) created through the real API and the Relationship Graph dialog. Every description and claim is explicitly marked "Demo sample", every evidence row points to a seeded demo source record, and no source URL was invented. A fresh seeded database starts with an empty relationship graph until relationships are added.

In development only, the Overview page accepts two query parameters to show its non-ready states:

- `/overview?previewState=empty` shows the empty state.
- `/overview?previewState=error` shows the error state.

Production builds ignore these parameters.

## What works in Milestone 4

- Royal-purple design system from one token file (`frontend/src/styles/tokens.css`).
- Responsive app shell: collapsible sidebar, mobile navigation drawer, top bar, breadcrumb, global search (`Ctrl+K`).
- Backend health check `GET /health` and database readiness check `GET /health/ready` (API version 0.4.0).
- Database schema with 13 tables, constraints, indexes and timestamps, managed by Alembic (latest migration `e84ef9d3c635`).
- Organization Intelligence API under `/api/v1/organizations`: create, list, search, detail, update, aliases, source records and organization relationships. Organizations also store an optional address.
- Organization Search, Organization Directory and Organization Profile pages connected to the API.
- Explainable entity resolution:
  - Organization name normalization service (case, whitespace, punctuation, legal suffixes, common abbreviations, Unicode).
  - Blocking-based candidate generation (name tokens, name prefix, registration identifier).
  - Transparent weighted match score with signals, conflicts, missing information and a plain-language explanation.
  - Entity Match Review page (`/entity-review`) with summary counts, filters, candidate list, side-by-side comparison, matching signals, conflicts, review history and Accept, Reject and Defer actions with confirmation dialogs and notes.
  - Reviewer decisions are recorded with reviewer identity and time. They never merge or delete organization records.
- Relationship Intelligence Graph (Milestone 4):
  - Database tables `relationships`, `relationship_evidence` and `relationship_reviews` with duplicate prevention, distinct-organization checks, a canonical order for undirected shared-address links and protected history.
  - Seven configurable relationship types with direction, description and caution text. Shared addresses, procurement links and leadership links never imply ownership or control.
  - Every proposed or verified relationship is traceable to at least one stored source record. Evidence stores source record, optional document, excerpt, optional source URL, retrieval time and the claim supported. URLs, excerpts, documents and retrieval times are copied from stored records and never invented. A relationship without evidence cannot be verified.
  - Relationship API under `/api/v1/relationships` (and `/api/v1/organizations/{id}/relationships`): types, summary, create proposed relationship, list, detail, graph data, add evidence, submit for review, verify, reject and review history. Actions validate input, use transactions, lock rows and write audit rows.
  - Relationship Graph page (`/relationships`): interactive SVG force layout (`d3-force`) with token-styled nodes, directed arrows and a distinct style for verified (solid green), proposed (dashed amber) and rejected (dotted rose) edges; zoom, pan, drag, fit, node drag; organization search to add nodes; relationship type and status filters; expansion from the selected organization; reset view; organization details panel; relationship evidence panel with review actions, dialogs and history.
- Backend test suite: 79 tests.
- Milestone 4 documentation updates.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — how the frontend, backend and database fit together.
- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) — colour, type, spacing, components and accessibility rules.
- [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — milestone plan and current status.
- [TESTING.md](TESTING.md) — what was checked and how to repeat the checks.
- [API_SPECIFICATION.md](API_SPECIFICATION.md) — endpoints, parameters, responses and error codes.
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — implemented tables, constraints and indexes.
