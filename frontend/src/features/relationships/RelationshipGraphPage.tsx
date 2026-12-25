import {
  Check,
  CircleAlert,
  Network,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { useWorkspace } from '../../app/workspace';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card, CardContent } from '../../components/ui/Card';
import { EmptyState, ErrorState, Skeleton } from '../../components/ui/States';
import { cn } from '../../lib/cn';
import { searchOrganizations } from '../organizations/api';
import { useApiQuery, useDebouncedValue } from '../organizations/hooks';
import { fieldClasses, labelClasses } from '../organizations/labels';
import type { OrganizationResult } from '../organizations/types';
import { getRelationshipGraph, getRelationshipStats, getRelationshipTypes } from './api';
import { AddRelationshipDialog } from './dialogs';
import { GraphCanvas } from './GraphCanvas';
import {
  isRelationshipStatus,
  isRelationshipType,
  RELATIONSHIP_TYPE_LABELS,
  RELATIONSHIP_TYPE_VALUES,
  relationshipStatusLabel,
} from './labels';
import { OrganizationPanel } from './OrganizationPanel';
import { RelationshipPanel, RelationshipPanelEmpty } from './RelationshipPanel';
import type {
  GraphEdge,
  GraphNode,
  RelationshipDetail,
  RelationshipStats,
  RelationshipStatus,
  RelationshipType,
  RelationshipTypeInfo,
} from './types';

type Message = { tone: 'success' | 'info' | 'error'; text: string };

function errorText(caught: unknown): string {
  if (caught instanceof Error) return caught.message;
  return 'The request did not complete.';
}

function plural(count: number, singular: string, pluralForm = `${singular}s`): string {
  return count === 1 ? singular : pluralForm;
}

function StatCard({
  label,
  value,
  hint,
  active,
  onClick,
  tone = 'default',
}: {
  label: string;
  value: number;
  hint: string;
  active: boolean;
  onClick: () => void;
  tone?: 'default' | 'verified' | 'pending' | 'discrepancy';
}) {
  const dotTone: Record<string, string> = {
    default: 'bg-brand',
    verified: 'bg-verified',
    pending: 'bg-pending',
    discrepancy: 'bg-discrepancy',
  };
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'rounded-card border p-4 text-left shadow-card transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent',
        active
          ? 'border-accent bg-brand-tint/60'
          : 'border-line bg-surface hover:border-lavender hover:bg-brand-tint/25',
      )}
    >
      <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">
        <span aria-hidden="true" className={cn('h-1.5 w-1.5 rounded-full', dotTone[tone])} />
        {label}
      </span>
      <span className="mt-1.5 block text-[26px] font-semibold leading-8 tracking-[-0.03em] text-ink tabular-nums">
        {value}
      </span>
      <span className="block text-[11.5px] leading-4 text-muted">{hint}</span>
    </button>
  );
}

function LegendSample({ status }: { status: RelationshipStatus }) {
  const stroke =
    status === 'verified'
      ? 'var(--color-verified)'
      : status === 'proposed'
        ? 'var(--color-pending)'
        : 'var(--color-discrepancy)';
  const dash = status === 'proposed' ? '6 4' : status === 'rejected' ? '1.5 4' : undefined;
  return (
    <svg width="28" height="10" viewBox="0 0 28 10" aria-hidden="true" className="shrink-0">
      <line
        x1="1"
        y1="5"
        x2="27"
        y2="5"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeDasharray={dash}
        style={{ stroke }}
      />
    </svg>
  );
}

export function RelationshipGraphPage() {
  const { canWriteData } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();

  const statusParam = searchParams.get('status') ?? '';
  const statusFilter: '' | RelationshipStatus = isRelationshipStatus(statusParam) ? statusParam : '';
  const typeParam = searchParams.get('type') ?? '';
  const typeFilter: '' | RelationshipType = isRelationshipType(typeParam) ? typeParam : '';

  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([]);
  const [graphEdges, setGraphEdges] = useState<GraphEdge[]>([]);
  const nodesRef = useRef<GraphNode[]>([]);
  const edgesRef = useRef<GraphEdge[]>([]);
  const [graphLoading, setGraphLoading] = useState(true);
  const [graphUpdating, setGraphUpdating] = useState(false);
  const [graphError, setGraphError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [graphKey, setGraphKey] = useState(0);
  const [statsKey, setStatsKey] = useState(0);
  const [detailKey, setDetailKey] = useState(0);
  const [canvasResetKey, setCanvasResetKey] = useState(0);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [expandingId, setExpandingId] = useState<string | null>(null);
  const [message, setMessage] = useState<Message | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const pendingSelectEdgeRef = useRef<string | null>(null);

  const [query, setQuery] = useState('');
  const debouncedQuery = useDebouncedValue(query.trim(), 220);
  const [searchResults, setSearchResults] = useState<OrganizationResult[] | null>(null);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);

  const updateParams = (patch: Record<string, string | null>) => {
    setSearchParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        Object.entries(patch).forEach(([key, value]) => {
          if (value === null || value === '') next.delete(key);
          else next.set(key, value);
        });
        return next;
      },
      { replace: true },
    );
  };

  const stats = useApiQuery<RelationshipStats>((signal) => getRelationshipStats(signal), [
    statsKey,
  ]);
  const typesQuery = useApiQuery<RelationshipTypeInfo[]>(
    (signal) => getRelationshipTypes(signal),
    [],
  );
  const types = typesQuery.data ?? [];

  const typeOptions = useMemo(
    () =>
      types.length > 0
        ? types.map((item) => ({ value: item.value, label: item.label }))
        : RELATIONSHIP_TYPE_VALUES.map((value) => ({
            value,
            label: RELATIONSHIP_TYPE_LABELS[value],
          })),
    [types],
  );

  function applyGraph(incomingNodes: GraphNode[], incomingEdges: GraphEdge[], replace: boolean) {
    const nodeMap = new Map<string, GraphNode>(
      (replace ? [] : nodesRef.current).map((node) => [node.id, node]),
    );
    const edgeMap = new Map<string, GraphEdge>(
      (replace ? [] : edgesRef.current).map((edge) => [edge.id, edge]),
    );
    const beforeNodes = nodeMap.size;
    const beforeEdges = edgeMap.size;
    incomingNodes.forEach((node) => nodeMap.set(node.id, node));
    incomingEdges.forEach((edge) => edgeMap.set(edge.id, edge));
    const nextNodes = Array.from(nodeMap.values()).sort((left, right) =>
      left.canonical_name.localeCompare(right.canonical_name),
    );
    const nextEdges = Array.from(edgeMap.values());
    nodesRef.current = nextNodes;
    edgesRef.current = nextEdges;
    setGraphNodes(nextNodes);
    setGraphEdges(nextEdges);
    return {
      nodes: nextNodes,
      edges: nextEdges,
      addedNodes: nodeMap.size - beforeNodes,
      addedEdges: edgeMap.size - beforeEdges,
    };
  }

  // Load the graph for the active filters, or reload after a change.
  useEffect(() => {
    const controller = new AbortController();
    const hadData = nodesRef.current.length > 0;
    if (hadData) setGraphUpdating(true);
    else setGraphLoading(true);
    setGraphError(null);

    getRelationshipGraph(
      { status: statusFilter, relationship_type: typeFilter },
      controller.signal,
    )
      .then((response) => {
        if (controller.signal.aborted) return;
        const result = applyGraph(response.nodes, response.edges, true);
        setLoaded(true);
        const pendingEdge = pendingSelectEdgeRef.current;
        if (pendingEdge) {
          pendingSelectEdgeRef.current = null;
          if (result.edges.some((edge) => edge.id === pendingEdge)) {
            setSelectedEdgeId(pendingEdge);
            setSelectedNodeId(null);
          }
        } else {
          if (selectedEdgeId && !result.edges.some((edge) => edge.id === selectedEdgeId)) {
            setSelectedEdgeId(null);
          }
          if (selectedNodeId && !result.nodes.some((node) => node.id === selectedNodeId)) {
            setSelectedNodeId(null);
          }
        }
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        if (hadData) {
          setMessage({
            tone: 'error',
            text: `The graph could not be refreshed. ${errorText(caught)}`,
          });
        } else {
          setGraphError(errorText(caught));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setGraphLoading(false);
          setGraphUpdating(false);
        }
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, typeFilter, graphKey]);

  // Search organizations to add to the graph.
  useEffect(() => {
    if (!debouncedQuery) {
      setSearchResults(null);
      setSearchError(null);
      setSearchLoading(false);
      return;
    }
    const controller = new AbortController();
    setSearchLoading(true);
    setSearchError(null);
    searchOrganizations({ q: debouncedQuery, page_size: 6 }, controller.signal)
      .then((page) => {
        if (controller.signal.aborted) return;
        setSearchResults(page.items);
      })
      .catch((caught: unknown) => {
        if (controller.signal.aborted) return;
        if (caught instanceof DOMException && caught.name === 'AbortError') return;
        setSearchResults([]);
        setSearchError(errorText(caught));
      })
      .finally(() => {
        if (!controller.signal.aborted) setSearchLoading(false);
      });
    return () => controller.abort();
  }, [debouncedQuery]);

  async function expandOrganization(organizationId: string, organizationName?: string) {
    if (expandingId) return;
    setExpandingId(organizationId);
    setMessage(null);
    try {
      const response = await getRelationshipGraph({
        organization_id: organizationId,
        depth: 1,
        status: statusFilter,
        relationship_type: typeFilter,
      });
      const result = applyGraph(response.nodes, response.edges, false);
      setSelectedNodeId(organizationId);
      setSelectedEdgeId(null);
      const name =
        organizationName ??
        result.nodes.find((node) => node.id === organizationId)?.canonical_name ??
        'This organization';
      if (result.addedNodes > 0 || result.addedEdges > 0) {
        setMessage({
          tone: 'success',
          text: `Expanded ${name}. Added ${result.addedNodes} ${plural(result.addedNodes, 'organization')} and ${result.addedEdges} ${plural(result.addedEdges, 'relationship')} to the graph.`,
        });
      } else {
        setMessage({
          tone: 'info',
          text: `No new connections were added for ${name} with the current filters.`,
        });
      }
    } catch (caught) {
      setMessage({ tone: 'error', text: errorText(caught) });
    } finally {
      setExpandingId(null);
    }
  }

  async function addFromSearch(result: OrganizationResult) {
    setSearchOpen(false);
    setQuery('');
    setSearchResults(null);
    await expandOrganization(result.id, result.canonical_name);
  }

  function handleCreated(created: RelationshipDetail) {
    setMessage({
      tone: 'success',
      text: `Proposed relationship created between ${created.source_organization.canonical_name} and ${created.target_organization.canonical_name}. It stays proposed until a reviewer verifies it.`,
    });
    pendingSelectEdgeRef.current = created.id;
    updateParams({ status: null, type: null });
    setSelectedNodeId(null);
    setSelectedEdgeId(created.id);
    setGraphKey((key) => key + 1);
    setStatsKey((key) => key + 1);
    setDetailKey((key) => key + 1);
  }

  function handleRelationshipChanged(text: string) {
    setMessage({ tone: 'success', text });
    setDetailKey((key) => key + 1);
    setGraphKey((key) => key + 1);
    setStatsKey((key) => key + 1);
  }

  function resetGraphView() {
    updateParams({ status: null, type: null });
    setQuery('');
    setSearchResults(null);
    setSearchOpen(false);
    setSelectedNodeId(null);
    setSelectedEdgeId(null);
    pendingSelectEdgeRef.current = null;
    setCanvasResetKey((key) => key + 1);
    setGraphKey((key) => key + 1);
    setStatsKey((key) => key + 1);
    setMessage({ tone: 'info', text: 'Graph view reset to all recorded relationships.' });
  }

  function clearFilters() {
    updateParams({ status: null, type: null });
  }

  function selectNode(nodeId: string) {
    setSelectedNodeId(nodeId);
    setSelectedEdgeId(null);
  }

  function selectEdge(edgeId: string) {
    setSelectedEdgeId(edgeId);
    setSelectedNodeId(null);
  }

  const hasFilters = Boolean(statusFilter || typeFilter);
  const statsData = stats.data;
  const nodesById = useMemo(() => new Map(graphNodes.map((node) => [node.id, node])), [graphNodes]);
  const selectedNode = selectedNodeId
    ? graphNodes.find((node) => node.id === selectedNodeId) ?? null
    : null;
  const emptyDescription = hasFilters
    ? 'No recorded relationships match the current status or type filter. Clear the filters to see the full graph.'
    : 'No documented relationships are stored yet. Add a relationship with evidence from a source record to start the graph.';

  return (
    <div className="min-w-0">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h1 className="text-[26px] font-semibold leading-8 tracking-[-0.025em] text-ink sm:text-[28px]">
            Relationship Graph
          </h1>
          <p className="mt-1.5 max-w-3xl text-[13.5px] leading-6 text-muted">
            Explore documented links between organizations. Every edge comes from stored evidence,
            and proposed links stay separate from verified facts.
          </p>
        </div>
        {canWriteData ? (
          <Button size="md" onClick={() => setAddOpen(true)} className="w-full sm:w-auto">
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add relationship
          </Button>
        ) : null}
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard
          label="All relationships"
          value={statsData?.total ?? 0}
          hint="All recorded links"
          tone="default"
          active={!statusFilter}
          onClick={clearFilters}
        />
        <StatCard
          label="Verified"
          value={statsData?.verified ?? 0}
          hint="Confirmed by a reviewer"
          tone="verified"
          active={statusFilter === 'verified'}
          onClick={() => updateParams({ status: statusFilter === 'verified' ? null : 'verified' })}
        />
        <StatCard
          label="Proposed"
          value={statsData?.proposed ?? 0}
          hint="Leads, not verified facts"
          tone="pending"
          active={statusFilter === 'proposed'}
          onClick={() => updateParams({ status: statusFilter === 'proposed' ? null : 'proposed' })}
        />
        <StatCard
          label="Rejected"
          value={statsData?.rejected ?? 0}
          hint="Not accepted by a reviewer"
          tone="discrepancy"
          active={statusFilter === 'rejected'}
          onClick={() => updateParams({ status: statusFilter === 'rejected' ? null : 'rejected' })}
        />
      </div>

      {message ? (
        <div
          role={message.tone === 'error' ? 'alert' : 'status'}
          className={cn(
            'mt-4 flex items-start justify-between gap-3 rounded-card border px-3.5 py-2.5 text-[12.5px] leading-5 text-ink',
            message.tone === 'error'
              ? 'border-discrepancy/40 bg-discrepancy-soft'
              : message.tone === 'success'
                ? 'border-verified/30 bg-verified-soft'
                : 'border-line bg-brand-tint/60',
          )}
        >
          <span className="flex min-w-0 items-start gap-2">
            {message.tone === 'error' ? (
              <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-discrepancy" aria-hidden="true" />
            ) : (
              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-verified" aria-hidden="true" />
            )}
            <span className="break-words">{message.text}</span>
          </span>
          <button
            type="button"
            onClick={() => setMessage(null)}
            aria-label="Dismiss message"
            className="flex h-6 w-6 shrink-0 items-center justify-center rounded-control text-muted hover:bg-surface hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      <Card className="mt-4">
        <CardContent className="p-4 sm:p-5">
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,250px)_auto] lg:items-end">
            <div className="relative min-w-0">
              <label className="block min-w-0">
                <span className={labelClasses}>Search organizations to add to the graph</span>
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                    aria-hidden="true"
                  />
                  <input
                    type="text"
                    value={query}
                    onChange={(event) => {
                      const next = event.target.value;
                      setQuery(next);
                      if (next.trim()) setSearchOpen(true);
                      else {
                        setSearchOpen(false);
                        setSearchResults(null);
                      }
                    }}
                    onFocus={() => {
                      if (query.trim()) setSearchOpen(true);
                    }}
                    onKeyDown={(event) => {
                      if (event.key === 'Escape') {
                        setSearchOpen(false);
                        setQuery('');
                        setSearchResults(null);
                      }
                    }}
                    role="combobox"
                    aria-label="Search organizations to add to the graph"
                    aria-expanded={searchOpen && Boolean(debouncedQuery)}
                    aria-controls="relationship-org-search-results"
                    aria-autocomplete="list"
                    autoComplete="off"
                    spellCheck={false}
                    placeholder="Name, alias or registration identifier…"
                    className={cn(fieldClasses, 'pl-9', query ? 'pr-9' : '')}
                  />
                  {searchLoading ? (
                    <RefreshCw
                      className="pointer-events-none absolute right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 animate-spin text-muted"
                      aria-hidden="true"
                    />
                  ) : query ? (
                    <button
                      type="button"
                      aria-label="Clear organization search"
                      onClick={() => {
                        setQuery('');
                        setSearchResults(null);
                        setSearchOpen(false);
                      }}
                      className="absolute right-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  ) : null}
                </div>
              </label>

              {searchOpen && debouncedQuery ? (
                <div
                  id="relationship-org-search-results"
                  className="absolute left-0 right-0 top-full z-30 mt-1.5 overflow-hidden rounded-card border border-line bg-surface p-1.5 shadow-popover"
                >
                  {searchError ? (
                    <p className="px-2.5 py-2 text-[12px] text-discrepancy" role="alert">
                      {searchError}
                    </p>
                  ) : searchResults && searchResults.length === 0 ? (
                    <p className="px-2.5 py-2 text-[12px] text-muted">
                      No organization matches “{debouncedQuery}”.
                    </p>
                  ) : (
                    <ul className="space-y-0.5" role="listbox" aria-label="Organization search results">
                      {(searchResults ?? []).map((result) => (
                        <li key={result.id} role="option" aria-selected="false">
                          <button
                            type="button"
                            onClick={() => addFromSearch(result)}
                            className="flex w-full items-start justify-between gap-2 rounded-control px-2.5 py-2 text-left transition-colors hover:bg-brand-tint focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                          >
                            <span className="min-w-0">
                              <span className="block break-words text-[12.5px] font-semibold leading-5 text-ink">
                                {result.canonical_name}
                              </span>
                              <span className="mt-0.5 block break-all font-mono text-[10.5px] leading-4 text-muted">
                                {result.registration_identifier ?? 'No identifier'} · {result.country}
                              </span>
                            </span>
                            <span className="mt-0.5 inline-flex shrink-0 items-center gap-1 text-[10.5px] font-semibold text-accent-strong">
                              Add
                              <Plus className="h-3 w-3" aria-hidden="true" />
                            </span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ) : null}
            </div>

            <label className="block min-w-0">
              <span className={labelClasses}>Relationship type</span>
              <select
                value={typeFilter}
                onChange={(event) => updateParams({ type: event.target.value || null })}
                className={fieldClasses}
              >
                <option value="">All relationship types</option>
                {typeOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>

            <Button
              variant="secondary"
              size="md"
              onClick={resetGraphView}
              className="w-full border border-line lg:w-auto"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset view
            </Button>
          </div>
          {hasFilters ? (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11.5px] text-muted">
              <span>Active filters:</span>
              {statusFilter ? (
                <Badge tone="neutral">Status: {relationshipStatusLabel(statusFilter)}</Badge>
              ) : null}
              {typeFilter ? (
                <Badge tone="neutral">Type: {RELATIONSHIP_TYPE_LABELS[typeFilter]}</Badge>
              ) : null}
              <button
                type="button"
                onClick={clearFilters}
                className="font-semibold text-accent-strong hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              >
                Clear filters
              </button>
            </div>
          ) : null}
        </CardContent>
      </Card>

      <div className="mt-4 grid grid-cols-1 items-start gap-5 xl:grid-cols-12">
        <div className="min-w-0 xl:col-span-8">
          <Card className="min-w-0">
            <CardContent className="p-4 sm:p-5">
              <div className="flex flex-col gap-2.5 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <h2 className="text-[15px] font-semibold leading-6 tracking-[-0.01em] text-ink">
                    Relationship map
                  </h2>
                  <p className="mt-0.5 text-[12px] leading-5 text-muted" role="status">
                    Showing <span className="font-semibold text-ink">{graphNodes.length}</span>{' '}
                    {plural(graphNodes.length, 'organization')} and{' '}
                    <span className="font-semibold text-ink">{graphEdges.length}</span>{' '}
                    {plural(graphEdges.length, 'relationship')}
                    {graphUpdating ? ' · Updating…' : ''}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[11px] font-medium text-muted">
                  {(['verified', 'proposed', 'rejected'] as RelationshipStatus[]).map((status) => (
                    <span key={status} className="inline-flex items-center gap-1.5">
                      <LegendSample status={status} />
                      {relationshipStatusLabel(status)}
                    </span>
                  ))}
                  <span className="inline-flex items-center gap-1.5">
                    <svg width="20" height="10" viewBox="0 0 20 10" aria-hidden="true">
                      <line
                        x1="1"
                        y1="5"
                        x2="14"
                        y2="5"
                        strokeWidth="2"
                        style={{ stroke: 'var(--color-muted)' }}
                      />
                      <path d="M 13 1.5 L 19 5 L 13 8.5 z" style={{ fill: 'var(--color-muted)' }} />
                    </svg>
                    Directed
                  </span>
                </div>
              </div>

              <div className="mt-3">
                {graphError && graphNodes.length === 0 ? (
                  <ErrorState
                    compact
                    title="We could not load the relationship graph"
                    description={graphError}
                    onRetry={() => setGraphKey((key) => key + 1)}
                  />
                ) : graphLoading && graphNodes.length === 0 ? (
                  <div role="status">
                    <span className="sr-only">Loading relationship graph…</span>
                    <Skeleton className="h-[440px] w-full rounded-card sm:h-[520px] xl:h-[620px]" />
                  </div>
                ) : loaded && graphNodes.length === 0 ? (
                  <EmptyState
                    compact
                    icon={Network}
                    title={hasFilters ? 'No relationships in this view' : 'No relationships yet'}
                    description={emptyDescription}
                    actionLabel={hasFilters ? 'Clear filters' : canWriteData ? 'Add relationship' : undefined}
                    onAction={hasFilters ? clearFilters : canWriteData ? () => setAddOpen(true) : undefined}
                  />
                ) : (
                  <GraphCanvas
                    nodes={graphNodes}
                    edges={graphEdges}
                    selectedNodeId={selectedNodeId}
                    selectedEdgeId={selectedEdgeId}
                    resetKey={canvasResetKey}
                    onSelectNode={selectNode}
                    onSelectEdge={selectEdge}
                  />
                )}
              </div>

              <p className="mt-2.5 text-[11.5px] leading-4 text-muted">
                Solid green edges are verified. Dashed amber edges are proposed leads, not verified
                facts. Dotted rose edges are rejected. Shared addresses have no arrow and do not
                prove ownership or control.
              </p>
            </CardContent>
          </Card>
        </div>

        <div className="min-w-0 xl:col-span-4">
          <Card>
            <CardContent className="p-4 sm:p-5">
              {selectedEdgeId ? (
                <RelationshipPanel
                  key={selectedEdgeId}
                  relationshipId={selectedEdgeId}
                  refreshKey={detailKey}
                  onChanged={handleRelationshipChanged}
                  onSelectNode={selectNode}
                  onClose={() => setSelectedEdgeId(null)}
                />
              ) : selectedNode ? (
                <OrganizationPanel
                  node={selectedNode}
                  edges={graphEdges}
                  nodesById={nodesById}
                  expanding={expandingId === selectedNode.id}
                  onExpand={(nodeId) => expandOrganization(nodeId)}
                  onSelectEdge={selectEdge}
                  onClose={() => setSelectedNodeId(null)}
                />
              ) : (
                <RelationshipPanelEmpty />
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      <AddRelationshipDialog
        open={addOpen && canWriteData}
        onOpenChange={setAddOpen}
        types={types}
        onCreated={handleCreated}
      />
    </div>
  );
}
