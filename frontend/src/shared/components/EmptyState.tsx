// Empty state component

import { cn } from '@/shared/utils/cn';
import { Button } from './Button';

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: {
    label: string;
    onClick: () => void;
    variant?: 'primary' | 'secondary' | 'outline';
  };
  secondaryAction?: {
    label: string;
    onClick: () => void;
  };
  className?: string;
  illustration?: React.ReactNode;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  secondaryAction,
  className,
  illustration,
}: EmptyStateProps) {
  return (
    <div className={cn('empty-state', className)}>
      {illustration ? (
        <div className="empty-state-icon text-neutral-300">{illustration}</div>
      ) : icon ? (
        <div className="empty-state-icon text-neutral-300">{icon}</div>
      ) : (
        <svg
          className="empty-state-icon h-16 w-16"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1}
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
      )}
      <h3 className="empty-state-title">{title}</h3>
      {description && <p className="empty-state-description">{description}</p>}
      {(action || secondaryAction) && (
        <div className="flex flex-col sm:flex-row gap-3 w-full max-w-sm mt-2">
          {action && (
            <Button
              variant={action.variant || 'primary'}
              className="w-full sm:w-auto"
              onClick={action.onClick}
            >
              {action.label}
            </Button>
          )}
          {secondaryAction && (
            <Button variant="outline" className="w-full sm:w-auto" onClick={secondaryAction.onClick}>
              {secondaryAction.label}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

// Predefined empty states
export const EmptyStates = {
  noDonations: () => (
    <EmptyState
      title="No donations yet"
      description="Get started by creating your first donation."
      action={{ label: 'Create Donation', onClick: () => {} }}
    />
  ),
  noInventory: () => (
    <EmptyState
      title="No inventory items"
      description="Inventory will appear here once donations are verified."
    />
  ),
  noRequests: () => (
    <EmptyState
      title="No requests submitted"
      description="Create a request to start receiving allocations."
      action={{ label: 'Create Request', onClick: () => {} }}
    />
  ),
  noTasks: () => (
    <EmptyState
      title="No available tasks"
      description="Check back later for new delivery tasks."
    />
  ),
  noAllocations: () => (
    <EmptyState
      title="No allocation proposals"
      description="Run an optimization to generate allocation proposals."
    />
  ),
  noResults: (searchTerm?: string) => (
    <EmptyState
      title="No results found"
      description={searchTerm ? `No results for "${searchTerm}"` : 'Try adjusting your filters or search terms.'}
    />
  ),
};

// Placeholder page for under-construction screens
export function PlaceholderPage({ title, description }: { title: string; description?: string }) {
  return (
    <EmptyState
      title={title}
      description={description || 'This page is under construction.'}
    />
  );
}
