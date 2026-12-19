import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';

import { ReviewQueueChart } from '../../components/charts/ReviewQueueChart';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import type { OverviewData } from './overviewData';

export function ReviewQueueCard({ queue }: { queue: OverviewData['reviewQueue'] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader title="Review queue" description="Candidate matches by confidence" />
      <CardContent className="flex flex-1 flex-col gap-3 pt-2">
        <ReviewQueueChart total={queue.total} bands={queue.bands} />
        <ul className="space-y-2">
          {queue.bands.map((band) => (
            <li key={band.label} className="flex items-center justify-between gap-3 text-[12.5px]">
              <span className="flex items-center gap-2 text-muted">
                <span
                  aria-hidden="true"
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: band.color }}
                />
                {band.label}
              </span>
              <span className="font-semibold tabular-nums text-ink">{band.value}</span>
            </li>
          ))}
        </ul>
        <div className="mt-auto border-t border-line pt-3">
          <Link
            to="/entity-review"
            className="inline-flex items-center gap-1 text-xs font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Open match review
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
