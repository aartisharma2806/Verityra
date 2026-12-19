import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from 'd3-force';
import { Building2, Maximize2, Minus, Plus } from 'lucide-react';
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from 'react';

import { cn } from '../../lib/cn';
import { relationshipTypeEdgeLabel } from './labels';
import type { GraphEdge, GraphNode, RelationshipStatus } from './types';

const MIN_ZOOM = 0.3;
const MAX_ZOOM = 2.4;
const NODE_RADIUS = 26;

const STATUS_COLOR: Record<RelationshipStatus, string> = {
  proposed: 'var(--color-pending)',
  verified: 'var(--color-verified)',
  rejected: 'var(--color-discrepancy)',
};

const STATUS_DASH: Record<RelationshipStatus, string | undefined> = {
  proposed: '8 6',
  verified: undefined,
  rejected: '2 6',
};

interface SimNode extends GraphNode, SimulationNodeDatum {
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
  fx?: number | null;
  fy?: number | null;
}

interface SimLink extends SimulationLinkDatum<SimNode> {
  id: string;
  source: string | SimNode;
  target: string | SimNode;
}

type DragState =
  | { type: 'pan'; pointerId: number; startX: number; startY: number; originX: number; originY: number }
  | { type: 'node'; pointerId: number; id: string };

interface ViewState {
  zoom: number;
  x: number;
  y: number;
}

interface GraphCanvasProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  resetKey: number;
  onSelectNode: (nodeId: string) => void;
  onSelectEdge: (edgeId: string) => void;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function labelLines(name: string): string[] {
  if (name.length <= 19) return [name];
  const words = name.split(/\s+/);
  let first = '';
  let second = '';
  for (const word of words) {
    if (!second && `${first} ${word}`.trim().length <= 19) {
      first = `${first} ${word}`.trim();
    } else {
      second = `${second} ${word}`.trim();
    }
  }
  if (second.length > 20) second = `${second.slice(0, 19)}…`;
  return second ? [first, second] : [first];
}

export function GraphCanvas({
  nodes,
  edges,
  selectedNodeId,
  selectedEdgeId,
  resetKey,
  onSelectNode,
  onSelectEdge,
}: GraphCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const simulationRef = useRef<Simulation<SimNode, SimLink> | null>(null);
  const dragRef = useRef<DragState | null>(null);
  const lastResetKeyRef = useRef(resetKey);

  const [size, setSize] = useState({ width: 800, height: 520 });
  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>({});
  const [view, setView] = useState<ViewState>({ zoom: 1, x: 0, y: 0 });
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null);

  const sizeRef = useRef(size);
  sizeRef.current = size;
  const viewRef = useRef(view);
  viewRef.current = view;

  function fitToNodes(list: SimNode[]) {
    const { width, height } = sizeRef.current;
    if (list.length === 0 || width < 20 || height < 20) {
      setView({ zoom: 1, x: 0, y: 0 });
      return;
    }
    const xs = list.map((node) => node.x ?? width / 2);
    const ys = list.map((node) => node.y ?? height / 2);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const spanX = Math.max(maxX - minX, 90);
    const spanY = Math.max(maxY - minY, 100);
    // Leave room for the two-line node labels (up to 200 graph units wide, 50 tall).
    // Padding shrinks on narrow screens so the whole graph still fits.
    const padX = Math.min(250, width * 0.36);
    const padY = Math.min(230, height * 0.38);
    const nextZoom = clamp(
      Math.min((width - padX) / spanX, (height - padY) / spanY),
      MIN_ZOOM,
      1.3,
    );
    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;
    setView({
      zoom: nextZoom,
      x: width / 2 - centerX * nextZoom,
      y: height / 2 - centerY * nextZoom,
    });
  }

  // Track the container size so the layout uses real pixels at every breakpoint.
  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const applyMeasurement = (rectWidth: number, rectHeight: number) => {
      const width = Math.max(280, Math.round(rectWidth));
      const height = Math.max(320, Math.round(rectHeight));
      setSize((current) =>
        current.width === width && current.height === height ? current : { width, height },
      );
    };
    // Measure now so the first layout and fit use the real container size even before
    // the ResizeObserver callback fires.
    const initialRect = element.getBoundingClientRect();
    applyMeasurement(initialRect.width, initialRect.height);
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) return;
      applyMeasurement(entry.contentRect.width, entry.contentRect.height);
    });
    observer.observe(element);
    const handleWindowResize = () => {
      const rect = element.getBoundingClientRect();
      applyMeasurement(rect.width, rect.height);
    };
    window.addEventListener('resize', handleWindowResize);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', handleWindowResize);
    };
  }, []);

  // Build and run the force simulation whenever nodes, edges or canvas size change.
  useEffect(() => {
    const { width, height } = size;
    if (width < 20 || height < 20) return;

    const previous = new Map<string, { x?: number; y?: number; vx?: number; vy?: number }>();
    const existing = simulationRef.current;
    if (existing) {
      for (const node of existing.nodes()) {
        previous.set(node.id, { x: node.x, y: node.y, vx: node.vx, vy: node.vy });
      }
    }

    const simNodes: SimNode[] = nodes.map((node, index) => {
      const prev = previous.get(node.id);
      if (prev && prev.x !== undefined && prev.y !== undefined) {
        return { ...node, x: prev.x, y: prev.y, vx: prev.vx ?? 0, vy: prev.vy ?? 0 };
      }
      const angle = (index / Math.max(nodes.length, 1)) * Math.PI * 2;
      const radius = Math.min(170, 50 + nodes.length * 12);
      return {
        ...node,
        x: width / 2 + Math.cos(angle) * radius,
        y: height / 2 + Math.sin(angle) * radius,
      };
    });
    const nodeIds = new Set(simNodes.map((node) => node.id));
    const simLinks: SimLink[] = edges
      .filter(
        (edge) =>
          nodeIds.has(edge.source_organization_id) && nodeIds.has(edge.target_organization_id),
      )
      .map((edge) => ({
        id: edge.id,
        source: edge.source_organization_id,
        target: edge.target_organization_id,
      }));

    const simulation = forceSimulation<SimNode>(simNodes)
      .force(
        'link',
        forceLink<SimNode, SimLink>(simLinks)
          .id((node) => node.id)
          .distance(nodes.length > 8 ? 145 : 165)
          .strength(0.45),
      )
      .force('charge', forceManyBody<SimNode>().strength(nodes.length > 8 ? -560 : -680))
      .force('center', forceCenter(width / 2, height / 2))
      .force('collide', forceCollide<SimNode>(54))
      .force('x', forceX<SimNode>(width / 2).strength(0.04))
      .force('y', forceY<SimNode>(height / 2).strength(0.05))
      .velocityDecay(0.36)
      .alpha(0.9)
      .alphaDecay(0.05);
    simulationRef.current = simulation;

    let frame = 0;
    const publish = () => {
      frame = 0;
      const next: Record<string, { x: number; y: number }> = {};
      for (const node of simNodes) {
        next[node.id] = { x: node.x ?? width / 2, y: node.y ?? height / 2 };
      }
      setPositions(next);
    };

    const reducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (reducedMotion) {
      simulation.stop();
      simulation.tick(180);
      publish();
      fitToNodes(simNodes);
    } else {
      simulation.on('tick', () => {
        if (!frame) frame = requestAnimationFrame(publish);
      });
      simulation.on('end', () => {
        publish();
        fitToNodes(simNodes);
      });
      publish();
      // Run a few warm-up ticks so nodes start near a readable layout.
      simulation.tick(24);
      publish();
      fitToNodes(simNodes);
      simulation.restart();
    }

    return () => {
      if (frame) cancelAnimationFrame(frame);
      simulation.stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nodes, edges, size.width, size.height]);

  // Fit the view again when the page asks to reset the view.
  useEffect(() => {
    if (lastResetKeyRef.current === resetKey) return;
    lastResetKeyRef.current = resetKey;
    const simulation = simulationRef.current;
    if (simulation) {
      fitToNodes(simulation.nodes());
    } else {
      setView({ zoom: 1, x: 0, y: 0 });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resetKey]);

  // Wheel zoom around the pointer. Non-passive so the page does not scroll instead.
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    function handleWheel(event: WheelEvent) {
      event.preventDefault();
      const rect = svg!.getBoundingClientRect();
      const pointerX = event.clientX - rect.left;
      const pointerY = event.clientY - rect.top;
      const current = viewRef.current;
      const factor = Math.exp(-event.deltaY * 0.0012);
      const nextZoom = clamp(current.zoom * factor, MIN_ZOOM, MAX_ZOOM);
      const ratio = nextZoom / current.zoom;
      setView({
        zoom: nextZoom,
        x: pointerX - (pointerX - current.x) * ratio,
        y: pointerY - (pointerY - current.y) * ratio,
      });
    }
    svg.addEventListener('wheel', handleWheel, { passive: false });
    return () => svg.removeEventListener('wheel', handleWheel);
  }, []);

  function zoomBy(factor: number) {
    setView((current) => {
      const { width, height } = sizeRef.current;
      const centerX = width / 2;
      const centerY = height / 2;
      const nextZoom = clamp(current.zoom * factor, MIN_ZOOM, MAX_ZOOM);
      const ratio = nextZoom / current.zoom;
      return {
        zoom: nextZoom,
        x: centerX - (centerX - current.x) * ratio,
        y: centerY - (centerY - current.y) * ratio,
      };
    });
  }

  function fitView() {
    const simulation = simulationRef.current;
    if (simulation) fitToNodes(simulation.nodes());
    else setView({ zoom: 1, x: 0, y: 0 });
  }

  function handlePointerDown(event: ReactPointerEvent<SVGSVGElement>) {
    const target = event.target as Element;
    const isBackground =
      target === event.currentTarget || target.getAttribute('data-background') === 'true';
    if (!isBackground) return;
    dragRef.current = {
      type: 'pan',
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      originX: viewRef.current.x,
      originY: viewRef.current.y,
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function startNodeDrag(event: ReactPointerEvent<SVGGElement>, nodeId: string) {
    event.stopPropagation();
    onSelectNode(nodeId);
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    dragRef.current = { type: 'node', pointerId: event.pointerId, id: nodeId };
    svgRef.current?.setPointerCapture(event.pointerId);
    const simulation = simulationRef.current;
    const simNode = simulation?.nodes().find((node) => node.id === nodeId);
    if (simulation && simNode) {
      simNode.fx = simNode.x;
      simNode.fy = simNode.y;
      simulation.alphaTarget(0.15).restart();
    }
  }

  function handlePointerMove(event: ReactPointerEvent<SVGSVGElement>) {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    if (drag.type === 'pan') {
      setView((current) => ({
        ...current,
        x: drag.originX + (event.clientX - drag.startX),
        y: drag.originY + (event.clientY - drag.startY),
      }));
      return;
    }
    const svg = svgRef.current;
    const simulation = simulationRef.current?.nodes().find((node) => node.id === drag.id);
    if (!svg || !simulation) return;
    const rect = svg.getBoundingClientRect();
    const current = viewRef.current;
    simulation.fx = (event.clientX - rect.left - current.x) / current.zoom;
    simulation.fy = (event.clientY - rect.top - current.y) / current.zoom;
  }

  function handlePointerUp(event: ReactPointerEvent<SVGSVGElement>) {
    const drag = dragRef.current;
    if (!drag || drag.pointerId !== event.pointerId) return;
    dragRef.current = null;
    if (svgRef.current?.hasPointerCapture(event.pointerId)) {
      svgRef.current.releasePointerCapture(event.pointerId);
    }
    if (drag.type === 'node') {
      const simulation = simulationRef.current;
      const simNode = simulation?.nodes().find((node) => node.id === drag.id);
      if (simulation && simNode) {
        simNode.fx = null;
        simNode.fy = null;
        simulation.alphaTarget(0);
      }
    }
  }

  const nodesById = new Map(nodes.map((node) => [node.id, node]));

  function edgeGeometry(edge: GraphEdge) {
    const sourcePos = positions[edge.source_organization_id];
    const targetPos = positions[edge.target_organization_id];
    if (!sourcePos || !targetPos) return null;
    const dx = targetPos.x - sourcePos.x;
    const dy = targetPos.y - sourcePos.y;
    const length = Math.hypot(dx, dy);
    if (length < 1) return null;
    const ux = dx / length;
    const uy = dy / length;
    const startInset = NODE_RADIUS + 2;
    const endInset = NODE_RADIUS + (edge.directed ? 8 : 2);
    if (length <= startInset + endInset + 6) return null;
    const x1 = sourcePos.x + ux * startInset;
    const y1 = sourcePos.y + uy * startInset;
    const x2 = targetPos.x - ux * endInset;
    const y2 = targetPos.y - uy * endInset;
    return { x1, y1, x2, y2, midX: (x1 + x2) / 2, midY: (y1 + y2) / 2 };
  }

  return (
    <div
      ref={containerRef}
      className="relative h-[440px] w-full min-w-0 overflow-hidden rounded-card border border-line bg-canvas/70 sm:h-[520px] xl:h-[620px]"
      style={{
        backgroundImage: 'radial-gradient(var(--color-lavender) 1.1px, transparent 1.1px)',
        backgroundSize: '22px 22px',
      }}
    >
      <svg
        ref={svgRef}
        className="h-full w-full touch-none select-none"
        role="img"
        aria-label={`Relationship graph with ${nodes.length} organizations and ${edges.length} relationships`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        <defs>
          {(Object.keys(STATUS_COLOR) as RelationshipStatus[]).map((status) => (
            <marker
              key={status}
              id={`rel-arrow-${status}`}
              viewBox="0 0 10 10"
              refX="8.5"
              refY="5"
              markerWidth="6.5"
              markerHeight="6.5"
              orient="auto-start-reverse"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" style={{ fill: STATUS_COLOR[status] }} />
            </marker>
          ))}
        </defs>

        <rect data-background="true" x="0" y="0" width="100%" height="100%" fill="none" pointerEvents="all" />

        <g transform={`translate(${view.x} ${view.y}) scale(${view.zoom})`}>
          {edges.map((edge) => {
            const geometry = edgeGeometry(edge);
            if (!geometry) return null;
            const { x1, y1, x2, y2 } = geometry;
            const selected = edge.id === selectedEdgeId;
            const incident =
              selectedNodeId !== null &&
              (edge.source_organization_id === selectedNodeId ||
                edge.target_organization_id === selectedNodeId);
            const dimmed = selectedEdgeId ? !selected : selectedNodeId ? !incident : false;
            const label = relationshipTypeEdgeLabel(edge.relationship_type);
            const sourceName = nodesById.get(edge.source_organization_id)?.canonical_name ?? 'Organization';
            const targetName = nodesById.get(edge.target_organization_id)?.canonical_name ?? 'Organization';

            return (
              <g
                key={edge.id}
                role="button"
                tabIndex={0}
                aria-label={`${label} relationship from ${sourceName} to ${targetName}, ${edge.status}, ${edge.evidence_count} evidence`}
                aria-pressed={selected}
                className="cursor-pointer outline-none"
                opacity={selected || incident ? 1 : dimmed ? 0.28 : 0.92}
                onPointerDown={(event) => {
                  event.stopPropagation();
                  onSelectEdge(edge.id);
                }}
                onPointerEnter={() => setHoveredEdgeId(edge.id)}
                onPointerLeave={() =>
                  setHoveredEdgeId((current) => (current === edge.id ? null : current))
                }
                onFocus={() => setHoveredEdgeId(edge.id)}
                onBlur={() => setHoveredEdgeId((current) => (current === edge.id ? null : current))}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    onSelectEdge(edge.id);
                  }
                }}
              >
                <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="transparent" strokeWidth={18} />
                <line
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  strokeWidth={selected ? 3.4 : 2.2}
                  strokeDasharray={STATUS_DASH[edge.status]}
                  strokeLinecap="round"
                  markerEnd={edge.directed ? `url(#rel-arrow-${edge.status})` : undefined}
                  style={{ stroke: STATUS_COLOR[edge.status] }}
                />
              </g>
            );
          })}

          {nodes.map((node) => {
            const position = positions[node.id];
            if (!position) return null;
            const lines = labelLines(node.canonical_name);
            const maxChars = Math.max(...lines.map((line) => line.length));
            const labelWidth = Math.min(200, Math.max(58, maxChars * 6.4 + 16));
            const labelHeight = lines.length * 13 + 10;
            const selected = node.id === selectedNodeId;
            return (
              <g
                key={node.id}
                transform={`translate(${position.x} ${position.y})`}
                role="button"
                tabIndex={0}
                aria-label={`${node.canonical_name}, ${node.country}`}
                aria-pressed={selected}
                className="cursor-grab outline-none active:cursor-grabbing"
                onPointerDown={(event) => startNodeDrag(event, node.id)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    onSelectNode(node.id);
                  }
                }}
              >
                {selected ? (
                  <circle r={37} style={{ fill: 'var(--color-accent-tint)' }} opacity={0.95} />
                ) : null}
                <circle
                  r={NODE_RADIUS}
                  style={{
                    fill: 'var(--color-surface)',
                    stroke: selected ? 'var(--color-accent-strong)' : 'var(--color-lavender)',
                  }}
                  strokeWidth={selected ? 3.2 : 2}
                />
                <circle r={20} style={{ fill: 'var(--color-brand-tint)' }} />
                <Building2
                  x={-9}
                  y={-9}
                  width={18}
                  height={18}
                  className="pointer-events-none text-brand"
                  strokeWidth={1.8}
                  aria-hidden="true"
                />
                <rect
                  x={-labelWidth / 2}
                  y={33}
                  width={labelWidth}
                  height={labelHeight}
                  rx={7}
                  style={{ fill: 'var(--color-surface)' }}
                  opacity={0.94}
                />
                {lines.map((line, index) => (
                  <text
                    key={`${line}-${index}`}
                    x={0}
                    y={46 + index * 13}
                    textAnchor="middle"
                    style={{
                      fontSize: 11.5,
                      fontWeight: 600,
                      fill: selected ? 'var(--color-brand)' : 'var(--color-ink)',
                      pointerEvents: 'none',
                    }}
                  >
                    {line}
                  </text>
                ))}
              </g>
            );
          })}

          {edges.map((edge) => {
            const selected = edge.id === selectedEdgeId;
            const incident =
              selectedNodeId !== null &&
              (edge.source_organization_id === selectedNodeId ||
                edge.target_organization_id === selectedNodeId);
            const hovered = edge.id === hoveredEdgeId;
            if (!selected && !incident && !hovered) return null;
            const geometry = edgeGeometry(edge);
            if (!geometry) return null;
            const label = relationshipTypeEdgeLabel(edge.relationship_type);
            const labelWidth = label.length * 5.8 + 16;
            return (
              <g
                key={`edge-label-${edge.id}`}
                transform={`translate(${geometry.midX} ${geometry.midY})`}
                pointerEvents="none"
              >
                <rect
                  x={-labelWidth / 2}
                  y={-9.5}
                  width={labelWidth}
                  height={19}
                  rx={9.5}
                  style={{
                    fill: 'var(--color-surface)',
                    stroke: selected || hovered ? 'var(--color-accent)' : 'var(--color-line)',
                  }}
                  strokeWidth={selected || hovered ? 1.4 : 1}
                />
                <text
                  x={0}
                  y={3.3}
                  textAnchor="middle"
                  style={{
                    fontSize: 9.5,
                    fontWeight: 600,
                    fill: selected || hovered ? 'var(--color-brand)' : 'var(--color-ink)',
                  }}
                >
                  {label}
                </text>
              </g>
            );
          })}
        </g>
      </svg>

      <div className="absolute right-3 top-3 flex flex-col gap-1 rounded-card border border-line bg-surface/95 p-1 shadow-card">
        <button
          type="button"
          aria-label="Zoom in"
          title="Zoom in"
          onClick={() => zoomBy(1.25)}
          className="flex h-8 w-8 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          aria-label="Zoom out"
          title="Zoom out"
          onClick={() => zoomBy(0.8)}
          className="flex h-8 w-8 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <Minus className="h-4 w-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          aria-label="Fit graph to view"
          title="Fit graph to view"
          onClick={fitView}
          className="flex h-8 w-8 items-center justify-center rounded-control text-muted transition-colors hover:bg-brand-tint hover:text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>

      <div
        className={cn(
          'pointer-events-none absolute bottom-3 left-3 hidden items-center gap-1.5 rounded-full border border-line bg-surface/95 px-2.5 py-1 text-[10.5px] font-medium text-muted shadow-card lg:flex',
        )}
      >
        Drag background to pan · Scroll to zoom · Drag a node to move it
      </div>
    </div>
  );
}
