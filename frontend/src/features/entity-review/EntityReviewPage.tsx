import {
  ArrowUpRight,
  Check,
  CircleAlert,
  Clock3,
  GitCompareArrows,
  ListFilter,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { cn } from '../../lib/cn';
import { formatIsoDateTime } from '../../lib/format';
import { ApiError } from '../organizations/api';
import { useApiQuery } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { Pagination } from '../organizations/Pagination';
import type { Page } from '../organizations/types';
import {
  decideCandidate,
  generateCandidates,
  getCandidate,
  getCandidateStats,
  listCandidates,
} from './api';
import { ConfirmDecisionDialog } from './ConfirmDecisionDialog';
import {
  DECISION_PAST_LABELS,
  isReviewStatus,
  MIN_SCORE_OPTIONS,
  REVIEW_STATUS_LABELS,
  REVIEW_STATUS_OPTIONS,
  reviewStatusLabel,
  reviewStatusTone,
  signalStatusLabel,
  signalStatusTone,
  SORT_OPTIONS,
} from './labels';
import type {
  CandidateDetail,
  CandidateOrganization,
  CandidateStats,
  CandidateSummary,
  MatchSignal,
  ReviewDecision,
  ReviewStatus,
} from './types';

const PAGE_SIZE = 6;

type Message = { tone: 'success' | 'info' | 'error'; text: string };

function scoreText(score: number): string {
  return score.toFixed(0);
}

function errorText(caught: unknown): string {
  if (caught instanceof ApiError || caught instanceof Error) return caught.message;
  return 'The request did not complete.';
}

function SignalChip({ signal }: { signal: MatchSignal }) {
  return (
    <span
      className={cn(
        'inline-flex max-w-full items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-semibold leading-4',
        signal.conflict || signal.status === 'disagree'
          ? 'bg-discrepancy-soft text-ink'
          : signal.status === 'missing'
            ? 'border border-line bg-surface text-muted'
            : 'bg-brand-tint text-brand-soft',
      )}
    >
      {signal.conflict ? (
        <ShieldAlert className="h-3 w-3 shrink-0 text-discrepancy" aria-hidden="true" />
      ) : null}
      <span className="truncate">{signal.label}</span>
      {signal.status !== 'missing' && signal.value !== null ? (
        <span className="shrink-0 tabular-nums">
          {signal.key === 'name_similarity' ? `${scoreText(signal.value * 100)}%` : signalStatusLabel(signal.status)}
        </span>
      ) : (
        <span className="shrink-0">missing</span>
      )}
    </span>
  );
}

function CandidateRow({
  candidate,
  selected,
  onSelect,
}: {
  candidate: CandidateSummary;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
        className={cn(
          'w-full rounded-card border p-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent',
          selected
            ? 'border-accent bg-brand-tint/50 shadow-card'
            : 'border-line bg-surface hover:border-lavender hover:bg-brand-tint/25',
        )}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <p className="break-words text-[13.5px] font-semibold leading-5 text-ink">
              {candidate.organization_a.canonical_name}
            </p>
            <p className="my-0.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-muted">vs</p>
            <p className="break-words text-[13.5px] font-semibold leading-5 text-ink">
              {candidate.organization_b.canonical_name}
            </p>
            <p className="mt-1.5 flex flex-wrap items-center gap-x-1.5 text-[11.5px] leading-4 text-muted">
              <span>{candidate.organization_a.country}</span>
              <span aria-hidden="true">·</span>
              <span>{candidate.organization_b.country}</span>
            </p>
          </div>
          <div className="shrink-0 text-right">
            <p className="text-[24px] font-semibold leading-7 tracking-[-0.03em] text-ink tabular-nums">
              {scoreText(candidate.match_score)}
            </p>
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted">score</p>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <Badge tone={reviewStatusTone(candidate.review_status)}>
            {reviewStatusLabel(candidate.review_status)}
          </Badge>
          {candidate.identifier_conflict ? (
            <Badge tone="discrepancy">Identifier conflict</Badge>
          ) : null}
          {candidate.top_signals
            .filter((signal) => signal.status !== 'missing')
            .slice(0, 2)
            .map((signal) => (
              <SignalChip key={signal.key} signal={signal} />
            ))}
        </div>
      </button>
    </li>
  );
}

function StatCard({
  label,
  value,
  hint,
  active,
  onClick,
  tone = 'default',
}: {
  label: string;
  value: number;
  hint: string;
  active: boolean;
  onClick: () => void;
  tone?: 'default' | 'verified' | 'pending' | 'discrepancy' | 'lavender';
}) {
  const dotTone: Record<string, string> = {
    default: 'bg-brand',
    verified: 'bg-verified',
    pending: 'bg-pending',
    discrepancy: 'bg-discrepancy',
    lavender: 'bg-accent',
  };
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'rounded-card border p-4 text-left shadow-card transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent',
        active ? 'border-accent bg-brand-tint/60' : 'border-line bg-surface hover:border-lavender hover:bg-brand-tint/25',
      )}
    >
      <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
        <span aria-hidden="true" className={cn('h-1.5 w-1.5 rounded-full', dotTone[tone])} />
        {label}
      </span>
      <span className="mt-1.5 block text-[26px] font-semibold leading-8 tracking-[-0.03em] text-ink tabular-nums">
        {value}
      </span>
      <span className="block text-[11.5px] leading-4 text-muted">{hint}</span>
    </button>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-4" aria-hidden="true">
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-2">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="h-6 w-44" />
        </div>
        <Skeleton className="h-12 w-24" />
      </div>
      <Skeleton className="h-16 w-full" />
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <Skeleton className="h-48 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
      <Skeleton className="h-28 w-full" />
    </div>
  );
}

function ComparisonField({
  label,
  children,
  highlight = false,
}: {
  label: string;
  children: React.ReactNode;
  highlight?: boolean;
}) {
  return (
    <div
      className={cn(
        'min-w-0 rounded-control px-2 py-1.5',
        highlight ? 'border border-discrepancy/40 bg-discrepancy-soft' : '',
      )}
    >
      <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</dt>
      <dd className="mt-0.5 break-words text-[12.5px] font-medium leading-5 text-ink">{children}</dd>
    </div>
  );
}

function ComparisonColumn({
  label,
  organization,
  identifierConflict,
}: {
  label: string;
  organization: CandidateOrganization;
  identifierConflict: boolean;
}) {
  const missing = <span className="font-normal text-muted">Not recorded</span>;
  return (
    <div className="min-w-0 rounded-card border border-line bg-canvas/60 p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-muted">{label}</p>
          <p className="mt-1 break-words text-[14px] font-semibold leading-5 text-ink">
            {organization.canonical_name}
          </p>
        </div>
        <Link
          to={`/organizations/${organization.id}`}
          className="inline-flex shrink-0 items-center gap-1 rounded-control px-1.5 py-1 text-[11.5px] font-semibold text-accent-strong hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Profile
          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
        </Link>
      </div>

      <div className="mt-2 rounded-control border border-line bg-surface px-2.5 py-2">
        <p className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">Normalized name</p>
        <p className="mt-0.5 break-words font-mono text-[12px] leading-5 text-ink">
          {organization.normalized_name || '—'}
        </p>
      </div>

      <dl className="mt-2.5 grid grid-cols-1 gap-1 sm:grid-cols-2 md:grid-cols-1">
        <ComparisonField label="Registration identifier" highlight={identifierConflict && Boolean(organization.registration_identifier)}>
          {organization.registration_identifier ? (
            <span className="break-all font-mono text-[12px]">{organization.registration_identifier}</span>
          ) : (
            missing
          )}
        </ComparisonField>
        <ComparisonField label="Identifier type">{organization.identifier_type ?? missing}</ComparisonField>
        <ComparisonField label="Country">{organization.country}</ComparisonField>
        <ComparisonField label="Address">{organization.address ?? missing}</ComparisonField>
        <ComparisonField label="Sector">{organization.sector ?? missing}</ComparisonField>
        <ComparisonField label="Website">
          {organization.website ? <span className="break-all">{organization.website}</span> : missing}
        </ComparisonField>
        <div className="min-w-0 px-2 py-1.5">
          <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">Aliases</dt>
          <dd className="mt-1">
            {organization.aliases.length === 0 ? (
              <span className="text-[12.5px] font-normal text-muted">None recorded</span>
            ) : (
              <ul className="space-y-1.5">
                {organization.aliases.map((alias, index) => (
                  <li key={alias.id}>
                    <span className="block break-words text-[12.5px] font-medium leading-5 text-ink">
                      {alias.alias}
                    </span>
                    <span className="block break-words font-mono text-[11px] leading-4 text-muted">
                      {organization.normalized_aliases[index] ?? ''}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
      </dl>
    </div>
  );
}

function SignalRow({ signal }: { signal: MatchSignal }) {
  const percent = signal.value === null ? null : Math.round(Math.max(0, Math.min(1, signal.value)) * 100);
  return (
    <li
      className={cn(
        'rounded-control border px-3 py-2.5',
        signal.conflict ? 'border-discrepancy/40 bg-discrepancy-soft/60' : 'border-line bg-surface',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {signal.conflict ? (
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
          ) : null}
          <span className="text-[13px] font-semibold text-ink">{signal.label}</span>
          <Badge tone={signalStatusTone(signal.status)}>{signalStatusLabel(signal.status)}</Badge>
          <span className="text-[11px] text-muted">weight {signal.weight}</span>
        </div>
        <span className="shrink-0 text-[12px] font-semibold tabular-nums text-ink">
          {signal.status === 'missing'
            ? 'Not counted'
            : `${signal.contribution >= 0 ? '+' : ''}${signal.contribution.toFixed(1)} pts`}
        </span>
      </div>
      {percent !== null && signal.status !== 'missing' ? (
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-brand-tint" aria-hidden="true">
          <div
            className={cn('h-full rounded-full', signal.conflict ? 'bg-discrepancy' : 'bg-accent')}
            style={{ width: `${percent}%` }}
          />
        </div>
      ) : null}
      <p className="mt-1.5 break-words text-[12px] leading-5 text-muted">{signal.detail}</p>
    </li>
  );
}

function CandidateDetailPanel({
  candidateId,
  refreshKey,
  onDecide,
}: {
  candidateId: string;
  refreshKey: number;
  onDecide: (detail: CandidateDetail, decision: ReviewDecision) => void;
}) {
  const { canReview } = useWorkspace();
  const detail = useApiQuery<CandidateDetail>(
    (signal) => getCandidate(candidateId, signal),
    [candidateId, refreshKey],
  );

  if (detail.status === 'error') {
    return (
      <ErrorState
        compact
        title="We could not load this candidate"
        description={detail.error ?? 'The candidate request did not complete.'}
        onRetry={detail.reload}
      />
    );
  }

  const data = detail.data;
  if (!data) return <DetailSkeleton />;

  const identifierConflictDetail =
    data.conflicts.find((item) => item.key === 'identifier')?.detail ?? 'The registration identifiers differ.';
  const latestReview = data.review_history[0];
  const updating = detail.status === 'loading';

  return (
    <div className={cn('space-y-5 transition-opacity', updating ? 'opacity-70' : 'opacity-100')}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">Candidate review</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h2 className="text-[20px] font-semibold leading-7 tracking-[-0.02em] text-ink">
              Are these the same organization?
            </h2>
            <Badge tone={reviewStatusTone(data.review_status)}>
              {reviewStatusLabel(data.review_status)}
            </Badge>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-3 rounded-card border border-line bg-canvas px-3 py-2">
          <div className="text-right">
            <p className="text-[24px] font-semibold leading-7 tracking-[-0.03em] text-ink tabular-nums">
              {scoreText(data.match_score)}
              <span className="text-[13px] font-medium text-muted"> / 100</span>
            </p>
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted">Match score</p>
          </div>
        </div>
      </div>
      <p className="-mt-2 text-[11.5px] leading-4 text-muted">
        Transparent rule score from configurable weights. Not a calibrated probability.
      </p>

      {data.identifier_conflict ? (
        <div
          role="note"
          className="flex items-start gap-2.5 rounded-card border border-discrepancy/40 bg-discrepancy-soft px-3.5 py-3"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-discrepancy" aria-hidden="true" />
          <div className="min-w-0">
            <p className="text-[12.5px] font-semibold text-ink">Conflicting registration identifiers</p>
            <p className="mt-0.5 break-words text-[12px] leading-5 text-ink">{identifierConflictDetail}</p>
          </div>
        </div>
      ) : null}

      <section aria-label="Side-by-side organization comparison">
        <h3 className="text-[13px] font-semibold text-ink">Side-by-side comparison</h3>
        <div className="mt-2.5 grid grid-cols-1 gap-3 md:grid-cols-2">
          <ComparisonColumn
            label="Organization A"
            organization={data.organization_a}
            identifierConflict={data.identifier_conflict}
          />
          <ComparisonColumn
            label="Organization B"
            organization={data.organization_b}
            identifierConflict={data.identifier_conflict}
          />
        </div>
      </section>

      <section aria-label="Why this candidate was generated">
        <h3 className="text-[13px] font-semibold text-ink">Why this candidate was generated</h3>
        <div className="mt-2 rounded-card border border-line bg-canvas/60 px-3.5 py-3">
          <p className="break-words text-[12.5px] leading-5 text-ink">{data.match_explanation}</p>
          {data.blocking_reasons.length > 0 ? (
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
              <span className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">
                Shared blocking keys
              </span>
              {data.blocking_reasons.map((reason) => (
                <Badge key={reason} tone="neutral">
                  {reason}
                </Badge>
              ))}
            </div>
          ) : null}
        </div>
      </section>

      <section aria-label="Matching signals">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-[13px] font-semibold text-ink">Matching signals</h3>
          <span className="text-[11px] text-muted">
            Weights: name {data.weights.name}, identifier {data.weights.identifier}, country{' '}
            {data.weights.country}, address {data.weights.address}, sector {data.weights.sector}, website{' '}
            {data.weights.website}
          </span>
        </div>
        <ul className="mt-2.5 space-y-2">
          {data.signals.map((signal) => (
            <SignalRow key={signal.key} signal={signal} />
          ))}
        </ul>
        {data.identifier_conflict ? (
          <p className="mt-2 text-[11.5px] leading-4 text-muted">
            A conflicting registration identifier subtracts {data.identifier_conflict_penalty} points from the
            weighted score.
          </p>
        ) : null}
      </section>

      {(data.conflicts.length > 0 || data.missing.length > 0) && (
        <section aria-label="Conflicts and missing information" className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="rounded-card border border-line bg-surface px-3.5 py-3">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              <CircleAlert className="h-3.5 w-3.5 text-discrepancy" aria-hidden="true" />
              Conflicting information
            </p>
            {data.conflicts.length === 0 ? (
              <p className="mt-1.5 text-[12.5px] text-muted">No conflicting fields were found.</p>
            ) : (
              <ul className="mt-1.5 space-y-1.5">
                {data.conflicts.map((conflict) => (
                  <li key={conflict.key} className="text-[12.5px] leading-5 text-ink">
                    <span className="font-semibold">{conflict.label}:</span> {conflict.detail}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="rounded-card border border-line bg-surface px-3.5 py-3">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
              <ListFilter className="h-3.5 w-3.5" aria-hidden="true" />
              Missing information
            </p>
            {data.missing.length === 0 ? (
              <p className="mt-1.5 text-[12.5px] text-muted">No fields are missing on both records.</p>
            ) : (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {data.missing.map((item) => (
                  <Badge key={item} tone="outline">
                    {item}
                  </Badge>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      <section
        aria-label="Reviewer decision"
        className="rounded-card border border-line bg-canvas/60 px-3.5 py-3.5"
      >
        <h3 className="text-[13px] font-semibold text-ink">Reviewer decision</h3>
        {canReview && data.allowed_actions.length > 0 ? (
          <>
            <p className="mt-1 text-[12px] leading-5 text-muted">
              Your decision is recorded with your reviewer identity and time. Both organization records stay
              unchanged. Verityra never merges or deletes records automatically.
            </p>
            <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
              {data.allowed_actions.includes('accept') ? (
                <Button size="md" onClick={() => onDecide(data, 'accept')} className="w-full sm:w-auto">
                  <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  Accept match
                </Button>
              ) : null}
              {data.allowed_actions.includes('reject') ? (
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => onDecide(data, 'reject')}
                  className="w-full border-discrepancy/40 text-ink hover:bg-discrepancy-soft sm:w-auto"
                >
                  <X className="h-3.5 w-3.5 text-discrepancy" aria-hidden="true" />
                  Reject match
                </Button>
              ) : null}
              {data.allowed_actions.includes('defer') ? (
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => onDecide(data, 'defer')}
                  className="w-full sm:w-auto"
                >
                  <Clock3 className="h-3.5 w-3.5" aria-hidden="true" />
                  Defer
                </Button>
              ) : null}
            </div>
            <p className="mt-3 text-[11px] leading-4 text-muted">
              Your decision is recorded under your signed-in account and requires the Reviewer or Admin role.
            </p>
          </>
        ) : data.allowed_actions.length > 0 ? (
          <p className="mt-1 text-[12px] leading-5 text-muted">
            Review decisions require the Reviewer or Admin role. You can still read the comparison, signals and history.
          </p>
        ) : (
          <div className="mt-2 flex items-start gap-2.5">
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-verified-soft text-verified">
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <p className="text-[12.5px] font-semibold text-ink">
                {latestReview
                  ? `${DECISION_PAST_LABELS[latestReview.decision]} by ${latestReview.reviewer_name ?? 'a reviewer'} on ${formatIsoDateTime(latestReview.created_at)}`
                  : `Candidate is ${reviewStatusLabel(data.review_status).toLowerCase()}.`}
              </p>
              <p className="mt-0.5 text-[12px] leading-5 text-muted">
                This decision is final. Both organization records remain separate and unchanged.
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

      <section aria-label="Review history">
        <h3 className="text-[13px] font-semibold text-ink">Review history</h3>
        {data.review_history.length === 0 ? (
          <p className="mt-2 text-[12.5px] text-muted">No reviews recorded yet.</p>
        ) : (
          <ol className="mt-2.5 space-y-2">
            {data.review_history.map((review) => (
              <li
                key={review.id}
                className="rounded-control border border-line bg-surface px-3 py-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      tone={
                        review.decision === 'accept'
                          ? 'verified'
                          : review.decision === 'reject'
                            ? 'discrepancy'
                            : 'lavender'
                      }
                    >
                      {DECISION_PAST_LABELS[review.decision]}
                    </Badge>
                    <span className="text-[12.5px] font-semibold text-ink">
                      {review.reviewer_name ?? 'Reviewer'}
                    </span>
                  </div>
                  <span className="text-[11.5px] text-muted">{formatIsoDateTime(review.created_at)}</span>
                </div>
                {review.review_notes ? (
                  <p className="mt-1.5 break-words text-[12.5px] leading-5 text-ink">{review.review_notes}</p>
                ) : (
                  <p className="mt-1.5 text-[12px] italic text-muted">No notes added.</p>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}

export function EntityReviewPage() {
  const { canWriteData } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const [refreshKey, setRefreshKey] = useState(0);
  const [message, setMessage] = useState<Message | null>(null);
  const [generating, setGenerating] = useState(false);
  const [dialog, setDialog] = useState<{ decision: ReviewDecision; candidate: CandidateDetail } | null>(null);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const detailTopRef = useRef<HTMLDivElement>(null);

  const statusParam = searchParams.get('status') ?? '';
  const status: '' | ReviewStatus = isReviewStatus(statusParam) ? statusParam : '';
  const minScoreRaw = searchParams.get('min_score') ?? '';
  const minScore = MIN_SCORE_OPTIONS.some((option) => option.value !== '' && String(option.value) === minScoreRaw)
    ? Number(minScoreRaw)
    : '';
  const sortParam = SORT_OPTIONS.some((option) => option.value === searchParams.get('sort'))
    ? (searchParams.get('sort') as (typeof SORT_OPTIONS)[number]['value'])
    : 'score_desc';
  const rawPage = Number(searchParams.get('page') ?? '1');
  const page = Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1;
  const selectedId = searchParams.get('candidate') ?? '';

  const updateParams = (patch: Record<string, string | null>, resetPage = true) => {
    setSearchParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        Object.entries(patch).forEach(([key, value]) => {
          if (value === null || value === '') next.delete(key);
          else next.set(key, value);
        });
        if (resetPage) next.delete('page');
        return next;
      },
      { replace: true },
    );
  };

  const stats = useApiQuery<CandidateStats>((signal) => getCandidateStats(signal), [refreshKey]);
  const list = useApiQuery<Page<CandidateSummary>>(
    (signal) =>
      listCandidates(
        {
          page,
          page_size: PAGE_SIZE,
          status,
          min_score: minScore,
          sort: sortParam === 'created_desc' ? 'created_at' : 'score',
          order: sortParam === 'score_asc' ? 'asc' : 'desc',
        },
        signal,
      ),
    [page, status, minScore, sortParam, refreshKey],
  );

  // Auto-select the first candidate when nothing is selected yet.
  useEffect(() => {
    if (selectedId) return;
    const first = list.data?.items[0];
    if (first) updateParams({ candidate: first.id }, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [list.data, selectedId]);

  // Step back when filters shrink the page count.
  useEffect(() => {
    if (!list.data) return;
    if (list.data.pages > 0 && page > list.data.pages) {
      updateParams({ page: list.data.pages > 1 ? String(list.data.pages) : null }, false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [list.data, page]);

  const hasFilters = Boolean(status || minScore !== '' || sortParam !== 'score_desc');

  function resetFilters() {
    updateParams({ status: null, min_score: null, sort: null });
  }

  async function handleGenerate() {
    setGenerating(true);
    setMessage(null);
    try {
      const result = await generateCandidates();
      setRefreshKey((value) => value + 1);
      if (result.candidates_created > 0) {
        setMessage({
          tone: 'success',
          text: `Found ${result.candidates_created} new candidate ${result.candidates_created === 1 ? 'pair' : 'pairs'}. ${result.organizations_scanned} organizations were scanned and ${result.pairs_evaluated} plausible ${result.pairs_evaluated === 1 ? 'pair was' : 'pairs were'} compared.`,
        });
      } else {
        setMessage({
          tone: 'info',
          text: `No new candidates found. ${result.candidates_skipped_existing} existing ${result.candidates_skipped_existing === 1 ? 'candidate was' : 'candidates were'} kept unchanged. ${result.organizations_scanned} organizations were scanned and ${result.pairs_evaluated} plausible ${result.pairs_evaluated === 1 ? 'pair was' : 'pairs were'} compared.`,
        });
      }
    } catch (caught) {
      setMessage({ tone: 'error', text: errorText(caught) });
    } finally {
      setGenerating(false);
    }
  }

  function openDecision(detail: CandidateDetail, decision: ReviewDecision) {
    setDecisionError(null);
    setDialog({ decision, candidate: detail });
  }

  async function submitDecision(reviewNotes: string) {
    if (!dialog) return;
    setDecisionBusy(true);
    setDecisionError(null);
    const { decision, candidate } = dialog;
    try {
      await decideCandidate(candidate.id, decision, reviewNotes);
      setDialog(null);
      setRefreshKey((value) => value + 1);
      setMessage({
        tone: 'success',
        text:
          decision === 'accept'
            ? 'Candidate accepted by the demo reviewer. Both organization records remain separate and unchanged.'
            : decision === 'reject'
              ? 'Candidate rejected by the demo reviewer. The explanation and review history are kept.'
              : 'Candidate deferred by the demo reviewer. It stays open for later investigation.',
      });
    } catch (caught) {
      setDecisionError(errorText(caught));
    } finally {
      setDecisionBusy(false);
    }
  }

  const data = list.data;
  const total = data?.total ?? 0;
  const rangeStart = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const rangeEnd = data ? Math.min(page * PAGE_SIZE, total) : 0;
  const listUpdating = list.status === 'loading' && data !== null;
  const statsData = stats.data;

  const emptyDescription =
    status || minScore !== ''
      ? 'No candidate matches the current filters. Clear one or more filters to see all candidates.'
      : 'No candidate pairs exist yet. Run candidate generation to compare organizations that share name tokens, a name prefix or a registration identifier.';

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Entity Match Review
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Review potential duplicate organizations and see why each pair was suggested. Decisions are made
            by a human reviewer and never merge or delete records.
          </p>
        </div>
        {canWriteData ? (
          <Button size="md" onClick={handleGenerate} disabled={generating} className="w-full sm:w-auto">
            {generating ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {generating ? 'Finding candidates…' : 'Find candidates'}
          </Button>
        ) : null}
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        <StatCard
          label="Total candidates"
          value={statsData?.total ?? 0}
          hint="All candidate pairs"
          tone="default"
          active={!status}
          onClick={() => updateParams({ status: null })}
        />
        <StatCard
          label="Pending review"
          value={statsData?.pending ?? 0}
          hint="Waiting for a decision"
          tone="pending"
          active={status === 'pending'}
          onClick={() => updateParams({ status: 'pending' })}
        />
        <StatCard
          label="Accepted"
          value={statsData?.accepted ?? 0}
          hint="Matches confirmed by a reviewer"
          tone="verified"
          active={status === 'accepted'}
          onClick={() => updateParams({ status: 'accepted' })}
        />
        <StatCard
          label="Rejected"
          value={statsData?.rejected ?? 0}
          hint="Not the same organization"
          tone="discrepancy"
          active={status === 'rejected'}
          onClick={() => updateParams({ status: 'rejected' })}
        />
        <StatCard
          label="Deferred"
          value={statsData?.deferred ?? 0}
          hint="Kept open for later review"
          tone="lavender"
          active={status === 'deferred'}
          onClick={() => updateParams({ status: 'deferred' })}
        />
      </div>

      {message ? (
        <div
          role={message.tone === 'error' ? 'alert' : 'status'}
          className={cn(
            'mt-4 flex items-start justify-between gap-3 rounded-card border px-3.5 py-2.5 text-[12.5px] leading-5 text-ink',
            message.tone === 'error'
              ? 'border-discrepancy/40 bg-discrepancy-soft'
              : message.tone === 'success'
                ? 'border-verified/30 bg-verified-soft'
                : 'border-line bg-brand-tint/60',
          )}
        >
          <span className="flex min-w-0 items-start gap-2">
            {message.tone === 'error' ? (
              <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
            ) : (
              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-verified" aria-hidden="true" />
            )}
            <span className="break-words">{message.text}</span>
          </span>
          <button
            type="button"
            onClick={() => setMessage(null)}
            aria-label="Dismiss message"
            className="flex h-6 w-6 shrink-0 items-center justify-center rounded-control text-muted hover:bg-surface hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      <Card className="mt-4">
        <CardContent className="p-4 sm:p-5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_auto] lg:items-end">
            <label className="block min-w-0">
              <span className={labelClasses}>Review status</span>
              <select
                value={status}
                onChange={(event) => updateParams({ status: event.target.value || null })}
                className={fieldClasses}
              >
                {REVIEW_STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block min-w-0">
              <span className={labelClasses}>Minimum score</span>
              <select
                value={minScore === '' ? '' : String(minScore)}
                onChange={(event) => updateParams({ min_score: event.target.value || null })}
                className={fieldClasses}
              >
                {MIN_SCORE_OPTIONS.map((option) => (
                  <option key={option.value === '' ? 'any' : option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="block min-w-0">
              <span className={labelClasses}>Sort</span>
              <select
                value={sortParam}
                onChange={(event) =>
                  updateParams({ sort: event.target.value === 'score_desc' ? null : event.target.value })
                }
                className={fieldClasses}
              >
                {SORT_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <Button
              variant="ghost"
              size="md"
              onClick={resetFilters}
              disabled={!hasFilters}
              className="w-full border border-line sm:col-span-2 lg:col-span-1 lg:w-auto"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset filters
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="mt-4 grid grid-cols-1 items-start gap-5 xl:grid-cols-12">
        <div className="min-w-0 xl:col-span-5">
          <div ref={detailTopRef} className="scroll-mt-24" />
          {list.status === 'error' ? (
            <ErrorState
              compact
              title="We could not load candidates"
              description={list.error ?? 'The candidate request did not complete.'}
              onRetry={list.reload}
            />
          ) : list.status === 'loading' && data === null ? (
            <div className="space-y-2.5" role="status">
              <span className="sr-only">Loading candidates…</span>
              {[0, 1, 2].map((item) => (
                <div key={item} className="rounded-card border border-line bg-surface p-4 shadow-card" aria-hidden="true">
                  <div className="flex justify-between gap-3">
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-2/3" />
                      <Skeleton className="h-3 w-8" />
                      <Skeleton className="h-4 w-1/2" />
                    </div>
                    <Skeleton className="h-10 w-12" />
                  </div>
                  <div className="mt-3 flex gap-1.5">
                    <Skeleton className="h-5 w-20" />
                    <Skeleton className="h-5 w-24" />
                  </div>
                </div>
              ))}
            </div>
          ) : data && data.items.length === 0 ? (
            <EmptyState
              compact
              icon={GitCompareArrows}
              title="No candidates to review"
              description={emptyDescription}
              actionLabel={hasFilters ? 'Clear filters' : canWriteData && !generating ? 'Find candidates' : undefined}
              onAction={hasFilters ? resetFilters : canWriteData ? handleGenerate : undefined}
            />
          ) : data ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-[12.5px] text-muted" role="status">
                  Showing <span className="font-semibold text-ink">{rangeStart}–{rangeEnd}</span> of{' '}
                  <span className="font-semibold text-ink">{total}</span>{' '}
                  {total === 1 ? 'candidate' : 'candidates'}
                  {status ? ` · ${REVIEW_STATUS_LABELS[status]}` : ''}
                </p>
                {listUpdating ? (
                  <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Updating…
                  </span>
                ) : null}
              </div>
              <ul className={cn('mt-2.5 space-y-2.5 transition-opacity', listUpdating ? 'opacity-60' : 'opacity-100')}>
                {data.items.map((candidate) => (
                  <CandidateRow
                    key={candidate.id}
                    candidate={candidate}
                    selected={candidate.id === selectedId}
                    onSelect={() => {
                      updateParams({ candidate: candidate.id }, false);
                      if (window.innerWidth < 1280) {
                        detailTopRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
                      }
                    }}
                  />
                ))}
              </ul>
              <Pagination
                page={data.page}
                pages={data.pages}
                onPageChange={(nextPage) => updateParams({ page: nextPage > 1 ? String(nextPage) : null }, false)}
              />
            </>
          ) : null}
        </div>

        <div className="min-w-0 xl:col-span-7">
          <Card>
            <CardContent className="p-4 sm:p-5">
              {selectedId ? (
                <CandidateDetailPanel candidateId={selectedId} refreshKey={refreshKey} onDecide={openDecision} />
              ) : (
                <EmptyState
                  compact
                  icon={GitCompareArrows}
                  title="Select a candidate to review"
                  description="Choose a candidate pair from the list to see the side-by-side comparison, matching signals and review actions."
                />
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <ConfirmDecisionDialog
        open={dialog !== null}
        candidate={dialog?.candidate ?? null}
        decision={dialog?.decision ?? null}
        busy={decisionBusy}
        error={decisionError}
        onOpenChange={(open) => {
          if (!open) {
            setDialog(null);
            setDecisionError(null);
          }
        }}
        onConfirm={submitDecision}
      />
    </div>
  );
}
