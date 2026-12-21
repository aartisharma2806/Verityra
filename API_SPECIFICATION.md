# Verityra API Specification

## Current state (Milestone 5)

Base URL: `http://127.0.0.1:8010`

API version: `0.5.0`

The frontend calls the organization endpoints, the entity resolution endpoints and the relationship endpoints. Authentication is not built yet: the API has no sign-in, sessions or role checks. All endpoints are open on localhost.

Interactive docs:

- Swagger UI: `/api/docs`
- OpenAPI JSON: `/api/openapi.json`
- ReDoc: disabled

CORS: allowed origins come from `CORS_ORIGINS` (default `http://127.0.0.1:5180,http://localhost:5180`). Credentials are allowed. Methods: `GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`. Headers: `Content-Type`, `X-CSRF-Token`, `X-Requested-With`.

## Health endpoints

### `GET /health`

Liveness check. Does not touch the database.

```json
{ "status": "ok", "service": "verityra-api", "version": "0.5.0" }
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

## Error format

Errors follow the FastAPI shape:

- Application errors: `{ "detail": "Message" }`
- Validation errors (422): `{ "detail": [ { "loc": [...], "msg": "...", "type": "..." } ] }`

Common codes:

| Code | When |
| --- | --- |
| `200` | Success |
| `201` | Organization created, relationship created or relationship evidence added |
| `404` | Organization, candidate, relationship, source record or reviewer not found |
| `409` | Identifier conflict, duplicate relationship or duplicate evidence, candidate or relationship already decided, verification without evidence, relationship not proposed for adding evidence, no reviewer, generation conflict |
| `422` | Invalid input, query or ID, self-link, disabled relationship type, invalid source record or evidence |
| `503` | Database unavailable (`/health/ready`) |

## Planned endpoints (later milestones)

Not implemented. Planned areas:

- Authentication: sign-in, sign-out, current user and session.
- Workspace and member management.
- Procurement notices, notice events and timeline.
- Evidence explorer and research reports.
- Discrepancies and reviewer decisions.
- Audit log queries.
