import type {
  CsvPreviewRequest,
  CsvPreviewResponse,
  ImportJob,
  ImportJobDetail,
  ImportIssue,
  ImportResult,
  MatchReviewResponse,
  MonitoringSummary,
  NoticeCreate,
  NoticeDetail,
  NoticeEvent,
  NoticeSummary,
  NoticeVersion,
  NoticeVersionListResponse,
  Page,
  SourceCapabilityList,
} from './types';

import { apiRequest } from '../organizations/api';

function toQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export function getMonitoringSummary(signal?: AbortSignal): Promise<MonitoringSummary> {
  return apiRequest<MonitoringSummary>('/procurement/monitoring/summary', { signal });
}

export function getSourceCapabilities(signal?: AbortSignal): Promise<SourceCapabilityList> {
  return apiRequest<SourceCapabilityList>('/procurement/sources', { signal });
}

export function listNotices(
  params: {
    page?: number;
    page_size?: number;
    q?: string;
    status?: string;
    category?: string;
    location?: string;
    issuing_organization_id?: string;
    linked_organization_id?: string;
    has_pending_matches?: boolean;
    published_from?: string;
    published_to?: string;
    closing_before?: string;
    closing_after?: string;
    first_seen_after?: string;
    sort?: string;
    order?: string;
  } = {},
  signal?: AbortSignal,
): Promise<Page<NoticeSummary>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    q: params.q,
    status: params.status,
    category: params.category,
    location: params.location,
    issuing_organization_id: params.issuing_organization_id,
    linked_organization_id: params.linked_organization_id,
    has_pending_matches: params.has_pending_matches,
    published_from: params.published_from,
    published_to: params.published_to,
    closing_before: params.closing_before,
    closing_after: params.closing_after,
    first_seen_after: params.first_seen_after,
    sort: params.sort,
    order: params.order,
  });
  return apiRequest<Page<NoticeSummary>>(`/procurement/notices${query}`, { signal });
}

export function getNotice(noticeId: string, signal?: AbortSignal): Promise<NoticeDetail> {
  return apiRequest<NoticeDetail>(`/procurement/notices/${encodeURIComponent(noticeId)}`, { signal });
}

export function getNoticeVersions(noticeId: string, signal?: AbortSignal): Promise<NoticeVersionListResponse> {
  return apiRequest<NoticeVersionListResponse>(`/procurement/notices/${encodeURIComponent(noticeId)}/versions`, { signal });
}

export function getNoticeHistory(noticeId: string, signal?: AbortSignal): Promise<{ notice_id: string; versions: NoticeVersion[]; events: NoticeEvent[]; last_changed_at: string | null }> {
  return apiRequest(`/procurement/notices/${encodeURIComponent(noticeId)}/history`, { signal });
}

export function getNoticeEvents(
  noticeId: string,
  params: { page?: number; page_size?: number } = {},
  signal?: AbortSignal,
): Promise<Page<NoticeEvent>> {
  const query = toQuery({ page: params.page, page_size: params.page_size });
  return apiRequest<Page<NoticeEvent>>(`/procurement/notices/${encodeURIComponent(noticeId)}/events${query}`, { signal });
}

export function reviewMatch(
  noticeId: string,
  linkId: string,
  body: { decision: 'confirm' | 'reject'; review_notes?: string | null; reviewer_id?: string | null },
  signal?: AbortSignal,
): Promise<MatchReviewResponse> {
  return apiRequest<MatchReviewResponse>(`/procurement/notices/${encodeURIComponent(noticeId)}/links/${encodeURIComponent(linkId)}/review`, {
    method: 'POST',
    body,
    signal,
  });
}

export function previewCsv(body: CsvPreviewRequest, signal?: AbortSignal): Promise<CsvPreviewResponse> {
  return apiRequest<CsvPreviewResponse>('/procurement/imports/csv/preview', { method: 'POST', body, signal });
}

export function importCsv(body: CsvPreviewRequest, signal?: AbortSignal): Promise<ImportResult> {
  return apiRequest<ImportResult>('/procurement/imports/csv', { method: 'POST', body, signal });
}

export function listImportJobs(
  params: { page?: number; page_size?: number; status?: string; source_name?: string } = {},
  signal?: AbortSignal,
): Promise<Page<ImportJob>> {
  const query = toQuery({ page: params.page, page_size: params.page_size, status: params.status, source_name: params.source_name });
  return apiRequest<Page<ImportJob>>(`/procurement/imports${query}`, { signal });
}

export function getImportJob(jobId: string, signal?: AbortSignal): Promise<ImportJobDetail> {
  return apiRequest<ImportJobDetail>(`/procurement/imports/${encodeURIComponent(jobId)}`, { signal });
}

export function listImportErrors(jobId: string, severity?: string, signal?: AbortSignal): Promise<ImportIssue[]> {
  const query = toQuery({ severity });
  return apiRequest<ImportIssue[]>(`/procurement/imports/${encodeURIComponent(jobId)}/errors${query}`, { signal });
}

export function getGlobalTimeline(
  params: { page?: number; page_size?: number; event_type?: string; notice_id?: string; organization_id?: string; occurred_after?: string; occurred_before?: string } = {},
  signal?: AbortSignal,
): Promise<Page<NoticeEvent>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    event_type: params.event_type,
    notice_id: params.notice_id,
    organization_id: params.organization_id,
    occurred_after: params.occurred_after,
    occurred_before: params.occurred_before,
  });
  return apiRequest<Page<NoticeEvent>>(`/procurement/timeline${query}`, { signal });
}

export function getOrganizationNotices(
  organizationId: string,
  params: { page?: number; page_size?: number; q?: string; status?: string; has_pending_matches?: boolean; sort?: string; order?: string } = {},
  signal?: AbortSignal,
): Promise<Page<NoticeSummary>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    q: params.q,
    status: params.status,
    has_pending_matches: params.has_pending_matches,
    sort: params.sort,
    order: params.order,
  });
  return apiRequest<Page<NoticeSummary>>(`/organizations/${encodeURIComponent(organizationId)}/procurement-notices${query}`, { signal });
}

export function createNotice(body: NoticeCreate, signal?: AbortSignal): Promise<NoticeDetail> {
  return apiRequest<NoticeDetail>('/procurement/notices', { method: 'POST', body, signal });
}
