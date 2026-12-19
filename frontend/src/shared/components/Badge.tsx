// Badge component for status indicators

import { cn } from '@/shared/utils/cn';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'primary' | 'success' | 'warning' | 'danger' | 'neutral' | 'info';
  size?: 'sm' | 'md';
  dot?: boolean;
  dotColor?: string;
}

export function Badge({
  children,
  variant = 'neutral',
  size = 'md',
  dot = false,
  dotColor,
  className,
  ...props
}: BadgeProps) {
  const variantClasses = {
    primary: 'badge-primary',
    success: 'badge-success',
    warning: 'badge-warning',
    danger: 'badge-danger',
    neutral: 'badge-neutral',
    info: 'badge-info',
  };

  const sizeClasses = {
    sm: 'px-2 py-0.5 text-[10px]',
    md: '',
  };

  return (
    <span
      className={cn('badge', variantClasses[variant], sizeClasses[size], className)}
      {...props}
    >
      {dot && (
        <span
          className={cn('w-1.5 h-1.5 rounded-full mr-1.5 flex-shrink-0', dotColor)}
          style={dotColor ? { backgroundColor: dotColor } : undefined}
          aria-hidden="true"
        />
      )}
      {children}
    </span>
  );
}

// StatusBadge specifically for status enums
import { STATUS_COLORS } from '@/shared/constants/enums';

export interface StatusBadgeProps extends Omit<BadgeProps, 'variant'> {
  status: string;
  customColors?: Record<string, string>;
}

export function StatusBadge({ status, customColors, ...props }: StatusBadgeProps) {
  const colorClass = customColors?.[status] || STATUS_COLORS[status] || 'badge-neutral';
  return <Badge variant="neutral" className={colorClass} {...props}>{status}</Badge>;
}
