import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge, type BadgeTone } from '../../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import type { DiscrepancySummary } from './overviewData';

const SEVERITY: Record<
  DiscrepancySummary['severity'],
  { label: string; tone: BadgeTone }
> = {
  high: { label: 'High', tone: 'discrepancy' },
  medium: { label: 'Medium', tone: 'pending' },
  low: { label: 'Low', tone: 'outline' },
};

const TOTAL_OPEN = 9;

export function DiscrepanciesCard({ items }: { items: DiscrepancySummary[] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Open discrepancies"
        description="Fields that conflict across sources"
        action={<Badge tone="neutral">{`${items.length} of ${TOTAL_OPEN} open`}</Badge>}
      />
      <CardContent className="flex flex-1 flex-col pt-3">
        <ul className="divide-y divide-line">
          {items.map((item) => {
            const severity = SEVERITY[item.severity];
            return (
              <li key={item.id} className="py-3 first:pt-0.5 last:pb-0">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-[13px] font-semibold leading-5 text-ink">{item.field}</p>
                    <p className="truncate text-[12px] leading-4 text-muted">{item.organization}</p>
                  </div>
                  <Badge tone={severity.tone}>{severity.label}</Badge>
                </div>
                <div className="mt-2 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1.5">
                  <span
                    className="truncate rounded-control border border-line bg-canvas px-2.5 py-1.5 text-[11.5px] leading-4 text-ink"
                    title={item.valueA}
                  >
                    {item.valueA}
                  </span>
                  <span className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-muted">
                    vs
                  </span>
                  <span
                    className="truncate rounded-control border border-line bg-canvas px-2.5 py-1.5 text-[11.5px] leading-4 text-ink"
                    title={item.valueB}
                  >
                    {item.valueB}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
        <div className="mt-auto flex flex-col gap-2 pt-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11.5px] leading-4 text-muted">
            An inconsistency is not proof of wrongdoing.
          </p>
          <Link
            to="/discrepancies"
            className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Review cases
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
