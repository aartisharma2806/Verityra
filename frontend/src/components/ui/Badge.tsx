import type { ReactNode } from 'react';

import { cn } from '../../lib/cn';

export type BadgeTone =
  | 'neutral'
  | 'accent'
  | 'lavender'
  | 'verified'
  | 'pending'
  | 'discrepancy'
  | 'outline';

interface BadgeProps {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: 'bg-brand-tint text-brand-soft',
  accent: 'bg-accent-tint text-brand',
  lavender: 'bg-lavender/55 text-brand-deep',
  verified: 'bg-verified-soft text-ink',
  pending: 'bg-pending-soft text-ink',
  discrepancy: 'bg-discrepancy-soft text-ink',
  outline: 'border border-line bg-surface text-muted',
};

const dotClasses: Partial<Record<BadgeTone, string>> = {
  verified: 'bg-verified',
  pending: 'bg-pending',
  discrepancy: 'bg-discrepancy',
};

/**
 * Compact status label. Semantic tones use a coloured dot plus dark ink text
 * so small labels keep readable contrast.
 */
export function Badge({ tone = 'neutral', children, className }: BadgeProps) {
  const dot = dotClasses[tone];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold leading-4',
        toneClasses[tone],
        className,
      )}
    >
      {dot ? <span aria-hidden="true" className={cn('h-1.5 w-1.5 rounded-full', dot)} /> : null}
      {children}
    </span>
  );
}
