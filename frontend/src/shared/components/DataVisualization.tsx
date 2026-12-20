import { useState } from 'react';
import { cn } from '@/shared/utils/cn';
import { formatNumber } from '@/shared/utils/format';

export function QuantityDisplay({
  value,
  unit,
  className,
}: {
  value: number;
  unit?: string | null;
  className?: string;
}) {
  return (
    <span className={cn('font-mono text-xs tabular-nums text-ink', className)}>
      {formatNumber(value)}
      {unit ? <span className="ml-1 text-ink-muted font-sans">{unit}</span> : null}
    </span>
  );
}

export function ProgressIndicator({
  value,
  max,
  label,
  tone = 'primary',
  className,
}: {
  value: number;
  max: number;
  label?: string;
  tone?: 'primary' | 'teal' | 'success' | 'warning';
  className?: string;
}) {
  const safeMax = max > 0 ? max : 1;
  const pct = Math.min(100, Math.max(0, Math.round((value / safeMax) * 100)));

  const barTone = {
    primary: 'bg-primary-600',
    teal: 'bg-teal-600',
    success: 'bg-success-600',
    warning: 'bg-warning-600',
  }[tone];

  return (
    <div className={cn('space-y-1', className)}>
      {label && (
        <div className="flex items-center justify-between text-[11px] text-ink-muted">
          <span>{label}</span>
          <span className="font-mono tabular-nums text-ink">{pct}%</span>
        </div>
      )}
      <div
        className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted"
        role="progressbar"
        aria-label={label || 'Completion progress'}
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={safeMax}
      >
        <div
          className={cn('h-full rounded-full transition-[width] duration-200', barTone)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export interface StockSegment {
  label: string;
  value: number;
  colorClass: string;
}

export function StackedQuantityBar({
  segments,
  total,
  unit,
  className,
}: {
  segments: StockSegment[];
  total: number;
  unit?: string;
  className?: string;
}) {
  const safeTotal = total > 0 ? total : segments.reduce((acc, s) => acc + s.value, 0) || 1;

  return (
    <div className={cn('space-y-2', className)}>
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-surface-muted">
        {segments.map((seg) => {
          const width = (seg.value / safeTotal) * 100;
          if (width <= 0) return null;
          return (
            <div
              key={seg.label}
              className={cn('h-full transition-[width] duration-200', seg.colorClass)}
              style={{ width: `${width}%` }}
              title={`${seg.label}: ${formatNumber(seg.value)}${unit ? ` ${unit}` : ''}`}
            />
          );
        })}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-muted">
        {segments.map((seg) => (
          <span key={seg.label} className="inline-flex items-center gap-1.5">
            <span className={cn('h-2 w-2 rounded-full', seg.colorClass)} />
            <span>{seg.label}:</span>
            <span className="font-mono font-medium text-ink tabular-nums">
              {formatNumber(seg.value)}
            </span>
          </span>
        ))}
      </div>
    </div>
  );
}

export interface BarDatum {
  label: string;
  value: number;
  color?: string;
}

export function HorizontalBarChart({
  title,
  unit,
  data,
  isLoading = false,
  emptyMessage = 'No data available for this breakdown.',
}: {
  title: string;
  unit: string;
  data: BarDatum[];
  isLoading?: boolean;
  emptyMessage?: string;
}) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  if (isLoading) {
    return (
      <div className="space-y-2.5">
        <div className="h-4 w-36 animate-pulse rounded bg-surface-muted" />
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-5 w-full animate-pulse rounded bg-surface-muted" />
        ))}
      </div>
    );
  }

  if (data.length === 0) {
    return <p className="text-xs text-ink-muted">{emptyMessage}</p>;
  }

  const maxVal = Math.max(...data.map((d) => d.value), 1);

  return (
    <div className="space-y-3" role="figure" aria-label={`${title} (${unit})`}>
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-ink">{title}</span>
        <span className="text-ink-muted">Unit: {unit}</span>
      </div>
      <div className="space-y-2.5">
        {data.map((item, idx) => {
          const pct = Math.max(2, Math.round((item.value / maxVal) * 100));
          const fill = item.color ?? '#356AE6';
          const isHovered = hoveredIdx === idx;

          return (
            <div
              key={item.label}
              onMouseEnter={() => setHoveredIdx(idx)}
              onMouseLeave={() => setHoveredIdx(null)}
              className="space-y-1"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="text-ink truncate max-w-[65%]">{item.label}</span>
                <span className="font-mono font-medium tabular-nums text-ink">
                  {formatNumber(item.value)} {isHovered ? unit : ''}
                </span>
              </div>
              <svg
                className="block h-2 w-full overflow-visible"
                viewBox="0 0 100 4"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <rect x="0" y="0" width="100" height="4" rx="2" fill="#F0F3F8" />
                <rect
                  x="0"
                  y="0"
                  width={pct}
                  height="4"
                  rx="2"
                  fill={fill}
                  opacity={hoveredIdx === null || isHovered ? 1 : 0.6}
                />
              </svg>
            </div>
          );
        })}
      </div>
    </div>
  );
}
