import {
  AlertCircle,
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  Clock,
  Flame,
  Minus,
  XCircle,
} from 'lucide-react';
import { cn } from '@/shared/utils/cn';
import { humanizeEnum } from '@/shared/utils/format';

type Tone = 'neutral' | 'primary' | 'teal' | 'success' | 'warning' | 'danger';

const STATUS_TONE_MAP: Record<string, Tone> = {
  verified: 'success',
  available: 'success',
  fulfilled: 'success',
  completed: 'success',
  optimal: 'success',
  delivered: 'success',
  active: 'success',
  ready: 'success',
  approved: 'teal',

  scheduled: 'primary',
  in_transit: 'primary',
  reserved: 'primary',
  matching: 'primary',
  proposal_ready: 'primary',
  running: 'primary',
  assigned: 'primary',
  accepted: 'primary',
  pickup_ready: 'primary',
  picked_up: 'primary',
  partially_fulfilled: 'teal',
  partially_delivered: 'teal',
  uploading: 'primary',
  processing: 'primary',

  pending: 'warning',
  draft: 'neutral',
  submitted: 'warning',
  proposed: 'warning',
  created: 'neutral',
  inactive: 'neutral',
  stale: 'warning',
  reassignment_required: 'warning',
  discrepancy_reported: 'warning',
  return_initiated: 'warning',
  quarantined: 'warning',

  cancelled: 'neutral',
  rejected: 'danger',
  expired: 'danger',
  damaged: 'danger',
  recalled: 'danger',
  infeasible: 'danger',
  timeout: 'danger',
  model_invalid: 'danger',
  failed: 'danger',
  reservation_failed: 'danger',
  assignment_rejected: 'danger',
  suspended: 'danger',
  deactivated: 'neutral',
  deleted: 'neutral',
};

const TONE_CLASSES: Record<Tone, string> = {
  neutral: 'bg-surface-muted text-ink-muted border-border',
  primary: 'bg-primary-50 text-primary-800 border-primary-200',
  teal: 'bg-teal-50 text-teal-800 border-teal-100',
  success: 'bg-success-50 text-success-800 border-success-100',
  warning: 'bg-warning-50 text-warning-800 border-warning-100',
  danger: 'bg-danger-50 text-danger-800 border-danger-100',
};

function StatusIcon({ tone }: { tone: Tone }) {
  switch (tone) {
    case 'success':
      return <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />;
    case 'danger':
      return <XCircle className="h-3 w-3 shrink-0" aria-hidden="true" />;
    case 'warning':
      return <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />;
    case 'primary':
    case 'teal':
      return <Clock className="h-3 w-3 shrink-0" aria-hidden="true" />;
    default:
      return <Minus className="h-3 w-3 shrink-0" aria-hidden="true" />;
  }
}

export function StatusBadge({ value, className }: { value?: string | null; className?: string }) {
  if (!value) return <span className="text-xs text-ink-muted">—</span>;
  const key = value.toLowerCase();
  const tone = STATUS_TONE_MAP[key] ?? 'neutral';

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium leading-4 whitespace-nowrap',
        TONE_CLASSES[tone],
        className,
      )}
    >
      <StatusIcon tone={tone} />
      <span>{humanizeEnum(value)}</span>
    </span>
  );
}

const PRIORITY_STYLES: Record<string, { classes: string; icon: typeof ArrowUp }> = {
  low: { classes: 'bg-surface-muted text-ink-muted border-border', icon: ArrowDown },
  normal: { classes: 'bg-surface-subtle text-ink border-border', icon: ArrowRight },
  high: { classes: 'bg-primary-50 text-primary-800 border-primary-200', icon: ArrowUp },
  urgent: { classes: 'bg-warning-50 text-warning-800 border-warning-100', icon: AlertCircle },
  emergency: { classes: 'bg-danger-50 text-danger-800 border-danger-100', icon: Flame },
};

export function PriorityIndicator({
  priority,
  className,
}: {
  priority?: string | null;
  className?: string;
}) {
  if (!priority) return <span className="text-xs text-ink-muted">—</span>;
  const key = priority.toLowerCase();
  const config = PRIORITY_STYLES[key] ?? PRIORITY_STYLES.normal;
  const Icon = config.icon;

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium leading-4 whitespace-nowrap',
        config.classes,
        className,
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{humanizeEnum(priority)}</span>
    </span>
  );
}
