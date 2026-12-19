import type { BadgeTone } from '../../components/ui/Badge';
import type { ReviewDecision, ReviewStatus, SignalStatus } from './types';

export const REVIEW_STATUS_LABELS: Record<ReviewStatus, string> = {
  pending: 'Pending review',
  accepted: 'Accepted',
  rejected: 'Rejected',
  deferred: 'Deferred',
};

export const REVIEW_STATUS_TONES: Record<ReviewStatus, BadgeTone> = {
  pending: 'pending',
  accepted: 'verified',
  rejected: 'discrepancy',
  deferred: 'lavender',
};

export const REVIEW_STATUS_OPTIONS: { value: '' | ReviewStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'pending', label: REVIEW_STATUS_LABELS.pending },
  { value: 'accepted', label: REVIEW_STATUS_LABELS.accepted },
  { value: 'rejected', label: REVIEW_STATUS_LABELS.rejected },
  { value: 'deferred', label: REVIEW_STATUS_LABELS.deferred },
];

export const DECISION_LABELS: Record<ReviewDecision, string> = {
  accept: 'Accept match',
  reject: 'Reject match',
  defer: 'Defer',
};

export const DECISION_PAST_LABELS: Record<ReviewDecision, string> = {
  accept: 'Accepted',
  reject: 'Rejected',
  defer: 'Deferred',
};

export const SIGNAL_STATUS_LABELS: Record<SignalStatus, string> = {
  agree: 'Agrees',
  similar: 'Similar',
  partial: 'Partly similar',
  different: 'Different',
  disagree: 'Differs',
  conflict: 'Conflict',
  missing: 'Missing',
};

export const SIGNAL_STATUS_TONES: Record<SignalStatus, BadgeTone> = {
  agree: 'verified',
  similar: 'verified',
  partial: 'pending',
  different: 'pending',
  disagree: 'pending',
  conflict: 'discrepancy',
  missing: 'outline',
};

export function isReviewStatus(value: string): value is ReviewStatus {
  return value in REVIEW_STATUS_LABELS;
}

export function reviewStatusLabel(value: string): string {
  return isReviewStatus(value) ? REVIEW_STATUS_LABELS[value] : value.replace(/_/g, ' ');
}

export function reviewStatusTone(value: string): BadgeTone {
  return isReviewStatus(value) ? REVIEW_STATUS_TONES[value] : 'outline';
}

export function signalStatusLabel(value: string): string {
  return SIGNAL_STATUS_LABELS[value as SignalStatus] ?? value.replace(/_/g, ' ');
}

export function signalStatusTone(value: string): BadgeTone {
  return SIGNAL_STATUS_TONES[value as SignalStatus] ?? 'outline';
}

export const MIN_SCORE_OPTIONS: { value: number | ''; label: string }[] = [
  { value: '', label: 'Any score' },
  { value: 50, label: '50 or higher' },
  { value: 75, label: '75 or higher' },
  { value: 90, label: '90 or higher' },
];

export const SORT_OPTIONS: { value: 'score_desc' | 'score_asc' | 'created_desc'; label: string }[] = [
  { value: 'score_desc', label: 'Highest score first' },
  { value: 'score_asc', label: 'Lowest score first' },
  { value: 'created_desc', label: 'Newest first' },
];
