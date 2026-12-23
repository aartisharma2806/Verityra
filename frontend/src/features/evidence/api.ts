import { apiRequest } from '../organizations/api';
import type { EvidenceDetail, EvidenceItem, EvidenceSummary, Page } from './types';

function toQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value));
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export interface EvidenceQuery {
  page?: number;
  page_size?: number;
  q?: string;
  evidence_type?: string;
  source_type?: string;
  organization_id?: string;
  notice_id?: string;
  date_from?: string;
  date_to?: string;
  has_discrepancy?: boolean;
}

export function listEvidence(params: EvidenceQuery = {}, signal?: AbortSignal): Promise<Page<EvidenceItem>> {
  return apiRequest<Page<EvidenceItem>>(`/evidence${toQuery({ ...params })}`, { signal });
}

export function getEvidence(evidenceId: string, signal?: AbortSignal): Promise<EvidenceDetail> {
  return apiRequest<EvidenceDetail>(`/evidence/${encodeURIComponent(evidenceId)}`, { signal });
}

export function getEvidenceSummary(signal?: AbortSignal): Promise<EvidenceSummary> {
  return apiRequest<EvidenceSummary>('/evidence/summary', { signal });
}
