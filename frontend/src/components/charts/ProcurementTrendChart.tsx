import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import type { NoticeTrendDatum } from '../../features/overview/overviewData';
import { AXIS_TICK, CHART_COLORS } from './chartTokens';
import { ChartLegend } from './ChartLegend';

interface TooltipEntry {
  dataKey?: string | number;
  name?: string | number;
  value?: number | string;
  color?: string;
  stroke?: string;
  fill?: string;
}

interface ChartTooltipProps {
  active?: boolean;
  label?: string | number;
  payload?: TooltipEntry[];
}

function NoticeTooltip({ active, label, payload }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="min-w-[172px] rounded-control border border-line bg-surface px-3 py-2.5 shadow-popover">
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
                style={{ backgroundColor: entry.color ?? entry.stroke ?? entry.fill }}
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
  { label: 'New notices', color: CHART_COLORS.accent },
  { label: 'Award notices', color: CHART_COLORS.brand },
];

export function ProcurementTrendChart({ data }: { data: NoticeTrendDatum[] }) {
  return (
    <div className="min-w-0">
      <ChartLegend items={LEGEND} />
      <div className="mt-3 h-[250px] w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={data}
            margin={{ top: 8, right: 6, left: -12, bottom: 0 }}
            accessibilityLayer
          >
            <defs>
              <linearGradient id="noticeAreaFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={CHART_COLORS.accent} stopOpacity={0.26} />
                <stop offset="100%" stopColor={CHART_COLORS.accent} stopOpacity={0.02} />
              </linearGradient>
            </defs>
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
              cursor={{ stroke: CHART_COLORS.lavender, strokeWidth: 1 }}
              content={<NoticeTooltip />}
            />
            <Area
              type="monotone"
              dataKey="newNotices"
              name="New notices"
              stroke={CHART_COLORS.accent}
              strokeWidth={2.2}
              fill="url(#noticeAreaFill)"
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: CHART_COLORS.surface, fill: CHART_COLORS.accent }}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="awards"
              name="Award notices"
              stroke={CHART_COLORS.brand}
              strokeWidth={2}
              dot={{ r: 2.5, fill: CHART_COLORS.brand, strokeWidth: 0 }}
              activeDot={{ r: 4, strokeWidth: 2, stroke: CHART_COLORS.surface, fill: CHART_COLORS.brand }}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
