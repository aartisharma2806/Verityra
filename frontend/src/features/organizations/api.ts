import type {
  Organization,
  OrganizationAliasList,
  OrganizationResult,
  OrganizationStatus,
  Page,
  SourceRecord,
  SourceType,
} from './types';
import { getAccessToken, notifySessionExpired, setAccessToken } from '../../lib/session';

const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8010/api/v1';
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

type QueryValue = string | number | undefined | null;

function toQuery(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

function extractErrorMessage(payload: unknown, status: number): string {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const { detail } = payload as { detail?: unknown };
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: unknown; loc?: unknown };
      if (typeof first?.msg === 'string') {
        const field = Array.isArray(first.loc)
          ? first.loc.filter((part): part is string => typeof part === 'string').join('.')
          : '';
        return field ? `${field}: ${first.msg}` : first.msg;
      }
    }
  }
  if (status === 404) return 'The requested record was not found.';
  if (status >= 500) return 'The Verityra API had a server error. Try again in a moment.';
  return `The request failed with status ${status}.`;
}

interface RequestOptions {
  signal?: AbortSignal;
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
}

let activeWorkspaceId: string | null = null;

/** Set the workspace UUID used to prefix every business API request. */
export function setActiveWorkspaceId(workspaceId: string | null): void {
  activeWorkspaceId = workspaceId;
}

export function getActiveWorkspaceId(): string | null {
  return activeWorkspaceId;
}

function resolveRequestPath(path: string): string {
  if (
    path === '/auth' ||
    path.startsWith('/auth/') ||
    path === '/workspaces' ||
    path.startsWith('/workspaces/')
  ) {
    return path;
  }
  if (!activeWorkspaceId) {
    throw new ApiError('Select a workspace before loading workspace data.', 0);
  }
  const suffix = path.startsWith('/') ? path : `/${path}`;
  return `/workspaces/${encodeURIComponent(activeWorkspaceId)}${suffix}`;
}

let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const refreshResponse = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
      });
      if (!refreshResponse.ok) return null;
      const refreshPayload = (await refreshResponse.json()) as { access_token?: string };
      if (!refreshPayload.access_token) return null;
      setAccessToken(refreshPayload.access_token);
      return refreshPayload.access_token;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

/** Shared JSON request helper for every Verityra feature. */
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
  _retry = true,
): Promise<T> {
  let response: Response;
  const method = options.method ?? 'GET';
  const headers: Record<string, string> = { Accept: 'application/json' };
  const token = getAccessToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: string | undefined;
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }
  const requestPath = resolveRequestPath(path);
  try {
    response = await fetch(`${API_BASE_URL}${requestPath}`, {
      method,
      signal: options.signal,
      headers,
      body,
      credentials: 'include',
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError(
      'Cannot reach the Verityra API. Check that the backend is running, then try again.',
      0,
    );
  }

  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const isAuthEndpoint = path.startsWith('/auth/');
    if (response.status === 401 && _retry && !isAuthEndpoint) {
      const refreshedToken = await refreshAccessToken();
      if (refreshedToken) {
        return apiRequest<T>(path, options, false);
      }
      notifySessionExpired();
    }
    throw new ApiError(extractErrorMessage(payload, response.status), response.status);
  }
  return payload as T;
}

function apiGet<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return apiRequest<T>(path, options);
}

export interface OrganizationListParams {
  page?: number;
  page_size?: number;
  country?: string;
  sector?: string;
  status?: OrganizationStatus | '';
  sort?: 'name' | 'created_at';
  order?: 'asc' | 'desc';
}

export interface OrganizationSearchParams extends OrganizationListParams {
  q: string;
}

export function listOrganizations(
  params: OrganizationListParams = {},
  signal?: AbortSignal,
): Promise<Page<OrganizationResult>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    country: params.country,
    sector: params.sector,
    status: params.status,
    sort: params.sort,
    order: params.order,
  });
  return apiGet<Page<OrganizationResult>>(`/organizations${query}`, { signal });
}

export function searchOrganizations(
  params: OrganizationSearchParams,
  signal?: AbortSignal,
): Promise<Page<OrganizationResult>> {
  const query = toQuery({
    q: params.q,
    page: params.page,
    page_size: params.page_size,
    country: params.country,
    sector: params.sector,
    status: params.status,
  });
  return apiGet<Page<OrganizationResult>>(`/organizations/search${query}`, { signal });
}

export function getOrganization(organizationId: string, signal?: AbortSignal): Promise<Organization> {
  return apiGet<Organization>(`/organizations/${encodeURIComponent(organizationId)}`, { signal });
}

export function getOrganizationAliases(
  organizationId: string,
  signal?: AbortSignal,
): Promise<OrganizationAliasList> {
  return apiGet<OrganizationAliasList>(
    `/organizations/${encodeURIComponent(organizationId)}/aliases`,
    { signal },
  );
}

export interface SourceRecordParams {
  page?: number;
  page_size?: number;
  source_type?: SourceType | '';
}

export function getOrganizationSourceRecords(
  organizationId: string,
  params: SourceRecordParams = {},
  signal?: AbortSignal,
): Promise<Page<SourceRecord>> {
  const query = toQuery({
    page: params.page,
    page_size: params.page_size,
    source_type: params.source_type,
  });
  return apiGet<Page<SourceRecord>>(
    `/organizations/${encodeURIComponent(organizationId)}/source-records${query}`,
    { signal },
  );
}
