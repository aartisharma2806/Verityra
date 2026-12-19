# Verityra

Verityra is an evidence-provenance and public supplier intelligence platform for research analysts. It links organizations, public procurement notices, review decisions and source evidence, and it keeps a traceable source for every claim.

> **Milestone 2 status:** database foundation and Organization Intelligence. The backend reads and writes organizations, aliases and source records in PostgreSQL through a versioned API. The frontend Organization Search and Organization Profile pages load data from that API. The Intelligence Overview still shows clearly labelled demo data. All other modules open a "planned" preview page. Authentication and roles are not built yet.

## Stack

| Part | Technology | Local address |
| --- | --- | --- |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS 4, Radix UI, Recharts | http://127.0.0.1:5180 |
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
│       ├── features/overview/ Intelligence Overview page, cards and demo snapshot
│       ├── lib/               Small helpers (class merging, formatting)
│       └── styles/            tokens.css (single token source) and base.css
├── backend/
│   ├── alembic/               Migrations (initial schema 7427a960f3d2)
│   ├── app/
│   │   ├── api/               Versioned router, dependencies, routes
│   │   ├── core/              Settings and database session
│   │   ├── models/            SQLAlchemy models (8 tables)
│   │   ├── schemas/           Pydantic request and response models
│   │   ├── services/          Organization queries, writes and audit helper
│   │   ├── main.py            FastAPI app, health checks, CORS
│   │   └── seed.py            Idempotent demo seed
│   └── tests/                 Pytest suite (29 tests)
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

## Demo data

Seeded records are fictional sample data. They are marked `(demo)` in their source names, their excerpts say "Sample record for demonstration only. Not from a real source.", and they carry no source URLs because no real source exists for them. The seed is idempotent and creates 10 organizations, 2 workspaces, 3 users and 5 memberships.

Overview figures, charts and activity are still demo data from `frontend/src/features/overview/overviewData.ts`. They do not come from the API.

In development only, the Overview page accepts two query parameters to show its non-ready states:

- `/overview?previewState=empty` shows the empty state.
- `/overview?previewState=error` shows the error state.

Production builds ignore these parameters.

## What works in Milestone 2

- Royal-purple design system from one token file (`frontend/src/styles/tokens.css`).
- Responsive app shell: collapsible sidebar, mobile navigation drawer, top bar, breadcrumb, global search (`Ctrl+K`).
- Backend health check `GET /health` and database readiness check `GET /health/ready`.
- Database schema with 8 tables, constraints, indexes and timestamps, managed by Alembic.
- Organization Intelligence API under `/api/v1/organizations`: create, list, search, detail, update, aliases and source records, with validation, pagination, filters and error codes.
- Organization Search page (`/organizations/search`) with text search, country, sector and status filters, pagination, URL sync, and loading, empty and error states with retry.
- Organization Directory page (`/organizations`) using the same list view without a search term.
- Organization Profile page (`/organizations/:organizationId`) with details, aliases and paginated source records, plus not-found and error views.
- Global search dialog (`Ctrl+K`) searches organizations through the API and opens the profile page.
- Intelligence Overview with demo data, unchanged from Milestone 1.
- Planned preview pages for the remaining modules and a 404 page.
- Backend test suite: 29 tests.

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — how the frontend, backend and database fit together.
- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) — colour, type, spacing, components and accessibility rules.
- [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) — milestone plan and current status.
- [TESTING.md](TESTING.md) — what was checked and how to repeat the checks.
- [API_SPECIFICATION.md](API_SPECIFICATION.md) — endpoints, parameters, responses and error codes.
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — implemented tables, constraints and indexes.
# Verityra
