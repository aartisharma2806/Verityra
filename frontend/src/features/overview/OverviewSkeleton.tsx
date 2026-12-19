import { Card } from '../../components/ui/Card';
import { Skeleton } from '../../components/ui/States';

export function OverviewSkeleton() {
  return (
    <div aria-busy="true" aria-live="polite" aria-label="Loading overview data">
      <span className="sr-only">Loading overview data…</span>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2.5">
          <Skeleton className="h-8 w-64 max-w-full" />
          <Skeleton className="h-4 w-80 max-w-full" />
        </div>
        <Skeleton className="h-8 w-36" />
      </div>
      <Skeleton className="mt-5 h-[62px] w-full rounded-card" />
      <div className="mt-5 grid grid-cols-2 gap-3.5 lg:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, index) => (
          <div
            key={index}
            className={`rounded-card border border-line bg-surface p-4 shadow-card ${
              index === 4 ? 'col-span-2 lg:col-span-1' : ''
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-9 w-9 rounded-control" />
            </div>
            <Skeleton className="mt-3 h-7 w-16" />
            <Skeleton className="mt-3 h-3 w-32 max-w-full" />
          </div>
        ))}
      </div>
      <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-12">
        {['xl:col-span-8', 'xl:col-span-4', 'xl:col-span-8', 'xl:col-span-4', 'xl:col-span-7', 'xl:col-span-5'].map((spanClass, index) => (
          <Card key={index} className={`${spanClass} p-5`}>
            <Skeleton className="h-4 w-40" />
            <Skeleton className="mt-2 h-3 w-56 max-w-full" />
            <Skeleton className="mt-4 h-[230px] w-full" />
          </Card>
        ))}
      </div>
    </div>
  );
}
