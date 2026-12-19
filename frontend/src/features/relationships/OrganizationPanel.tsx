import {
  ArrowLeft,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpRight,
  Info,
  Network,
  RefreshCw,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';

import { Badge } from '../../components/ui/Badge';
import { Button, buttonClasses } from '../../components/ui/Button';
import { cn } from '../../lib/cn';
import { statusLabel, statusTone } from '../organizations/labels';
import {
  relationshipStatusLabel,
  relationshipStatusTone,
  relationshipTypeLabel,
} from './labels';
import type { GraphEdge, GraphNode } from './types';

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</dt>
      <dd className="mt-0.5 break-words text-[12.5px] font-medium leading-5 text-ink">{children}</dd>
    </div>
  );
}

export function OrganizationPanel({
  node,
  edges,
  nodesById,
  expanding,
  onExpand,
  onSelectEdge,
  onClose,
}: {
  node: GraphNode;
  edges: GraphEdge[];
  nodesById: Map<string, GraphNode>;
  expanding: boolean;
  onExpand: (nodeId: string) => void;
  onSelectEdge: (edgeId: string) => void;
  onClose: () => void;
}) {
  const related = edges.filter(
    (edge) =>
      edge.source_organization_id === node.id || edge.target_organization_id === node.id,
  );

  return (
    <div className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted">
            Organization
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h2 className="break-words text-[18px] font-semibold leading-6 tracking-[-0.015em] text-ink">
              {node.canonical_name}
            </h2>
            <Badge tone={statusTone(node.status)}>{statusLabel(node.status)}</Badge>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close organization details"
          className="-mr-1 -mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <dl className="grid grid-cols-1 gap-x-4 gap-y-3 rounded-card border border-line bg-canvas/60 p-3.5 sm:grid-cols-2">
        <Field label="Registration identifier">
          {node.registration_identifier ? (
            <span className="break-all font-mono text-[12px]">{node.registration_identifier}</span>
          ) : (
            <span className="font-normal text-muted">Not recorded</span>
          )}
        </Field>
        <Field label="Country">{node.country}</Field>
        <Field label="Sector">
          {node.sector ?? <span className="font-normal text-muted">Not recorded</span>}
        </Field>
        <Field label="Address">
          {node.address ?? <span className="font-normal text-muted">Not recorded</span>}
        </Field>
      </dl>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-1">
        <Button
          size="md"
          onClick={() => onExpand(node.id)}
          disabled={expanding}
          className="w-full"
        >
          {expanding ? (
            <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Network className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {expanding ? 'Loading connections…' : 'Expand connections'}
        </Button>
        <Link
          to={`/organizations/${node.id}`}
          className={buttonClasses({ variant: 'secondary', size: 'md', className: 'w-full' })}
        >
          Open full profile
          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>
      <p className="-mt-1 text-[11px] leading-4 text-muted">
        Expand loads documented links of this organization from the database and adds them to the
        current graph.
      </p>

      <section aria-label="Relationships in this graph">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-[13px] font-semibold text-ink">Relationships in this graph</h3>
          <Badge tone="outline">{related.length}</Badge>
        </div>
        {related.length === 0 ? (
          <p className="mt-2 rounded-control border border-dashed border-lavender bg-brand-tint/35 px-3 py-3 text-[12px] leading-5 text-muted">
            No matching relationships are loaded for this organization. Use Expand connections to
            load its links from the database.
          </p>
        ) : (
          <ul className="mt-2 space-y-2">
            {related.map((edge) => {
              const outgoing = edge.source_organization_id === node.id;
              const otherId = outgoing ? edge.target_organization_id : edge.source_organization_id;
              const other = nodesById.get(otherId);
              const DirectionIcon = !edge.directed
                ? ArrowLeftRight
                : outgoing
                  ? ArrowRight
                  : ArrowLeft;
              return (
                <li key={edge.id}>
                  <button
                    type="button"
                    onClick={() => onSelectEdge(edge.id)}
                    className="w-full rounded-control border border-line bg-surface px-3 py-2.5 text-left transition-colors hover:border-lavender hover:bg-brand-tint/30 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                  >
                    <span className="flex items-start justify-between gap-2">
                      <span className="min-w-0">
                        <span className="flex items-center gap-1.5 text-[12.5px] font-semibold text-ink">
                          <DirectionIcon
                            className="h-3.5 w-3.5 shrink-0 text-accent-strong"
                            aria-hidden="true"
                          />
                          <span className="break-words">{relationshipTypeLabel(edge.relationship_type)}</span>
                        </span>
                        <span className="mt-0.5 block break-words text-[12px] leading-5 text-muted">
                          {other?.canonical_name ?? 'Organization'}
                        </span>
                      </span>
                      <Badge tone={relationshipStatusTone(edge.status)} className="shrink-0">
                        {relationshipStatusLabel(edge.status)}
                      </Badge>
                    </span>
                    <span className="mt-1.5 block text-[11px] text-muted">
                      {edge.evidence_count} stored {edge.evidence_count === 1 ? 'evidence row' : 'evidence rows'}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <div
        className={cn(
          'flex items-start gap-2.5 rounded-card border border-line bg-brand-tint/50 px-3 py-2.5 text-[11.5px] leading-5 text-ink',
        )}
      >
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent-strong" aria-hidden="true" />
        <p className="min-w-0">
          Links come only from stored records. A shared address or supplier link does not prove
          ownership or control.
        </p>
      </div>
    </div>
  );
}
