import { ArrowLeft, FileWarning, Link2 } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { ErrorState, Skeleton } from '../../components/ui/States';
import { formatIsoDate, formatIsoDateTime } from '../../lib/format';
import { useApiQuery } from '../organizations/hooks';
import { isSafeHttpUrl } from '../organizations/labels';
import { getEvidence } from './api';
import { EvidenceCard, SourceMetadata } from './EvidenceCard';
import { evidenceTypeLabel, evidenceTypeTone } from './labels';
import type { EvidenceDetail } from './types';

export function EvidenceDetailPage() {
  const { evidenceId } = useParams();
  const id = evidenceId ?? '';
  const query = useApiQuery<EvidenceDetail>((signal) => getEvidence(id, signal), [id]);
  const item = query.data;

  if (query.status === 'loading' && !item) {
    return <Skeleton className="h-72 w-full rounded-card" />;
  }
  if (query.status === 'error' || !item) {
    return (
      <ErrorState
        title="We could not load this evidence"
        description={query.error ?? 'The evidence item may not exist.'}
        onRetry={query.reload}
      />
    );
  }

  return (
    <div className="min-w-0">
      <Link to="/evidence" className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-accent-strong hover:text-brand">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to Evidence Explorer
      </Link>

      <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={evidenceTypeTone(item.evidence_type)}>{evidenceTypeLabel(item.evidence_type)}</Badge>
            {item.has_discrepancy ? <Badge tone="discrepancy">Related finding</Badge> : null}
          </div>
          <h1 className="mt-2 break-words text-[24px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[26px]">
            {item.title}
          </h1>
          <p className="mt-1 text-[12.5px] text-muted">
            {item.organization ? item.organization.canonical_name : 'No organization linked'}
            {item.notice ? ` · ${item.notice.title}` : ''}
          </p>
        </div>
        <p className="shrink-0 text-[11.5px] text-muted">Recorded {formatIsoDate(item.occurred_at ?? item.created_at)}</p>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Card>
            <CardHeader title="Original source content" description="Stored excerpt. Verityra does not rewrite it." />
            <CardContent>
              {item.content_available && item.original_content ? (
                <blockquote className="whitespace-pre-wrap break-words rounded-control border-l-4 border-accent bg-brand-tint/40 px-4 py-3 text-[13px] leading-6 text-ink">
                  {item.original_content}
                </blockquote>
              ) : (
                <p className="rounded-control border border-dashed border-lavender bg-brand-tint/30 px-3 py-3 text-[12.5px] leading-5 text-muted">
                  {item.content_unavailable_reason ?? 'No original content is stored for this evidence item.'}
                </p>
              )}
              {item.description ? (
                <p className="mt-3 text-[12.5px] leading-5 text-muted">{item.description}</p>
              ) : null}
              {item.provenance_note ? (
                <p className="mt-3 border-t border-line pt-3 text-[11.5px] leading-5 text-muted">{item.provenance_note}</p>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader title="Provenance" description="Stored metadata for this evidence item" />
            <CardContent>
              <SourceMetadata item={item} />
              <dl className="mt-3 grid grid-cols-1 gap-x-4 gap-y-1.5 border-t border-line pt-3 text-[11.5px] sm:grid-cols-2">
                <div>
                  <dt className="text-muted">Source identifier</dt>
                  <dd className="break-words text-ink">{item.source.external_reference ?? 'Not stored'}</dd>
                </div>
                <div>
                  <dt className="text-muted">Publication date</dt>
                  <dd className="text-ink">{item.source.publication_date ? formatIsoDate(item.source.publication_date) : 'Not recorded'}</dd>
                </div>
                <div>
                  <dt className="text-muted">Record created</dt>
                  <dd className="text-ink">{formatIsoDateTime(item.created_at)}</dd>
                </div>
                <div>
                  <dt className="text-muted">Evidence reference</dt>
                  <dd className="break-all font-mono text-[10.5px] text-muted">{item.id}</dd>
                </div>
              </dl>
              {item.missing_information.length > 0 ? (
                <div className="mt-3 rounded-control bg-pending-soft/70 px-3 py-2">
                  <p className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-ink">Unavailable information</p>
                  <ul className="mt-1 list-disc pl-4 text-[11.5px] leading-5 text-ink">
                    {item.missing_information.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {item.version_history.length > 0 ? (
            <Card>
              <CardHeader title="Version history" description="Stored observations for the linked notice" />
              <CardContent>
                <ol className="space-y-2">
                  {item.version_history.map((version) => (
                    <li key={version.id} className="border-b border-line pb-2 last:border-0">
                      <p className="text-[12px] font-semibold text-ink">
                        {version.source_name} · {formatIsoDateTime(version.retrieved_at)}
                      </p>
                      <p className="text-[11.5px] text-muted">{version.change_summary ?? 'No change summary recorded'}</p>
                      <p className="break-all font-mono text-[10px] text-muted">Hash {version.content_hash.slice(0, 16)}…</p>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>
          ) : null}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Related discrepancies" description="System comparisons that cite this evidence" />
            <CardContent>
              {item.related_discrepancies.length === 0 ? (
                <p className="text-[12px] text-muted">No discrepancy cites this evidence.</p>
              ) : (
                <ul className="space-y-2.5">
                  {item.related_discrepancies.map((finding) => (
                    <li key={finding.id} className="rounded-control border border-line p-3">
                      <Link
                        to={`/discrepancies/${finding.id}`}
                        className="flex items-start gap-1.5 text-[12.5px] font-semibold text-accent-strong hover:text-brand"
                      >
                        <FileWarning className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span className="break-words">{finding.summary}</span>
                      </Link>
                      <p className="mt-1 text-[11px] text-muted">
                        {finding.category.replace(/_/g, ' ')} · status {finding.status} · field {finding.field_name}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader title="Linked records" description="Organization and notice references" />
            <CardContent>
              <dl className="space-y-2.5 text-[12px]">
                <div>
                  <dt className="text-muted">Organization</dt>
                  <dd className="text-ink">
                    {item.organization ? (
                      <Link to={`/organizations/${item.organization.id}`} className="font-semibold text-accent-strong hover:text-brand">
                        {item.organization.canonical_name}
                      </Link>
                    ) : (
                      'Not linked'
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted">Procurement notice</dt>
                  <dd className="text-ink">
                    {item.notice ? (
                      <Link to={`/procurement/notices/${item.notice.id}`} className="font-semibold text-accent-strong hover:text-brand">
                        {item.notice.title}
                      </Link>
                    ) : (
                      'Not linked'
                    )}
                  </dd>
                </div>
                {item.notice?.reference_number ? (
                  <div>
                    <dt className="text-muted">Notice reference</dt>
                    <dd className="text-ink">{item.notice.reference_number}</dd>
                  </div>
                ) : null}
                {isSafeHttpUrl(item.source.source_url) ? (
                  <div>
                    <dt className="text-muted">Stored source URL</dt>
                    <dd>
                      <a href={item.source.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 break-all font-semibold text-accent-strong hover:text-brand">
                        <Link2 className="h-3 w-3" aria-hidden="true" /> Open source
                      </a>
                    </dd>
                  </div>
                ) : null}
              </dl>
            </CardContent>
          </Card>
        </div>
      </div>

      {item.related_evidence.length > 0 ? (
        <Card className="mt-4">
          <CardHeader title="Other linked evidence" description="Evidence for the same organization or notice" />
          <CardContent>
            <ul className="divide-y divide-line">
              {item.related_evidence.map((related) => (
                <EvidenceCard key={related.id} item={related} showExcerpt={false} />
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
