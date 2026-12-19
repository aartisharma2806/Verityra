import { cn } from '../../lib/cn';

/** Verityra mark: two stacked V strokes for layers of evidence, with a source node. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 36 36"
      role="img"
      aria-label="Verityra"
      className={cn('h-9 w-9 shrink-0', className)}
    >
      <rect width="36" height="36" rx="10" className="fill-accent" />
      <path
        d="M11.2 12.6 19 24.2l7.8-11.6"
        fill="none"
        className="stroke-lavender/60"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        transform="translate(2.6 -1.9)"
      />
      <path
        d="M11.2 12.6 19 24.2l7.8-11.6"
        fill="none"
        className="stroke-surface"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="19" cy="8.7" r="1.7" className="fill-lavender" />
    </svg>
  );
}
