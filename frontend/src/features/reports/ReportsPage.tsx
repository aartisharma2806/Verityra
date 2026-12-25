import { useEffect, useState } from 'react';
import { Inbox, Plus, Search } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery, useDebouncedValue } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { listOrganizations } from '../organizations/api';
import { listNotices } from '../procurement/api';
import { listDiscrepancies } from '../discrepancies/api';
import { listEvidence } from '../evidence/api';
import { createReport, listReports } from './api';
import type { ReportItemType, ReportStatus, ReportSummary } from './types';

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'draft', label: 'Draft' },
  { value: 'in_review', label: 'In review' },
  { value: 'final', label: 'Final' },
];

const ITEM_TYPE_OPTIONS: { value: ReportItemType; label: string }[] = [
  { value: 'organization', label: 'Organization' },
  { value: 'procurement_notice', label: 'Procurement notice' },
  { value: 'evidence', label: 'Evidence' },
  { value: 'discrepancy', label: 'Discrepancy' },
];

interface DraftItem {
  item_type: ReportItemType;
  item_ref: string;
  note: string;
}

const EMPTY_ITEM: DraftItem = { item_type: 'organization', item_ref: '', note: '' };

export function ReportsPage() {
  const { canWriteData } = useWorkspace();
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [observations, setObservations] = useState('');
  const [findings, setFindings] = useState('');
  const [reportStatus, setReportStatus] = useState<ReportStatus>('draft');
  const [items, setItems] = useState<DraftItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const debouncedQuery = useDebouncedValue(query.trim(), 250);
  const hasFilters = Boolean(query.trim() || status);

  useEffect(() => {
    setPage(1);
  }, [debouncedQuery, status]);

  const reports = useApiQuery(
    (signal) =>
      listReports(
        {
          page,
          page_size: 20,
          q: debouncedQuery || undefined,
          status: status || undefined,
        },
        signal,
      ),
    [page, debouncedQuery, status],
  );

  const organizations = useApiQuery((signal) => listOrganizations({ page_size: 100 }, signal), []);
  const notices = useApiQuery((signal) => listNotices({ page_size: 100 }, signal), []);
  const discrepancies = useApiQuery((signal) => listDiscrepancies({ page_size: 100 }, signal), []);
  const evidence = useApiQuery((signal) => listEvidence({ page_size: 100 }, signal), []);

  function resetForm() {
    setTitle('');
    setDescription('');
    setObservations('');
    setFindings('');
    setReportStatus('draft');
    setItems([]);
    setError(null);
  }

  function addItem() {
    setItems((current) => [...current, { ...EMPTY_ITEM }]);
  }

  function updateItem(index: number, patch: Partial<DraftItem>) {
    setItems((current) =>
      current.map((item, position) => (position === index ? { ...item, ...patch } : item)),
    );
  }

  function removeItem(index: number) {
    setItems((current) => current.filter((_, position) => position !== index));
  }

  async function handleCreate() {
    if (!title.trim()) {
      setError('A report title is required.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const cleanedItems = items
        .filter((item) => item.item_ref.trim())
        .map((item) => ({
          item_type: item.item_type,
          item_ref: item.item_ref.trim(),
          note: item.note.trim() || null,
        }));
      const report = await createReport({
        title: title.trim(),
        description: description.trim() || null,
        analyst_observations: observations.trim() || null,
        findings: findings.trim() || null,
        status: reportStatus,
        items: cleanedItems,
      });
      resetForm();
      setShowCreate(false);
      navigate(`/reports/${report.id}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The report could not be created.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Research reports
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Build traceable reports from organizations, notices, evidence and findings. Every selected item keeps a
            source-linked snapshot. Export a print-friendly copy at any time.
          </p>
        </div>
        {canWriteData ? (
          <Button onClick={() => setShowCreate((value) => !value)} className="self-start">
            <Plus className="h-4 w-4" aria-hidden="true" />
            {showCreate ? 'Close form' : 'New report'}
          </Button>
        ) : null}
      </div>

      {showCreate && canWriteData ? (
        <Card className="mt-4">
          <CardHeader
            title="Create a research report"
            description="Analyst text is separate from stored source facts. Selected items keep a snapshot."
          />
          <CardContent className="space-y-3">
            <label className="block">
              <span className={labelClasses}>Title</span>
              <input
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                className={fieldClasses}
                placeholder="Report title"
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Description</span>
              <textarea
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                rows={2}
                className={fieldClasses}
                placeholder="Scope and purpose of the report"
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Analyst observations</span>
              <textarea
                value={observations}
                onChange={(event) => setObservations(event.target.value)}
                rows={3}
                className={fieldClasses}
                placeholder="What you observed while reviewing the material"
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Findings</span>
              <textarea
                value={findings}
                onChange={(event) => setFindings(event.target.value)}
                rows={3}
                className={fieldClasses}
                placeholder="Analyst-confirmed findings, separate from system comparisons"
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Status</span>
              <select
                value={reportStatus}
                onChange={(event) => setReportStatus(event.target.value as ReportStatus)}
                className={fieldClasses}
              >
                <option value="draft">Draft</option>
                <option value="in_review">In review</option>
                <option value="final">Final</option>
              </select>
            </label>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
                  Selected items
                </span>
                <Button variant="secondary" size="sm" onClick={addItem}>
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add item
                </Button>
              </div>
              {items.length === 0 ? (
                <p className="text-[12px] text-muted">No items selected. A report can be created without items.</p>
              ) : (
                <ul className="space-y-3">
                  {items.map((item, index) => (
                    <li key={index} className="rounded-control border border-line p-3">
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                        <label className="block">
                          <span className={labelClasses}>Item type</span>
                          <select
                            value={item.item_type}
                            onChange={(event) =>
                              updateItem(index, { item_type: event.target.value as ReportItemType, item_ref: '' })
                            }
                            className={fieldClasses}
                          >
                            {ITEM_TYPE_OPTIONS.map((option) => (
                              <option key={option.value} value={option.value}>
                                {option.label}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="block md:col-span-2">
                          <span className={labelClasses}>Reference</span>
                          {item.item_type === 'organization' ? (
                            <select
                              value={item.item_ref}
                              onChange={(event) => updateItem(index, { item_ref: event.target.value })}
                              className={fieldClasses}
                            >
                              <option value="">Select an organization</option>
                              {(organizations.data?.items ?? []).map((organization) => (
                                <option key={organization.id} value={organization.id}>
                                  {organization.canonical_name}
                                </option>
                              ))}
                            </select>
                          ) : item.item_type === 'procurement_notice' ? (
                            <select
                              value={item.item_ref}
                              onChange={(event) => updateItem(index, { item_ref: event.target.value })}
                              className={fieldClasses}
                            >
                              <option value="">Select a notice</option>
                              {(notices.data?.items ?? []).map((notice) => (
                                <option key={notice.id} value={notice.id}>
                                  {notice.title}
                                </option>
                              ))}
                            </select>
                          ) : item.item_type === 'discrepancy' ? (
                            <select
                              value={item.item_ref}
                              onChange={(event) => updateItem(index, { item_ref: event.target.value })}
                              className={fieldClasses}
                            >
                              <option value="">Select a finding</option>
                              {(discrepancies.data?.items ?? []).map((finding) => (
                                <option key={finding.id} value={finding.id}>
                                  {finding.summary}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <select
                              value={item.item_ref}
                              onChange={(event) => updateItem(index, { item_ref: event.target.value })}
                              className={fieldClasses}
                            >
                              <option value="">Select evidence</option>
                              {(evidence.data?.items ?? []).map((entry) => (
                                <option key={entry.id} value={entry.id}>
                                  {entry.title}
                                </option>
                              ))}
                            </select>
                          )}
                        </label>
                        <label className="block md:col-span-3">
                          <span className={labelClasses}>Note</span>
                          <input
                            value={item.note}
                            onChange={(event) => updateItem(index, { note: event.target.value })}
                            className={fieldClasses}
                            placeholder="Why this item is included"
                          />
                        </label>
                      </div>
                      <div className="mt-2 flex justify-end">
                        <Button variant="ghost" size="sm" onClick={() => removeItem(index)}>
                          Remove
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {error ? (
              <p className="text-[12.5px] text-discrepancy" role="alert">
                {error}
              </p>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <Button onClick={handleCreate} disabled={saving}>
                {saving ? 'Creating…' : 'Create report'}
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  resetForm();
                  setShowCreate(false);
                }}
              >
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <Card className="mt-4">
        <CardHeader
          title="Reports"
          description={
            reports.status === 'error'
              ? 'Unavailable'
              : reports.data
                ? `${reports.data.total} report${reports.data.total === 1 ? '' : 's'}`
                : 'Loading'
          }
        />
        <CardContent>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <label className="block">
              <span className={labelClasses}>Search</span>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden="true" />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Title or description"
                  className={`${fieldClasses} pl-9`}
                />
              </div>
            </label>
            <label className="block">
              <span className={labelClasses}>Status</span>
              <select value={status} onChange={(event) => setStatus(event.target.value)} className={fieldClasses}>
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {reports.status === 'loading' && (reports.data?.items.length ?? 0) === 0 ? (
            <Skeleton className="mt-4 h-32 w-full rounded-card" />
          ) : reports.status === 'error' ? (
            <ErrorState title="We could not load reports" description={reports.error ?? ''} onRetry={reports.reload} />
          ) : (reports.data?.items.length ?? 0) === 0 ? (
            <EmptyState
              icon={Inbox}
              title={hasFilters ? 'No reports match these filters' : 'No reports yet'}
              description={
                hasFilters
                  ? 'Clear a filter to see saved reports.'
                  : 'Create a report to capture findings and source references.'
              }
              actionLabel={hasFilters ? 'Clear filters' : canWriteData ? 'New report' : undefined}
              onAction={
                hasFilters
                  ? () => {
                      setQuery('');
                      setStatus('');
                    }
                  : canWriteData
                    ? () => setShowCreate(true)
                    : undefined
              }
            />
          ) : (
            <>
              <ul className="mt-4 divide-y divide-line">
                {(reports.data?.items ?? []).map((report: ReportSummary) => (
                  <li key={report.id} className="py-3">
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <Link
                          to={`/reports/${report.id}`}
                          className="block break-words text-[13.5px] font-semibold text-accent-strong hover:text-brand"
                        >
                          {report.title}
                        </Link>
                        <p className="text-[11.5px] text-muted">
                          {report.description ?? 'No description'} · {report.item_count} item{report.item_count === 1 ? '' : 's'}
                        </p>
                      </div>
                      <div className="shrink-0 text-right text-[11px] text-muted">
                        <Badge tone={report.status === 'final' ? 'verified' : report.status === 'in_review' ? 'accent' : 'outline'}>
                          {report.status.replace(/_/g, ' ')}
                        </Badge>
                        <p className="mt-1">Updated {new Date(report.updated_at).toLocaleDateString()}</p>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
              {reports.data ? (
                <Pagination page={reports.data.page} pages={reports.data.pages} onPageChange={setPage} />
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
