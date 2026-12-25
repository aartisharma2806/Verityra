import { useState } from 'react';
import { ArrowLeft, Download, FileText, Pencil } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { ErrorState, Skeleton } from '../../components/ui/States';
import { useWorkspace } from '../../app/workspace';
import { useApiQuery } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { exportReport, getReport, updateReport } from './api';
import type { ReportDetail, ReportStatus } from './types';

export function ReportDetailPage() {
  const { canWriteData } = useWorkspace();
  const { reportId } = useParams();
  const id = reportId ?? '';
  const query = useApiQuery<ReportDetail>((signal) => getReport(id, signal), [id]);
  const [status, setStatus] = useState<ReportStatus | null>(null);
  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editDescription, setEditDescription] = useState('');
  const [editObservations, setEditObservations] = useState('');
  const [editFindings, setEditFindings] = useState('');
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const report = query.data;

  function startEditing() {
    if (!report) return;
    setEditTitle(report.title);
    setEditDescription(report.description ?? '');
    setEditObservations(report.analyst_observations ?? '');
    setEditFindings(report.findings ?? '');
    setError(null);
    setMessage(null);
    setEditing(true);
  }

  async function handleDetailsSave() {
    if (!report) return;
    if (!editTitle.trim()) {
      setError('A report title is required.');
      return;
    }
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await updateReport(report.id, {
        title: editTitle.trim(),
        description: editDescription.trim() || null,
        analyst_observations: editObservations.trim() || null,
        findings: editFindings.trim() || null,
      });
      setEditing(false);
      setMessage('Report details updated.');
      query.reload();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The update failed.');
    } finally {
      setSaving(false);
    }
  }

  async function handleStatusSave() {
    if (!status || !report) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await updateReport(report.id, { status });
      setMessage('Report status updated.');
      query.reload();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The update failed.');
    } finally {
      setSaving(false);
    }
  }

  async function handleExport() {
    if (!report) return;
    setExporting(true);
    setError(null);
    try {
      const result = await exportReport(report.id);
      const blob = new Blob([result.content], { type: result.media_type });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = result.file_name;
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      // Give the browser time to start the download before the blob URL is released.
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setMessage('Export downloaded.');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Export failed.');
    } finally {
      setExporting(false);
    }
  }

  if (query.status === 'loading' && !report) {
    return <Skeleton className="h-72 w-full rounded-card" />;
  }
  if (query.status === 'error' || !report) {
    return (
      <ErrorState
        title="We could not load this report"
        description={query.error ?? 'The report may not exist.'}
        onRetry={query.reload}
      />
    );
  }

  const currentStatus = status ?? report.status;

  return (
    <div className="min-w-0">
      <Link
        to="/reports"
        className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-accent-strong hover:text-brand"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to Research Reports
      </Link>

      <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={report.status === 'final' ? 'verified' : report.status === 'in_review' ? 'accent' : 'outline'}>
              {report.status.replace(/_/g, ' ')}
            </Badge>
            <Badge tone="outline">{report.items.length} item{report.items.length === 1 ? '' : 's'}</Badge>
          </div>
          <h1 className="mt-2 break-words text-[24px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[26px]">
            {report.title}
          </h1>
          <p className="mt-1 text-[12px] text-muted">
            Created by {report.created_by_name ?? 'Unknown reviewer'} · {new Date(report.created_at).toLocaleString()} ·
            updated {new Date(report.updated_at).toLocaleString()}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 self-start">
          {canWriteData ? (
            <Button variant="secondary" size="sm" onClick={() => (editing ? setEditing(false) : startEditing())}>
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
              {editing ? 'Close editor' : 'Edit details'}
            </Button>
          ) : null}
          <Button variant="secondary" size="sm" onClick={handleExport} disabled={exporting}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            {exporting ? 'Exporting…' : 'Export HTML'}
          </Button>
        </div>
      </div>

      {message ? (
        <div role="status" className="mt-3 rounded-card border border-line bg-verified-soft px-3.5 py-2.5 text-[12.5px] text-ink">
          {message}
        </div>
      ) : null}
      {error ? (
        <div role="alert" className="mt-3 rounded-card border border-line bg-discrepancy-soft px-3.5 py-2.5 text-[12.5px] text-ink">
          {error}
        </div>
      ) : null}

      {editing && canWriteData ? (
        <Card className="mt-4">
          <CardHeader
            title="Edit report details"
            description="Analyst text stays separate from stored source facts. Selected items keep their snapshots."
          />
          <CardContent className="space-y-3">
            <label className="block">
              <span className={labelClasses}>Title</span>
              <input
                value={editTitle}
                onChange={(event) => setEditTitle(event.target.value)}
                maxLength={300}
                className={fieldClasses}
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Description</span>
              <textarea
                value={editDescription}
                onChange={(event) => setEditDescription(event.target.value)}
                rows={2}
                className={fieldClasses}
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Analyst observations</span>
              <textarea
                value={editObservations}
                onChange={(event) => setEditObservations(event.target.value)}
                rows={3}
                className={fieldClasses}
              />
            </label>
            <label className="block">
              <span className={labelClasses}>Findings</span>
              <textarea
                value={editFindings}
                onChange={(event) => setEditFindings(event.target.value)}
                rows={3}
                className={fieldClasses}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={handleDetailsSave} disabled={saving}>
                {saving ? 'Saving…' : 'Save details'}
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setEditing(false)} disabled={saving}>
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          {report.description ? (
            <Card>
              <CardHeader title="Description" />
              <CardContent>
                <p className="whitespace-pre-wrap text-[13px] leading-6 text-ink">{report.description}</p>
              </CardContent>
            </Card>
          ) : null}

          {report.sections.map((section) => (
            <Card key={section.key}>
              <CardHeader title={section.title} description={section.note} />
              <CardContent>
                {section.kind === 'analyst_text' ? (
                  <div className="space-y-2">
                    {section.items.map((item, index) => (
                      <div key={index} className="text-[13px] leading-6 text-ink">
                        {Object.entries(item).map(([key, value]) => {
                          if (value === null || value === undefined) return null;
                          if (Array.isArray(value) && value.length === 0) return null;
                          const text = Array.isArray(value)
                            ? value.join(', ')
                            : typeof value === 'object'
                              ? null
                              : String(value);
                          if (!text || !text.trim()) return null;
                          return (
                            <p key={key} className="whitespace-pre-wrap">
                              {key === 'description' ? text : `${key.replace(/_/g, ' ')}: ${text}`}
                            </p>
                          );
                        })}
                      </div>
                    ))}
                  </div>
                ) : section.kind === 'selected_items' ? (
                  section.items.length === 0 ? (
                    <p className="text-[12px] text-muted">No items selected for this section.</p>
                  ) : (
                    <ul className="space-y-3">
                      {section.items.map((item, index) => (
                        <li key={index} className="rounded-control border border-line p-3">
                          <p className="text-[13px] font-semibold text-ink">{String(item.label ?? '')}</p>
                          {item.note ? (
                            <p className="mt-1 text-[11.5px] text-muted">{String(item.note)}</p>
                          ) : null}
                          {item.snapshot && typeof item.snapshot === 'object' ? (
                            <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-[11.5px] sm:grid-cols-2">
                              {Object.entries(item.snapshot as Record<string, unknown>)
                                .filter(([, value]) => value !== null && value !== undefined && typeof value !== 'object')
                                .slice(0, 12)
                                .map(([key, value]) => (
                                  <div key={key}>
                                    <dt className="text-muted">{key.replace(/_/g, ' ')}</dt>
                                    <dd className="break-words text-ink">{String(value)}</dd>
                                  </div>
                                ))}
                            </dl>
                          ) : null}
                          {(item.snapshot as { excerpt?: string | null } | undefined)?.excerpt ? (
                            <blockquote className="mt-2 border-l-2 border-lavender pl-2 text-[11.5px] leading-5 text-ink">
                              {String((item.snapshot as { excerpt?: string | null }).excerpt)}
                            </blockquote>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )
                ) : section.kind === 'source_references' ? (
                  section.source_references.length === 0 ? (
                    <p className="text-[12px] text-muted">No source references recorded.</p>
                  ) : (
                    <ul className="space-y-2">
                      {section.source_references.map((reference, index) => (
                        <li key={index} className="border-b border-line pb-2 last:border-0">
                          <p className="text-[12px] font-semibold text-ink">{reference.label}</p>
                          <p className="text-[11px] text-muted">
                            {reference.source_name ?? 'Source not recorded'} ·{' '}
                            {reference.source_url ? (
                              <a
                                href={reference.source_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-accent-strong hover:text-brand"
                              >
                                {reference.source_url}
                              </a>
                            ) : (
                              'No stored URL'
                            )}
                          </p>
                          <p className="text-[11px] text-muted">
                            Retrieved {reference.retrieved_at ? new Date(reference.retrieved_at).toLocaleString() : 'not recorded'}
                            {reference.value ? ` · value “${reference.value}”` : ''}
                          </p>
                        </li>
                      ))}
                    </ul>
                  )
                ) : section.kind === 'limitations' ? (
                  <ul className="list-disc pl-5 space-y-1 text-[12.5px] text-ink">
                    {section.items.map((item, index) => (
                      <li key={index}>{String(item.limitation ?? '')}</li>
                    ))}
                  </ul>
                ) : (
                  <pre className="whitespace-pre-wrap text-[11px] text-muted">
                    {JSON.stringify(section.items, null, 2)}
                  </pre>
                )}
              </CardContent>
            </Card>
          ))}

        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Report status" />
            <CardContent className="space-y-3">
              <label className="block">
                <span className={labelClasses}>Status</span>
                <select
                  value={currentStatus}
                  onChange={(event) => setStatus(event.target.value as ReportStatus)}
                  disabled={!canWriteData}
                  className={fieldClasses}
                >
                  <option value="draft">Draft</option>
                  <option value="in_review">In review</option>
                  <option value="final">Final</option>
                </select>
              </label>
              {canWriteData ? (
                <Button size="sm" onClick={handleStatusSave} disabled={saving || currentStatus === report.status}>
                  {saving ? 'Saving…' : 'Save status'}
                </Button>
              ) : (
                <p className="text-[11.5px] leading-5 text-muted">Report edits require the Admin or Analyst role.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader title="Items" description={`${report.items.length} selected`} />
            <CardContent>
              {report.items.length === 0 ? (
                <p className="text-[12px] text-muted">No items selected.</p>
              ) : (
                <ul className="space-y-2">
                  {report.items.map((item) => (
                    <li key={item.id} className="border-b border-line pb-2 last:border-0">
                      <p className="text-[12.5px] font-semibold text-ink">{item.label}</p>
                      <p className="text-[11px] text-muted">
                        {item.item_type.replace(/_/g, ' ')} · position {item.position + 1}
                      </p>
                      {item.note ? <p className="text-[11.5px] text-ink">{item.note}</p> : null}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <p className="flex items-start gap-2 text-[11px] leading-5 text-muted">
            <FileText className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Export produces a self-contained HTML file suitable for printing. No PDF library is configured.
          </p>
        </div>
      </div>
    </div>
  );
}
