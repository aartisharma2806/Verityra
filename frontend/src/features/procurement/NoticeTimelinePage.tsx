import { useState } from 'react';

import { Inbox } from 'lucide-react';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { getGlobalTimeline } from './api';
import { formatDateTime } from './labels';
import type { NoticeEvent } from './types';

export function NoticeTimelinePage() {
  const [eventType, setEventType] = useState('');
  const [page, setPage] = useState(1);

  const state = useApiQuery(
    (signal) => getGlobalTimeline({ page, page_size: 30, event_type: eventType || undefined }, signal),
    [page, eventType],
  );

  const items = state.data?.items ?? [];

  return (
    <div className="min-w-0">
      <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
        Notice timeline
      </h1>
      <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
        Recorded lifecycle events for procurement notices. Missing stages are not filled in.
      </p>

      <Card className="mt-4">
        <CardContent className="p-4 sm:p-5">
          <label className="block max-w-xs">
            <span className={labelClasses}>Event type</span>
            <select value={eventType} onChange={(event) => { setEventType(event.target.value); setPage(1); }} className={fieldClasses}>
              <option value="">All events</option>
              <option value="created">Created</option>
              <option value="updated">Updated</option>
              <option value="field_changed">Field changed</option>
              <option value="organization_linked">Organization linked</option>
              <option value="match_reviewed">Match reviewed</option>
            </select>
          </label>
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Events" description={state.data ? `${state.data.total} recorded` : ''} />
        <CardContent>
          {state.status === 'loading' && items.length === 0 ? (
            <Skeleton className="h-40 w-full rounded-card" />
          ) : state.status === 'error' ? (
            <ErrorState title="We could not load the timeline" description={state.error ?? ''} onRetry={state.reload} />
          ) : items.length === 0 ? (
            <EmptyState icon={Inbox} title="No events recorded" description="Import or create a notice to start the timeline." />
          ) : (
            <>
              <ol className="space-y-3">
                {items.map((event: NoticeEvent) => (
                  <li key={event.id} className="border-b border-line pb-3 last:border-0">
                    <p className="text-[12.5px] font-semibold text-ink">
                      {event.notice_title ?? 'Unknown notice'} · {event.event_type}
                    </p>
                    <p className="text-[11.5px] text-muted">{event.message}</p>
                    {event.old_value || event.new_value ? (
                      <p className="text-[11px] text-muted">
                        {event.old_value ?? 'not stated'} → {event.new_value ?? 'not stated'}
                      </p>
                    ) : null}
                    <p className="text-[10.5px] text-muted">{formatDateTime(event.created_at)}</p>
                  </li>
                ))}
              </ol>
              {state.data ? <Pagination page={state.data.page} pages={state.data.pages} onPageChange={setPage} /> : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
