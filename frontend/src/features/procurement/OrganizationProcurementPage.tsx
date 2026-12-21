import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Link } from 'react-router-dom';
import { Inbox } from 'lucide-react';

import { Badge } from '../../components/ui/Badge';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { Pagination } from '../organizations/Pagination';
import { useApiQuery } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import { getOrganizationNotices } from './api';
import { formatMoney, noticeStatusLabel, noticeStatusTone } from './labels';
import type { NoticeStatus } from './types';

export function OrganizationProcurementPage() {
  const { organizationId } = useParams();
  const id = organizationId ?? '';
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<'' | NoticeStatus>('');

  useEffect(() => {
    setPage(1);
  }, [status]);

  const state = useApiQuery(
    (signal) => getOrganizationNotices(id, { page, page_size: 20, status: status || undefined }, signal),
    [id, page, status],
  );

  const items = state.data?.items ?? [];

  return (
    <div className="min-w-0">
      <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
        Organization procurement activity
      </h1>
      <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
        Notices linked to this organization through recorded issuer or supplier matches.
      </p>

      <Card className="mt-4">
        <CardContent className="p-4 sm:p-5">
          <label className="block max-w-xs">
            <span className={labelClasses}>Status</span>
            <select value={status} onChange={(event) => setStatus(event.target.value as '' | NoticeStatus)} className={fieldClasses}>
              <option value="">All statuses</option>
              <option value="open">Open</option>
              <option value="closed">Closed</option>
              <option value="cancelled">Cancelled</option>
              <option value="awarded">Awarded</option>
            </select>
          </label>
        </CardContent>
      </Card>

      <Card className="mt-4">
        <CardHeader title="Linked notices" description={state.data ? `${state.data.total} recorded` : ''} />
        <CardContent>
          {state.status === 'loading' && items.length === 0 ? (
            <Skeleton className="h-40 w-full rounded-card" />
          ) : state.status === 'error' ? (
            <ErrorState title="We could not load notices" description={state.error ?? ''} onRetry={state.reload} />
          ) : items.length === 0 ? (
            <EmptyState icon={Inbox} title="No linked notices" description="No notice is linked to this organization yet." />
          ) : (
            <>
              <ul className="divide-y divide-line">
                {items.map((notice) => (
                  <li key={notice.id} className="py-3">
                    <Link to={`/procurement/notices/${notice.id}`} className="text-[13.5px] font-semibold text-accent-strong hover:text-brand">
                      {notice.title}
                    </Link>
                    <p className="text-[11.5px] text-muted">
                      {notice.issuing_organization_name ?? 'Issuer not stated'} · {formatMoney(notice.estimated_value, notice.currency)}
                    </p>
                    <div className="mt-1">
                      <Badge tone={noticeStatusTone(notice.notice_status)}>{noticeStatusLabel(notice.notice_status)}</Badge>
                    </div>
                  </li>
                ))}
              </ul>
              {state.data ? <Pagination page={state.data.page} pages={state.data.pages} onPageChange={setPage} /> : null}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
