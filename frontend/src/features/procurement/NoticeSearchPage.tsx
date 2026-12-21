import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Inbox } from 'lucide-react';

import { Badge } from '../../components/ui/Badge';
import { Card, CardContent } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery, useDebouncedValue } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { listNotices } from './api';
import { formatMoney, noticeStatusLabel, noticeStatusTone } from './labels';
import type { NoticeSummary, NoticeStatus } from './types';

const STATUS_OPTIONS: { value: '' | NoticeStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'open', label: 'Open' },
  { value: 'closed', label: 'Closed' },
  { value: 'cancelled', label: 'Cancelled' },
  { value: 'awarded', label: 'Awarded' },
];

export function NoticeSearchPage() {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<'' | NoticeStatus>('');
  const [page, setPage] = useState(1);
  const debouncedQuery = useDebouncedValue(query.trim(), 250);

  useEffect(() => {
    setPage(1);
  }, [debouncedQuery, status]);

  const loader = (signal: AbortSignal) =>
    listNotices(
      {
        page,
        page_size: 20,
        q: debouncedQuery || undefined,
        status: status || undefined,
        sort: 'first_seen',
        order: 'desc',
      },
      signal,
    );

  const state = useApiQuery(loader, [page, debouncedQuery, status]);
  const items = state.data?.items ?? [];

  const summary = useMemo(() => {
    if (!state.data) return '';
    return `${state.data.total} notice${state.data.total === 1 ? '' : 's'}`;
  }, [state.data]);

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Notice search
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Search and filter stored procurement notices. Values come from recorded source versions only.
          </p>
        </div>
      </div>

      <Card className="mt-4">
        <CardContent className="p-4 sm:p-5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_220px]">
            <label className="block">
              <span className={labelClasses}>Search</span>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Title, reference, issuer, category…"
                  className={`${fieldClasses} pl-9`}
                />
              </div>
            </label>
            <label className="block">
              <span className={labelClasses}>Status</span>
              <select value={status} onChange={(event) => setStatus(event.target.value as '' | NoticeStatus)} className={fieldClasses}>
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardContent>
          {state.status === 'loading' && items.length === 0 ? (
            <Skeleton className="h-40 w-full rounded-card" />
          ) : state.status === 'error' ? (
            <ErrorState title="We could not load notices" description={state.error ?? ''} onRetry={state.reload} />
          ) : items.length === 0 ? (
            <EmptyState icon={Inbox} title="No notices found" description="Try a different search or import a CSV file." />
          ) : (
            <>
              <p className="mb-3 text-[12px] text-muted">{summary}</p>
              <ul className="divide-y divide-line">
                {items.map((notice: NoticeSummary) => (
                  <li key={notice.id} className="py-3">
                    <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <Link to={`/procurement/notices/${notice.id}`} className="text-[13.5px] font-semibold text-accent-strong hover:text-brand">
                          {notice.title}
                        </Link>
                        <p className="text-[11.5px] text-muted">
                          {notice.reference_number ? `${notice.reference_number} · ` : ''}
                          {notice.issuing_organization_name ?? 'Issuer not stated'} · {notice.source_name}
                        </p>
                        <p className="text-[11.5px] text-muted">
                          Value: {formatMoney(notice.estimated_value, notice.currency)} · Deadline: {notice.submission_deadline ? new Date(notice.submission_deadline).toLocaleString() : 'Not stated'}
                        </p>
                      </div>
                      <div className="flex shrink-0 flex-col items-start gap-1 sm:items-end">
                        <Badge tone={noticeStatusTone(notice.notice_status)}>{noticeStatusLabel(notice.notice_status)}</Badge>
                        {notice.pending_match_count > 0 ? (
                          <Badge tone="pending">{notice.pending_match_count} pending match{notice.pending_match_count === 1 ? '' : 'es'}</Badge>
                        ) : null}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
              {state.data ? (
                <Pagination page={state.data.page} pages={state.data.pages} onPageChange={setPage} />
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
