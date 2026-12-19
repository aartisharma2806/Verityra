import { apiRequest } from '../organizations/api';
import type { Page } from '../organizations/types';
import type {
  EvidencePayload,
  GraphResponse,
  RelationshipCreatePayload,
  RelationshipDetail,
  RelationshipReview,
  RelationshipStats,
  RelationshipStatus,
  RelationshipSummary,
  RelationshipType,
  RelationshipTypeInfo,
} from './types';

const BASE = '/relationships';

export interface RelationshipListParams {
  page?: number;
  page_size?: number;
  status?: RelationshipStatus | '';
  relationship_type?: RelationshipType | '';
  organization_id?: string;
  order?: 'asc' | 'desc';
}

export interface GraphParams {
  organization_id?: string;
  depth?: number;
  status?: RelationshipStatus | '';
  relationship_type?: RelationshipType | '';
}

function toQuery(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export function getRelationshipTypes(signal?: AbortSignal): Promise<RelationshipTypeInfo[]> {
  return apiRequest<{ items: RelationshipTypeInfo[] }>(`${BASE}/types`, { signal }).then(
    (response) => response.items,
  );
}

export function getRelationshipStats(signal?: AbortSignal): Promise<RelationshipStats> {
  return apiRequest<RelationshipStats>(`${BASE}/summary`, { signal });
}

export function listRelationships(
  params: RelationshipListParams = {},
  signal?: AbortSignal,
): Promise<Page<RelationshipSummary>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    status: params.status,
    relationship_type: params.relationship_type,
    organization_id: params.organization_id,
    order: params.order,
  });
  return apiRequest<Page<RelationshipSummary>>(`${BASE}${query}`, { signal });
}

export function getOrganizationRelationships(
  organizationId: string,
  params: RelationshipListParams = {},
  signal?: AbortSignal,
): Promise<Page<RelationshipSummary>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    status: params.status,
    relationship_type: params.relationship_type,
    order: params.order,
  });
  return apiRequest<Page<RelationshipSummary>>(
    `/organizations/${encodeURIComponent(organizationId)}/relationships${query}`,
    { signal },
  );
}

export function getRelationshipGraph(
  params: GraphParams = {},
  signal?: AbortSignal,
): Promise<GraphResponse> {
  const query = toQuery({
    organization_id: params.organization_id,
    depth: params.depth,
    status: params.status,
    relationship_type: params.relationship_type,
  });
  return apiRequest<GraphResponse>(`${BASE}/graph${query}`, { signal });
}

export function getRelationship(
  relationshipId: string,
  signal?: AbortSignal,
): Promise<RelationshipDetail> {
  return apiRequest<RelationshipDetail>(`${BASE}/${encodeURIComponent(relationshipId)}`, { signal });
}

export function getRelationshipReviews(
  relationshipId: string,
  signal?: AbortSignal,
): Promise<{ items: RelationshipReview[]; total: number }> {
  return apiRequest<{ items: RelationshipReview[]; total: number }>(
    `${BASE}/${encodeURIComponent(relationshipId)}/reviews`,
    { signal },
  );
}

export function createRelationship(
  payload: RelationshipCreatePayload,
  signal?: AbortSignal,
): Promise<RelationshipDetail> {
  return apiRequest<RelationshipDetail>(BASE, { method: 'POST', body: payload, signal });
}

export function addRelationshipEvidence(
  relationshipId: string,
  payload: EvidencePayload,
  signal?: AbortSignal,
): Promise<RelationshipDetail> {
  return apiRequest<RelationshipDetail>(
    `${BASE}/${encodeURIComponent(relationshipId)}/evidence`,
    { method: 'POST', body: payload, signal },
  );
}

export function decideRelationship(
  relationshipId: string,
  action: 'submit' | 'verify' | 'reject',
  reviewNotes: string,
  signal?: AbortSignal,
): Promise<RelationshipDetail> {
  const notes = reviewNotes.trim();
  return apiRequest<RelationshipDetail>(
    `${BASE}/${encodeURIComponent(relationshipId)}/${action}`,
    {
      method: 'POST',
      body: notes ? { review_notes: notes } : {},
      signal,
    },
  );
}
