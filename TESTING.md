# Testing

This file records what was checked, how to repeat the checks, and what is not covered yet.

## Automated checks

Run from the repository root unless noted.

| Check | Command | Expected |
| --- | --- | --- |
| Backend tests | `cd backend && ./.venv/Scripts/python.exe -m pytest` | Exit code 0; 63 passed |
| Backend tests (macOS / Linux) | `cd backend && ./.venv/bin/python -m pytest` | Exit code 0; 63 passed |
| Migrations | `cd backend && ./.venv/Scripts/alembic.exe upgrade head` | Exit code 0; database at revision `c4d4cdb02514` |
| Seed demo data | `cd backend && ./.venv/Scripts/python.exe -m app.seed` | Prints created and skipped counts; safe to run twice |
| Frontend type check and production build | `cd frontend && npm run build` | Exit code 0; Vite reports the built bundle |
| Frontend type check only | `cd frontend && npm run typecheck` | Exit code 0 |
| API liveness | `curl http://127.0.0.1:8010/health` | `{"status":"ok","service":"verityra-api","version":"0.3.0"}` |
| API readiness | `curl http://127.0.0.1:8010/health/ready` | `{"status":"ok","database":"ok"}` |
| Compose file syntax | `docker compose config --quiet` | Exit code 0 |

Backend tests need PostgreSQL running on port 5434 (`docker compose up -d db`). They create and migrate a separate `verityra_test` database. Each test runs inside a transaction that is rolled back, so test data does not stay in the database.

## Backend test suite

63 tests, grouped by file:

| File | Tests | What it covers |
| --- | --- | --- |
| `tests/test_health.py` | 3 | Liveness response, readiness success, database connection |
| `tests/test_migrations.py` | 4 | Upgrade from scratch, downgrade and upgrade again, expected tables, key constraints and indexes |
| `tests/test_seed.py` | 2 | Seed counts (12 organizations) and content rules (no source URLs, demo excerpts), idempotence |
| `tests/test_organizations.py` | 20 | Create, duplicate identifier 409, validation 422, list, filters, sorting, pagination, search by name/alias/identifier/country/sector, wildcard escaping, blank query 422, detail, 404, malformed UUID 422, update and audit rows, aliases, source records and filter |
| `tests/test_normalization.py` | 9 | Case, whitespace, punctuation, legal suffixes (`Pvt Ltd`, `Private Limited`, `Ltd`, `Limited`, `GmbH`, `B.V.`, `AB`, `PLC`, dotted forms), abbreviations, Unicode and accents, identifiers, addresses, websites; meaningful words and digits kept |
| `tests/test_entity_matching.py` | 9 | String and token similarity, alias name comparison, identical records score 100, conflicting identifier flagged and penalized, matching identifier ignores case/punctuation, missing attributes excluded from weighting, disagreement lowers score, configurable weights and determinism, blocking keys |
| `tests/test_entity_candidates.py` | 16 | Organization address round trip; candidate generation and blocking; repeat generation skips existing pairs; reversed and self pairs rejected by database constraints; matching identifier case; conflicting identifier highlighted; missing attributes reported; list filters, pagination, sort; summary counts; detail and explanation endpoint; accept records decision, reviewer and audit row and leaves both organizations unchanged; reject is final and keeps explanation; defer with notes then accept, history order; validation errors (404, 409, 422, notes length, reviewer); no reviewer available returns 409 |

## Milestone 3 verification record

Checked on 19 December 2026 on Windows, with the packaged Chromium preview against the Vite dev server (`127.0.0.1:5180`) and the FastAPI dev server (`127.0.0.1:8010`), and PostgreSQL 17 in Docker (`verityra-db`, port 5434).

### Automated results

- Backend tests: `63 passed, 1 warning` in 5.94 s. The warning is the Starlette `TestClient` over `httpx` deprecation notice, not from project code.
- Frontend type check: exit 0.
- Frontend production build: exit 0. Output: JS bundle 1,007.97 kB (291.86 kB gzip), CSS 54.57 kB (12.76 kB gzip). The chunk-size warning for the main JS bundle is expected; the recharts chart library is in the main chunk.
- Migrations: migration `c4d4cdb02514` was generated with Alembic, reviewed and applied to the development database. The test suite downgrades the test database to base and upgrades to head, which exercises both migrations, the new constraints and the downgrade path.

### Live API and database checks

- Seed after the update: `Seed complete: 2 organizations created, 10 skipped (already present)` — 12 organizations in total, existing records unchanged.
- `POST /api/v1/entity-candidates/generate`: 12 organizations scanned, 10 blocks considered, 2 pairs evaluated, 2 candidates created, 0 existing skipped.
  - **Halden Data Collective / Halden Data Collective AB** — score 100.0, pending, no identifier conflict, missing information: registration identifier, address, website.
  - **Dunmore Transit Engineering / Dunmore Transit Engineering Ltd** — score 53.68, pending, identifier conflict (`IE-CRO-602914` vs `IE-CRO-602915`), 20-point penalty applied, name similarity 100%, country agrees.
- `GET /api/v1/entity-candidates/summary` after the browser checks: `{"total":2,"pending":0,"accepted":1,"rejected":0,"deferred":1}`.
- Organization detail checks after decisions returned both Dunmore records unchanged (same names and identifiers) and 12 organizations total. Accept did not merge or delete anything.

### Entity Match Review page checks (desktop)

- **Overview cards:** total 2, pending 2, accepted 0, rejected 0, deferred 0. Cards set the status filter when clicked.
- **Candidate list:** both candidates show names, score, status and signal chips. Dunmore shows an "Identifier conflict" badge. Sorted highest score first.
- **Candidate detail (Dunmore, 1440 px):** conflicting identifier banner shows both identifiers; both identifier fields are highlighted; side-by-side comparison shows original names, normalized names, identifiers, country, address (missing on one side), sector, website and aliases; explanation lists missing information and blocking reasons; signals show weights and point contributions.
- **Accept flow:** "Accept match" opened the confirmation dialog with notes field. Confirming with a note changed the candidate to Accepted, wrote the review history row ("Accepted · Idris Bello · note"), replaced the action buttons with the final decision panel and updated the counts to accepted 1.
- **Defer flow:** selecting Halden and clicking "Defer", adding a note and confirming changed the candidate to Deferred. Action buttons became "Accept match" and "Reject match" only. Counts: pending 0, accepted 1, deferred 1.
- **Reject dialog:** "Reject match" on the deferred candidate opened the confirmation dialog with its warning text, notes field and "Confirm reject" button; it was cancelled (no reject decision was recorded in the browser check; reject behaviour is covered by automated tests).
- **Success and info messages:** accept and defer showed success banners; "Find candidates" showed "No new candidates found. 2 existing candidates were kept unchanged…" because both pairs already existed.
- **Filters and URL state:** `/entity-review?status=accepted` showed 1 candidate and auto-selected it; `/entity-review?status=pending` showed the empty state with "Clear filters"; "Clear filters" restored both candidates. Status, minimum score and sort controls write `status`, `min_score` and `sort` to the URL.
- **Pagination:** the list uses 6 candidates per page and the shared `Pagination` component. With 2 demo candidates the control is hidden. Backend pagination, page sizes and page reset are covered by automated tests; the pagination component itself was verified in Milestone 2.

### Responsive checks (Entity Match Review)

For each width the page was checked on `/entity-review` with a candidate selected. `document.documentElement.scrollWidth` was compared with `window.innerWidth`, elements were checked for edges past the viewport, and screenshots were inspected.

| Width | Result |
| --- | --- |
| 1440 px | No overflow (scrollWidth 1425, innerWidth 1440). Five summary cards in one row (296–1393). List and detail side by side. Screenshot inspected. |
| 1280 px | No overflow (scrollWidth 1265). Five summary cards. List 296–674 and detail 695–1233. Screenshot inspected this time (not cropped). |
| 1024 px | No overflow (scrollWidth 1009). Summary cards in a 3 + 2 grid. List and detail stacked; comparison stays two columns. Screenshot inspected. |
| 768 px | No overflow (scrollWidth 753). Mobile top bar. Summary cards 3 + 2. Filters stack. Comparison in two columns, fields in one column. Top and detail screenshots inspected. |
| 390 px | No overflow (scrollWidth 375). Mobile top bar. Summary cards 2 columns. Filters and buttons full width. Comparison and fields stack in one column. Top and detail screenshots inspected. |

No clipping or overlap was found in inspected screenshots. No layout fixes were needed.

### Regression checks for Milestone 2 pages

- `/organizations/search?q=dunmore` returned 2 results with the same layout and status chips.
- Dunmore profile `/organizations/bd051633-e3e2-51d7-a8ac-7fb553bf2268` showed the title, status, identifiers, country, new Address field, sector, source record (with demo excerpt) and alias. No overflow at 1280 px (scrollWidth 1265).
- `tokens.css` is unchanged. No raw hex colour values under `frontend/src` outside token files (0 matches).
- Console log on the final `/entity-review` load: only Vite connection and React DevTools info messages. No console errors. The only failed network entries were `ERR_ABORTED` for cancelled development fetches during automatic selection; all API calls returned 200.

### Demo state after verification

The browser checks recorded real review decisions in the local development database: Dunmore Transit Engineering is accepted (1 review, with note) and Halden Data Collective is deferred (1 review, with note). Automated tests are isolated in `verityra_test` and do not touch this data.

## Milestone 2 verification record

Checked on 18 December 2026 on Windows, with the packaged Chromium preview against the Vite dev server and the FastAPI dev server, and PostgreSQL 17 in Docker.

### Automated results

- Backend tests: `29 passed` (health 3, migrations 4, seed 2, organizations 20).
- Frontend production build: exit 0. JS bundle 973.86 kB (285.24 kB gzip), CSS 72.78 kB.
- Alembic initial migration: upgrade, downgrade to base and upgrade again ran without error.

### Functional checks at 1440 px

- Search page loads 10 seeded organizations with 8 per page; page 2 shows the remaining 2. Filters and URL sync work. Empty state, not-found view and error state with retry were checked (API stopped, then restarted).
- Profile page shows aliases, source records, record pagination and "No source URL recorded" for demo records.
- Global search dialog (`Ctrl+K`) reads organizations from the API; `Enter` opens the profile.
- Responsive checks at 1440, 1280, 1024, 768 and 390 px showed no horizontal overflow, clipping or overlap (1280 px was verified by DOM measurements because screenshots were cropped).
- Persistence across API restart: a temporary organization created through the API was still returned after the API restarted, then deleted; the 10 seeded organizations remained. An append-only `organization.created` audit row for the deleted ID stays in `audit_logs`.

## Milestone 1 verification record

Checked on 18 December 2026.

- Frontend build passed; `GET /health` returned version `0.1.0` at the time.
- Charts had animations disabled and rendered their bars, lines and donut sectors.
- No horizontal overflow at 1440, 1280, 1024, 768 and 390 px on the Overview.
- Search, notifications, profile menu, pending module pages, workspace switcher, sidebar collapse, mobile drawer, active navigation, 404, empty and error preview states were checked.
- Recharts animations are disabled; only warning at the time was the main JS chunk size.

## Not checked yet

- No automated frontend tests (unit, component or end-to-end). Frontend checks are manual browser checks plus the TypeScript build.
- No automated calibration or accuracy evaluation of the match score. The score is a transparent rule score, and no precision, recall or probability claims are made.
- No authentication or role tests, because authentication is not built. Reviewer identity falls back to the seeded reviewer account.
- The "Reject match" decision was not confirmed in the browser check; it is covered by automated API tests.
- Entity Match Review pagination was not visibly exercised in the browser because the demo data has 2 candidates (below the 6-per-page size).
- No large-dataset performance test for blocking or candidate generation.
- Keyboard-only navigation through every menu and dialog was not exhaustively tested (basic `Esc`, arrow keys and `Enter` in search and menus were).
- Screen-reader testing was not done.
- Safari, Firefox and real mobile devices were not tested.
- Redis from `docker-compose.yml` was validated for configuration syntax only; it is not used by the app yet.
- Docker build or deployment was not tested.
- Frontend production build was not served with `npm run preview` in a browser; the dev server was used for browser checks.
