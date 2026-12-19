/** Chart colours reference the design tokens in tokens.css. No raw values here. */
export const CHART_COLORS = {
  accent: 'var(--color-accent)',
  brand: 'var(--color-brand)',
  violetSoft: 'var(--color-violet-soft)',
  lavender: 'var(--color-lavender)',
  pending: 'var(--color-pending)',
  grid: 'var(--color-line)',
  muted: 'var(--color-muted)',
  surface: 'var(--color-surface)',
  brandTint: 'var(--color-brand-tint)',
} as const;

export const AXIS_TICK = {
  fill: CHART_COLORS.muted,
  fontSize: 11.5,
  fontFamily: 'var(--font-sans)',
} as const;
