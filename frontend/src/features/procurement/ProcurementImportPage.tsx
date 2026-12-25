import { useRef, useState } from 'react';
import { Inbox } from 'lucide-react';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { getSourceCapabilities, importCsv, listImportErrors, listImportJobs, previewCsv } from './api';
import type { CsvPreviewResponse, ImportIssue, ImportJob, ImportResult } from './types';

function countDataRows(csvText: string): number {
  const lines = csvText.split(/\r?\n/).filter((line) => line.trim().length > 0);
  return Math.max(lines.length - 1, 0);
}

export function ProcurementImportPage() {
  const { canWriteData } = useWorkspace();
  const [sourceName, setSourceName] = useState('CSV source');
  const [fileName, setFileName] = useState<string | null>(null);
  const [csvText, setCsvText] = useState('');
  const [preview, setPreview] = useState<CsvPreviewResponse | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [jobsPage, setJobsPage] = useState(1);
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [jobErrors, setJobErrors] = useState<Record<string, ImportIssue[]>>({});
  const [jobErrorsLoading, setJobErrorsLoading] = useState<string | null>(null);
  const [jobErrorsError, setJobErrorsError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const sourcesQuery = useApiQuery((signal) => getSourceCapabilities(signal), []);
  const jobsQuery = useApiQuery((signal) => listImportJobs({ page: jobsPage, page_size: 10 }, signal), [result, jobsPage]);

  function handleFile(file: File) {
    const reader = new FileReader();
    reader.onload = () => {
      setCsvText(String(reader.result ?? ''));
      setFileName(file.name);
      setPreview(null);
      setResult(null);
      setError(null);
    };
    reader.onerror = () => setError('The file could not be read.');
    reader.readAsText(file);
  }

  async function handlePreview() {
    if (!csvText.trim()) {
      setError('Choose a CSV file first.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await previewCsv({ csv_text: csvText, source_name: sourceName, file_name: fileName });
      setPreview(response);
      setResult(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Preview failed.');
    } finally {
      setBusy(false);
    }
  }

  async function handleImport() {
    if (!csvText.trim()) {
      setError('Choose a CSV file first.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await importCsv({ csv_text: csvText, source_name: sourceName, file_name: fileName });
      setResult(response);
      setPreview(null);
      setJobsPage(1);
      jobsQuery.reload();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Import failed.');
    } finally {
      setBusy(false);
    }
  }

  async function toggleJobErrors(jobId: string) {
    if (expandedJobId === jobId) {
      setExpandedJobId(null);
      return;
    }
    setExpandedJobId(jobId);
    setJobErrorsError(null);
    if (jobErrors[jobId]) return;
    setJobErrorsLoading(jobId);
    try {
      const issues = await listImportErrors(jobId);
      setJobErrors((current) => ({ ...current, [jobId]: issues }));
    } catch (caught) {
      setJobErrorsError(caught instanceof Error ? caught.message : 'Import errors failed to load.');
    } finally {
      setJobErrorsLoading(null);
    }
  }

  return (
    <div className="min-w-0">
      <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
        Import and data sources
      </h1>
      <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
        Import CSV files you are permitted to use. Preview every row before writing. No live portal feed is connected.
      </p>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Data sources" />
          <CardContent>
            {sourcesQuery.status === 'loading' ? (
              <Skeleton className="h-24 w-full rounded-card" />
            ) : sourcesQuery.status === 'error' ? (
              <ErrorState title="We could not load source capabilities" description={sourcesQuery.error ?? ''} onRetry={sourcesQuery.reload} />
            ) : (
              <ul className="space-y-3">
                {(sourcesQuery.data?.items ?? []).map((source) => (
                  <li key={source.key} className="rounded-control border border-line p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-[12.5px] font-semibold text-ink">{source.name}</p>
                      <Badge tone={source.status === 'available' ? 'verified' : 'outline'}>{source.status}</Badge>
                    </div>
                    <p className="mt-1 text-[11.5px] text-muted">{source.description}</p>
                    <p className="mt-1 text-[10.5px] text-muted">Live sync: {source.live_sync ? 'Yes' : 'No'}</p>
                  </li>
                ))}
              </ul>
            )}
            {sourcesQuery.data ? (
              <p className="mt-3 text-[11px] text-muted">{sourcesQuery.data.monitoring_note}</p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader title="CSV import" />
          <CardContent className="space-y-3">
            <label className="block">
              <span className={labelClasses}>Source name</span>
              <input value={sourceName} onChange={(event) => setSourceName(event.target.value)} className={fieldClasses} />
            </label>
            <label className="block">
              <span className={labelClasses}>CSV file</span>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) handleFile(file);
                }}
                className={fieldClasses}
              />
            </label>
            {fileName ? <p className="text-[11.5px] text-muted">Loaded {fileName} ({countDataRows(csvText)} data rows)</p> : null}
            {error ? <p className="text-[12px] text-discrepancy" role="alert">{error}</p> : null}
            {canWriteData ? (
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" size="sm" onClick={handlePreview} disabled={busy || !csvText.trim()}>
                  Preview
                </Button>
                <Button size="sm" onClick={handleImport} disabled={busy || !csvText.trim()}>
                  Import
                </Button>
              </div>
            ) : (
              <p className="text-[11.5px] leading-5 text-muted">
                CSV preview and import require the Admin or Analyst role. You can still review import history below.
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {preview ? (
        <Card className="mt-4">
          <CardHeader title="Preview" description={`${preview.valid_rows} valid, ${preview.error_rows} errors, ${preview.warning_count} warnings`} />
          <CardContent>
            <p className="text-[12px] text-muted">
              {preview.new_notices} new, {preview.existing_notices} existing, {preview.duplicate_rows_in_file} duplicate rows in file.
            </p>
            {preview.missing_required_columns.length > 0 ? (
              <p className="mt-2 text-[12px] text-discrepancy" role="alert">
                Missing required columns: {preview.missing_required_columns.join(', ')}.
              </p>
            ) : null}
            {preview.issues.length > 0 ? (
              <ul className="mt-2 space-y-1">
                {preview.issues.map((issue, index) => (
                  <li
                    key={`${issue.row_number ?? 'file'}-${issue.field ?? 'general'}-${index}`}
                    className={`text-[11.5px] ${issue.severity === 'error' ? 'text-discrepancy' : 'text-pending'}`}
                  >
                    {issue.row_number ? `Row ${issue.row_number}: ` : ''}
                    {issue.message}
                  </li>
                ))}
              </ul>
            ) : null}
            <div className="mt-3 overflow-x-auto">
              <table className="min-w-full text-[11.5px]">
                <thead>
                  <tr className="text-left text-muted">
                    <th className="px-2 py-1">Row</th>
                    <th className="px-2 py-1">Title</th>
                    <th className="px-2 py-1">Action</th>
                    <th className="px-2 py-1">Issues</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.map((row) => (
                    <tr key={row.row_number} className="border-t border-line">
                      <td className="px-2 py-1">{row.row_number}</td>
                      <td className="px-2 py-1">{row.title ?? ''}</td>
                      <td className="px-2 py-1">{row.action}</td>
                      <td className="px-2 py-1">
                        {row.issues.map((issue, index) => (
                          <span key={index} className={`mr-1 inline-flex rounded px-1.5 py-0.5 text-[10px] ${issue.severity === 'error' ? 'bg-discrepancy-soft text-discrepancy' : 'bg-pending-soft text-pending'}`}>
                            {issue.message}
                          </span>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result ? (
        <Card className="mt-4">
          <CardHeader title="Import result" />
          <CardContent>
            <p className="text-[12.5px] text-ink">
              {result.created_notices} created, {result.updated_notices} updated, {result.unchanged_notices} unchanged, {result.error_rows} error rows, {result.warning_count} warnings.
            </p>
          </CardContent>
        </Card>
      ) : null}

      <Card className="mt-4">
        <CardHeader title="Recent import jobs" />
        <CardContent>
          {jobsQuery.status === 'loading' && (jobsQuery.data?.items.length ?? 0) === 0 ? (
            <Skeleton className="h-24 w-full rounded-card" />
          ) : jobsQuery.status === 'error' ? (
            <ErrorState title="We could not load import jobs" description={jobsQuery.error ?? ''} onRetry={jobsQuery.reload} />
          ) : (jobsQuery.data?.items.length ?? 0) === 0 ? (
            <EmptyState icon={Inbox} title="No import jobs" description="Import a CSV file to create the first job." />
          ) : (
            <>
              <ul className="divide-y divide-line">
                {(jobsQuery.data?.items ?? []).map((job: ImportJob) => (
                  <li key={job.id} className="py-2">
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                      <div className="min-w-0">
                        <p className="break-words text-[12.5px] font-semibold text-ink">{job.source_name} · {job.status}</p>
                        <p className="break-words text-[11px] text-muted">
                          {job.total_rows} rows · {job.created_count} created · {job.updated_count} updated · {job.unchanged_count} unchanged · {job.error_count} errors · {job.warning_count} warnings · {job.created_at}
                        </p>
                      </div>
                      {job.error_count > 0 ? (
                        <Button variant="secondary" size="sm" onClick={() => toggleJobErrors(job.id)} disabled={jobErrorsLoading === job.id}>
                          {expandedJobId === job.id ? 'Hide errors' : `Show ${job.error_count} errors`}
                        </Button>
                      ) : null}
                    </div>
                    {expandedJobId === job.id ? (
                      <div className="mt-2 rounded-control border border-line bg-canvas/60 p-2.5">
                        {jobErrorsError ? (
                          <p className="text-[11.5px] text-discrepancy" role="alert">{jobErrorsError}</p>
                        ) : jobErrorsLoading === job.id ? (
                          <p className="text-[11.5px] text-muted">Loading errors…</p>
                        ) : (jobErrors[job.id]?.length ?? 0) === 0 ? (
                          <p className="text-[11.5px] text-muted">No error or warning details were recorded for this job.</p>
                        ) : (
                          <ul className="space-y-1">
                            {(jobErrors[job.id] ?? []).map((issue, index) => (
                              <li key={index} className={`break-words text-[11.5px] ${issue.severity === 'error' ? 'text-discrepancy' : 'text-pending'}`}>
                                {issue.row_number ? `Row ${issue.row_number}: ` : ''}
                                {issue.field ? `${issue.field}: ` : ''}
                                {issue.message}
                                {issue.raw_value ? ` (value: ${issue.raw_value})` : ''}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ) : null}
                  </li>
                ))}
              </ul>
              {jobsQuery.data ? (
                <Pagination page={jobsQuery.data.page} pages={jobsQuery.data.pages} onPageChange={setJobsPage} />
              ) : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
