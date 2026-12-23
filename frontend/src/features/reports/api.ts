import { apiRequest } from '../organizations/api';
import type {
  Page,
  ReportCreateRequest,
  ReportDetail,
  ReportExport,
  ReportItemType,
  ReportSummary,
} from './types';

function toQuery(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value));
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

export function listReports(
  params: { page?: number; page_size?: number; q?: string; status?: string } = {},
  signal?: AbortSignal,
): Promise<Page<ReportSummary>> {
  return apiRequest<Page<ReportSummary>>(`/reports${toQuery(params)}`, { signal });
}

export function createReport(body: ReportCreateRequest, signal?: AbortSignal): Promise<ReportDetail> {
  return apiRequest<ReportDetail>('/reports', { method: 'POST', body, signal });
}

export function getReport(reportId: string, signal?: AbortSignal): Promise<ReportDetail> {
  return apiRequest<ReportDetail>(`/reports/${encodeURIComponent(reportId)}`, { signal });
}

export function updateReport(
  reportId: string,
  body: Partial<ReportCreateRequest>,
  signal?: AbortSignal,
): Promise<ReportDetail> {
  return apiRequest<ReportDetail>(`/reports/${encodeURIComponent(reportId)}`, {
    method: 'PATCH',
    body,
    signal,
  });
}

export function exportReport(reportId: string, signal?: AbortSignal): Promise<ReportExport> {
  return apiRequest<ReportExport>(`/reports/${encodeURIComponent(reportId)}/export`, {
    method: 'POST',
    body: {},
    signal,
  });
}

export function itemTypeLabel(type: ReportItemType): string {
  if (type === 'procurement_notice') return 'Procurement notice';
  return type.charAt(0).toUpperCase() + type.slice(1);
}
