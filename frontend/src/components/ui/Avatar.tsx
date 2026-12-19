import { cn } from '../../lib/cn';

interface AvatarProps {
  name: string;
  className?: string;
  tone?: 'brand' | 'accent' | 'lavender';
}

const tones = {
  brand: 'bg-brand text-white',
  accent: 'bg-accent text-white',
  lavender: 'bg-lavender text-brand-deep',
};

function initialsOf(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

export function Avatar({ name, className, tone = 'brand' }: AvatarProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        'flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[11px] font-bold tracking-[0.02em]',
        tones[tone],
        className,
      )}
    >
      {initialsOf(name)}
    </span>
  );
}
