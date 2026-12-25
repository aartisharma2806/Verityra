import { useEffect, useState } from 'react';
import { Inbox, Search, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { useWorkspace } from '../../app/workspace';
import { formatCount, formatIsoDateTime } from '../../lib/format';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery, useDebouncedValue } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { detectDiscrepancies, getDiscrepancySummary, listDiscrepancies } from './api';
import {
  CATEGORY_LABELS,
  SEVERITY_LABELS,
  STATUS_LABELS,
  categoryLabel,
  severityTone,
  statusLabel,
  statusTone,
} from './labels';
import type { DetectionResponse, DiscrepancyStatus } from './types';

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  ...Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label })),
];

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-control border border-line bg-surface px-4 py-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</p>
      <p className="mt-1 text-[24px] font-semibold leading-7 text-ink">{formatCount(value)}</p>
    </div>
  );
}

export function DiscrepancyListPage() {
  const { canWriteData } = useWorkspace();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState<'' | DiscrepancyStatus>('');
  const [severity, setSeverity] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const [detecting, setDetecting] = useState(false);
  const [detection, setDetection] = useState<DetectionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const debouncedQuery = useDebouncedValue(query.trim(), 250);

  const summary = useApiQuery((signal) => getDiscrepancySummary(signal), []);
  const findings = useApiQuery(
    (signal) =>
      listDiscrepancies(
        {
          page,
          page_size: 20,
          q: debouncedQuery || undefined,
          category: category || undefined,
          status: status || undefined,
          severity: severity || undefined,
          date_from: dateFrom ? `${dateFrom}T00:00:00Z` : undefined,
          date_to: dateTo ? `${dateTo}T23:59:59Z` : undefined,
        },
        signal,
      ),
    [page, debouncedQuery, category, status, severity, dateFrom, dateTo],
  );

  useEffect(() => {
    setPage(1);
  }, [debouncedQuery, category, status, severity, dateFrom, dateTo]);

  async function runDetection() {
    setDetecting(true);
    setError(null);
    setDetection(null);
    try {
      const result = await detectDiscrepancies();
      setDetection(result);
      summary.reload();
      findings.reload();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Detection failed.');
    } finally {
      setDetecting(false);
    }
  }

  const counts = summary.data?.counts;
  const hasFilters = Boolean(query.trim() || category || status || severity || dateFrom || dateTo);
  function clearFilters() {
    setQuery('');
    setCategory('');
    setStatus('');
    setSeverity('');
    setDateFrom('');
    setDateTo('');
  }

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Discrepancy management
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Deterministic rules compare stored values across sources. A finding is an explainable difference,
            not a claim of wrongdoing. Every review decision is recorded.
          </p>
        </div>
        {canWriteData ? (
          <Button onClick={runDetection} disabled={detecting} className="self-start">
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            {detecting ? 'Running detection…' : 'Run detection'}
          </Button>
        ) : null}
      </div>

      {error ? (
        <div role="alert" className="mt-3 rounded-card border border-line bg-discrepancy-soft px-3.5 py-2.5 text-[12.5px] text-ink">
          {error}
        </div>
      ) : null}

      {detection ? (
        <div className="mt-3 rounded-card border border-line bg-brand-tint/50 px-4 py-3 text-[12.5px] text-ink">
          <p className="font-semibold">Detection finished.</p>
          <p className="mt-0.5">
            Scanned {detection.scanned_organizations} organization(s) and {detection.scanned_notices} notice(s).
            Created {detection.created}, refreshed {detection.unchanged}, superseded {detection.superseded}.
          </p>
          <p className="mt-1 text-[11px] text-muted">{detection.notes.join(' ')}</p>
        </div>
      ) : null}

      <section aria-label="Discrepancy overview" className="mt-4">
        {summary.status === 'loading' && !counts ? (
          <Skeleton className="h-24 w-full rounded-card" />
        ) : summary.status === 'error' ? (
          <ErrorState compact title="We could not load discrepancy counts" description={summary.error ?? ''} onRetry={summary.reload} />
        ) : counts ? (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <Stat label="Total" value={counts.total} />
            <Stat label="Pending review" value={counts.pending} />
            <Stat label="Under investigation" value={counts.investigating} />
            <Stat label="Confirmed" value={counts.confirmed} />
            <Stat label="Resolved" value={counts.resolved} />
            <Stat label="Deferred" value={counts.deferred} />
          </div>
        ) : null}
      </section>

      <Card className="mt-4">
        <CardHeader title="Search and filter" description="Search by organization, notice reference, finding ID or field" />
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
                  placeholder="Organization, notice, finding ID…"
                  className={`${fieldClasses} pl-9`}
                />
              </div>
            </label>
            <label className="block">
              <span className={labelClasses}>Category</span>
              <select value={category} onChange={(event) => setCategory(event.target.value)} className={fieldClasses}>
                <option value="">All categories</option>
                {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Review status</span>
              <select value={status} onChange={(event) => setStatus(event.target.value as '' | DiscrepancyStatus)} className={fieldClasses}>
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>{option.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Severity</span>
              <select value={severity} onChange={(event) => setSeverity(event.target.value)} className={fieldClasses}>
                <option value="">All severities</option>
                {Object.entries(SEVERITY_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className={labelClasses}>Detected from</span>
              <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className={fieldClasses} />
            </label>
            <label className="block">
              <span className={labelClasses}>Detected to</span>
              <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className={fieldClasses} />
            </label>
          </div>
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader
          title="Findings"
          description={
            findings.status === 'error'
              ? 'Unavailable'
              : findings.data
                ? `${formatCount(findings.data.total)} finding${findings.data.total === 1 ? '' : 's'}`
                : 'Loading'
          }
        />
        <CardContent>
          {findings.status === 'loading' && (findings.data?.items.length ?? 0) === 0 ? (
            <Skeleton className="h-48 w-full rounded-card" />
          ) : findings.status === 'error' ? (
            <ErrorState title="We could not load findings" description={findings.error ?? ''} onRetry={findings.reload} />
          ) : (findings.data?.items.length ?? 0) === 0 ? (
            <EmptyState
              icon={Inbox}
              title={hasFilters ? 'No findings match these filters' : 'No findings yet'}
              description={
                hasFilters
                  ? 'Clear a filter to see stored findings, or run detection again.'
                  : 'Run detection to compare stored values. Source records need extracted field values to produce a comparison.'
              }
              actionLabel={hasFilters ? 'Clear filters' : canWriteData ? 'Run detection' : undefined}
              onAction={hasFilters ? clearFilters : canWriteData ? runDetection : undefined}
            />
          ) : (
            <>
              <ul className="divide-y divide-line">
                {(findings.data?.items ?? []).map((finding) => (
                  <li key={finding.id} className="py-4">
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge tone={statusTone(finding.status)}>{statusLabel(finding.status)}</Badge>
                          <Badge tone={severityTone(finding.severity)}>{SEVERITY_LABELS[finding.severity]} severity</Badge>
                          <Badge tone="outline">{categoryLabel(finding.category)}</Badge>
                        </div>
                        <Link
                          to={`/discrepancies/${finding.id}`}
                          className="mt-1.5 block break-words text-[13.5px] font-semibold text-accent-strong hover:text-brand"
                        >
                          {finding.summary}
                        </Link>
                        <p className="text-[11.5px] text-muted">
                          {finding.organization?.canonical_name ?? finding.notice?.title ?? 'Entity not available'}
                          {finding.notice?.reference_number ? ` · ${finding.notice.reference_number}` : ''}
                          {` · field ${finding.field_name.replace(/_/g, ' ')}`}
                        </p>
                      </div>
                      <div className="shrink-0 text-left text-[11px] text-muted sm:text-right">
                        <p>{finding.evidence_count} supporting source{finding.evidence_count === 1 ? '' : 's'}</p>
                        <p>Detected {formatIsoDateTime(finding.first_detected_at)}</p>
                        {finding.detection_count > 1 ? <p>Seen {finding.detection_count} times</p> : null}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
              {findings.data ? (
                <Pagination page={findings.data.page} pages={findings.data.pages} onPageChange={setPage} />
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
