import type { BadgeTone } from '../../components/ui/Badge';
import type { AliasType, OrganizationStatus, SourceType } from './types';

export const STATUS_LABELS: Record<OrganizationStatus, string> = {
  active: 'Active',
  under_review: 'Under review',
  inactive: 'Inactive',
};

export const STATUS_TONES: Record<OrganizationStatus, BadgeTone> = {
  active: 'neutral',
  under_review: 'pending',
  inactive: 'outline',
};

export const STATUS_OPTIONS: { value: '' | OrganizationStatus; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'active', label: STATUS_LABELS.active },
  { value: 'under_review', label: STATUS_LABELS.under_review },
  { value: 'inactive', label: STATUS_LABELS.inactive },
];

export const ALIAS_TYPE_LABELS: Record<AliasType, string> = {
  legal_name: 'Legal name',
  trading_name: 'Trading name',
  former_name: 'Former name',
  translation: 'Translation',
  abbreviation: 'Abbreviation',
  other: 'Other',
};

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  registry: 'Registry',
  procurement: 'Procurement',
  gazette: 'Gazette',
  award: 'Award',
  manual: 'Manual entry',
  other: 'Other',
};

export function isOrganizationStatus(value: string): value is OrganizationStatus {
  return value in STATUS_LABELS;
}

export function statusLabel(value: string): string {
  return isOrganizationStatus(value) ? STATUS_LABELS[value] : value.replace(/_/g, ' ');
}

export function statusTone(value: string): BadgeTone {
  return isOrganizationStatus(value) ? STATUS_TONES[value] : 'outline';
}

export function aliasTypeLabel(value: string): string {
  return ALIAS_TYPE_LABELS[value as AliasType] ?? value.replace(/_/g, ' ');
}

export function sourceTypeLabel(value: string): string {
  return SOURCE_TYPE_LABELS[value as SourceType] ?? value.replace(/_/g, ' ');
}

/** Shared input style for filter fields and search inputs. */
export const fieldClasses =
  'h-10 w-full rounded-control border border-line bg-surface px-3 text-[13px] text-ink placeholder:text-muted transition-colors hover:border-lavender focus:border-accent focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent';

export const labelClasses =
  'mb-1 block text-[11px] font-semibold uppercase tracking-[0.08em] text-muted';

/** Only allow http(s) links from API data in anchor tags. */
export function isSafeHttpUrl(value: string | null | undefined): value is string {
  return typeof value === 'string' && /^https?:\/\/[^\s]+$/i.test(value);
}
