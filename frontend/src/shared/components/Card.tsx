// Card components

import { cn } from '@/shared/utils/cn';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'bordered' | 'elevated';
  padding?: 'none' | 'sm' | 'md' | 'lg';
  hover?: boolean;
}

export function Card({
  children,
  variant = 'default',
  padding = 'md',
  hover = false,
  className,
  ...props
}: CardProps) {
  const variantClasses = {
    default: 'bg-white rounded-xl border border-neutral-200 shadow-sm',
    bordered: 'bg-white rounded-xl border-2 border-neutral-200',
    elevated: 'bg-white rounded-xl shadow-lg border border-neutral-100',
  };

  const paddingClasses = {
    none: '',
    sm: 'p-4',
    md: 'p-6',
    lg: 'p-8',
  };

  return (
    <div
      className={cn(
        variantClasses[variant],
        paddingClasses[padding],
        hover && 'transition-shadow hover:shadow-md cursor-pointer',
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export interface CardHeaderProps extends React.HTMLAttributes<HTMLDivElement> {
  title: string;
  description?: string;
  action?: React.ReactNode;
}

export function CardHeader({ title, description, action, className, children, ...props }: CardHeaderProps) {
  return (
    <div className={cn('flex items-start justify-between gap-4 mb-4', className)} {...props}>
      <div className="flex-1 min-w-0">
        {children ? (
          children
        ) : (
          <>
            <h3 className="text-lg font-semibold text-neutral-900 truncate">{title}</h3>
            {description && <p className="text-sm text-neutral-500 mt-0.5">{description}</p>}
          </>
        )}
      </div>
      {action && <div className="flex-shrink-0">{action}</div>}
    </div>
  );
}

export function CardBody({ children, className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn(className)} {...props}>{children}</div>;
}

export function CardFooter({ children, className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('flex items-center justify-end gap-3 pt-4 border-t border-neutral-200', className)}
      {...props}
    >
      {children}
    </div>
  );
}

// Stat Card for dashboards
export interface StatCardProps {
  title: string;
  value: string | number;
  change?: {
    value: number;
    label: string;
    trend: 'up' | 'down' | 'neutral';
  };
  icon?: React.ReactNode;
  iconColor?: string;
  variant?: 'default' | 'primary' | 'success' | 'warning' | 'danger';
}

export function StatCard({ title, value, change, icon, iconColor, variant = 'default' }: StatCardProps) {
  const variantClasses = {
    default: 'bg-white border-neutral-200',
    primary: 'bg-primary-50 border-primary-200',
    success: 'bg-success-50 border-success-200',
    warning: 'bg-warning-50 border-warning-200',
    danger: 'bg-danger-50 border-danger-200',
  };

  const trendIcons = {
    up: (
      <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 10l7-7m0 0l7 7m-7-7v18" />
      </svg>
    ),
    down: (
      <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
      </svg>
    ),
    neutral: (
      <svg className="h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 12h14" />
      </svg>
    ),
  };

  const trendColors = {
    up: 'text-success-600',
    down: 'text-danger-600',
    neutral: 'text-neutral-500',
  };

  return (
    <Card variant="bordered" className={variantClasses[variant]}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-neutral-600">{title}</p>
          <p className="text-2xl font-bold text-neutral-900 mt-1">{value}</p>
          {change && (
            <div className="flex items-center gap-1 mt-2">
              <span className={cn('text-sm font-medium', trendColors[change.trend])}>
                {change.trend === 'up' ? '+' : change.trend === 'down' ? '' : ''}
                {change.value}{change.label}
              </span>
              <span className={cn(trendColors[change.trend])}>{trendIcons[change.trend]}</span>
            </div>
          )}
        </div>
        {icon && (
          <div
            className={cn('p-3 rounded-xl', iconColor || 'bg-neutral-100 text-neutral-600')}
            style={iconColor ? { backgroundColor: `${iconColor}15`, color: iconColor } : undefined}
          >
            {icon}
          </div>
        )}
      </div>
    </Card>
  );
}
