import type { BadgeTone } from '../../components/ui/Badge';
import type {
  DiscrepancyAction,
  DiscrepancyCategory,
  DiscrepancySeverity,
  DiscrepancyStatus,
} from './types';

export const CATEGORY_LABELS: Record<DiscrepancyCategory, string> = {
  organization_name_inconsistency: 'Organization name inconsistency',
  organization_identifier_conflict: 'Registration identifier conflict',
  organization_address_inconsistency: 'Address inconsistency',
  organization_country_inconsistency: 'Country or jurisdiction inconsistency',
  organization_website_inconsistency: 'Website or domain inconsistency',
  procurement_field_change: 'Procurement notice field change',
};

export const STATUS_LABELS: Record<DiscrepancyStatus, string> = {
  pending: 'Pending review',
  investigating: 'Under investigation',
  confirmed: 'Confirmed inconsistency',
  rejected: 'Rejected',
  deferred: 'Deferred',
  resolved: 'Resolved',
};

export const STATUS_TONES: Record<DiscrepancyStatus, BadgeTone> = {
  pending: 'pending',
  investigating: 'accent',
  confirmed: 'discrepancy',
  rejected: 'outline',
  deferred: 'lavender',
  resolved: 'verified',
};

export const SEVERITY_LABELS: Record<DiscrepancySeverity, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
};

export const SEVERITY_TONES: Record<DiscrepancySeverity, BadgeTone> = {
  low: 'outline',
  medium: 'pending',
  high: 'discrepancy',
};

export const ACTION_LABELS: Record<Exclude<DiscrepancyAction, 'note'>, string> = {
  investigate: 'Start investigation',
  confirm: 'Confirm finding',
  reject: 'Reject finding',
  defer: 'Defer finding',
  resolve: 'Resolve finding',
};

export const ACTION_EFFECTS: Record<Exclude<DiscrepancyAction, 'note'>, string> = {
  investigate: 'The finding moves to Under investigation. Previous decisions stay in the history.',
  confirm: 'The finding moves to Confirmed inconsistency. This is an analyst decision, not proof of misconduct.',
  reject: 'The finding moves to Rejected and stays in the record for audit.',
  defer: 'The finding moves to Deferred. It can be reviewed again later.',
  resolve: 'The finding moves to Resolved. The evidence stays available.',
};

export function categoryLabel(value: string): string {
  return CATEGORY_LABELS[value as DiscrepancyCategory] ?? value.replace(/_/g, ' ');
}

export function statusLabel(value: string): string {
  return STATUS_LABELS[value as DiscrepancyStatus] ?? value.replace(/_/g, ' ');
}

export function statusTone(value: string): BadgeTone {
  return STATUS_TONES[value as DiscrepancyStatus] ?? 'outline';
}

export function severityLabel(value: string): string {
  return SEVERITY_LABELS[value as DiscrepancySeverity] ?? value;
}

export function severityTone(value: string): BadgeTone {
  return SEVERITY_TONES[value as DiscrepancySeverity] ?? 'outline';
}

export function actionLabel(value: DiscrepancyAction): string {
  if (value === 'note') return 'Add note';
  return ACTION_LABELS[value];
}
