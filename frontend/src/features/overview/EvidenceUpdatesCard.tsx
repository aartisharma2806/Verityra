import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge, type BadgeTone } from '../../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import type { EvidenceUpdate } from './overviewData';

const TAG_META: Record<EvidenceUpdate['tag'], { label: string; tone: BadgeTone }> = {
  new: { label: 'New', tone: 'accent' },
  updated: { label: 'Updated', tone: 'lavender' },
  linked: { label: 'Linked', tone: 'outline' },
};

export function EvidenceUpdatesCard({ items }: { items: EvidenceUpdate[] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader title="Recent evidence updates" description="Latest source records added or changed" />
      <CardContent className="flex flex-1 flex-col pt-3">
        <ul className="space-y-3.5">
          {items.map((item) => {
            const tag = TAG_META[item.tag];
            return (
              <li key={item.id} className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-[12.5px] font-semibold leading-[1.4] text-ink">{item.title}</p>
                  <p className="mt-0.5 truncate text-[11.5px] leading-4 text-muted">
                    {item.organization} · {item.source}
                  </p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1 pt-0.5">
                  <Badge tone={tag.tone}>{tag.label}</Badge>
                  <span className="whitespace-nowrap text-[10.5px] leading-4 text-muted">{item.time}</span>
                </div>
              </li>
            );
          })}
        </ul>
        <div className="mt-auto border-t border-line pt-3">
          <Link
            to="/evidence"
            className="inline-flex items-center gap-1 text-xs font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Open evidence explorer
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
