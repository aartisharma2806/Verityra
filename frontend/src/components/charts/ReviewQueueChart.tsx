import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';

import type { ReviewBand } from '../../features/overview/overviewData';

interface TooltipEntry {
  name?: string | number;
  value?: number | string;
  payload?: ReviewBand;
}

interface ChartTooltipProps {
  active?: boolean;
  payload?: TooltipEntry[];
}

function QueueTooltip({ active, payload }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  const entry = payload[0];
  return (
    <div className="rounded-control border border-line bg-surface px-3 py-2 shadow-popover">
      <p className="text-[11px] font-medium text-muted">{entry.name}</p>
      <p className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
        {entry.value} {Number(entry.value) === 1 ? 'candidate' : 'candidates'}
      </p>
    </div>
  );
}

interface ReviewQueueChartProps {
  total: number;
  bands: ReviewBand[];
}

export function ReviewQueueChart({ total, bands }: ReviewQueueChartProps) {
  return (
    <div className="relative mx-auto h-[188px] w-full max-w-[236px]">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart accessibilityLayer>
          <Pie
            data={bands}
            dataKey="value"
            nameKey="label"
            innerRadius={60}
            outerRadius={82}
            paddingAngle={3}
            cornerRadius={6}
            startAngle={90}
            endAngle={-270}
            stroke="none"
            isAnimationActive={false}
          >
            {bands.map((band) => (
              <Cell key={band.label} fill={band.color} />
            ))}
          </Pie>
          <Tooltip content={<QueueTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[28px] font-semibold leading-none tracking-[-0.03em] text-ink tabular-nums">
          {total}
        </span>
        <span className="mt-1.5 text-[11px] font-medium text-muted">candidates</span>
      </div>
    </div>
  );
}
