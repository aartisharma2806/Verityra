import { Building2, ChevronRight, RefreshCw, RotateCcw, Search, SearchX } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { cn } from '../../lib/cn';
import { listOrganizations, searchOrganizations } from './api';
import { useApiQuery, useDebouncedValue } from './hooks';
import {
  fieldClasses,
  isOrganizationStatus,
  labelClasses,
  statusLabel,
  statusTone,
  STATUS_OPTIONS,
} from './labels';
import { Pagination } from './Pagination';
import type { OrganizationResult, OrganizationStatus, Page } from './types';

const PAGE_SIZE = 8;

function ResultSkeleton() {
  return (
    <div className="mt-4 space-y-2.5" aria-hidden="true">
      {[0, 1, 2, 3].map((item) => (
        <div
          key={item}
          className="flex items-start gap-4 rounded-card border border-line bg-surface p-4 shadow-card"
        >
          <Skeleton className="h-10 w-10 shrink-0" />
          <div className="min-w-0 flex-1 space-y-2.5">
            <Skeleton className="h-4 w-2/3 max-w-[260px]" />
            <Skeleton className="h-3 w-1/2 max-w-[220px]" />
            <Skeleton className="h-4 w-44 max-w-full" />
          </div>
        </div>
      ))}
    </div>
  );
}

function OrganizationResultRow({ organization }: { organization: OrganizationResult }) {
  return (
    <li>
      <Link
        to={`/organizations/${organization.id}`}
        className="flex items-start gap-3 rounded-card border border-line bg-surface p-4 shadow-card transition-colors hover:border-lavender hover:bg-brand-tint/30 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:gap-4"
      >
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control bg-brand-tint text-brand">
          <Building2 className="h-[18px] w-[18px]" strokeWidth={1.9} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className="break-words text-[14px] font-semibold leading-5 text-ink">
              {organization.canonical_name}
            </span>
            {organization.matched_on === 'alias' && organization.matched_alias ? (
              <span className="text-[11px] font-medium text-accent-strong">
                alias: {organization.matched_alias}
              </span>
            ) : null}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12px] leading-5 text-muted">
            <span className="break-all font-mono text-[11.5px]">
              {organization.registration_identifier ?? 'No identifier'}
            </span>
            <span aria-hidden="true">·</span>
            <span>{organization.country}</span>
            {organization.sector ? (
              <>
                <span aria-hidden="true">·</span>
                <span>{organization.sector}</span>
              </>
            ) : null}
          </div>
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <Badge tone={statusTone(organization.status)}>
              {statusLabel(organization.status)}
            </Badge>
            <Badge tone="outline">
              {organization.alias_count} {organization.alias_count === 1 ? 'alias' : 'aliases'}
            </Badge>
            <Badge tone="outline">
              {organization.source_count}{' '}
              {organization.source_count === 1 ? 'source' : 'sources'}
            </Badge>
          </div>
        </div>
        <ChevronRight
          className="mt-1 hidden h-4 w-4 shrink-0 text-muted sm:block"
          aria-hidden="true"
        />
      </Link>
    </li>
  );
}

interface OrganizationSearchPageProps {
  mode: 'search' | 'directory';
}

export function OrganizationSearchPage({ mode }: OrganizationSearchPageProps) {
  const isSearch = mode === 'search';
  const [searchParams, setSearchParams] = useSearchParams();

  const q = isSearch ? (searchParams.get('q') ?? '') : '';
  const country = searchParams.get('country') ?? '';
  const sector = searchParams.get('sector') ?? '';
  const statusParam = searchParams.get('status') ?? '';
  const status: '' | OrganizationStatus = isOrganizationStatus(statusParam) ? statusParam : '';
  const rawPage = Number(searchParams.get('page') ?? '1');
  const page = Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1;

  const [queryInput, setQueryInput] = useState(q);
  const [countryInput, setCountryInput] = useState(country);
  const [sectorInput, setSectorInput] = useState(sector);
  const resultsTopRef = useRef<HTMLDivElement>(null);

  const debouncedQuery = useDebouncedValue(queryInput.trim(), 300);
  const debouncedCountry = useDebouncedValue(countryInput.trim(), 400);
  const debouncedSector = useDebouncedValue(sectorInput.trim(), 400);

  const updateParams = useCallback(
    (patch: Record<string, string | null>, resetPage = true) => {
      setSearchParams(
        (previous) => {
          const next = new URLSearchParams(previous);
          Object.entries(patch).forEach(([key, value]) => {
            if (value === null || value === '') {
              next.delete(key);
            } else {
              next.set(key, value);
            }
          });
          if (resetPage) next.delete('page');
          return next;
        },
        { replace: true },
      );
    },
    [setSearchParams],
  );

  // Keep inputs aligned when the URL changes (clear action, back/forward).
  useEffect(() => {
    setQueryInput(q);
  }, [q]);
  useEffect(() => {
    setCountryInput(country);
  }, [country]);
  useEffect(() => {
    setSectorInput(sector);
  }, [sector]);

  // Push debounced text inputs to the URL once typing pauses.
  useEffect(() => {
    if (!isSearch) return;
    if (queryInput.trim() === q) return;
    if (debouncedQuery !== queryInput.trim()) return;
    updateParams({ q: debouncedQuery || null });
  }, [debouncedQuery, queryInput, q, isSearch, updateParams]);

  useEffect(() => {
    if (countryInput.trim() === country) return;
    if (debouncedCountry !== countryInput.trim()) return;
    updateParams({ country: debouncedCountry || null });
  }, [debouncedCountry, countryInput, country, updateParams]);

  useEffect(() => {
    if (sectorInput.trim() === sector) return;
    if (debouncedSector !== sectorInput.trim()) return;
    updateParams({ sector: debouncedSector || null });
  }, [debouncedSector, sectorInput, sector, updateParams]);

  const activeQuery = isSearch ? q.trim() : '';
  const hasActiveFilters = Boolean(q || country || sector || status);

  const query = useApiQuery<Page<OrganizationResult>>(
    (signal) =>
      activeQuery
        ? searchOrganizations(
            {
              q: activeQuery,
              page,
              page_size: PAGE_SIZE,
              country: country || undefined,
              sector: sector || undefined,
              status,
            },
            signal,
          )
        : listOrganizations(
            {
              page,
              page_size: PAGE_SIZE,
              country: country || undefined,
              sector: sector || undefined,
              status,
              sort: 'name',
              order: 'asc',
            },
            signal,
          ),
    [activeQuery, page, country, sector, status],
  );

  // If the current page disappears (filters narrowed the result set), step back.
  useEffect(() => {
    if (!query.data) return;
    if (query.data.pages > 0 && page > query.data.pages) {
      updateParams({ page: query.data.pages > 1 ? String(query.data.pages) : null }, false);
    }
  }, [query.data, page, updateParams]);

  function clearAll() {
    setQueryInput('');
    setCountryInput('');
    setSectorInput('');
    setSearchParams(new URLSearchParams(), { replace: true });
  }

  function goToPage(nextPage: number) {
    updateParams({ page: nextPage > 1 ? String(nextPage) : null }, false);
    resultsTopRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }

  const data = query.data;
  const total = data?.total ?? 0;
  const rangeStart = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const rangeEnd = data ? Math.min(page * PAGE_SIZE, total) : 0;
  const updating = query.status === 'loading' && data !== null;

  const filterDescription = [
    country ? `country “${country}”` : null,
    sector ? `sector “${sector}”` : null,
    status ? `status “${statusLabel(status)}”` : null,
  ]
    .filter(Boolean)
    .join(', ');

  let emptyDescription = 'No organization records exist yet.';
  if (activeQuery) {
    emptyDescription = `No organization matches “${activeQuery}”${
      filterDescription ? ` with ${filterDescription}` : ''
    }. Try a shorter name, an alias, a country, a sector or an identifier.`;
  } else if (filterDescription) {
    emptyDescription = `No organization matches ${filterDescription}. Clear one or more filters to widen the search.`;
  }

  return (
    <div className="min-w-0">
      <div className="min-w-0">
        <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
          {isSearch ? 'Organization Search' : 'Organization Profiles'}
        </h1>
        <p className="mt-1.5 max-w-2xl text-[13.5px] leading-6 text-muted">
          {isSearch
            ? 'Search organizations by name, alias, registration identifier, country or sector. Results come from the Verityra database.'
            : 'Browse every organization record. Select a record to open its aliases and source records.'}
        </p>
      </div>

      <Card className="mt-5">
        <CardContent className="p-4 sm:p-5">
          {isSearch ? (
            <label className="relative block">
              <span className="sr-only">Search organizations</span>
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                aria-hidden="true"
              />
              <input
                type="search"
                value={queryInput}
                onChange={(event) => setQueryInput(event.target.value)}
                placeholder="Search by name, alias, registration identifier, country or sector…"
                autoComplete="off"
                spellCheck={false}
                className={cn(fieldClasses, 'h-11 pl-9 text-[14px]')}
              />
            </label>
          ) : null}

          <div
            className={cn(
              'grid grid-cols-1 gap-3 sm:grid-cols-2',
              isSearch ? 'mt-3' : '',
              'lg:grid-cols-[1fr_1fr_180px_auto] lg:items-end',
            )}
          >
            <label className="block min-w-0">
              <span className={labelClasses}>Country</span>
              <input
                type="text"
                value={countryInput}
                onChange={(event) => setCountryInput(event.target.value)}
                placeholder="Any country"
                autoComplete="off"
                className={fieldClasses}
              />
            </label>
            <label className="block min-w-0">
              <span className={labelClasses}>Sector</span>
              <input
                type="text"
                value={sectorInput}
                onChange={(event) => setSectorInput(event.target.value)}
                placeholder="Any sector"
                autoComplete="off"
                className={fieldClasses}
              />
            </label>
            <label className="block min-w-0">
              <span className={labelClasses}>Status</span>
              <select
                value={status}
                onChange={(event) => updateParams({ status: event.target.value || null })}
                className={fieldClasses}
              >
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value || 'all'} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
            <Button
              variant="ghost"
              size="md"
              onClick={clearAll}
              disabled={!hasActiveFilters && !queryInput && !countryInput && !sectorInput}
              className="w-full border border-line sm:col-span-2 lg:col-span-1 lg:w-auto"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset filters
            </Button>
          </div>
        </CardContent>
      </Card>

      <div ref={resultsTopRef} className="mt-4 scroll-mt-24">
        {query.status === 'error' ? (
          <ErrorState
            title="We could not load organizations"
            description={query.error ?? 'The organization request did not complete.'}
            onRetry={query.reload}
          />
        ) : null}
      </div>

      {query.status === 'error' ? null : query.status === 'loading' && data === null ? (
        <>
          <div className="mt-4 flex items-center gap-2 text-[12px] text-muted" role="status">
            <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            Loading organizations…
          </div>
          <ResultSkeleton />
        </>
      ) : data && data.items.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            icon={SearchX}
            title="No organizations found"
            description={emptyDescription}
            actionLabel={
              hasActiveFilters || queryInput || countryInput || sectorInput
                ? 'Clear search and filters'
                : undefined
            }
            onAction={clearAll}
          />
        </div>
      ) : data ? (
        <>
          <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
            <p className="text-[12.5px] text-muted" role="status">
              Showing <span className="font-semibold text-ink">{rangeStart}–{rangeEnd}</span> of{' '}
              <span className="font-semibold text-ink">{total}</span>{' '}
              {total === 1 ? 'organization' : 'organizations'}
              {activeQuery ? (
                <>
                  {' '}
                  for “<span className="font-medium text-ink">{activeQuery}</span>”
                </>
              ) : null}
              {filterDescription ? ` · ${filterDescription}` : ''}
            </p>
            {updating ? (
              <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
                <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                Updating…
              </span>
            ) : null}
          </div>

          <ul
            className={cn(
              'mt-3 space-y-2.5 transition-opacity',
              updating ? 'opacity-60' : 'opacity-100',
            )}
          >
            {data.items.map((organization) => (
              <OrganizationResultRow key={organization.id} organization={organization} />
            ))}
          </ul>

          <Pagination page={data.page} pages={data.pages} onPageChange={goToPage} />
        </>
      ) : null}
    </div>
  );
}
