import { FileText, RefreshCw } from 'lucide-react';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { useApiQuery } from '../organizations/hooks';
import { getMonitoringSummary, listNotices } from './api';
import { formatDateTime, noticeStatusLabel, noticeStatusTone } from './labels';
import type { MonitoringSummary, NoticeSummary } from './types';

export function ProcurementOverviewPage() {
  const summaryQuery = useApiQuery<MonitoringSummary>((signal) => getMonitoringSummary(signal), []);
  const recentQuery = useApiQuery<{ items: NoticeSummary[] }>((signal) => listNotices({ page: 1, page_size: 8, sort: 'first_seen', order: 'desc' }, signal).then((page) => ({ items: page.items })), []);

  const summary = summaryQuery.data;
  const recent = recentQuery.data?.items ?? [];

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Procurement overview
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Monitoring summary built from stored notices, source versions and organization links. No external site is checked automatically.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => { summaryQuery.reload(); recentQuery.reload(); }} disabled={summaryQuery.status === 'loading'}>
          <RefreshCw className={`h-3.5 w-3.5 ${summaryQuery.status === 'loading' ? 'animate-spin' : ''}`} aria-hidden="true" />
          Reload
        </Button>
      </div>

      {summaryQuery.status === 'loading' && !summary ? (
        <div className="mt-5"><Skeleton className="h-40 w-full rounded-card" /></div>
      ) : null}
      {summaryQuery.status === 'error' ? (
        <div className="mt-5"><ErrorState title="We could not load the monitoring summary" description={summaryQuery.error ?? ''} onRetry={summaryQuery.reload} /></div>
      ) : null}

      {summary ? (
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Total notices', summary.total_notices],
            ['Open', summary.open_notices],
            ['Closing soon', summary.closing_soon],
            ['Pending matches', summary.pending_matches],
            ['New notices', summary.new_notices],
            ['Updated notices', summary.updated_notices],
            ['Recently closed', summary.recently_closed],
            ['Missing source URL', summary.notices_missing_source_url],
          ].map(([label, value]) => (
            <Card key={label as string}>
              <CardContent className="p-4">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</p>
                <p className="mt-1.5 text-[24px] font-semibold text-ink tabular-nums">{value}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}

      <Card className="mt-5">
        <CardHeader title="Recently seen notices" description="Newest first by first-seen time" />
        <CardContent>
          {recentQuery.status === 'loading' && recent.length === 0 ? (
            <Skeleton className="h-24 w-full rounded-card" />
          ) : recent.length === 0 ? (
            <EmptyState icon={FileText} title="No notices yet" description="Import a CSV file or create a notice manually to start monitoring." />
          ) : (
            <ul className="divide-y divide-line">
              {recent.map((notice) => (
                <li key={notice.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <p className="text-[13px] font-semibold text-ink">{notice.title}</p>
                    <p className="text-[11.5px] text-muted">
                      {notice.issuing_organization_name ?? 'Issuer not stated'} · {notice.source_name} · first seen {formatDateTime(notice.first_seen_at)}
                    </p>
                  </div>
                  <Badge tone={noticeStatusTone(notice.notice_status)}>{noticeStatusLabel(notice.notice_status)}</Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {summary ? (
        <p className="mt-4 text-[11.5px] text-muted">
          Windows: new {summary.new_window_days} days, closing soon {summary.closing_soon_window_days} days, recently closed {summary.recently_closed_window_days} days. Generated {formatDateTime(summary.generated_at)}.
        </p>
      ) : null}
    </div>
  );
}
