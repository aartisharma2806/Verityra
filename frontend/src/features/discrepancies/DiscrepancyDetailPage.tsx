import { useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { ArrowLeft, FileWarning, Inbox, Link2, X } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { ErrorState, Skeleton } from '../../components/ui/States';
import { dialogContentClass, overlayClass } from '../../components/ui/overlays';
import { useWorkspace } from '../../app/workspace';
import { formatIsoDateTime } from '../../lib/format';
import { isSafeHttpUrl } from '../organizations/labels';
import { useApiQuery } from '../organizations/hooks';
import { actOnDiscrepancy, getDiscrepancy } from './api';
import {
  ACTION_EFFECTS,
  ACTION_LABELS,
  SEVERITY_LABELS,
  actionLabel,
  categoryLabel,
  severityTone,
  statusLabel,
  statusTone,
} from './labels';
import type { DiscrepancyAction, DiscrepancyDetail } from './types';

const CONSEQUENTIAL: Exclude<DiscrepancyAction, 'note'>[] = [
  'investigate',
  'confirm',
  'reject',
  'defer',
  'resolve',
];

function ValueCard({ side, evidence }: { side: 'a' | 'b'; evidence: DiscrepancyDetail['evidence'] }) {
  const items = evidence.filter((item) => item.side === side);
  return (
    <div className="min-w-0 rounded-control border border-line bg-surface p-4">
      <p className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted">
        Source {side.toUpperCase()}
      </p>
      {items.length === 0 ? (
        <p className="mt-2 text-[12px] text-muted">No stored evidence for this side. The value came from a stored change event.</p>
      ) : (
        <ul className={items.length > 1 ? 'mt-1 divide-y divide-line' : 'mt-1'}>
          {items.map((item) => (
            <li key={item.id} className="py-2.5 first:pt-0 last:pb-0">
              <p className="break-words text-[14px] font-semibold text-ink">{item.value_text}</p>
              <p className="mt-1 text-[11.5px] text-muted">{item.source_name}</p>
              <dl className="mt-1 space-y-0.5 text-[11px] text-muted">
                <div>
                  <dt className="inline">Document: </dt>
                  <dd className="inline">{item.source_document_title ?? 'Not linked'}</dd>
                </div>
                <div>
                  <dt className="inline">Identifier: </dt>
                  <dd className="inline">{item.source_identifier ?? 'Not stored'}</dd>
                </div>
                <div>
                  <dt className="inline">Retrieved: </dt>
                  <dd className="inline">{formatIsoDateTime(item.retrieved_at)}</dd>
                </div>
              </dl>
              {item.excerpt ? (
                <blockquote className="mt-1.5 line-clamp-4 border-l-2 border-lavender pl-2 text-[11.5px] leading-5 text-ink">
                  {item.excerpt}
                </blockquote>
              ) : (
                <p className="mt-1.5 text-[11px] italic text-muted">No excerpt stored.</p>
              )}
              {isSafeHttpUrl(item.source_url) ? (
                <a
                  href={item.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-1 inline-flex items-center gap-1 break-all text-[11px] font-semibold text-accent-strong hover:text-brand"
                >
                  <Link2 className="h-3 w-3" aria-hidden="true" /> Open stored source
                </a>
              ) : (
                <p className="mt-1 text-[11px] text-muted">No source URL is stored.</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function DiscrepancyDetailPage() {
  const { canReview } = useWorkspace();
  const { discrepancyId } = useParams();
  const id = discrepancyId ?? '';
  const query = useApiQuery<DiscrepancyDetail>((signal) => getDiscrepancy(id, signal), [id]);
  const [pendingAction, setPendingAction] = useState<Exclude<DiscrepancyAction, 'note'> | null>(null);
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const finding = query.data;

  async function submit(action: DiscrepancyAction) {
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      await actOnDiscrepancy(id, action, { review_notes: notes.trim() || null });
      setMessage(`${actionLabel(action)} recorded.`);
      setNotes('');
      setPendingAction(null);
      query.reload();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The review action failed.');
    } finally {
      setSaving(false);
    }
  }

  if (query.status === 'loading' && !finding) {
    return <Skeleton className="h-72 w-full rounded-card" />;
  }
  if (query.status === 'error' || !finding) {
    return (
      <ErrorState
        title="We could not load this finding"
        description={query.error ?? 'The finding may not exist.'}
        onRetry={query.reload}
      />
    );
  }

  return (
    <div className="min-w-0">
      <Link to="/discrepancies" className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-accent-strong hover:text-brand">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to Discrepancy Management
      </Link>

      <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={statusTone(finding.status)}>{statusLabel(finding.status)}</Badge>
            <Badge tone={severityTone(finding.severity)}>{SEVERITY_LABELS[finding.severity]} severity</Badge>
            <Badge tone="outline">{categoryLabel(finding.category)}</Badge>
          </div>
          <h1 className="mt-2 break-words text-[23px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[26px]">
            {finding.summary}
          </h1>
          <p className="mt-1 text-[12px] text-muted">
            Field {finding.field_name.replace(/_/g, ' ')} · first detected {formatIsoDateTime(finding.first_detected_at)}
            {finding.detection_count > 1 ? ` · seen ${finding.detection_count} times` : ''}
          </p>
        </div>
      </div>

      {finding.superseded_by ? (
        <div className="mt-3 rounded-card border border-line bg-pending-soft px-3.5 py-2.5 text-[12.5px] text-ink">
          This finding was superseded by a newer detection. It is kept for history. Review actions are closed.
        </div>
      ) : null}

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

      <Card className="mt-4">
        <CardHeader title="Side-by-side comparison" description="Values from stored source evidence" />
        <CardContent>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <ValueCard side="a" evidence={finding.evidence} />
            <ValueCard side="b" evidence={finding.evidence} />
          </div>
        </CardContent>
      </Card>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Card>
            <CardHeader title="Why this was detected" description={`Rule ${finding.rule_version}`} />
            <CardContent>
              <p className="text-[12.5px] leading-6 text-ink">{finding.detection_reason}</p>
              <p className="mt-3 border-t border-line pt-3 text-[11.5px] leading-5 text-muted">{finding.status_note}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader title="Review actions" description="Every action is recorded in the review history" />
            <CardContent>
              {canReview ? (
                <label className="block">
                  <span className="mb-1 block text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">Reviewer notes</span>
                  <textarea
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    rows={3}
                    maxLength={4000}
                    placeholder="Add the reason for your decision. Notes are stored with the action."
                    className="w-full rounded-control border border-line bg-surface px-3 py-2 text-[13px] text-ink placeholder:text-muted focus:border-accent focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                  />
                </label>
              ) : (
                <p className="text-[12px] leading-5 text-muted">
                  Review decisions require the Reviewer or Admin role. You can still read the comparison and history.
                </p>
              )}

              {!canReview || finding.superseded_by ? null : (
                <div className="mt-3 flex flex-wrap gap-2">
                  {CONSEQUENTIAL.filter((action) => finding.allowed_actions.includes(action)).map((action) => (
                    <Button
                      key={action}
                      size="sm"
                      variant={action === 'confirm' ? 'primary' : 'secondary'}
                      onClick={() => {
                        setPendingAction(action);
                        setError(null);
                      }}
                    >
                      {ACTION_LABELS[action]}
                    </Button>
                  ))}
                  {finding.allowed_actions.includes('note') ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={saving || notes.trim().length === 0}
                      onClick={() => submit('note')}
                    >
                      Add note only
                    </Button>
                  ) : null}
                </div>
              )}
              <p className="mt-3 text-[11px] leading-5 text-muted">
                Actions are recorded under your signed-in account and require the Reviewer or Admin role.
              </p>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="Affected entity" />
            <CardContent>
              <dl className="space-y-2.5 text-[12px]">
                <div>
                  <dt className="text-muted">Organization</dt>
                  <dd className="text-ink">
                    {finding.organization ? (
                      <Link to={`/organizations/${finding.organization.id}`} className="font-semibold text-accent-strong hover:text-brand">
                        {finding.organization.canonical_name}
                      </Link>
                    ) : (
                      'Not linked'
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted">Procurement notice</dt>
                  <dd className="text-ink">
                    {finding.notice ? (
                      <Link to={`/procurement/notices/${finding.notice.id}`} className="font-semibold text-accent-strong hover:text-brand">
                        {finding.notice.title}
                      </Link>
                    ) : (
                      'Not linked'
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted">Finding reference</dt>
                  <dd className="break-all font-mono text-[10.5px] text-muted">{finding.id}</dd>
                </div>
                <div>
                  <dt className="text-muted">Superseded</dt>
                  <dd className="text-ink">{finding.superseded_by_id ? 'Yes' : 'No'}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader title="Review history" description={`${finding.review_history.length} recorded action${finding.review_history.length === 1 ? '' : 's'}`} />
            <CardContent>
              {finding.review_history.length === 0 ? (
                <p className="flex items-start gap-2 text-[12px] text-muted">
                  <Inbox className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  No review action has been recorded.
                </p>
              ) : (
                <ol className="space-y-3">
                  {finding.review_history.map((review) => (
                    <li key={review.id} className="border-b border-line pb-3 last:border-0 last:pb-0">
                      <p className="text-[12px] font-semibold text-ink">
                        {actionLabel(review.decision)} · {statusLabel(review.to_status)}
                      </p>
                      <p className="text-[11px] text-muted">
                        {review.reviewer_name ?? 'Reviewer not named'} · {formatIsoDateTime(review.created_at)}
                      </p>
                      {review.review_notes ? (
                        <p className="mt-1 whitespace-pre-wrap break-words text-[11.5px] leading-5 text-ink">{review.review_notes}</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>

          <p className="flex items-start gap-2 text-[11px] leading-5 text-muted">
            <FileWarning className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Findings and evidence are never deleted. A rejected or resolved finding stays in the audit record.
          </p>
        </div>
      </div>

      <Dialog.Root open={pendingAction !== null} onOpenChange={(open) => (!open ? setPendingAction(null) : null)}>
        <Dialog.Portal>
          <Dialog.Overlay className={overlayClass} />
          <Dialog.Content className={`${dialogContentClass} left-1/2 top-1/2 w-[min(92vw,460px)] -translate-x-1/2 -translate-y-1/2 p-5`}>
            <div className="flex items-start justify-between gap-3">
              <Dialog.Title className="text-[16px] font-semibold leading-6 text-ink">
                {pendingAction ? ACTION_LABELS[pendingAction] : 'Confirm action'}
              </Dialog.Title>
              <Dialog.Close asChild>
                <button
                  type="button"
                  aria-label="Close dialog"
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted hover:bg-brand-tint hover:text-brand focus-visible:outline-accent"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </Dialog.Close>
            </div>
            <Dialog.Description className="mt-2 text-[12.5px] leading-5 text-muted">
              {pendingAction ? ACTION_EFFECTS[pendingAction] : ''}
            </Dialog.Description>
            {notes.trim() ? (
              <p className="mt-2 whitespace-pre-wrap break-words rounded-control bg-brand-tint/60 px-3 py-2 text-[12px] text-ink">
                Note: {notes.trim()}
              </p>
            ) : null}
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <Dialog.Close asChild>
                <Button variant="secondary" size="sm">Cancel</Button>
              </Dialog.Close>
              <Button
                size="sm"
                disabled={saving}
                onClick={() => {
                  if (pendingAction) void submit(pendingAction);
                }}
              >
                {saving ? 'Saving…' : 'Confirm action'}
              </Button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
