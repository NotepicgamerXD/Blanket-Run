import type { ReactNode } from 'react';
import { cn } from '@/shared/utils/cn';

export function MetricCard({
  label,
  value,
  unit,
  hint,
  tone = 'default',
  isLoading = false,
  unavailable = false,
  icon,
  className,
}: {
  label: string;
  value: string | number;
  unit?: string;
  hint?: string;
  tone?: 'default' | 'primary' | 'teal' | 'warning' | 'danger' | 'success';
  isLoading?: boolean;
  unavailable?: boolean;
  icon?: ReactNode;
  className?: string;
}) {
  const accentText = {
    default: 'text-ink',
    primary: 'text-primary-700',
    teal: 'text-teal-700',
    warning: 'text-warning-700',
    danger: 'text-danger-700',
    success: 'text-success-700',
  }[tone];

  return (
    <div
      className={cn(
        'rounded-xl border border-border bg-surface p-4 shadow-xs flex flex-col justify-between',
        className,
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-ink-muted">{label}</span>
        {icon && (
          <span className="text-ink-subtle shrink-0" aria-hidden="true">
            {icon}
          </span>
        )}
      </div>

      <div className="mt-2">
        {isLoading ? (
          <div className="h-7 w-20 animate-pulse rounded bg-surface-muted" />
        ) : unavailable ? (
          <span className="text-sm font-medium text-ink-subtle">Unavailable</span>
        ) : (
          <div className="flex items-baseline gap-1.5">
            <span className={cn('text-metric-value', accentText)}>{value}</span>
            {unit && <span className="text-xs text-ink-muted">{unit}</span>}
          </div>
        )}
      </div>

      {hint && <p className="mt-1.5 text-[11px] text-ink-muted leading-4">{hint}</p>}
    </div>
  );
}
