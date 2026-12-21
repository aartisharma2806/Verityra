import type { BadgeTone } from '../../components/ui/Badge';
import type { ImportSeverity, MatchStatus, NoticeStatus, ProcurementSourceType } from './types';

export const NOTICE_STATUS_LABELS: Record<string, string> = {
  open: 'Open',
  closed: 'Closed',
  cancelled: 'Cancelled',
  awarded: 'Awarded',
};

export const NOTICE_STATUS_TONES: Record<string, BadgeTone> = {
  open: 'pending',
  closed: 'neutral',
  cancelled: 'outline',
  awarded: 'verified',
};

export const SOURCE_TYPE_LABELS: Record<ProcurementSourceType, string> = {
  manual: 'Manual',
  csv: 'CSV',
  portal: 'Portal',
  dataset: 'Dataset',
  other: 'Other',
};

export const MATCH_STATUS_LABELS: Record<MatchStatus, string> = {
  proposed: 'Proposed',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
};

export function noticeStatusLabel(value: NoticeStatus | null): string {
  if (!value) return 'Status not stated';
  return NOTICE_STATUS_LABELS[value] ?? value;
}

export function noticeStatusTone(value: NoticeStatus | null): BadgeTone {
  if (!value) return 'outline';
  return NOTICE_STATUS_TONES[value] ?? 'outline';
}

export function sourceTypeLabel(value: ProcurementSourceType): string {
  return SOURCE_TYPE_LABELS[value] ?? value;
}

export function severityTone(value: ImportSeverity): BadgeTone {
  if (value === 'error') return 'discrepancy';
  if (value === 'warning') return 'pending';
  return 'neutral';
}

export function formatMoney(value: number | null, currency: string | null): string {
  if (value === null) return 'Not stated';
  try {
    return new Intl.NumberFormat(undefined, {
      style: currency ? 'currency' : 'decimal',
      currency: currency ?? undefined,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${value}${currency ? ` ${currency}` : ''}`;
  }
}

export function formatDate(value: string | null): string {
  if (!value) return 'Not stated';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString();
}

export function formatDateTime(value: string | null): string {
  if (!value) return 'Not stated';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}
