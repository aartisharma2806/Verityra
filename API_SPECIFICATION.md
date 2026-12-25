# Verityra API Specification

## Current state (Milestone 6)

Base URL: `http://127.0.0.1:8010`

API version: `0.7.1`

The frontend calls the organization, entity resolution, relationship, procurement, evidence, discrepancy and report endpoints. All of these are implemented. Authentication is not built yet: the API has no sign-in, sessions or role checks. All endpoints are open on localhost.

Implemented endpoint groups:

- `/api/v1/organizations` — organizations, aliases, source records, relationships and procurement notices
- `/api/v1/entity-candidates` — entity candidates and review decisions
- `/api/v1/relationships` — relationship graph, evidence and review decisions
- `/api/v1/procurement` — notices, versions, history, events, timeline, monitoring, sources, imports and match review
- `/api/v1/evidence` — unified Evidence Explorer over existing provenance records
- `/api/v1/discrepancies` — deterministic detection, findings and human review workflow
- `/api/v1/reports` — research reports and HTML export

Interactive docs:

- Swagger UI: `/api/docs`
- OpenAPI JSON: `/api/openapi.json`
- ReDoc: disabled

CORS: allowed origins come from `CORS_ORIGINS` (default `http://127.0.0.1:5180,http://localhost:5180`). Credentials are allowed. Methods: `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`. Headers: `Content-Type`, `X-CSRF-Token`, `X-Requested-With`.

## Health endpoints

### `GET /health`

Liveness check. Does not touch the database.

```json
{ "status": "ok", "service": "verityra-api", "version": "0.7.1" }
```

### `GET /health/ready`

Readiness check. Runs `SELECT 1` against PostgreSQL.

- `200`: `{ "status": "ok", "database": "ok" }`
- `503`: `{ "status": "error", "database": "unavailable" }` when the database cannot be reached.

## Organization endpoints

All paths below start with `/api/v1`. Request and response bodies are JSON.

### Common response shape (pages)

List, search and source-record endpoints return a page object:

```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total": 0,
  "pages": 0,
  "has_next": false,
  "has_previous": false
}
```

Pagination query parameters on all paged endpoints:

| Parameter | Type | Default | Rules |
| --- | --- | --- | --- |
| `page` | integer | `1` | Must be ≥ 1 |
| `page_size` | integer | `20` | Must be 1–100 |

### Organization object

```json
{
  "id": "cfe224b1-a755-57f2-9c4b-e8c1e08e6e2b",
  "canonical_name": "Aurelia Civic Systems",
  "registration_identifier": "NL-KVK-88412031",
  "identifier_type": "Chamber of Commerce",
  "country": "Netherlands",
  "sector": "Civic infrastructure",
  "address": null,
  "website": null,
  "description": "...",
  "status": "active",
  "alias_count": 2,
  "source_count": 3,
  "created_at": "2026-12-18T10:00:00Z",
  "updated_at": "2026-12-18T10:00:00Z"
}
```

`status` is one of `active`, `under_review`, `inactive`.

### `POST /api/v1/organizations`

Create an organization, optionally with aliases.

Request body fields:

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `canonical_name` | string | yes | 1–255 characters, not blank; whitespace is collapsed |
| `country` | string | yes | 1–100 characters, not blank |
| `registration_identifier` | string | no | Up to 100 characters; blank becomes null; must be unique (case-insensitive) |
| `identifier_type` | string | no | Up to 100 characters |
| `sector` | string | no | Up to 120 characters |
| `address` | string | no | Up to 500 characters (added in Milestone 3) |
| `website` | string | no | Up to 500 characters; must start with `http://` or `https://` and include a host |
| `description` | string | no | Up to 5000 characters |
| `status` | string | no | Default `active` |
| `aliases` | array | no | Up to 50 items. Each item has `alias` (1–255 characters, not blank, no duplicates in the same request, case-insensitive) and `alias_type` (default `other`) |

`alias_type` is one of `legal_name`, `trading_name`, `former_name`, `translation`, `abbreviation`, `other`.

Responses:

- `201`: the created organization object
- `409`: another organization already has this registration identifier
- `422`: validation error

Writes an `organization.created` audit row.

### `GET /api/v1/organizations`

List organizations with optional filters and sorting.

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `country` | string | | Exact country name, case-insensitive |
| `sector` | string | | Exact sector name, case-insensitive |
| `status` | string | | `active`, `under_review` or `inactive` |
| `sort` | string | `name` | `name` or `created_at` |
| `order` | string | `asc` | `asc` or `desc` |
| `page`, `page_size` | integer | | See pagination |

Returns a page of organization objects, sorted by name (case-insensitive) or creation time, with ID as a tie-breaker.

### `GET /api/v1/organizations/search`

Search organizations.

| Parameter | Type | Required | Notes |
| --- | --- | --- | --- |
| `q` | string | yes | 1–200 characters, not blank (blank returns 422) |
| `country`, `sector`, `status` | string | no | Same filters as the list endpoint |
| `page`, `page_size` | integer | no | See pagination |

Matching rules:

- The query is split into words. Every word must match the name, an alias, the registration identifier, the country or the sector.
- Matching is case-insensitive substring matching. LIKE wildcards (`%`, `_`) in the query are treated as literal characters.
- Hyphens are ignored when matching registration identifiers, so `NLKVK88412031` matches `NL-KVK-88412031`.

Each result is an organization object plus:

- `matched_on`: `name`, `alias`, `identifier`, `country` or `sector`
- `matched_alias`: the alias text when `matched_on` is `alias`, otherwise null

Results are ranked: name prefix, name substring, alias or identifier, country or sector, then any other field match. Ties are sorted by name.

Responses: `200` page of results, `422` when `q` is missing or blank.

### `GET /api/v1/organizations/{organization_id}`

Retrieve one organization. `organization_id` must be a UUID.

- `200`: organization object
- `404`: `{ "detail": "Organization not found" }`
- `422`: malformed UUID

### `PATCH /api/v1/organizations/{organization_id}`

Partially update an organization. Send only the fields to change. Allowed fields: `canonical_name`, `registration_identifier`, `identifier_type`, `country`, `sector`, `address`, `website`, `description`, `status`.

Rules:

- The body must contain at least one allowed field; an empty body returns 422.
- `canonical_name`, `country` and `status` cannot be set to null.
- `registration_identifier` must be unique (case-insensitive) among other organizations.
- Updates to aliases are not supported through this endpoint.
- If no value changes, no audit row is written.

Responses:

- `200`: updated organization object
- `404`: organization not found
- `409`: registration identifier already used by another organization
- `422`: validation error

When a field changes, writes an `organization.updated` audit row with `details.changed_fields` holding `{from, to}` for each changed field.

### `GET /api/v1/organizations/{organization_id}/aliases`

List aliases for an organization, sorted by alias.

Response:

```json
{
  "items": [
    {
      "id": "...",
      "organization_id": "...",
      "alias": "Aurelia Civic Systems B.V.",
      "alias_type": "legal_name",
      "source_document_id": null,
      "created_at": "...",
      "updated_at": "..."
    }
  ],
  "total": 2
}
```

Responses: `200`, `404` when the organization does not exist, `422` for a malformed UUID.

### `GET /api/v1/organizations/{organization_id}/source-records`

List source records for an organization. Newest record first, with ID as a tie-breaker.

| Parameter | Type | Notes |
| --- | --- | --- |
| `source_type` | string | Optional filter: `registry`, `procurement`, `gazette`, `award`, `manual`, `other` |
| `page`, `page_size` | integer | See pagination |

Each item includes the provenance fields plus an optional `source_document` object (`title`, `source_name`, `document_type`, `url`, `publication_date`).

Responses: `200`, `404` when the organization does not exist, `422` for invalid parameters.

## Entity Match Review endpoints

All paths below start with `/api/v1/entity-candidates`.

Scores are 0–100 heuristic rule scores from transparent weights. They are not calibrated probabilities.

### `POST /api/v1/entity-candidates/generate`

Generate candidate pairs from blocking keys (name prefix, name tokens, registration identifier) and score them.

- Existing pairs are never changed. Their score, explanation and review status stay as they are.
- Only organizations sharing a blocking key are compared. Blocks larger than `MATCH_MAX_BLOCK_SIZE` are skipped.
- A pair becomes a candidate when `score ≥ MATCH_THRESHOLD` (55), identifiers agree, or name similarity is at least 0.6.

Response (`200`):

```json
{
  "organizations_scanned": 12,
  "blocks_considered": 10,
  "blocks_skipped": 0,
  "pairs_evaluated": 2,
  "pairs_below_threshold": 0,
  "candidates_created": 2,
  "candidates_skipped_existing": 0,
  "threshold": 55.0,
  "weights": {
    "name": 50.0,
    "identifier": 25.0,
    "country": 15.0,
    "address": 10.0,
    "sector": 5.0,
    "website": 5.0,
    "identifier_conflict_penalty": 20.0
  }
}
```

Writes an `entity_candidates.generated` audit row when at least one candidate is created. Returns `409` if a concurrent request causes a uniqueness conflict.

### `GET /api/v1/entity-candidates/summary`

Counts by review status.

```json
{ "total": 2, "pending": 2, "accepted": 0, "rejected": 0, "deferred": 0 }
```

### `GET /api/v1/entity-candidates`

List candidates.

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `status` | string | | Filter: `pending`, `accepted`, `rejected`, `deferred` |
| `min_score` | number | | Filter: minimum match score, 0–100 |
| `sort` | string | `score` | `score` or `created_at` |
| `order` | string | `desc` | `asc` or `desc` |
| `page`, `page_size` | integer | 1 / 20 | Page size 1–100 |

Each item (`CandidateSummary`):

| Field | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Candidate ID |
| `organization_a`, `organization_b` | object | `id`, `canonical_name`, `normalized_name`, `registration_identifier`, `country`, `sector`, `address`, `status` |
| `match_score` | number | 0–100 |
| `review_status` | string | `pending`, `accepted`, `rejected`, `deferred` |
| `identifier_conflict` | boolean | True when both identifiers exist and differ |
| `top_signals` | array | Up to three non-missing signals with the highest contribution |
| `match_explanation` | string | Plain-language explanation |
| `created_at`, `updated_at` | timestamp | |

### `GET /api/v1/entity-candidates/{candidate_id}`

Retrieve one candidate (`CandidateDetail`). Fields:

- `organization_a`, `organization_b` — full organization comparison object: `id`, `canonical_name`, `normalized_name`, `normalized_aliases`, `aliases`, `registration_identifier`, `identifier_type`, `country`, `sector`, `address`, `website`, `description`, `status`, `created_at`, `updated_at`.
- `match_score`, `review_status`, `match_explanation`, `identifier_conflict`.
- `signals` — six signal objects: `key`, `label`, `weight`, `status`, `value`, `contribution`, `detail`, `conflict`. Signal keys: `name_similarity`, `identifier`, `country`, `address`, `sector`, `website`. Statuses: `agree`, `similar`, `partial`, `different`, `disagree`, `conflict`, `missing`.
- `conflicts` — list of `{key, label, detail}` for conflicting or differing fields.
- `missing` — labels of signals with missing information.
- `generated_by` — reasons used in the explanation.
- `blocking_reasons` — shared blocking keys that made the pair eligible for comparison.
- `name_comparison` — best name pair: `score`, `string_similarity`, `token_similarity`, source (`name` or `alias`), original and normalized values, `shared_tokens`, `only_a_tokens`, `only_b_tokens`.
- `weights`, `identifier_conflict_penalty`, `method`, `score_scale`.
- `allowed_actions` — `["accept", "reject", "defer"]` for pending; `["accept", "reject"]` for deferred; `[]` for accepted or rejected.
- `review_history` — newest first.
- `created_at`, `updated_at`.

Responses: `200`, `404` (`Candidate not found`), `422` (malformed UUID).

### `GET /api/v1/entity-candidates/{candidate_id}/explanation`

Returns the explanation payload only: `candidate_id`, `match_score`, `identifier_conflict`, `explanation`, `signals`, `conflicts`, `missing`, `generated_by`, `blocking_reasons`, `name_comparison`, `weights`, `identifier_conflict_penalty`, `method`, `score_scale`.

Responses: `200`, `404`, `422`.

### `GET /api/v1/entity-candidates/{candidate_id}/reviews`

Review history for a candidate, newest first.

```json
{
  "items": [
    {
      "id": "...",
      "candidate_id": "...",
      "reviewer_id": "...",
      "reviewer_name": "Idris Bello",
      "decision": "accept",
      "review_notes": "Same operator; the newer filing shows a new registration number.",
      "created_at": "2026-12-19T13:03:00Z"
    }
  ],
  "total": 1
}
```

Responses: `200`, `404`, `422`.

### `POST /api/v1/entity-candidates/{candidate_id}/accept`

### `POST /api/v1/entity-candidates/{candidate_id}/reject`

### `POST /api/v1/entity-candidates/{candidate_id}/defer`

Record a reviewer decision in one database transaction.

Request body (all fields optional; send `{}` for a decision without notes):

| Field | Type | Rules |
| --- | --- | --- |
| `review_notes` | string | Up to 2000 characters; whitespace is trimmed; blank becomes null |
| `reviewer_id` | uuid | Optional. Must be an existing active user. When omitted, the API uses the first active reviewer in a workspace, else the first active user. Authentication is not built yet. |

Rules:

- `pending` can be accepted, rejected or deferred.
- `deferred` can be accepted or rejected. Deferring again returns `409`.
- `accepted` and `rejected` are final. Any further decision returns `409`.
- The candidate's `review_status` and a new `entity_reviews` row are written in the same transaction with a row lock.
- Both organization records stay unchanged. Accepting a candidate never merges, renames or deletes organizations.
- Writes an audit row `entity_candidate.accept`, `entity_candidate.reject` or `entity_candidate.defer` with the reviewer as actor.

Responses:

- `200`: the updated `CandidateDetail`
- `404`: `Candidate not found` or `Reviewer not found`
- `409`: candidate already has a final decision, candidate already deferred, reviewer account is not active, no reviewer is available, or a concurrent change prevented saving
- `422`: validation error or malformed UUID

## Relationship Graph endpoints

All paths below start with `/api/v1`. Relationship records start as `proposed`. A proposed or verified relationship must be traceable to at least one stored source record; a relationship without stored evidence cannot be verified. `shared_address` is the only undirected type; all other types are directed. Shared addresses and procurement links do not imply ownership or control.

Statuses: `proposed`, `verified`, `rejected`. Types: `parent_organization`, `subsidiary`, `ownership`, `director_leadership`, `shared_address`, `procurement_supplier`, `other`. Types can be restricted with `RELATIONSHIP_ENABLED_TYPES`.

### `GET /api/v1/relationships/types`

List enabled relationship types.

```json
{
  "items": [
    {
      "value": "shared_address",
      "label": "Shared address",
      "directed": false,
      "description": "Both organizations are recorded at the same address.",
      "caution": "A shared address is a documented link. It does not prove ownership or control."
    }
  ]
}
```

All seven initial types are returned by default. Each type has `label`, `directed`, `description` and `caution` (caution is null only if a type has no warning).

### `GET /api/v1/relationships/summary`

Counts by status plus total evidence rows.

```json
{ "total": 10, "proposed": 7, "verified": 2, "rejected": 1, "evidence_total": 12 }
```

### `POST /api/v1/relationships`

Create a proposed relationship with at least one evidence row in one transaction.

Request body:

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `source_organization_id` | uuid | yes | Must exist; must differ from the target |
| `target_organization_id` | uuid | yes | Must exist; must differ from the source |
| `relationship_type` | string | yes | One of the enabled relationship types |
| `description` | string | yes | 1–2000 characters after whitespace is collapsed; not blank |
| `evidence` | array | yes | 1–20 items; each item's `source_record_id` must be unique within the request |

Each evidence item:

| Field | Type | Required | Rules |
| --- | --- | --- | --- |
| `source_record_id` | uuid | yes | Must exist and belong to the source or target organization |
| `claim_supported` | string | yes | 1–500 characters, not blank |
| `evidence_excerpt` | string | no | Up to 4000 characters; when omitted or blank, the stored excerpt on the source record is used. If neither exists, returns 422 |
| `source_url` | string | no | http/https URL with a host, up to 1000 characters. When omitted, copied from the stored source record URL or its source document URL; never invented |
| `retrieved_at` | timestamp | no | When omitted, copied from the stored source record or its source document; never invented |

The source document ID is always copied from the source record. The client cannot set status: a new relationship is always `proposed`.

Rules:

- For `shared_address`, source and target are stored in canonical UUID order, so either ordering is accepted and creates the same link.
- Duplicate `(source, target, type)` relationships return 409, including a reversed duplicate `shared_address`. Self-links return 422.
- A disabled relationship type returns 422.
- Missing organizations or source record return 404. Unrelated, missing, or excerpt-less source records return 422.
- Writes a `relationship.created` audit row.

Responses: `201` `RelationshipDetail`, `404`, `409`, `422`.

### `GET /api/v1/relationships`

List relationships, newest first by default.

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `status` | string | | Filter: `proposed`, `verified`, `rejected` |
| `relationship_type` | string | | Filter by type |
| `organization_id` | uuid | | Only relationships where the organization is source or target |
| `order` | string | `desc` | `asc` or `desc` by creation time |
| `page`, `page_size` | integer | 1 / 20 | Page size 1–100 |

Returns a page of `RelationshipSummary` items:

```json
{
  "id": "...",
  "source_organization": { "id": "...", "canonical_name": "...", "country": "...", "sector": "...", "status": "active", "registration_identifier": "..." },
  "target_organization": { "id": "...", "canonical_name": "...", "country": "...", "sector": "...", "status": "active", "registration_identifier": "..." },
  "relationship_type": "procurement_supplier",
  "directed": true,
  "description": "...",
  "status": "proposed",
  "evidence_count": 1,
  "created_at": "...",
  "updated_at": "..."
}
```

### `GET /api/v1/relationships/{relationship_id}`

Retrieve `RelationshipDetail`. Fields are `RelationshipSummary` plus:

- `evidence` — evidence rows in chronological order, each with `id`, `relationship_id`, `source_record_id`, `source_document_id`, `source_document_title`, `source_name`, `source_type`, `external_reference`, `evidence_excerpt`, `source_url`, `retrieved_at`, `claim_supported`, `created_at`.
- `review_history` — newest first: `id`, `relationship_id`, `reviewer_id`, `reviewer_name`, `decision`, `review_notes`, `created_at`.
- `allowed_actions` — `["submit_for_review", "verify", "reject"]` while proposed; `[]` after verified or rejected.
- `type_caution` — caution text for the relationship type.

Responses: `200`, `404` (`Relationship not found`), `422` malformed UUID.

### `GET /api/v1/organizations/{organization_id}/relationships`

List relationships where the organization is source or target. Same query parameters as `GET /relationships` (`status`, `relationship_type`, `order`, `page`, `page_size`). Returns a page of `RelationshipSummary`.

Responses: `200`, `404` organization or relationship not found, `422` invalid parameters.

### `GET /api/v1/relationships/graph`

Retrieve organization nodes and relationship edges for the interactive graph.

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `organization_id` | uuid | | Focus organization for expansion |
| `depth` | integer | 1 | Hops to walk from the focus organization, 1 to `RELATIONSHIP_GRAPH_MAX_DEPTH` (default max 3). Only used with `organization_id` |
| `status` | string | | Filter edges by status: `proposed`, `verified`, `rejected` |
| `relationship_type` | string | | Filter edges by type |

Behavior:

- **No focus organization:** returns all relationships matching the filters plus their endpoint organizations. Isolated organizations (no matching relationship) are excluded.
- **With focus organization:** walks breadth-first up to `depth` hops, traversing edges in either direction regardless of relationship direction, and returns matching edges and visited nodes. The focus node is included even when it has no matching relationship. A missing organization returns `404`.
- Edges report `directed` from the relationship type; edge lists are ordered by creation time. Node counts and edge counts are included.

Response (`GraphResponse`):

```json
{
  "nodes": [
    { "id": "...", "canonical_name": "...", "country": "...", "sector": "...", "status": "active", "registration_identifier": "...", "address": null }
  ],
  "edges": [
    {
      "id": "...",
      "source_organization_id": "...",
      "target_organization_id": "...",
      "relationship_type": "ownership",
      "directed": true,
      "status": "verified",
      "description": "...",
      "evidence_count": 1,
      "created_at": "...",
      "updated_at": "..."
    }
  ],
  "node_count": 1,
  "edge_count": 1,
  "focus_organization_id": null,
  "depth": 0,
  "status_filter": null,
  "type_filter": null
}
```

Responses: `200`, `404` focus organization not found, `422` malformed UUID, depth outside the allowed range or unknown filter value.

### `POST /api/v1/relationships/{relationship_id}/evidence`

Attach another source-backed evidence row to a **proposed** relationship.

Request body is the same evidence item shape as `POST /relationships` (`source_record_id`, `claim_supported`, optional `evidence_excerpt`, `source_url`, `retrieved_at`). Defaults and validation are identical: the excerpt, URL, retrieval time and document come only from the stored source record/document.

- Returns `201` `RelationshipDetail`.
- `404`: relationship or source record not found.
- `409`: relationship is already verified or rejected, or the source record is already attached to this relationship.
- `422`: source record does not belong to the source or target organization, source record has no excerpt and none was supplied, or invalid fields/URL.
- Writes a `relationship.evidence_added` audit row.

### `POST /api/v1/relationships/{relationship_id}/submit`

### `POST /api/v1/relationships/{relationship_id}/verify`

### `POST /api/v1/relationships/{relationship_id}/reject`

Record a review action in one transaction with a row lock on the relationship.

Request body (all fields optional; send `{}` for an action without notes):

| Field | Type | Rules |
| --- | --- | --- |
| `review_notes` | string | Up to 2000 characters; whitespace collapsed; blank becomes null |
| `reviewer_id` | uuid | Optional. Must be an existing active user (404 unknown, 409 inactive). When omitted the API uses the first active reviewer-role user, else the first active user; if none exists, 409. Authentication is not built yet. |

Rules:

- **submit:** records a `submit_for_review` review row and history entry. The relationship stays `proposed`.
- **verify:** requires at least one stored evidence row (otherwise `409`); sets status to `verified`.
- **reject:** sets status to `rejected`.
- `verified` and `rejected` are final: any submit, verify or reject on a final relationship returns `409`.
- Writes audit rows `relationship.submitted_for_review`, `relationship.verified` or `relationship.rejected` with the reviewer as `actor_user_id`.
- A verified relationship cannot exist without stored evidence: creation and evidence attachment always require it, deleting evidence is not supported, and verification checks the stored evidence count in the same transaction.

Responses: `200` updated `RelationshipDetail`, `404` relationship or reviewer not found, `409` final relationship, no supporting evidence for verification, inactive reviewer or no reviewer available, `422` validation error.

### `GET /api/v1/relationships/{relationship_id}/reviews`

Retrieve the review history for a relationship, newest first.

```json
{
  "items": [
    {
      "id": "...",
      "relationship_id": "...",
      "reviewer_id": "...",
      "reviewer_name": "Idris Bello",
      "decision": "verify",
      "review_notes": "Checked the registry extract.",
      "created_at": "2026-12-19T14:15:00Z"
    }
  ],
  "total": 1
}
```

Responses: `200`, `404` relationship not found, `422` malformed UUID.

## Procurement endpoints (Milestone 5)

All paths below start with `/api/v1/procurement`, except the organization-linked notices endpoint. Notices come from manual entry or uploaded CSV files. **Live source synchronisation is not implemented**; source capabilities report `live_sync: false`. Notice-to-organization match scores are rule scores, not probabilities.

Notice statuses: `open`, `closed`, `cancelled`, `awarded` (or null). Source types: `portal`, `dataset`, `manual`, `csv`, `other`. Event types: `created`, `updated`, `field_changed`, `organization_linked`, `match_reviewed`. Import job statuses: `completed`, `completed_with_errors`, `failed`.

### `GET /api/v1/procurement/sources`

Lists source capabilities (`key`, `name`, `source_type`, `status`, `description`, `live_sync`, `notes`) and a `monitoring_note`. No live connectors exist.

### `GET /api/v1/procurement/monitoring/summary`

Returns monitoring counts: `total_notices`, `open_notices`, `closed_notices`, `awarded_notices`, `cancelled_notices`, `status_unknown`, `new_notices`, `updated_notices`, `closing_soon`, `recently_closed`, `pending_matches`, `notices_missing_source_url`, the three window lengths and `generated_at`.

### `GET /api/v1/procurement/timeline`

Global append-only notice event timeline.

Query parameters: `event_type`, `notice_id`, `organization_id`, `occurred_after`, `occurred_before` (ISO timestamps), `page`, `page_size`. Returns a page of `NoticeEventRead` items: `id`, `notice_id`, `notice_title`, `version_id`, `event_type`, `field_name`, `old_value`, `new_value`, `message`, `created_at`.

### `POST /api/v1/procurement/notices`

Create one manual notice with its initial version and `created` event.

Request body: `title` (required, 1–400), and optional `reference_number`, `source_identifier`, `issuing_organization_name`, `issuing_organization_id`, `supplier_names` (up to 50), `category`, `description`, `estimated_value`, `currency` (three-letter code), `publication_date`, `submission_deadline`, `notice_status`, `location`, `source_name` (default `Manual entry`), `source_type` (default `manual`), `source_url` (http/https or null). Missing values stay null and are never generated.

Responses: `201` `NoticeDetail`, `404` linked organization not found, `422` validation error. Writes `procurement.notice_created`.

### `GET /api/v1/procurement/notices`

List notices with filters and sorting.

| Parameter | Type | Notes |
| --- | --- | --- |
| `q` | string | Text search |
| `status` | string | `open`, `closed`, `cancelled`, `awarded` |
| `category`, `location` | string | Filters |
| `issuing_organization_id`, `linked_organization_id` | uuid | Organization filters |
| `has_pending_matches` | boolean | Only notices with pending proposed organization matches |
| `published_from`, `published_to` | date | Publication date range |
| `closing_before`, `closing_after` | timestamp | Submission deadline range |
| `first_seen_after` | timestamp | First-seen filter |
| `sort` | string | `publication_date`, `submission_deadline`, `first_seen` (default), `updated`, `title` |
| `order` | string | `asc` or `desc` (default `desc`) |
| `page`, `page_size` | integer | See pagination |

Returns a page of `NoticeSummary`: `id`, `title`, `reference_number`, `issuing_organization_name`, `issuer_organization`, `supplier_count`, `category`, `estimated_value`, `currency`, `publication_date`, `submission_deadline`, `notice_status`, `location`, source fields, `first_seen_at`, `last_seen_at`, `last_changed_at`, `pending_match_count`, `created_at`, `updated_at`.

### `GET /api/v1/procurement/notices/{notice_id}`

Returns `NoticeDetail`: `NoticeSummary` plus `description`, `source_document_id`, `source_document_title`, `dedupe_key`, `field_provenance` (per field: `field`, `value`, `source_name`, `source_identifier`, `source_url`, `retrieved_at`, `version_id`, `import_job_id`, `changed_at`), `organization_links`, `version_count`, `latest_version_retrieved_at`, `created_event_at`, `allowed_actions`.

Responses: `200`, `404` (`Notice not found`), `422` malformed UUID.

### `GET /api/v1/procurement/notices/{notice_id}/versions`

Returns `{ "items": [NoticeVersionRead], "total": n }`. Each version has `id`, `notice_id`, `import_job_id`, `source_name`, `source_identifier`, `source_url`, `retrieved_at`, `content_hash`, `snapshot`, `raw_payload`, `change_summary`, `created_at`.

### `GET /api/v1/procurement/notices/{notice_id}/history`

Returns `{ "notice_id", "versions": [...], "events": [...], "last_changed_at" }`.

### `GET /api/v1/procurement/notices/{notice_id}/events`

Page of `NoticeEventRead` for one notice (`page`, `page_size`).

### `POST /api/v1/procurement/notices/{notice_id}/links/{link_id}/review`

Review a proposed notice-to-organization match.

Request body: `decision` (`confirm` or `reject`), optional `review_notes` (up to 2000 characters) and optional `reviewer_id` (validated; otherwise the seeded reviewer resolver is used). Returns `MatchReviewResponse` with the updated `link` and `review`. Responses: `200`, `404` notice or link not found, `409` match already reviewed or reviewer problem, `422` validation error. Writes `procurement.match_confirmed` or `procurement.match_rejected`.

### `POST /api/v1/procurement/imports/csv/preview`

Validate CSV text without saving anything.

Request body: `csv_text` (1–2,000,000 characters), `source_name` (1–200), optional `source_type` (default `csv`) and `file_name`.

Response: `source_name`, `file_name`, `total_rows`, `columns`, `missing_required_columns`, `valid_rows`, `error_rows`, `warning_count`, `new_notices`, `existing_notices`, `duplicate_rows_in_file`, `rows`, `issues`, `truncated`. Row limit is `PROCUREMENT_CSV_MAX_ROWS` (default 500).

### `POST /api/v1/procurement/imports/csv`

Import CSV text. Same request body as preview. Creates a completed import job, notices, versions, append-only events and proposed organization links.

Responses: `201` `ImportResult` (`job`, `created_notices`, `updated_notices`, `unchanged_notices`, `error_rows`, `warning_count`, `notices`), `422` validation error. Writes `procurement.import_completed` and notice-level audit rows.

### `GET /api/v1/procurement/imports`

List import jobs (`status`, `source_name`, `page`, `page_size`). Page of `ImportJobRead`: `id`, `source_name`, `source_type`, `mode`, `status`, `file_name`, `total_rows`, `created_count`, `updated_count`, `unchanged_count`, `error_count`, `warning_count`, `summary`, `details`, `completed_at`, `created_at`.

### `GET /api/v1/procurement/imports/{job_id}`

Returns `ImportJobDetail` (`ImportJobRead` plus `errors`). `404` not found, `422` malformed UUID.

### `GET /api/v1/procurement/imports/{job_id}/errors`

Returns a list of `ImportIssue` (`row_number`, `severity`, `field`, `message`, `raw_value`). Optional `severity` filter: `error` or `warning`.

### `GET /api/v1/organizations/{organization_id}/procurement-notices`

Notices linked to one organization. Query: `q`, `status`, `has_pending_matches`, `sort`, `order`, `page`, `page_size`. Returns a page of `NoticeSummary`. `404` when the organization does not exist.

## Evidence Explorer endpoints (Milestone 6)

All paths below start with `/api/v1/evidence`. Evidence is a read-only view over existing provenance records; it does not copy data into a new table. Each evidence item has a composite ID `type:uuid`, where `type` is one of `source_record`, `source_document`, `organization_alias`, `relationship_evidence`, `notice_version`, `notice_event`, `discrepancy`.

**Scale and verification limits:** each source type is read with a hard cap of 3,000 rows (`MAX_ROWS_PER_TYPE`), and the merged list is searched, filtered, sorted and paginated in memory. Source verification status is not tracked.

### Evidence item shape

`EvidenceItem` fields: `id` (composite string), `evidence_type`, `title`, `excerpt` (stored excerpt or null), `description`, `source` (`source_document_id`, `source_document_title`, `source_name`, `source_type`, `source_url`, `external_reference`, `retrieved_at`, `publication_date`), `organization` (`id`, `canonical_name`, `country` or null), `notice` (`id`, `title`, `reference_number` or null), `occurred_at`, `created_at`, `has_discrepancy`, `discrepancy_count`, `provenance_note`, `missing_information` (explicit list of unavailable fields).

`EvidenceDetail` adds `related_evidence`, `related_discrepancies`, `version_history`, `original_content`, `content_available`, `content_unavailable_reason`.

### `GET /api/v1/evidence`

List evidence, newest first by `occurred_at` (falling back to `created_at`).

| Parameter | Type | Notes |
| --- | --- | --- |
| `q` | string | Every token must match title, excerpt, description, organization name, notice title/reference, source name, document title or external reference (case-insensitive) |
| `evidence_type` | string | One of the seven types above; any other value returns `422` |
| `source_type` | string | Exact source type shown on the item (for example `registry`, `procurement`, `document`, `notice_version`, `notice_event`, `discrepancy`) |
| `organization_id` | uuid | Items linked to this organization |
| `notice_id` | uuid | Items linked to this notice |
| `date_from`, `date_to` | date | Inclusive range over the occurrence day |
| `has_discrepancy` | boolean | Only items linked (or not linked) to a discrepancy |
| `page`, `page_size` | integer | See pagination |

Returns a page of `EvidenceItem`. Unknown/missing records return `404`; validation errors return `422`.

### `GET /api/v1/evidence/summary`

Returns `total_evidence`, `source_documents`, `organization_linked`, `notice_linked`, `discrepancy_linked`, `recently_added`, `recent_window_days`, `counts_by_type` (`source_records`, `source_documents`, `organization_aliases`, `relationship_evidence`, `notice_versions`, `notice_events`, `discrepancies`), `generated_at` and `notes`.

### `GET /api/v1/evidence/{evidence_id}`

Retrieve one evidence item by composite ID (for example `source_record:37561cee-...`). Returns `EvidenceDetail`. Any malformed value, unknown type or missing row returns `404` (`Evidence not found`). Stored excerpts and metadata are returned as stored; missing URLs and excerpts stay null and appear in `missing_information`.

## Discrepancy endpoints (Milestone 6)

All paths below start with `/api/v1/discrepancies`. Detection is deterministic (`rules_v1`) and compares stored values only. A finding is an explainable comparison, not proof of misconduct.

- Categories: `organization_name_inconsistency`, `organization_identifier_conflict`, `organization_address_inconsistency`, `organization_country_inconsistency`, `organization_website_inconsistency`, `procurement_field_change`
- Entity types: `organization`, `procurement_notice`
- Statuses: `pending`, `investigating`, `confirmed`, `rejected`, `deferred`, `resolved`
- Severities: `low`, `medium`, `high`
- Review decisions: `investigate`, `confirm`, `reject`, `defer`, `resolve`, `note`

### `GET /api/v1/discrepancies`

List findings (superseded findings are hidden by default).

| Parameter | Type | Default | Notes |
| --- | --- | --- | --- |
| `q` | string | | Every token must match summary, detection reason, field name, finding ID, organization name/identifier, notice title/reference |
| `category` | string | | Category filter |
| `status` | string | | Status filter (query alias `status`) |
| `severity` | string | | Severity filter |
| `organization_id`, `notice_id` | uuid | | Entity filters |
| `date_from`, `date_to` | timestamp | | Range over `last_detected_at` |
| `include_superseded` | boolean | `false` | Include superseded findings |
| `sort` | string | `detected` | `detected` (`last_detected_at`), `status`, `severity` |
| `order` | string | `desc` | `asc` or `desc` |
| `page`, `page_size` | integer | 1 / 20 | Page size 1–100 |

Returns a page of `DiscrepancySummary`: `id`, `category`, `entity_type`, `organization` (`id`, `canonical_name`, `country`, `registration_identifier` or null), `notice` (`id`, `title`, `reference_number` or null), `field_name`, `severity`, `status`, `summary`, `current_values` (`a`, `b`), `evidence_count`, `detection_count`, `first_detected_at`, `last_detected_at`, `superseded_by_id`.

### `GET /api/v1/discrepancies/summary`

Returns `counts` (`total`, `pending`, `investigating`, `confirmed`, `rejected`, `deferred`, `resolved`), `by_category`, `by_severity`, `superseded`, `generated_at`.

### `POST /api/v1/discrepancies/detect`

Run deterministic detection. Optional body: `{ "organization_id": uuid, "notice_id": uuid }`; omitted or empty body scans all stored data. Both filters can be combined only by restricting each rule source: organization rules use `organization_id`, notice rules use `notice_id`.

Response: `scanned_organizations`, `scanned_notices`, `created`, `updated`, `superseded`, `unchanged`, `findings_by_category`, `generated_at`, `rules`, `notes`.

Rules:

- Repeated detection with the same values does not create duplicates; it updates `last_detected_at` and increments `detection_count` (`unchanged`).
- A changed value for an existing finding key creates a new pending finding and marks the earlier active one superseded.
- Writes a `discrepancies.detected` audit row.
- `409` if a concurrent request causes a uniqueness conflict.

### `GET /api/v1/discrepancies/{discrepancy_id}`

Returns `DiscrepancyDetail`: summary fields plus `detection_reason`, `rule_version`, `evidence`, `review_history`, `allowed_actions`, `status_note`, `superseded_by`.

Each evidence row: `id`, `side` (`a` or `b`), `source_record_id`, `notice_version_id`, `source_document_id`, `source_document_title`, `source_name`, `source_type`, `value_text`, `excerpt`, `source_url`, `source_identifier`, `retrieved_at`, `created_at`. Review history is newest first: `id`, `reviewer_id`, `reviewer_name`, `decision`, `from_status`, `to_status`, `review_notes`, `created_at`.

Responses: `200`, `404` (`Discrepancy not found`), `422` malformed UUID.

### `GET /api/v1/discrepancies/{discrepancy_id}/history`

Returns the review history as a JSON list (newest first), not wrapped in a page object. `404` / `422` as above.

### `POST /api/v1/discrepancies/{discrepancy_id}/investigate`

### `POST /api/v1/discrepancies/{discrepancy_id}/confirm`

### `POST /api/v1/discrepancies/{discrepancy_id}/reject`

### `POST /api/v1/discrepancies/{discrepancy_id}/defer`

### `POST /api/v1/discrepancies/{discrepancy_id}/resolve`

### `POST /api/v1/discrepancies/{discrepancy_id}/notes`

Record a human review action in one transaction with a row lock.

Request body (optional; send `{}` for an action without notes): `review_notes` (up to 4,000 characters; trimmed; blank becomes null) and optional `reviewer_id` (validated; otherwise the shared resolver uses the first active reviewer user, Idris Bello in demo data).

Allowed transitions:

- `pending` → `investigating`, `confirmed`, `rejected`, `deferred`
- `investigating` → `confirmed`, `rejected`, `deferred`
- `deferred` → `investigating`, `confirmed`, `rejected`
- `confirmed` → `resolved`
- `rejected` and `resolved` are final
- `note` is allowed in any status and keeps the status unchanged

Rules:

- An invalid transition, a repeated identical decision, or a review on a superseded finding returns `409`.
- Each action appends a `discrepancy_reviews` row with from/to status, decision, notes, resolved reviewer and timestamp, updates the finding status, and writes an audit row `discrepancy.<decision>` (`discrepancy.investigate`, `discrepancy.confirm`, `discrepancy.reject`, `discrepancy.defer`, `discrepancy.resolve`, `discrepancy.note`).
- Original evidence is never changed or deleted by a review decision.

Responses: `200` updated `DiscrepancyDetail`, `404` finding or reviewer not found, `409` invalid transition, duplicate decision, superseded finding, reviewer problem or concurrent conflict, `422` validation error.

## Research Report endpoints (Milestone 6)

All paths below start with `/api/v1/reports`. Report statuses: `draft`, `in_review`, `final`. Item types: `organization`, `procurement_notice`, `evidence`, `discrepancy`.

### `GET /api/v1/reports`

List reports, most recently updated first.

Query parameters: `q` (case-insensitive substring over title and description), `status`, `page`, `page_size`.

Returns a page of `ReportSummary`: `id`, `title`, `description`, `status`, `item_count`, `created_by_name`, `created_at`, `updated_at`.

### `POST /api/v1/reports`

Create an analyst report with optional selected items.

Request body: `title` (required, 1–300, whitespace collapsed), optional `description` (≤5,000), `analyst_observations` (≤20,000), `findings` (≤20,000), `status` (default `draft`), `items` (≤200). Each item has `item_type`, `item_ref` (1–120) and optional `note` (≤2,000).

- `organization`, `procurement_notice` and `discrepancy` items use the record UUID.
- `evidence` items use the Evidence Explorer composite ID `type:uuid`.
- The same `(item_type, item_ref)` cannot appear twice in one report (`422`).
- A missing selected record returns `404`; invalid reference format or fields returns `422`.

Each item stores a JSONB snapshot of its label and key facts at selection time. Report text is analyst-authored and kept separate from source facts. `created_by_id` uses the reviewer resolver (null if no active user exists).

Responses: `201` `ReportDetail`. Writes `report.created`.

### `GET /api/v1/reports/{report_id}`

Returns `ReportDetail`: `id`, `title`, `description`, `status`, `analyst_observations`, `findings`, `created_by_id`, `created_by_name`, `created_at`, `updated_at`, `items` (`ReportItemRead`: `id`, `item_type`, `item_ref`, `item_id`, `label`, `note`, `snapshot`, `position`, `created_at`), `sections`, `limitations`, `source_references`.

Sections are built on read from snapshots in this order: `summary` (Executive summary), `scope` (Scope of investigation), `organizations`, `notices`, `evidence`, `discrepancies`, `observations` (Analyst observations), `findings`, `sources` (Source references), `limitations` (Limitations and missing information). Each `ReportSection` has `key`, `title`, `kind`, `items`, `source_references` and `note`. Each source reference has `label`, `source_name`, `source_url`, `source_document_title`, `retrieved_at`, `value`; missing stored URLs stay null.

Responses: `200`, `404` (`Report not found`), `422` malformed UUID.

### `PATCH /api/v1/reports/{report_id}`

Update report text, status or selected items. Send only fields to change: `title` (cannot be null or blank), `description`, `analyst_observations`, `findings`, `status` (cannot be null), `items` (replaces the full ordered item list; same rules as create). Source records and evidence are not changed.

Responses: `200` updated `ReportDetail`, `404` report or selected record not found, `409` concurrent change or uniqueness conflict, `422` validation error. Writes `report.updated` with `changed_fields`.

### `POST /api/v1/reports/{report_id}/export`

Render a print-friendly, self-contained HTML document for the stored report. No request body.

Response: `report_id`, `file_name`, `media_type` (`text/html`), `content` (complete HTML document with escaped text, report sections, stored source references and limitations) and `generated_at`. Missing stored URLs appear as "No stored URL"; no URL or citation is generated. Writes `report.exported`.

**PDF export is not implemented.** Responses: `200`, `404`, `422` malformed UUID. No report delete endpoint exists.

## Error format

Errors follow the FastAPI shape:

- Application errors: `{ "detail": "Message" }`
- Validation errors (422): `{ "detail": [ { "loc": [...], "msg": "...", "type": "..." } ] }`

Common codes:

| Code | When |
| --- | --- |
| `200` | Success |
| `201` | Organization created, relationship created, relationship evidence added, manual notice created, CSV import created, or report created |
| `404` | Organization, candidate, relationship, source record, notice, import job, evidence, discrepancy, report or reviewer not found |
| `409` | Identifier conflict, duplicate relationship or duplicate evidence, candidate/relationship/match already decided, verification without evidence, relationship not proposed for adding evidence, no reviewer, generation/import/report conflict, invalid or duplicate discrepancy review decision, or review on a superseded finding |
| `422` | Invalid input, query or ID, self-link, disabled relationship type, invalid source record or evidence, invalid evidence type, invalid report item reference, or duplicate report item |
| `503` | Database unavailable (`/health/ready`) |

## Authentication (Milestone 7.1)

Implemented endpoints under `/api/v1/auth`:

- `POST /auth/register` (public) - create an account with email, full name and password. Returns an access token and sets the refresh cookie.
- `POST /auth/login` (public) - sign in with email and password.
- `POST /auth/refresh` (public, cookie) - exchange the refresh cookie for a new access token and rotated refresh cookie.
- `POST /auth/logout` (authenticated) - revoke the current session and clear the cookie.
- `GET /auth/me` (authenticated) - current user, memberships and verification state.
- `POST /auth/verify-email` (public) - confirm an email address with a single-use token.
- `POST /auth/resend-verification` (authenticated) - send a new verification token.
- `POST /auth/password-reset` (public) - request a password reset message. Always returns the same message.
- `POST /auth/password-reset/confirm` (public) - set a new password using a single-use token.

All business endpoints under `/api/v1` now require a valid bearer access token (`Authorization: Bearer <token>`). `/health` and `/health/ready` remain public.

Session design: short-lived JWT access token (HS256, kept in memory by the client) plus an opaque refresh token in an HttpOnly, path-scoped cookie. Refresh tokens are stored as SHA-256 hashes in `auth_sessions`; rotation occurs on refresh and revocation on logout or password reset.

Development email: verification and reset tokens are delivered through a console sender by default (printed to the backend log) unless `AUTH_EMAIL_PROVIDER=smtp` and a real provider are configured. `AUTH_REQUIRE_EMAIL_VERIFICATION` defaults to false so the development flow stays usable.

Not implemented limitations that apply to current endpoints:

- Workspace tenancy and role-based authorization beyond the authenticated user are deferred to M7.2. Reviewer identity defaults to the authenticated user when no explicit `reviewer_id` is supplied.
- Email delivery requires a configured provider; the console sender is development only.
- Evidence Explorer merges up to 3,000 rows per type in memory; large-dataset performance has not been validated.
- Source verification status is not tracked; URLs are stored values, not fetched or checked live.
