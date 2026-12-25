import { useMemo } from 'react';
import { Info, Inbox, RefreshCw } from 'lucide-react';

import { EntityResolutionChart } from '../../components/charts/EntityResolutionChart';
import { ProcurementTrendChart } from '../../components/charts/ProcurementTrendChart';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState } from '../../components/ui/States';
import { useWorkspace, workspaceRoleLabel } from '../../app/workspace';
import { formatDateTime } from '../../lib/format';
import { DiscrepanciesCard } from './DiscrepanciesCard';
import { EvidenceUpdatesCard } from './EvidenceUpdatesCard';
import { KpiCard } from './KpiCard';
import { OverviewSkeleton } from './OverviewSkeleton';
import { ResearchActivityCard } from './ResearchActivityCard';
import { ReviewQueueCard } from './ReviewQueueCard';
import { useOverviewData } from './useOverviewData';

function PageHeading({
  workspaceName,
  roleLabel,
  lastUpdated,
  onReload,
  reloading,
}: {
  workspaceName: string;
  roleLabel: string;
  lastUpdated: Date | null;
  onReload: () => void;
  reloading: boolean;
}) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Intelligence Overview
          </h1>
          <Badge tone="lavender">Demo data</Badge>
          <Badge tone="outline">{roleLabel}</Badge>
        </div>
        <p className="mt-1.5 max-w-2xl text-[13.5px] leading-6 text-muted">
          A summary of organizations, review work, procurement notices and evidence in{' '}
          <span className="font-medium text-ink">{workspaceName}</span>.
        </p>
      </div>
      <div className="flex shrink-0 flex-col items-start gap-1.5 sm:items-end">
        <Button
          variant="secondary"
          size="sm"
          onClick={onReload}
          disabled={reloading}
          className="whitespace-nowrap"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${reloading ? 'animate-spin' : ''}`} aria-hidden="true" />
          Reload demo data
        </Button>
        <span className="whitespace-nowrap text-[11px] leading-4 text-muted">
          {lastUpdated ? `Last snapshot: ${formatDateTime(lastUpdated)}` : 'No snapshot loaded yet'}
        </span>
      </div>
    </div>
  );
}

export function OverviewPage() {
  const { workspace } = useWorkspace();
  const { status, data, lastUpdated, reload } = useOverviewData(workspace?.id ?? '');
  const isReady = status === 'ready' && data !== null;

  const kpiCards = useMemo(() => {
    if (!data) return [];
    return data.kpis.map((kpi, index) => (
      <div
        key={kpi.id}
        className={`animate-fade-up min-w-0 ${index === 4 ? 'col-span-2 lg:col-span-1' : ''}`}
        style={{ animationDelay: `${index * 40}ms` }}
      >
        <KpiCard datum={kpi} />
      </div>
    ));
  }, [data]);

  return (
    <div className="min-w-0">
      <PageHeading
        workspaceName={workspace?.name ?? ''}
        roleLabel={workspace ? workspaceRoleLabel(workspace.role) : ''}
        lastUpdated={lastUpdated}
        onReload={reload}
        reloading={status === 'loading'}
      />

      {status === 'loading' ? (
        <div className="mt-5">
          <OverviewSkeleton />
        </div>
      ) : null}

      {status === 'error' ? (
        <div className="mt-5">
          <ErrorState
            title="We could not load the overview"
            description="The demo snapshot did not load. Check your connection and try again."
            onRetry={reload}
          />
        </div>
      ) : null}

      {status === 'empty' ? (
        <div className="mt-5">
          <EmptyState
            icon={Inbox}
            title="No overview data yet"
            description="This workspace has no demo snapshot for the overview. Reload the demo data to try again."
            actionLabel="Reload demo data"
            onAction={reload}
          />
        </div>
      ) : null}

      {isReady && data ? (
        <div className="mt-5 space-y-5">
          <div
            role="note"
            className="animate-fade-up flex items-start gap-3 rounded-card border border-lavender bg-brand-tint/70 px-4 py-3"
          >
            <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent-tint text-accent-strong">
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
            <p className="text-[12.5px] leading-5 text-ink">
              <span className="font-semibold">Demo workspace.</span> All figures, organizations and
              updates on this page are sample data. They are not live intelligence and do not come
              from real sources.
            </p>
          </div>

          <section aria-label="Key indicators" className="grid grid-cols-2 gap-3.5 lg:grid-cols-3 xl:grid-cols-5">
            {kpiCards}
          </section>

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
            <Card className="animate-fade-up min-w-0 xl:col-span-8" style={{ animationDelay: '120ms' }}>
              <CardHeader
                title="Entity resolution activity"
                description="Reviewer decisions on candidate matches, last six months (demo)"
                action={<Badge tone="outline">Monthly</Badge>}
              />
              <CardContent className="pt-2">
                <EntityResolutionChart data={data.resolutionActivity} />
              </CardContent>
            </Card>

            <div className="animate-fade-up min-w-0 xl:col-span-4" style={{ animationDelay: '160ms' }}>
              <ReviewQueueCard queue={data.reviewQueue} />
            </div>

            <Card className="animate-fade-up min-w-0 xl:col-span-8" style={{ animationDelay: '200ms' }}>
              <CardHeader
                title="Procurement notice trends"
                description="New notices and award records by month (demo)"
                action={<Badge tone="outline">Monthly</Badge>}
              />
              <CardContent className="pt-2">
                <ProcurementTrendChart data={data.noticeTrends} />
              </CardContent>
            </Card>

            <div className="animate-fade-up min-w-0 xl:col-span-4" style={{ animationDelay: '240ms' }}>
              <EvidenceUpdatesCard items={data.evidenceUpdates} />
            </div>

            <div className="animate-fade-up min-w-0 xl:col-span-7" style={{ animationDelay: '280ms' }}>
              <ResearchActivityCard items={data.researchActivity} />
            </div>

            <div className="animate-fade-up min-w-0 xl:col-span-5" style={{ animationDelay: '320ms' }}>
              <DiscrepanciesCard items={data.discrepancies} />
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
