import type { ReactNode } from 'react';
import { CircleAlert, RefreshCw, type LucideIcon } from 'lucide-react';

import { cn } from '../../lib/cn';
import { Button, buttonClasses } from './Button';

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn('skeleton-pulse rounded-control bg-brand-tint', className)} />;
}

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  secondary?: ReactNode;
  compact?: boolean;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
  secondary,
  compact = false,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-card border border-dashed border-lavender bg-brand-tint/35 px-6 text-center',
        compact ? 'py-10' : 'min-h-[420px] py-16',
      )}
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-card bg-accent-tint text-accent-strong">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </span>
      <h2 className="mt-4 text-base font-semibold text-ink">{title}</h2>
      <p className="mt-1.5 max-w-md text-[13px] leading-5 text-muted">{description}</p>
      {actionLabel && onAction ? (
        <Button variant="secondary" size="sm" className="mt-5" onClick={onAction}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {actionLabel}
        </Button>
      ) : null}
      {secondary ? <div className="mt-4">{secondary}</div> : null}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  description?: string;
  onRetry?: () => void;
  compact?: boolean;
  secondary?: ReactNode;
}

export function ErrorState({
  title = 'We could not load this content',
  description = 'Something went wrong while preparing the data. Try again in a moment.',
  onRetry,
  compact = false,
  secondary,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={cn(
        'flex flex-col items-center justify-center rounded-card border border-line bg-surface px-6 text-center shadow-card',
        compact ? 'py-10' : 'min-h-[420px] py-16',
      )}
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-card bg-discrepancy-soft text-discrepancy">
        <CircleAlert className="h-5 w-5" aria-hidden="true" />
      </span>
      <h2 className="mt-4 text-base font-semibold text-ink">{title}</h2>
      <p className="mt-1.5 max-w-md text-[13px] leading-5 text-muted">{description}</p>
      {onRetry ? (
        <button type="button" onClick={onRetry} className={buttonClasses({ size: 'sm', className: 'mt-5' })}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Try again
        </button>
      ) : null}
      {secondary ? <div className="mt-4">{secondary}</div> : null}
    </div>
  );
}
