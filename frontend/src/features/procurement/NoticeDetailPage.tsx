import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { Check, X, Inbox } from 'lucide-react';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { useApiQuery } from '../organizations/hooks';
import { getNotice, getNoticeEvents, getNoticeVersions, reviewMatch } from './api';
import { formatDateTime, formatMoney, noticeStatusLabel, noticeStatusTone } from './labels';
import type { NoticeDetail, NoticeEvent, NoticeVersion } from './types';

export function NoticeDetailPage() {
  const { canReview } = useWorkspace();
  const { noticeId } = useParams();
  const id = noticeId ?? '';
  const [message, setMessage] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState<string | null>(null);

  const noticeQuery = useApiQuery<NoticeDetail>((signal) => getNotice(id, signal), [id]);
  const versionsQuery = useApiQuery<{ items: NoticeVersion[] }>((signal) => getNoticeVersions(id, signal).then((result) => ({ items: result.items })), [id]);
  const eventsQuery = useApiQuery<{ items: NoticeEvent[] }>((signal) => getNoticeEvents(id, { page: 1, page_size: 50 }, signal).then((result) => ({ items: result.items })), [id]);

  const notice = noticeQuery.data;

  async function handleReview(linkId: string, decision: 'confirm' | 'reject') {
    setReviewing(linkId);
    setMessage(null);
    try {
      await reviewMatch(id, linkId, { decision, review_notes: decision === 'confirm' ? 'Confirmed in UI' : 'Rejected in UI' });
      setMessage(`Match ${decision === 'confirm' ? 'confirmed' : 'rejected'}.`);
      noticeQuery.reload();
      eventsQuery.reload();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Review failed.');
    } finally {
      setReviewing(null);
    }
  }

  if (noticeQuery.status === 'loading' && !notice) {
    return <Skeleton className="h-64 w-full rounded-card" />;
  }
  if (noticeQuery.status === 'error' || !notice) {
    return <ErrorState title="We could not load this notice" description={noticeQuery.error ?? ''} onRetry={noticeQuery.reload} />;
  }

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[26px]">
            {notice.title}
          </h1>
          <p className="mt-1 text-[12.5px] text-muted">
            {notice.reference_number ? `${notice.reference_number} · ` : ''}
            {notice.source_name} · {notice.source_type}
          </p>
        </div>
        <Badge tone={noticeStatusTone(notice.notice_status)}>{noticeStatusLabel(notice.notice_status)}</Badge>
      </div>

      {message ? (
        <div className="mt-3 rounded-card border border-line bg-brand-tint/60 px-3.5 py-2.5 text-[12.5px] text-ink">{message}</div>
      ) : null}

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Notice details" />
          <CardContent>
            <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {[
                ['Issuing organization', notice.issuing_organization_name ?? 'Not stated'],
                ['Category', notice.category ?? 'Not stated'],
                ['Estimated value', formatMoney(notice.estimated_value, notice.currency)],
                ['Publication date', notice.publication_date ?? 'Not stated'],
                ['Submission deadline', notice.submission_deadline ? new Date(notice.submission_deadline).toLocaleString() : 'Not stated'],
                ['Location', notice.location ?? 'Not stated'],
                ['First seen', formatDateTime(notice.first_seen_at)],
                ['Last changed', notice.last_changed_at ? formatDateTime(notice.last_changed_at) : 'No recorded change'],
                ['Source URL', notice.source_url ?? 'Not stated'],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</dt>
                  <dd className="mt-0.5 break-words text-[13px] text-ink">{value}</dd>
                </div>
              ))}
            </dl>
            {notice.description ? (
              <div className="mt-4">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">Description</p>
                <p className="mt-1 whitespace-pre-wrap text-[13px] leading-6 text-ink">{notice.description}</p>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader title="Organization links" description="Proposed matches need review" />
          <CardContent>
            {notice.organization_links.length === 0 ? (
              <EmptyState icon={Inbox} title="No linked organizations" description="No organization match met the configured threshold." />
            ) : (
              <ul className="space-y-3">
                {notice.organization_links.map((link) => (
                  <li key={link.id} className="rounded-control border border-line p-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-[12.5px] font-semibold text-ink">{link.organization.canonical_name}</p>
                        <p className="text-[11px] text-muted">{link.role} · recorded as “{link.recorded_name}”</p>
                        <p className="text-[11px] text-muted">Method: {link.match_method} · score {link.match_score ?? 'n/a'}</p>
                      </div>
                      <Badge tone={link.match_status === 'confirmed' ? 'verified' : link.match_status === 'rejected' ? 'discrepancy' : 'pending'}>
                        {link.match_status}
                      </Badge>
                    </div>
                    {link.match_status === 'proposed' && canReview ? (
                      <div className="mt-2 flex gap-2">
                        <Button size="sm" disabled={reviewing === link.id} onClick={() => handleReview(link.id, 'confirm')}>
                          <Check className="h-3.5 w-3.5" aria-hidden="true" /> Confirm
                        </Button>
                        <Button size="sm" variant="secondary" disabled={reviewing === link.id} onClick={() => handleReview(link.id, 'reject')}>
                          <X className="h-3.5 w-3.5" aria-hidden="true" /> Reject
                        </Button>
                      </div>
                    ) : link.match_status === 'proposed' ? (
                      <p className="mt-2 text-[11px] leading-4 text-muted">
                        Match review requires the Reviewer or Admin role.
                      </p>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Field provenance" description="Source and retrieval time for each stored field" />
          <CardContent>
            {notice.field_provenance.length === 0 ? (
              <EmptyState icon={Inbox} title="No provenance" description="No fields were recorded." />
            ) : (
              <ul className="space-y-2">
                {notice.field_provenance.map((item) => (
                  <li key={item.field} className="border-b border-line pb-2 last:border-0">
                    <p className="text-[12px] font-semibold text-ink">{item.field}</p>
                    <p className="text-[11.5px] text-muted">
                      {item.value ?? 'Not stated'} · {item.source_name ?? 'Unknown source'} · {item.retrieved_at ? formatDateTime(item.retrieved_at) : 'No retrieval time'}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader title="Source versions" description={`${notice.version_count} recorded version${notice.version_count === 1 ? '' : 's'}`} />
          <CardContent>
            {versionsQuery.status === 'loading' ? (
              <Skeleton className="h-20 w-full rounded-card" />
            ) : (versionsQuery.data?.items.length ?? 0) === 0 ? (
              <EmptyState icon={Inbox} title="No versions" description="No source version was recorded." />
            ) : (
              <ul className="space-y-2">
                {(versionsQuery.data?.items ?? []).map((version: NoticeVersion) => (
                  <li key={version.id} className="border-b border-line pb-2 last:border-0">
                    <p className="text-[12px] font-semibold text-ink">{version.source_name} · {formatDateTime(version.retrieved_at)}</p>
                    <p className="text-[11.5px] text-muted">{version.change_summary ?? 'No change summary'}</p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Timeline" description="Recorded events for this notice" />
        <CardContent>
          {eventsQuery.status === 'loading' ? (
            <Skeleton className="h-20 w-full rounded-card" />
          ) : (eventsQuery.data?.items.length ?? 0) === 0 ? (
            <EmptyState icon={Inbox} title="No events" description="No events were recorded." />
          ) : (
            <ol className="space-y-2">
              {(eventsQuery.data?.items ?? []).map((event: NoticeEvent) => (
                <li key={event.id} className="border-b border-line pb-2 last:border-0">
                  <p className="text-[12px] font-semibold text-ink">{event.event_type} {event.field_name ? `· ${event.field_name}` : ''}</p>
                  <p className="text-[11.5px] text-muted">{event.message}</p>
                  <p className="text-[10.5px] text-muted">{formatDateTime(event.created_at)}</p>
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
