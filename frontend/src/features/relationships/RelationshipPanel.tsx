import {
  ArrowLeftRight,
  ArrowRight,
  Check,
  ExternalLink,
  FileSearch,
  Info,
  Plus,
  Send,
  ShieldAlert,
  X,
} from 'lucide-react';
import { useState } from 'react';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { cn } from '../../lib/cn';
import { formatIsoDateTime } from '../../lib/format';
import { useApiQuery } from '../organizations/hooks';
import { getRelationship } from './api';
import {
  AddEvidenceDialog,
  RelationshipActionDialog,
  isSafeRelationshipUrl,
} from './dialogs';
import {
  RELATIONSHIP_DECISION_LABELS,
  RELATIONSHIP_DECISION_TONES,
  relationshipStatusLabel,
  relationshipStatusTone,
  relationshipTypeLabel,
} from './labels';
import type { RelationshipDetail, RelationshipReviewDecision } from './types';

function PanelSkeleton() {
  return (
    <div className="space-y-4" aria-hidden="true">
      <div className="space-y-2">
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-6 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
      </div>
      <Skeleton className="h-16 w-full" />
      <div className="space-y-2">
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-28 w-full" />
      </div>
      <Skeleton className="h-24 w-full" />
    </div>
  );
}

function EvidenceCard({ evidence }: { evidence: RelationshipDetail['evidence'][number] }) {
  const safeUrl = isSafeRelationshipUrl(evidence.source_url) ? evidence.source_url : null;
  return (
    <li className="rounded-card border border-line bg-canvas/55 px-3.5 py-3">
      <p className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">
        Claim supported
      </p>
      <p className="mt-0.5 break-words text-[12.5px] font-semibold leading-5 text-ink">
        {evidence.claim_supported}
      </p>
      <blockquote className="mt-2 break-words rounded-control border-l-2 border-accent bg-surface px-3 py-2 text-[12.5px] leading-5 text-ink">
        “{evidence.evidence_excerpt}”
      </blockquote>
      <dl className="mt-2.5 grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
        <div className="min-w-0">
          <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">Source</dt>
          <dd className="mt-0.5 break-words text-[12px] font-medium leading-5 text-ink">
            {evidence.source_name}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">
            Source document
          </dt>
          <dd className="mt-0.5 break-words text-[12px] font-medium leading-5 text-ink">
            {evidence.source_document_title ?? (
              <span className="font-normal text-muted">Not recorded</span>
            )}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">
            Source record
          </dt>
          <dd className="mt-0.5 break-all font-mono text-[10.5px] leading-4 text-ink">
            {evidence.external_reference ? `${evidence.external_reference} · ` : ''}
            {evidence.source_record_id}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">
            Retrieved
          </dt>
          <dd className="mt-0.5 text-[12px] font-medium leading-5 text-ink">
            {evidence.retrieved_at ? formatIsoDateTime(evidence.retrieved_at) : 'Not recorded'}
          </dd>
        </div>
      </dl>
      <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] leading-4 text-muted">
        {safeUrl ? (
          <a
            href={safeUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Open source
            <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
          </a>
        ) : (
          <span>No source URL recorded</span>
        )}
        <span className="break-all">{evidence.source_url ?? ''}</span>
      </div>
    </li>
  );
}

export function RelationshipPanel({
  relationshipId,
  refreshKey,
  onChanged,
  onSelectNode,
  onClose,
}: {
  relationshipId: string;
  refreshKey: number;
  onChanged: (message: string) => void;
  onSelectNode: (nodeId: string) => void;
  onClose: () => void;
}) {
  const detail = useApiQuery<RelationshipDetail>(
    (signal) => getRelationship(relationshipId, signal),
    [relationshipId, refreshKey],
  );
  const { canWriteData, canReview } = useWorkspace();
  const [addOpen, setAddOpen] = useState(false);
  const [dialogAction, setDialogAction] = useState<RelationshipReviewDecision | null>(null);

  if (detail.status === 'error') {
    return (
      <ErrorState
        compact
        title="We could not load this relationship"
        description={detail.error ?? 'The relationship request did not complete.'}
        onRetry={detail.reload}
      />
    );
  }

  const data = detail.data;
  if (!data) return <PanelSkeleton />;

  const updating = detail.status === 'loading';
  const latestReview = data.review_history[0];
  const DirectionIcon = data.directed ? ArrowRight : ArrowLeftRight;
  const canVerify = data.evidence.length > 0;

  return (
    <div className={cn('space-y-4 transition-opacity', updating ? 'opacity-70' : 'opacity-100')}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
            Relationship evidence
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h2 className="break-words text-[18px] font-semibold leading-6 tracking-[-0.015em] text-ink">
              {relationshipTypeLabel(data.relationship_type)}
            </h2>
            <Badge tone={relationshipStatusTone(data.status)}>
              {relationshipStatusLabel(data.status)}
            </Badge>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close relationship details"
          className="-mr-1 -mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="rounded-card border border-line bg-canvas/60 px-3.5 py-3">
        <div className="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-2.5">
          <button
            type="button"
            onClick={() => onSelectNode(data.source_organization.id)}
            className="min-w-0 break-words text-left text-[12.5px] font-semibold leading-5 text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            {data.source_organization.canonical_name}
          </button>
          <span className="inline-flex shrink-0 items-center gap-1 self-start rounded-full border border-line bg-surface px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted sm:self-auto">
            <DirectionIcon className="h-3 w-3" aria-hidden="true" />
            {data.directed ? 'to' : 'and'}
          </span>
          <button
            type="button"
            onClick={() => onSelectNode(data.target_organization.id)}
            className="min-w-0 break-words text-left text-[12.5px] font-semibold leading-5 text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            {data.target_organization.canonical_name}
          </button>
        </div>
        <p className="mt-2 break-words text-[12.5px] leading-5 text-ink">{data.description}</p>
      </div>

      {data.type_caution ? (
        <div className="flex items-start gap-2.5 rounded-card border border-line bg-brand-tint/50 px-3 py-2.5 text-[11.5px] leading-5 text-ink">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent-strong" aria-hidden="true" />
          <p className="min-w-0">{data.type_caution}</p>
        </div>
      ) : null}

      {data.status === 'proposed' ? (
        <div className="flex items-start gap-2.5 rounded-card border border-pending/40 bg-pending-soft px-3 py-2.5 text-[11.5px] leading-5 text-ink">
          <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-pending" aria-hidden="true" />
          <p className="min-w-0">
            This link is proposed, not verified. Treat it as a lead and check the stored evidence.
          </p>
        </div>
      ) : null}

      <section aria-label="Supporting evidence">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h3 className="text-[13px] font-semibold text-ink">Supporting evidence</h3>
            <Badge tone="outline">{data.evidence.length}</Badge>
          </div>
          {data.status === 'proposed' && canWriteData ? (
            <Button variant="secondary" size="sm" onClick={() => setAddOpen(true)}>
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add evidence
            </Button>
          ) : null}
        </div>
        {data.evidence.length === 0 ? (
          <div className="mt-2 rounded-card border border-dashed border-pending/60 bg-pending-soft/50 px-3.5 py-4 text-center">
            <p className="text-[12.5px] font-semibold text-ink">No evidence attached</p>
            <p className="mt-1 text-[12px] leading-5 text-muted">
              A relationship cannot be verified without supporting evidence.
            </p>
          </div>
        ) : (
          <ul className="mt-2 space-y-2.5">
            {data.evidence.map((evidence) => (
              <EvidenceCard key={evidence.id} evidence={evidence} />
            ))}
          </ul>
        )}
      </section>

      <section
        aria-label="Relationship review decision"
        className="rounded-card border border-line bg-canvas/60 px-3.5 py-3.5"
      >
        <h3 className="text-[13px] font-semibold text-ink">Review decision</h3>
        {data.allowed_actions.length > 0 && (canReview || canWriteData) ? (
          <>
            <p className="mt-1 text-[12px] leading-5 text-muted">
              Analysts and Admins submit a link for review. Reviewers and Admins verify or reject it
              with stored evidence. A verified or rejected decision is final.
            </p>
            <div className="mt-3 flex flex-col gap-2">
              {canReview ? (
                <>
                  <Button
                    size="md"
                    onClick={() => setDialogAction('verify')}
                    disabled={!canVerify}
                    className="w-full"
                  >
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    Verify relationship
                  </Button>
                  {!canVerify ? (
                    <p className="text-[11px] leading-4 text-muted">
                      Add at least one stored evidence row before verifying.
                    </p>
                  ) : null}
                </>
              ) : null}
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {canWriteData ? (
                  <Button
                    variant="secondary"
                    size="md"
                    onClick={() => setDialogAction('submit_for_review')}
                    className="w-full"
                  >
                    <Send className="h-3.5 w-3.5" aria-hidden="true" />
                    Submit for review
                  </Button>
                ) : null}
                {canReview ? (
                  <Button
                    variant="secondary"
                    size="md"
                    onClick={() => setDialogAction('reject')}
                    className="w-full border-discrepancy/40 text-ink hover:bg-discrepancy-soft"
                  >
                    <X className="h-3.5 w-3.5 text-discrepancy" aria-hidden="true" />
                    Reject relationship
                  </Button>
                ) : null}
              </div>
            </div>
            <p className="mt-3 text-[11px] leading-4 text-muted">
              Actions are recorded under your signed-in account and follow your workspace role.
            </p>
          </>
        ) : (
          <div className="mt-2 flex items-start gap-2.5">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-verified-soft text-verified">
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="text-[12.5px] font-semibold text-ink">
                {latestReview
                  ? `${RELATIONSHIP_DECISION_LABELS[latestReview.decision]} by ${latestReview.reviewer_name ?? 'a reviewer'} on ${formatIsoDateTime(latestReview.created_at)}`
                  : `Relationship is ${relationshipStatusLabel(data.status).toLowerCase()}.`}
              </p>
              <p className="mt-0.5 text-[12px] leading-5 text-muted">
                This decision is final. Evidence and review history stay available.
              </p>
              {latestReview?.review_notes ? (
                <p className="mt-2 break-words rounded-control border border-line bg-surface px-3 py-2 text-[12.5px] leading-5 text-ink">
                  “{latestReview.review_notes}”
                </p>
              ) : null}
            </div>
          </div>
        )}
      </section>

      <section aria-label="Relationship review history">
        <h3 className="text-[13px] font-semibold text-ink">Review history</h3>
        {data.review_history.length === 0 ? (
          <p className="mt-2 text-[12.5px] text-muted">No review actions recorded yet.</p>
        ) : (
          <ol className="mt-2.5 space-y-2">
            {data.review_history.map((review) => (
              <li key={review.id} className="rounded-control border border-line bg-surface px-3 py-2.5">
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={RELATIONSHIP_DECISION_TONES[review.decision]}>
                      {RELATIONSHIP_DECISION_LABELS[review.decision]}
                    </Badge>
                    <span className="text-[12.5px] font-semibold text-ink">
                      {review.reviewer_name ?? 'Reviewer'}
                    </span>
                  </div>
                  <span className="text-[11.5px] text-muted">
                    {formatIsoDateTime(review.created_at)}
                  </span>
                </div>
                {review.review_notes ? (
                  <p className="mt-1.5 break-words text-[12.5px] leading-5 text-ink">
                    {review.review_notes}
                  </p>
                ) : (
                  <p className="mt-1.5 text-[12px] italic text-muted">No notes added.</p>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>

      <AddEvidenceDialog
        open={addOpen}
        onOpenChange={setAddOpen}
        relationship={data}
        onAdded={() =>
          onChanged('Evidence added to the relationship. The source record and excerpt are stored.')
        }
      />
      <RelationshipActionDialog
        open={dialogAction !== null}
        onOpenChange={(next) => {
          if (!next) setDialogAction(null);
        }}
        action={dialogAction}
        relationship={data}
        onDone={(message) => {
          setDialogAction(null);
          onChanged(message);
        }}
      />
    </div>
  );
}

export function RelationshipPanelEmpty({ icon = FileSearch }: { icon?: typeof FileSearch }) {
  const Icon = icon;
  return (
    <EmptyState
      compact
      icon={Icon}
      title="Select an organization or relationship"
      description="Click a node to see organization details and expand its connections. Click an edge to read the evidence behind a relationship."
    />
  );
}

