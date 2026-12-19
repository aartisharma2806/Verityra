import * as Dialog from '@radix-ui/react-dialog';
import {
  ArrowUp,
  Building2,
  CircleAlert,
  CornerDownLeft,
  RefreshCw,
  Search,
  SearchX,
  X,
} from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { useNavigate } from 'react-router-dom';

import { listOrganizations, searchOrganizations } from '../../features/organizations/api';
import { useDebouncedValue } from '../../features/organizations/hooks';
import { statusLabel, statusTone } from '../../features/organizations/labels';
import type { OrganizationResult } from '../../features/organizations/types';
import { cn } from '../../lib/cn';
import { Badge } from '../ui/Badge';
import { Button, buttonClasses } from '../ui/Button';
import { Skeleton } from '../ui/States';
import { dialogContentClass, overlayClass } from '../ui/overlays';

const DIALOG_RESULT_LIMIT = 8;
const SUGGESTION_LIMIT = 4;

type SearchStatus = 'loading' | 'ready' | 'error';

interface SearchDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function SearchDialog({ open, onOpenChange }: SearchDialogProps) {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<OrganizationResult[]>([]);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState<SearchStatus>('ready');
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [activeIndex, setActiveIndex] = useState(0);

  const trimmed = query.trim();
  const debounced = useDebouncedValue(trimmed, 200);
  const loading = status === 'loading';
  const canAct = status === 'ready' && debounced === trimmed && results.length > 0;
  const safeIndex = Math.min(activeIndex, Math.max(results.length - 1, 0));

  useEffect(() => {
    if (open) {
      setQuery('');
      setActiveIndex(0);
      setError(null);
    }
  }, [open]);

  useEffect(() => {
    setActiveIndex(0);
  }, [debounced]);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    setStatus('loading');
    setError(null);
    setResults([]);
    setTotal(0);

    const request = debounced
      ? searchOrganizations({ q: debounced, page_size: DIALOG_RESULT_LIMIT }, controller.signal)
      : listOrganizations(
          { page_size: SUGGESTION_LIMIT, sort: 'name', order: 'asc' },
          controller.signal,
        );

    request
      .then((page) => {
        if (controller.signal.aborted) return;
        setResults(page.items);
        setTotal(page.total);
        setStatus('ready');
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setResults([]);
        setTotal(0);
        setError(caught instanceof Error ? caught.message : 'The search request did not complete.');
        setStatus('error');
      });

    return () => controller.abort();
  }, [open, debounced, reloadKey]);

  function selectOrganization(organization: OrganizationResult) {
    onOpenChange(false);
    navigate(`/organizations/${organization.id}`);
  }

  function openOrganizationSearch() {
    onOpenChange(false);
    navigate(trimmed ? `/organizations/search?q=${encodeURIComponent(trimmed)}` : '/organizations/search');
  }

  function handleInputKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!canAct) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setActiveIndex((safeIndex + 1) % results.length);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActiveIndex((safeIndex - 1 + results.length) % results.length);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const selected = results[safeIndex];
      if (selected) selectOrganization(selected);
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className={overlayClass} />
        <Dialog.Content
          className={cn(
            dialogContentClass,
            'left-1/2 top-[9vh] w-[min(660px,calc(100vw-24px))] -translate-x-1/2 overflow-hidden',
          )}
          onOpenAutoFocus={(event) => {
            event.preventDefault();
            inputRef.current?.focus();
          }}
        >
          <Dialog.Title className="sr-only">Search organizations</Dialog.Title>
          <Dialog.Description className="sr-only">
            Search organizations by name, alias, country, sector or registration identifier.
            Selecting a result opens its profile. Results come from the Verityra database.
          </Dialog.Description>

          <div className="flex items-center gap-2.5 border-b border-line px-4 py-3 sm:px-5">
            <Search className="h-[18px] w-[18px] shrink-0 text-accent" aria-hidden="true" />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={handleInputKeyDown}
              role="combobox"
              aria-label="Search organizations by name, alias or registration identifier"
              aria-expanded={canAct}
              aria-controls={results.length > 0 ? 'org-search-results' : undefined}
              aria-autocomplete="list"
              aria-busy={loading}
              aria-activedescendant={canAct ? `org-option-${safeIndex}` : undefined}
              placeholder="Search by name, alias or registration identifier…"
              autoComplete="off"
              spellCheck={false}
              className="h-8 min-w-0 flex-1 bg-transparent text-[14px] font-medium text-ink placeholder:font-normal placeholder:text-muted focus:outline-none"
            />
            {loading ? (
              <RefreshCw
                className="h-3.5 w-3.5 shrink-0 animate-spin text-muted"
                aria-hidden="true"
              />
            ) : null}
            <kbd className="hidden rounded-md border border-line bg-canvas px-1.5 py-0.5 text-[10px] font-semibold text-muted sm:inline-flex">
              Esc
            </kbd>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close search"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-accent"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <div className="scrollbar-subtle max-h-[56vh] overflow-y-auto p-2">
            <div className="flex items-center justify-between gap-2 px-3 pb-1.5 pt-2">
              <p className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-muted">
                {trimmed ? `Results (${total})` : 'Organizations'}
              </p>
              <span className="hidden text-[11px] text-muted sm:block">
                {trimmed
                  ? total > results.length
                    ? `Showing top ${results.length} of ${total}`
                    : 'Name, alias, identifier, country or sector'
                  : 'Alphabetical'}
              </span>
            </div>

            {loading ? (
              <div className="space-y-1 px-3 py-2" role="status" aria-label="Loading results">
                {[0, 1, 2].map((item) => (
                  <div key={item} className="flex items-start gap-3 py-2" aria-hidden="true">
                    <Skeleton className="h-9 w-9 shrink-0" />
                    <div className="min-w-0 flex-1 space-y-2">
                      <Skeleton className="h-3.5 w-1/2 max-w-[200px]" />
                      <Skeleton className="h-3 w-3/4 max-w-[280px]" />
                    </div>
                  </div>
                ))}
              </div>
            ) : status === 'error' ? (
              <div className="flex flex-col items-center px-6 py-10 text-center" role="alert">
                <span className="flex h-11 w-11 items-center justify-center rounded-card bg-discrepancy-soft text-discrepancy">
                  <CircleAlert className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-3 text-sm font-semibold text-ink">
                  We could not search organizations
                </p>
                <p className="mt-1 max-w-sm text-[12.5px] leading-5 text-muted">
                  {error ?? 'The search request did not complete.'}
                </p>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-4"
                  onClick={() => setReloadKey((value) => value + 1)}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Try again
                </Button>
              </div>
            ) : results.length > 0 ? (
              <ul
                id="org-search-results"
                role="listbox"
                aria-label="Organization results"
                className="space-y-0.5"
              >
                {results.map((organization, index) => {
                  const active = canAct && index === safeIndex;
                  return (
                    <li
                      key={organization.id}
                      id={`org-option-${index}`}
                      role="option"
                      aria-selected={active}
                    >
                      <button
                        type="button"
                        tabIndex={-1}
                        onMouseEnter={() => setActiveIndex(index)}
                        onClick={() => selectOrganization(organization)}
                        className={cn(
                          'flex w-full items-start gap-3 rounded-control px-3 py-2.5 text-left transition-colors',
                          active ? 'bg-brand-tint' : 'bg-transparent',
                        )}
                      >
                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-control bg-surface text-brand shadow-card">
                          <Building2 className="h-4 w-4" strokeWidth={1.9} aria-hidden="true" />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
                            <span className="break-words text-[13.5px] font-semibold text-ink">
                              {organization.canonical_name}
                            </span>
                            {organization.matched_on === 'alias' && organization.matched_alias ? (
                              <span className="text-[11px] font-medium text-accent-strong">
                                alias: {organization.matched_alias}
                              </span>
                            ) : null}
                          </span>
                          <span className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11.5px] text-muted">
                            <span className="break-all font-mono text-[11px]">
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
                            <span className="sm:hidden">
                              · {organization.alias_count}{' '}
                              {organization.alias_count === 1 ? 'alias' : 'aliases'} ·{' '}
                              {organization.source_count}{' '}
                              {organization.source_count === 1 ? 'source' : 'sources'}
                            </span>
                          </span>
                        </span>
                        <span className="hidden shrink-0 flex-col items-end gap-1.5 sm:flex">
                          <Badge tone={statusTone(organization.status)}>
                            {statusLabel(organization.status)}
                          </Badge>
                          <span className="text-[10.5px] text-muted">
                            {organization.source_count}{' '}
                            {organization.source_count === 1 ? 'source' : 'sources'}
                          </span>
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            ) : trimmed ? (
              <div className="flex flex-col items-center px-6 py-10 text-center">
                <span className="flex h-11 w-11 items-center justify-center rounded-card bg-accent-tint text-accent-strong">
                  <SearchX className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-3 text-sm font-semibold text-ink">No organizations found</p>
                <p className="mt-1 max-w-sm text-[12.5px] leading-5 text-muted">
                  No organization matches “{trimmed}”. Try a shorter name, an alias, a country, a
                  sector or an identifier.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    setQuery('');
                    setActiveIndex(0);
                    inputRef.current?.focus();
                  }}
                  className={buttonClasses({ variant: 'secondary', size: 'sm', className: 'mt-4' })}
                >
                  Clear search
                </button>
              </div>
            ) : (
              <div className="flex flex-col items-center px-6 py-10 text-center">
                <span className="flex h-11 w-11 items-center justify-center rounded-card bg-accent-tint text-accent-strong">
                  <SearchX className="h-5 w-5" aria-hidden="true" />
                </span>
                <p className="mt-3 text-sm font-semibold text-ink">No organizations yet</p>
                <p className="mt-1 max-w-sm text-[12.5px] leading-5 text-muted">
                  The database has no organization records yet. Create one through the Verityra API,
                  then search again.
                </p>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-canvas/60 px-4 py-2.5 text-[11px] text-muted sm:px-5">
            <span className="hidden items-center gap-3 sm:flex">
              <span className="flex items-center gap-1">
                <ArrowUp className="h-3 w-3" aria-hidden="true" />
                <span>↑↓</span>
              </span>
              to move
              <span className="flex items-center gap-1">
                <CornerDownLeft className="h-3 w-3" aria-hidden="true" />
                Enter
              </span>
              to open
            </span>
            <button
              type="button"
              onClick={openOrganizationSearch}
              className="rounded-md font-semibold text-accent-strong transition-colors hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {trimmed ? 'Open Organization Search for filters and more results' : 'Browse all organizations'}
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
