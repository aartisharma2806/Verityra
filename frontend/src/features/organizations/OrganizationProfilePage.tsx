import {
  ArrowLeft,
  ExternalLink,
  FileSearch,
  Globe,
  RefreshCw,
  SearchX,
  Tag,
} from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Link, useParams } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { buttonClasses } from '../../components/ui/Button';
import { Card, CardContent, CardHeader } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { cn } from '../../lib/cn';
import { formatIsoDate, formatIsoDateTime } from '../../lib/format';
import {
  ApiError,
  getOrganization,
  getOrganizationAliases,
  getOrganizationSourceRecords,
} from './api';
import { useApiQuery } from './hooks';
import {
  aliasTypeLabel,
  isSafeHttpUrl,
  sourceTypeLabel,
  statusLabel,
  statusTone,
} from './labels';
import { Pagination } from './Pagination';
import type {
  Organization,
  OrganizationAliasList,
  Page,
  SourceRecord,
} from './types';

const RECORDS_PAGE_SIZE = 3;

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</dt>
      <dd className="mt-1 break-words text-[13px] font-medium leading-5 text-ink">{children}</dd>
    </div>
  );
}

function ProfileSkeleton() {
  return (
    <div className="space-y-5" aria-hidden="true">
      <Skeleton className="h-4 w-44" />
      <div className="rounded-card border border-line bg-surface p-5 shadow-card sm:p-6">
        <Skeleton className="h-3 w-32" />
        <Skeleton className="mt-3 h-7 w-2/3 max-w-[380px]" />
        <Skeleton className="mt-3 h-4 w-full max-w-[520px]" />
        <div className="mt-6 grid grid-cols-2 gap-4 border-t border-line pt-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((item) => (
            <div key={item} className="space-y-2">
              <Skeleton className="h-3 w-24" />
              <Skeleton className="h-4 w-32 max-w-full" />
            </div>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="rounded-card border border-line bg-surface p-5 shadow-card xl:col-span-8">
          <Skeleton className="h-5 w-40" />
          <div className="mt-5 space-y-4">
            {[0, 1, 2].map((item) => (
              <div key={item} className="space-y-2 border-b border-line pb-4 last:border-b-0 last:pb-0">
                <Skeleton className="h-4 w-3/4 max-w-[300px]" />
                <Skeleton className="h-3 w-1/2 max-w-[200px]" />
                <Skeleton className="h-4 w-full max-w-[420px]" />
              </div>
            ))}
          </div>
        </div>
        <div className="space-y-5 xl:col-span-4">
          <div className="rounded-card border border-line bg-surface p-5 shadow-card">
            <Skeleton className="h-5 w-24" />
            <div className="mt-4 space-y-2">
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function OrganizationNotFound() {
  return (
    <div className="animate-fade-up flex min-h-[60vh] items-center justify-center">
      <Card className="w-full max-w-lg">
        <CardContent className="flex flex-col items-center py-10 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-card bg-accent-tint text-accent-strong">
            <SearchX className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="mt-4 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
            404 · Organization not found
          </p>
          <h1 className="mt-1.5 text-xl font-semibold tracking-[-0.02em] text-ink">
            We cannot find this organization
          </h1>
          <p className="mt-2 max-w-sm text-[13px] leading-5 text-muted">
            No organization with this identifier exists in the Verityra database. The record may have
            been removed, or the link may be wrong.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2">
            <Link to="/organizations/search" className={buttonClasses({ size: 'md' })}>
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to search
            </Link>
            <Link
              to="/organizations"
              className={buttonClasses({ variant: 'secondary', size: 'md' })}
            >
              All organizations
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function SourceRecordItem({ record }: { record: SourceRecord }) {
  const title = record.source_document?.title ?? record.source_name;
  const safeUrl = isSafeHttpUrl(record.source_url) ? record.source_url : null;
  return (
    <li className="py-3.5 first:pt-0.5 last:pb-0">
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
        <div className="min-w-0">
          <p className="break-words text-[13px] font-semibold leading-5 text-ink">{title}</p>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11.5px] leading-4 text-muted">
            <span>{record.source_name}</span>
            <span aria-hidden="true">·</span>
            <span>{sourceTypeLabel(record.source_type)}</span>
          </p>
        </div>
        <Badge tone="outline" className="shrink-0">
          Retrieved {record.retrieved_at ? formatIsoDate(record.retrieved_at) : 'date not recorded'}
        </Badge>
      </div>
      {record.excerpt ? (
        <p className="mt-2 break-words text-[12.5px] leading-5 text-ink">{record.excerpt}</p>
      ) : null}
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] leading-4 text-muted">
        {record.external_reference ? (
          <span>
            Reference{' '}
            <span className="break-all font-mono text-[11px] text-ink">
              {record.external_reference}
            </span>
          </span>
        ) : null}
        {safeUrl ? (
          <a
            href={safeUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <span className="break-all">Open source</span>
            <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
          </a>
        ) : (
          <span>No source URL recorded</span>
        )}
      </div>
    </li>
  );
}

function SourceRecordsCard({ organizationId }: { organizationId: string }) {
  const [page, setPage] = useState(1);
  const topRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setPage(1);
  }, [organizationId]);

  const records = useApiQuery<Page<SourceRecord>>(
    (signal) =>
      getOrganizationSourceRecords(
        organizationId,
        { page, page_size: RECORDS_PAGE_SIZE },
        signal,
      ),
    [organizationId, page],
  );

  function changePage(nextPage: number) {
    setPage(nextPage);
    topRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  const data = records.data;
  const updating = records.status === 'loading' && data !== null;

  return (
    <Card className="flex h-full min-w-0 flex-col">
      <div ref={topRef} className="scroll-mt-24" />
      <CardHeader
        title="Source records"
        description="Records extracted from sources for this organization"
        action={
          <Badge tone="outline">
            {data ? `${data.total} ${data.total === 1 ? 'record' : 'records'}` : '—'}
          </Badge>
        }
      />
      <CardContent className="flex flex-1 flex-col pt-3">
        {records.status === 'loading' && data === null ? (
          <div className="space-y-5" role="status">
            <span className="sr-only">Loading source records…</span>
            {[0, 1, 2].map((item) => (
              <div key={item} className="space-y-2" aria-hidden="true">
                <Skeleton className="h-4 w-2/3 max-w-[280px]" />
                <Skeleton className="h-3 w-1/2 max-w-[200px]" />
                <Skeleton className="h-4 w-full max-w-[440px]" />
              </div>
            ))}
          </div>
        ) : records.status === 'error' ? (
          <ErrorState
            compact
            title="We could not load source records"
            description={records.error ?? 'The source record request did not complete.'}
            onRetry={records.reload}
          />
        ) : data && data.items.length === 0 ? (
          <EmptyState
            compact
            icon={FileSearch}
            title="No source records yet"
            description="No source record is linked to this organization. Source records will appear here with their source name, retrieval time and excerpt."
          />
        ) : data ? (
          <>
            <ul
              className={cn(
                'divide-y divide-line transition-opacity',
                updating ? 'opacity-60' : 'opacity-100',
              )}
            >
              {data.items.map((record) => (
                <SourceRecordItem key={record.id} record={record} />
              ))}
            </ul>
            <Pagination page={data.page} pages={data.pages} onPageChange={changePage} />
          </>
        ) : null}
      </CardContent>
    </Card>
  );
}

function AliasesCard({ organizationId }: { organizationId: string }) {
  const aliases = useApiQuery<OrganizationAliasList>(
    (signal) => getOrganizationAliases(organizationId, signal),
    [organizationId],
  );
  const data = aliases.data;

  return (
    <Card className="min-w-0">
      <CardHeader
        title="Aliases"
        description="Other names recorded for this organization"
        action={<Badge tone="outline">{data ? data.total : '—'}</Badge>}
      />
      <CardContent className="pt-3">
        {aliases.status === 'loading' && data === null ? (
          <div className="space-y-2" role="status">
            <span className="sr-only">Loading aliases…</span>
            {[0, 1].map((item) => (
              <Skeleton key={item} className="h-9 w-full" />
            ))}
          </div>
        ) : aliases.status === 'error' ? (
          <ErrorState
            compact
            title="We could not load aliases"
            description={aliases.error ?? 'The alias request did not complete.'}
            onRetry={aliases.reload}
          />
        ) : data && data.items.length === 0 ? (
          <EmptyState
            compact
            icon={Tag}
            title="No aliases recorded"
            description="No alternative names are linked to this organization yet."
          />
        ) : data ? (
          <ul className="space-y-2">
            {data.items.map((alias) => (
              <li
                key={alias.id}
                className="flex items-start justify-between gap-2 rounded-control border border-line bg-canvas px-3 py-2"
              >
                <span className="min-w-0 break-words text-[12.5px] font-medium leading-5 text-ink">
                  {alias.alias}
                </span>
                <Badge tone="outline" className="shrink-0">
                  {aliasTypeLabel(alias.alias_type)}
                </Badge>
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  );
}

function OrganizationHeader({ organization }: { organization: Organization }) {
  const safeWebsite = isSafeHttpUrl(organization.website) ? organization.website : null;
  return (
    <Card>
      <CardContent className="p-5 sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
              Organization profile
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <h1 className="break-words text-[24px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
                {organization.canonical_name}
              </h1>
              <Badge tone={statusTone(organization.status)}>
                {statusLabel(organization.status)}
              </Badge>
            </div>
            <p className="mt-2 text-[12px] leading-5 text-muted">
              Record ID{' '}
              <span className="break-all font-mono text-[11.5px] text-ink">{organization.id}</span>
            </p>
          </div>
          {safeWebsite ? (
            <a
              href={safeWebsite}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClasses({
                variant: 'secondary',
                size: 'sm',
                className: 'self-start',
              })}
            >
              <Globe className="h-3.5 w-3.5" aria-hidden="true" />
              Visit website
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ) : null}
        </div>

        {organization.description ? (
          <p className="mt-3 max-w-3xl text-[13.5px] leading-6 text-ink">
            {organization.description}
          </p>
        ) : null}

        <dl className="mt-5 grid grid-cols-1 gap-x-6 gap-y-4 border-t border-line pt-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Registration identifier">
            {organization.registration_identifier ? (
              <span className="break-all font-mono text-[12.5px]">
                {organization.registration_identifier}
              </span>
            ) : (
              <span className="font-normal text-muted">Not recorded</span>
            )}
          </Field>
          <Field label="Identifier type">
            {organization.identifier_type ?? <span className="font-normal text-muted">Not recorded</span>}
          </Field>
          <Field label="Country">{organization.country}</Field>
          <Field label="Address">
            {organization.address ?? <span className="font-normal text-muted">Not recorded</span>}
          </Field>
          <Field label="Sector">
            {organization.sector ?? <span className="font-normal text-muted">Not recorded</span>}
          </Field>
        </dl>
      </CardContent>
    </Card>
  );
}

export function OrganizationProfilePage() {
  const { organizationId } = useParams<{ organizationId: string }>();
  const id = organizationId ?? '';

  const detail = useApiQuery<Organization>(
    (signal) => {
      if (!id) return Promise.reject(new ApiError('Organization not found', 404));
      return getOrganization(id, signal);
    },
    [id],
  );

  if (detail.status === 'error' && (detail.errorStatus === 404 || detail.errorStatus === 422)) {
    return <OrganizationNotFound />;
  }

  if (detail.status === 'error') {
    return (
      <div className="animate-fade-up space-y-4">
        <Link
          to="/organizations/search"
          className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to organization search
        </Link>
        <ErrorState
          title="We could not load this organization"
          description={detail.error ?? 'The organization request did not complete.'}
          onRetry={detail.reload}
        />
      </div>
    );
  }

  const organization = detail.data;
  if (!organization) {
    return (
      <div className="animate-fade-up">
        <ProfileSkeleton />
      </div>
    );
  }

  return (
    <div className="animate-fade-up min-w-0 space-y-5">
      <Link
        to="/organizations/search"
        className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to organization search
      </Link>

      <OrganizationHeader organization={organization} />

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="min-w-0 xl:col-span-8">
          <SourceRecordsCard organizationId={organization.id} />
        </div>

        <div className="min-w-0 space-y-5 xl:col-span-4">
          <AliasesCard organizationId={organization.id} />

          <Card>
            <CardHeader title="Record details" description="Counts and timestamps" />
            <CardContent className="pt-3">
              <dl className="grid grid-cols-2 gap-x-4 gap-y-4">
                <Field label="Aliases">{organization.alias_count}</Field>
                <Field label="Source records">{organization.source_count}</Field>
                <div className="col-span-2">
                  <Field label="Created">{formatIsoDateTime(organization.created_at)}</Field>
                </div>
                <div className="col-span-2">
                  <Field label="Last updated">{formatIsoDateTime(organization.updated_at)}</Field>
                </div>
              </dl>
              {detail.status === 'loading' ? (
                <p className="mt-3 inline-flex items-center gap-1.5 text-[11.5px] text-muted">
                  <RefreshCw className="h-3 w-3 animate-spin" aria-hidden="true" />
                  Refreshing…
                </p>
              ) : null}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
