import { apiRequest } from '../organizations/api';
import type {
  DetectionResponse,
  DiscrepancyAction,
  DiscrepancyDetail,
  DiscrepancyListResponse,
  DiscrepancySummaryResponse,
} from './types';

function toQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value));
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export interface DiscrepancyQuery {
  page?: number;
  page_size?: number;
  q?: string;
  category?: string;
  status?: string;
  severity?: string;
  organization_id?: string;
  notice_id?: string;
  date_from?: string;
  date_to?: string;
  include_superseded?: boolean;
  sort?: string;
  order?: string;
}

export function listDiscrepancies(
  params: DiscrepancyQuery = {},
  signal?: AbortSignal,
): Promise<DiscrepancyListResponse> {
  return apiRequest<DiscrepancyListResponse>(`/discrepancies${toQuery({ ...params })}`, { signal });
}

export function getDiscrepancySummary(signal?: AbortSignal): Promise<DiscrepancySummaryResponse> {
  return apiRequest<DiscrepancySummaryResponse>('/discrepancies/summary', { signal });
}

export function getDiscrepancy(id: string, signal?: AbortSignal): Promise<DiscrepancyDetail> {
  return apiRequest<DiscrepancyDetail>(`/discrepancies/${encodeURIComponent(id)}`, { signal });
}

export function detectDiscrepancies(
  body: { organization_id?: string; notice_id?: string } = {},
  signal?: AbortSignal,
): Promise<DetectionResponse> {
  return apiRequest<DetectionResponse>('/discrepancies/detect', { method: 'POST', body, signal });
}

export function actOnDiscrepancy(
  id: string,
  action: DiscrepancyAction,
  body: { review_notes?: string | null } = {},
  signal?: AbortSignal,
): Promise<DiscrepancyDetail> {
  const path = action === 'note' ? 'notes' : action;
  return apiRequest<DiscrepancyDetail>(`/discrepancies/${encodeURIComponent(id)}/${path}`, {
    method: 'POST',
    body,
    signal,
  });
}
