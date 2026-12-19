import type { ResearchActivityItem } from './overviewData';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';

function initials(name: string): string {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

export function ResearchActivityCard({ items }: { items: ResearchActivityItem[] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader title="Research activity" description="Recent work by the research team" />
      <CardContent className="pt-3">
        <ol className="relative space-y-4">
          {items.map((item, index) => (
            <li key={item.id} className="flex gap-3">
              <div className="flex flex-col items-center">
                <span
                  aria-hidden="true"
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent-tint text-[10.5px] font-semibold text-accent-strong"
                >
                  {initials(item.actor)}
                </span>
                {index < items.length - 1 ? (
                  <span aria-hidden="true" className="mt-1 w-px flex-1 bg-line" />
                ) : null}
              </div>
              <div className="min-w-0 pb-0.5">
                <p className="text-[12.5px] leading-[1.45] text-muted">
                  <span className="font-semibold text-ink">{item.actor}</span> {item.action}{' '}
                  <span className="font-medium text-ink">{item.target}</span>
                </p>
                <p className="mt-0.5 text-[11px] leading-4 text-muted">{item.time}</p>
              </div>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}
