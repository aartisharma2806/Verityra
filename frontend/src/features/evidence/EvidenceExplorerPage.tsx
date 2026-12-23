import { useEffect, useState } from 'react';
import { FileSearch, Inbox, Search } from 'lucide-react';

import { Badge } from '../../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { formatCount } from '../../lib/format';
import { listNotices } from '../procurement/api';
import { listOrganizations } from '../organizations/api';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery, useDebouncedValue } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { getEvidenceSummary, listEvidence } from './api';
import { EvidenceCard } from './EvidenceCard';
import { EVIDENCE_TYPE_LABELS, SOURCE_TYPE_OPTIONS } from './labels';
import type { EvidenceType } from './types';

const TYPE_OPTIONS = [
  { value: '', label: 'All evidence types' },
  ...Object.entries(EVIDENCE_TYPE_LABELS).map(([value, label]) => ({ value, label })),
];

function SummaryFigure({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div className="rounded-control border border-line bg-surface px-4 py-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</p>
      <p className="mt-1 text-[24px] font-semibold leading-7 text-ink">{formatCount(value)}</p>
      {hint ? <p className="mt-0.5 text-[11px] text-muted">{hint}</p> : null}
    </div>
  );
}

export function EvidenceExplorerPage() {
  const [query, setQuery] = useState('');
  const [type, setType] = useState<'' | EvidenceType>('');
  const [sourceType, setSourceType] = useState('');
  const [organizationId, setOrganizationId] = useState('');
  const [noticeId, setNoticeId] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [onlyFindings, setOnlyFindings] = useState(false);
  const [page, setPage] = useState(1);
  const debouncedQuery = useDebouncedValue(query.trim(), 250);

  const summary = useApiQuery((signal) => getEvidenceSummary(signal), []);
  const organizations = useApiQuery((signal) => listOrganizations({ page_size: 100 }, signal), []);
  const notices = useApiQuery((signal) => listNotices({ page_size: 100 }, signal), []);

  useEffect(() => {
    setPage(1);
  }, [debouncedQuery, type, sourceType, organizationId, noticeId, dateFrom, dateTo, onlyFindings]);

  const evidence = useApiQuery(
    (signal) =>
      listEvidence(
        {
          page,
          page_size: 20,
          q: debouncedQuery || undefined,
          evidence_type: type || undefined,
          source_type: sourceType || undefined,
          organization_id: organizationId || undefined,
          notice_id: noticeId || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          has_discrepancy: onlyFindings ? true : undefined,
        },
        signal,
      ),
    [page, debouncedQuery, type, sourceType, organizationId, noticeId, dateFrom, dateTo, onlyFindings],
  );

  const stats = summary.data;

  return (
    <div className="min-w-0">
      <div>
        <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
          Evidence explorer
        </h1>
        <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
          Search stored source records, documents, notice versions and findings. Every item keeps its stored
          source metadata and retrieval time. Missing information is shown as unavailable.
        </p>
      </div>

      <section aria-label="Evidence overview" className="mt-4">
        {summary.status === 'loading' && !stats ? (
          <Skeleton className="h-28 w-full rounded-card" />
        ) : summary.status === 'error' ? (
          <ErrorState compact title="We could not load evidence statistics" description={summary.error ?? ''} onRetry={summary.reload} />
        ) : stats ? (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
              <SummaryFigure label="Total evidence" value={stats.total_evidence} />
              <SummaryFigure label="Source documents" value={stats.source_documents} />
              <SummaryFigure label="Organization linked" value={stats.organization_linked} />
              <SummaryFigure label="Notice linked" value={stats.notice_linked} />
              <SummaryFigure label="Related to findings" value={stats.discrepancy_linked} />
              <SummaryFigure
                label="Recently added"
                value={stats.recently_added}
                hint={`Last ${stats.recent_window_days} days`}
              />
            </div>
            <p className="mt-2 text-[11px] text-muted">{stats.notes.join(' ')}</p>
          </>
        ) : null}
      </section>

      <Card className="mt-4">
        <CardHeader title="Search evidence" description="Search names, source titles, identifiers, references and excerpts" />
        <CardContent>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
            <label className="block xl:col-span-2">
              <span className={labelClasses}>Search</span>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Organization, source, identifier, excerpt…"
                  className={`${fieldClasses} pl-9`}
                />
              </div>
            </label>
            <label className="block">
              <span className={labelClasses}>Evidence type</span>
              <select value={type} onChange={(event) => setType(event.target.value as '' | EvidenceType)} className={fieldClasses}>
                {TYPE_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Source type</span>
              <select value={sourceType} onChange={(event) => setSourceType(event.target.value)} className={fieldClasses}>
                {SOURCE_TYPE_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Organization</span>
              <select value={organizationId} onChange={(event) => setOrganizationId(event.target.value)} className={fieldClasses}>
                <option value="">All organizations</option>
                {(organizations.data?.items ?? []).map((organization) => (
                  <option key={organization.id} value={organization.id}>{organization.canonical_name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Procurement notice</span>
              <select value={noticeId} onChange={(event) => setNoticeId(event.target.value)} className={fieldClasses}>
                <option value="">All notices</option>
                {(notices.data?.items ?? []).map((notice) => (
                  <option key={notice.id} value={notice.id}>{notice.title}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>From date</span>
              <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className={fieldClasses} />
            </label>
            <label className="block">
              <span className={labelClasses}>To date</span>
              <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className={fieldClasses} />
            </label>
          </div>
          <label className="mt-3 flex w-fit items-center gap-2 text-[12.5px] text-ink">
            <input
              type="checkbox"
              checked={onlyFindings}
              onChange={(event) => setOnlyFindings(event.target.checked)}
              className="h-4 w-4 rounded border-line text-accent focus-visible:outline-accent"
            />
            Only evidence linked to a discrepancy
          </label>
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader
          title="Evidence results"
          description={
            evidence.status === 'error'
              ? 'Unavailable'
              : evidence.data
                ? `${formatCount(evidence.data.total)} matching item${evidence.data.total === 1 ? '' : 's'}`
                : 'Loading'
          }
          action={
            evidence.status === 'loading' ? <Badge tone="outline">Loading</Badge> : null
          }
        />
        <CardContent>
          {evidence.status === 'loading' && (evidence.data?.items.length ?? 0) === 0 ? (
            <Skeleton className="h-48 w-full rounded-card" />
          ) : evidence.status === 'error' ? (
            <ErrorState title="We could not load evidence" description={evidence.error ?? ''} onRetry={evidence.reload} />
          ) : (evidence.data?.items.length ?? 0) === 0 ? (
            <EmptyState
              icon={Inbox}
              title="No evidence matches these filters"
              description="Clear a filter or run detection to create explainable findings."
              actionLabel="Clear search"
              onAction={() => {
                setQuery('');
                setType('');
                setSourceType('');
                setOrganizationId('');
                setNoticeId('');
                setDateFrom('');
                setDateTo('');
                setOnlyFindings(false);
              }}
            />
          ) : (
            <>
              <ul className="divide-y divide-line">
                {(evidence.data?.items ?? []).map((item) => (
                  <EvidenceCard key={item.id} item={item} />
                ))}
              </ul>
              {evidence.data ? (
                <Pagination page={evidence.data.page} pages={evidence.data.pages} onPageChange={setPage} />
              ) : null}
            </>
          )}
        </CardContent>
      </Card>

      <p className="mt-3 flex items-center gap-1.5 text-[11px] text-muted">
        <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
        Source verification status is not tracked, so no verified badge is shown.
      </p>
    </div>
  );
}
