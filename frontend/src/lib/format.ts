const dateTimeFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
});

const dateFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});

export function formatDateTime(date: Date): string {
  return dateTimeFormatter.format(date);
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat('en-GB').format(value);
}

/** Format an ISO timestamp. Returns "Not recorded" for empty or invalid values. */
export function formatIsoDateTime(value: string | null | undefined): string {
  if (!value) return 'Not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Not recorded' : dateTimeFormatter.format(date);
}

/**
 * Format an ISO date or timestamp as a calendar day. Plain dates (YYYY-MM-DD)
 * are read as local dates so the day does not shift with the time zone.
 */
export function formatIsoDate(value: string | null | undefined): string {
  if (!value) return 'Not recorded';
  const plainDate = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const date = plainDate
    ? new Date(Number(plainDate[1]), Number(plainDate[2]) - 1, Number(plainDate[3]))
    : new Date(value);
  return Number.isNaN(date.getTime()) ? 'Not recorded' : dateFormatter.format(date);
}

export function prefersMacPlatform(): boolean {
  if (typeof navigator === 'undefined') return false;
  return /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent);
}

export function searchShortcutLabel(): string {
  return prefersMacPlatform() ? '⌘K' : 'Ctrl K';
}
