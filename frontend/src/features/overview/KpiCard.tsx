import {
  Building2,
  FileText,
  GitBranch,
  ListChecks,
  ShieldAlert,
  type LucideIcon,
} from 'lucide-react';

import { formatCount } from '../../lib/format';
import type { KpiDatum, KpiId } from './overviewData';

const KPI_META: Record<KpiId, { icon: LucideIcon; tileClass: string }> = {
  organizations: { icon: Building2, tileClass: 'bg-brand-tint text-brand' },
  review: { icon: ListChecks, tileClass: 'bg-pending-soft text-ink' },
  relationships: { icon: GitBranch, tileClass: 'bg-accent-tint text-accent-strong' },
  notices: { icon: FileText, tileClass: 'bg-lavender/45 text-brand' },
  discrepancies: { icon: ShieldAlert, tileClass: 'bg-discrepancy-soft text-ink' },
};

export function KpiCard({ datum }: { datum: KpiDatum }) {
  const meta = KPI_META[datum.id];
  const Icon = meta.icon;

  return (
    <article className="flex h-full min-w-0 flex-col rounded-card border border-line bg-surface p-4 shadow-card transition-colors duration-200 hover:border-lavender">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[12.5px] font-medium leading-[1.35] text-muted">{datum.label}</p>
        <span
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-control ${meta.tileClass}`}
        >
          <Icon className="h-[18px] w-[18px]" strokeWidth={1.9} aria-hidden="true" />
        </span>
      </div>
      <p className="mt-1.5 text-[30px] font-semibold leading-none tracking-[-0.03em] text-ink tabular-nums">
        {formatCount(datum.value)}
      </p>
      <p className="mt-2 text-[11.5px] leading-4 text-muted">{datum.hint}</p>
    </article>
  );
}
