# Testing

This file records what was checked, how to repeat the checks, and what is not covered yet.

## Automated checks

Run from the repository root unless noted.

| Check | Command | Expected |
| --- | --- | --- |
| Backend tests | `cd backend && ./.venv/Scripts/python.exe -m pytest` | Exit code 0; 97 passed |
| Backend tests (macOS / Linux) | `cd backend && ./.venv/bin/python -m pytest` | Exit code 0; 97 passed |
| Migrations | `cd backend && ./.venv/Scripts/alembic.exe upgrade head` | Exit code 0; database at revision `250b78e5c5ad` |
| Seed demo data | `cd backend && ./.venv/Scripts/python.exe -m app.seed` | Prints created and skipped counts; safe to run twice |
| Frontend type check and production build | `cd frontend && npm run build` | Exit code 0; Vite reports the built bundle |
| Frontend type check only | `cd frontend && npm run typecheck` | Exit code 0 |
| API liveness | `curl http://127.0.0.1:8010/health` | `{"status":"ok","service":"verityra-api","version":"0.5.0"}` |
| API readiness | `curl http://127.0.0.1:8010/health/ready` | `{"status":"ok","database":"ok"}` |
| Compose file syntax | `docker compose config --quiet` | Exit code 0 |

Backend tests need PostgreSQL running on port 5434 (`docker compose up -d db`). They create and migrate a separate `verityra_test` database. Each test runs inside a transaction that is rolled back, so test data does not stay in the database.

## Backend test suite

79 tests, grouped by file:

| File | Tests | What it covers |
| --- | --- | --- |
| `tests/test_health.py` | 3 | Liveness response (version 0.5.0), readiness success, database connection |
| `tests/test_migrations.py` | 4 | Upgrade from scratch, downgrade and upgrade again, expected tables, key constraints and indexes, including relationship duplicate/self-link/shared-address ordering constraints and foreign keys |
| `tests/test_seed.py` | 2 | Seed counts (12 organizations) and content rules (no source URLs, demo excerpts), idempotence |
| `tests/test_organizations.py` | 20 | Create, duplicate identifier 409, validation 422, list, filters, sorting, pagination, search by name/alias/identifier/country/sector, wildcard escaping, blank query 422, detail, 404, malformed UUID 422, update and audit rows, aliases, source records and filter |
| `tests/test_normalization.py` | 9 | Case, whitespace, punctuation, legal suffixes (`Pvt Ltd`, `Private Limited`, `Ltd`, `Limited`, `GmbH`, `B.V.`, `AB`, `PLC`, dotted forms), abbreviations, Unicode and accents, identifiers, addresses, websites; meaningful words and digits kept |
| `tests/test_entity_matching.py` | 9 | String and token similarity, alias name comparison, identical records score 100, conflicting identifier flagged and penalized, matching identifier ignores case/punctuation, missing attributes excluded from weighting, disagreement lowers score, configurable weights and determinism, blocking keys |
| `tests/test_entity_candidates.py` | 16 | Organization address round trip; candidate generation and blocking; repeat generation skips existing pairs; reversed and self pairs rejected by database constraints; matching identifier case; conflicting identifier highlighted; missing attributes reported; list filters, pagination, sort; summary counts; detail and explanation endpoint; accept records decision, reviewer and audit row and leaves both organizations unchanged; reject is final and keeps explanation; defer with notes then accept, history order; validation errors (404, 409, 422, notes length, reviewer); no reviewer available returns 409 |
| `tests/test_relationships.py` | 16 | Relationship types endpoint and cautions; creation with defaulted evidence (excerpt, URL, retrieved time, document copied from stored record) and audit row; explicit evidence values; no URL, document or excerpt ever invented; invalid organization IDs, self-links and payload validation; unrelated, missing or excerpt-less source records rejected; duplicate relationship prevention (API and database constraint); database constraints for self-links and reversed shared-address rows; shared-address canonical ordering; evidence attachment, duplicate evidence 409 and evidence blocked on final relationships; missing evidence blocks creation and verification, smuggled status ignored; submit/verify/reject workflow, history order and audit rows; final statuses reject further actions; reviewer validation (unknown 404, inactive 409, none 409); list, detail, organization relationships, summary and pagination; graph overview, status/type filters, focus expansion, depth, isolated focus node and error cases; unverified relationships never appear as verified unless a reviewer verifies them with stored evidence |

## Milestone 4 verification record

Checked on 19 December 2026 on Windows, with the packaged Chromium preview against the Vite dev server (`127.0.0.1:5180`), the FastAPI dev server (`127.0.0.1:8010`, version 0.5.0) and PostgreSQL 17 in Docker (`verityra-db`, port 5434).

### Automated results

- Backend tests: `97 passed, 1 warning` in current run (`pytest`, from `backend/`). The warning is the existing Starlette `TestClient` over `httpx` deprecation notice, not from project code.
- Frontend type check: exit 0.
- Frontend production build: exit 0. Output: JS bundle 1,088.50 kB (312.94 kB gzip), CSS 57.12 kB (13.18 kB gzip). The only build warning is the main JS chunk size (existing Recharts bundle; the only graph dependency added was `d3-force`).
- Migrations: `alembic current` reports `250b78e5c5ad (head)`. The migration was applied to the development database without changing existing rows; the test suite downgrades the test database to base and upgrades to head.
- Colour check: searching `frontend/src/features/relationships` for raw hex colours or Tailwind blue/indigo/sky/cyan/slate utilities returned 0 matches.

### Live API and database checks

- `GET /api/v1/relationships/types`: 7 enabled types with labels, direction and cautions. `shared_address` is the only undirected type.
- Created 9 demo relationships through the real API across 11 organizations. Descriptions and claims are explicitly marked "Demo sample" and reference seeded demo source records only.
- Verified the ownership link Briarwood Public Works Ltd → Fenwick Harbour Logistics as Idris Bello; rejected the procurement link Eldermere Environmental Services → Glenrose Facilities Group; submitted the Halden Data Collective → Halden Data Collective AB link (stayed proposed with one review row); attached a second evidence row to the Fenwick Harbour Logistics → Dunmore Transit Engineering link.
- Validation: duplicate relationship 409, self-link 422, missing organization 404, no evidence 422.
- `GET /api/v1/relationships/graph`: 11 nodes and 9 edges (7 proposed, 1 verified, 1 rejected); `?status=verified` returned 1 edge and its 2 organizations; focus on Dunmore Transit Engineering Ltd at depth 1 returned 2 nodes and 1 edge; isolated Jarrow Marine Surveyors returned 1 node and 0 edges; Fenwick Harbour Logistics had 3 relationships; `GET /relationships/summary` returned `{"total":9,"proposed":7,"verified":1,"rejected":1,"evidence_total":10}` at that stage; review history endpoint returned the recorded decisions.
- Additional relationships created and processed later through the browser UI are listed under demo state below.

### Relationship Graph page checks (desktop)

- **Load:** `/relationships` rendered 12 organizations and 10 relationships (after the UI-created Jarrow link) with summary cards 10 all / 2 verified / 7 proposed / 1 rejected. Legend explains verified (solid green), proposed (dashed amber), rejected (dotted rose), directed arrows, and that shared addresses have no arrow and do not prove ownership or control. Empty state prompts the user to select an organization or relationship.
- **Node selection:** clicking the Dunmore Transit Engineering circle selected the node, highlighted incident edges and opened the organization panel with status, registration identifier, country, sector, address, Expand connections, Open full profile and the 2 relationships currently loaded for that node.
- **Edge selection:** clicking the ownership edge opened the relationship evidence panel with Verified badge, FROM/TO organizations, description, caution, claim supported, excerpt, source, source document title, source record reference, retrieval time, "No source URL recorded", allowed actions and review history. The selected edge showed its type label pill and the other edges were dimmed.
- **Add evidence:** on the proposed Fenwick Harbour Logistics → Dunmore Transit Engineering edge, Add evidence opened a dialog listing stored records for both organizations. Attaching DEMO-04-03 with a "Demo sample" claim copied its stored excerpt and created a second evidence row; the panel, graph label aria-label and toast updated ("Evidence added to the relationship. The source record and excerpt are stored.").
- **Submit for review:** the confirmation dialog accepted a "Demo sample" note. The relationship stayed proposed, the review history showed Submitted for review by Idris Bello with the note, and toast text said it is still proposed.
- **Add relationship:** created Jarrow Marine Surveyors → Fenwick Harbour Logistics (`other` type) with DEMO-10-01 as initial evidence. The dialog loaded only records for the two chosen organizations and copied the stored excerpt; the new edge appeared selected as proposed, the graph grew to 12 organizations and 10 relationships, and the summary cards updated.
- **Verify with evidence:** verifying the Jarrow → Fenwick link through the confirmation dialog with a note marked it verified, changed its arrow marker to the verified style, removed the action buttons (final decision), showed the review history entry and updated the counts to verified 2 / proposed 7 / rejected 1. API checks confirmed the stored evidence and review row.
- **Search to add and expansion:** searching "Jarrow" listed the organization with registration identifier and country; adding it placed the isolated node in the graph and opened its panel (0 relationships). Expand connections returned "No new connections were added for Jarrow Marine Surveyors with the current filters." The focus-expansion API path was also exercised at the API level above.
- **Filters and URL state:** clicking the Verified card navigated to `?status=verified` and showed 2 organizations and 1 verified ownership edge. Selecting Ownership as relationship type navigated to `?type=ownership` and showed the same 2 organizations and 1 edge. Reset view cleared URL filters and selection, restored the overview graph (11 organizations / 9 relationships at that time) and removed the locally added isolated node.
- **View controls:** Zoom in changed scale from 0.789 to 0.986; a dispatched wheel event changed it to 1.316 around the pointer; Fit graph to view restored the fitted scale. Synthetic pointer drags with pointer capture stubbed translated the view by +60/+40 and selected a dragged node. Node movement itself was not visually confirmed because the preview pauses animations while hidden (the simulation was paused); the drag handler executed and selection updated.
- **Console:** after clearing logs and loading `/relationships` fresh, selecting a node and an edge produced only Vite connection and React DevTools info messages. No console errors or warnings and all API calls returned 200.

### Responsive checks (Relationship Graph)

For each width the page was checked on `/relationships` with the demo graph. `document.documentElement.scrollWidth` was compared with `window.innerWidth`, elements were checked for edges past the viewport, and screenshots were inspected.

| Width | Result |
| --- | --- |
| 1440 px | No overflow (scrollWidth 1425, innerWidth 1440). Sidebar 264 px, main graph + evidence panel side by side. SVG 681 × 618; all 12 node circles and 24 text labels inside the SVG at fitted scale 0.604. Screenshot inspected with verified ownership edge selected and evidence panel open. |
| 1280 px | No overflow (scrollWidth 1265). Sidebar 264 px, main 1001 px. SVG 575 × 618. Graph and panel remain side by side; legend wraps "Directed" to a second line. Screenshot inspected. |
| 1024 px | No overflow (scrollWidth 1009). Sidebar 264 px, main 745 px. Summary cards wrap to 3 + 2 rows; filters fit in one row; SVG 638 × 518. Evidence panel stacks below the graph (below the top screenshot). Screenshot inspected. |
| 768 px | No overflow (scrollWidth 753, innerWidth 768). Sidebar becomes an off-canvas drawer with a menu button; main fills the width (753 px). Summary cards sit in one 4-card row; filters stack; SVG 398 × 518. Screenshot inspected. |
| 390 px | No overflow (scrollWidth 375, innerWidth 390); no `main` descendant extends past the viewport. Summary cards 2 × 2; filters and Reset view stack full width; Add relationship is full width; SVG 308 × 438. With the fitted view all 12 circles and 24 labels stay inside the SVG (fit scale about 0.32). Screenshots of the top and graph were inspected. |

Limitation found at 390 px: fitting 12 nodes on a 308 px canvas makes node labels very small at the default fit. The zoom controls remain available for reading (verified by the zoom/fit checks above); labels are not clipped. Pinch gestures were not tested.

### Regression checks

- Organization search `/organizations/search?q=dunmore`: 2 results (Dunmore Transit Engineering with 2 aliases and 4 sources, and Dunmore Transit Engineering Ltd with 1 alias and 1 source) at 1440 px, scrollWidth 1440. No error.
- Organization profile `/organizations/bd051633-e3e2-51d7-a8ac-7fb553bf2268`: page title, Active status, registration identifier, country, address, sector, source records and alias section rendered at 1440 px, scrollWidth 1440. No error.
- Entity Match Review `/entity-review`: 2 candidates loaded with accepted 1 / deferred 1, Dunmore and Halden details visible, scrollWidth 1425. No error.
- Raw colours: no raw hex or blue-family Tailwind utility classes in `frontend/src/features/relationships`.

### Demo state after verification

The local development database contains 10 demo relationships (7 proposed, 2 verified, 1 rejected) and 12 evidence rows. The seed still creates no relationships. Automated tests are isolated in `verityra_test` and do not touch this data.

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
- No large-dataset performance test for blocking, candidate generation or relationship graph queries. The graph endpoint returns all matching edges and the SVG force layout targets demo-scale graphs.
- Relationship Graph: the reject confirmation was not completed in the browser (relationship reject is covered by automated API tests); node drag movement was not visually confirmed while the preview paused animations (selection and pan/zoom were verified); no `shared_address` relationship exists in the local demo data for a visual check of an undirected edge; mobile fit-to-view labels are very small at 390 px and pinch zoom was not tested.
- Relationship editing, deletion and an audit-log viewer are not implemented and were not tested.
- Keyboard-only navigation through every menu and dialog was not exhaustively tested (basic `Esc`, arrow keys and `Enter` in search and menus were).
- Screen-reader testing was not done.
- Safari, Firefox and real mobile devices were not tested.
- Redis from `docker-compose.yml` was validated for configuration syntax only; it is not used by the app yet.
- Docker build or deployment was not tested.
- Frontend production build was not served with `npm run preview` in a browser; the dev server was used for browser checks.
