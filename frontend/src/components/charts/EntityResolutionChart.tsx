import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { ResolutionDatum } from '../../features/overview/overviewData';
import { AXIS_TICK, CHART_COLORS } from './chartTokens';
import { ChartLegend } from './ChartLegend';

interface TooltipEntry {
  dataKey?: string | number;
  name?: string | number;
  value?: number | string;
  color?: string;
}

interface ChartTooltipProps {
  active?: boolean;
  label?: string | number;
  payload?: TooltipEntry[];
}

function ResolutionTooltip({ active, label, payload }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="min-w-[168px] rounded-control border border-line bg-surface px-3 py-2.5 shadow-popover">
      <p className="text-[10.5px] font-semibold uppercase tracking-[0.08em] text-muted">{label}</p>
      <div className="mt-2 space-y-1.5">
        {payload.map((entry) => (
          <div
            key={String(entry.dataKey)}
            className="flex items-center justify-between gap-4 text-xs"
          >
            <span className="flex items-center gap-2 text-muted">
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: entry.color }}
              />
              {entry.name}
            </span>
            <span className="font-semibold tabular-nums text-ink">{entry.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

const LEGEND = [
  { label: 'Accepted', color: CHART_COLORS.accent },
  { label: 'Deferred', color: CHART_COLORS.pending },
  { label: 'Rejected', color: CHART_COLORS.lavender },
];

export function EntityResolutionChart({ data }: { data: ResolutionDatum[] }) {
  return (
    <div className="min-w-0">
      <ChartLegend items={LEGEND} />
      <div className="mt-3 h-[250px] w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            margin={{ top: 8, right: 4, left: -12, bottom: 0 }}
            barCategoryGap="30%"
            accessibilityLayer
          >
            <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} strokeDasharray="3 5" />
            <XAxis
              dataKey="month"
              tickLine={false}
              axisLine={false}
              tick={AXIS_TICK}
              tickMargin={8}
            />
            <YAxis
              tickLine={false}
              axisLine={false}
              tick={AXIS_TICK}
              width={38}
              allowDecimals={false}
              tickCount={5}
            />
            <Tooltip
              cursor={{ fill: CHART_COLORS.brandTint, opacity: 0.65 }}
              content={<ResolutionTooltip />}
            />
            <Bar
              dataKey="accepted"
              name="Accepted"
              stackId="resolution"
              fill={CHART_COLORS.accent}
              barSize={22}
              isAnimationActive={false}
            />
            <Bar
              dataKey="deferred"
              name="Deferred"
              stackId="resolution"
              fill={CHART_COLORS.pending}
              barSize={22}
              isAnimationActive={false}
            />
            <Bar
              dataKey="rejected"
              name="Rejected"
              stackId="resolution"
              fill={CHART_COLORS.lavender}
              barSize={22}
              radius={[5, 5, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
