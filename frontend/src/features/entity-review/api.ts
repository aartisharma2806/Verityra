import { apiRequest } from '../organizations/api';
import type { Page } from '../organizations/types';
import type {
  CandidateDetail,
  CandidateGenerateResult,
  CandidateStats,
  CandidateSummary,
  ReviewDecision,
  ReviewStatus,
} from './types';

const BASE = '/entity-candidates';

export interface CandidateListParams {
  page?: number;
  page_size?: number;
  status?: ReviewStatus | '';
  min_score?: number | '';
  sort?: 'score' | 'created_at';
  order?: 'asc' | 'desc';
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

export function listCandidates(
  params: CandidateListParams = {},
  signal?: AbortSignal,
): Promise<Page<CandidateSummary>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    status: params.status,
    min_score: params.min_score,
    sort: params.sort,
    order: params.order,
  });
  return apiRequest<Page<CandidateSummary>>(`${BASE}${query}`, { signal });
}

export function getCandidateStats(signal?: AbortSignal): Promise<CandidateStats> {
  return apiRequest<CandidateStats>(`${BASE}/summary`, { signal });
}

export function getCandidate(candidateId: string, signal?: AbortSignal): Promise<CandidateDetail> {
  return apiRequest<CandidateDetail>(`${BASE}/${encodeURIComponent(candidateId)}`, { signal });
}

export function generateCandidates(signal?: AbortSignal): Promise<CandidateGenerateResult> {
  return apiRequest<CandidateGenerateResult>(`${BASE}/generate`, { method: 'POST', signal });
}

export function decideCandidate(
  candidateId: string,
  decision: ReviewDecision,
  reviewNotes: string,
  signal?: AbortSignal,
): Promise<CandidateDetail> {
  const notes = reviewNotes.trim();
  return apiRequest<CandidateDetail>(
    `${BASE}/${encodeURIComponent(candidateId)}/${decision}`,
    {
      method: 'POST',
      body: notes ? { review_notes: notes } : {},
      signal,
    },
  );
}
