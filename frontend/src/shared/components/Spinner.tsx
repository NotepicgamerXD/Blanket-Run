// Spinner and loading components

import { cn } from '@/shared/utils/cn';

export interface SpinnerProps extends React.HTMLAttributes<HTMLDivElement> {
  size?: 'sm' | 'md' | 'lg';
  color?: 'primary' | 'white' | 'neutral';
}

export function Spinner({ size = 'md', color = 'primary', className, ...props }: SpinnerProps) {
  const sizeClasses = {
    sm: 'h-4 w-4 border-1.5',
    md: 'h-6 w-6 border-2',
    lg: 'h-8 w-8 border-2',
  };

  const colorClasses = {
    primary: 'border-neutral-200 border-t-primary-600',
    white: 'border-white/30 border-t-white',
    neutral: 'border-neutral-200 border-t-neutral-600',
  };

  return (
    <div
      className={cn('animate-spin rounded-full', sizeClasses[size], colorClasses[color], className)}
      role="status"
      aria-label="Loading"
      {...props}
    >
      <span className="sr-only">Loading...</span>
    </div>
  );
}

export interface LoadingOverlayProps {
  isLoading: boolean;
  message?: string;
  children: React.ReactNode;
}

export function LoadingOverlay({ isLoading, message, children }: LoadingOverlayProps) {
  return (
    <div className="relative">
      {children}
      {isLoading && (
        <div className="absolute inset-0 bg-white/80 backdrop-blur-sm flex items-center justify-center z-10">
          <div className="flex flex-col items-center gap-3 p-6 bg-white rounded-xl shadow-lg border border-neutral-200">
            <Spinner size="lg" />
            {message && <p className="text-sm text-neutral-600">{message}</p>}
          </div>
        </div>
      )}
    </div>
  );
}

export function LoadingButton({ loading, children, ...props }: { loading?: boolean } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      disabled={loading || props.disabled}
      {...props}
    >
      {loading ? (
        <span className="flex items-center gap-2">
          <Spinner size="sm" color="white" />
          <span>Loading...</span>
        </span>
      ) : (
        children
      )}
    </button>
  );
}

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('animate-pulse bg-neutral-200 rounded', className)}
      {...props}
    />
  );
}

export function SkeletonText({ lines = 3, className, ...props }: { lines?: number } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('space-y-2', className)} {...props}>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton key={i} className="h-4 w-full" />
      ))}
    </div>
  );
}

export function SkeletonCard({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('card animate-pulse', className)} {...props}>
      <div className="card-header">
        <Skeleton className="h-6 w-1/4" />
      </div>
      <div className="card-body space-y-4">
        <SkeletonText lines={4} />
      </div>
    </div>
  );
}
