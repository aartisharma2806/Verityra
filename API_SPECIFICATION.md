# Verityra API Specification

## Current state (Milestone 3)

Base URL: `http://127.0.0.1:8010`

API version: `0.3.0`

The frontend calls the organization endpoints and the entity resolution endpoints. Authentication is not built yet: the API has no sign-in, sessions or role checks. All endpoints are open on localhost.

Interactive docs:

- Swagger UI: `/api/docs`
- OpenAPI JSON: `/api/openapi.json`
- ReDoc: disabled

CORS: allowed origins come from `CORS_ORIGINS` (default `http://127.0.0.1:5180,http://localhost:5180`). Credentials are allowed. Methods: `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`. Headers: `Content-Type`, `X-CSRF-Token`, `X-Requested-With`.

## Health endpoints

### `GET /health`

Liveness check. Does not touch the database.

```json
{ "status": "ok", "service": "verityra-api", "version": "0.3.0" }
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

## Error format

Errors follow the FastAPI shape:

- Application errors: `{ "detail": "Message" }`
- Validation errors (422): `{ "detail": [ { "loc": [...], "msg": "...", "type": "..." } ] }`

Common codes:

| Code | When |
| --- | --- |
| `200` | Success |
| `201` | Organization created |
| `404` | Organization, candidate or reviewer not found |
| `409` | Identifier conflict, candidate already decided, no reviewer, generation conflict |
| `422` | Invalid input, query or ID |
| `503` | Database unavailable (`/health/ready`) |

## Planned endpoints (later milestones)

Not implemented. Planned areas:

- Authentication: sign-in, sign-out, current user and session.
- Workspace and member management.
- Relationship graph edges with evidence.
- Procurement notices, notice events and timeline.
- Evidence explorer and research reports.
- Discrepancies and reviewer decisions.
- Audit log queries.
