// Custom hooks for API integration with React Query

import { useQuery, useMutation, useQueryClient, UseQueryOptions, UseMutationOptions } from '@tanstack/react-query';
import { apiClient } from '@/shared/api';

// Custom error class for API errors
export class ApiError extends Error {
  constructor(
    message: string,
    public code: string,
    public status: number,
    public fieldErrors?: Record<string, string[]>
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

// Generic query hook with consistent error handling
export function useApiQuery<T>(
  key: readonly unknown[],
  queryFn: () => Promise<T>,
  options?: Omit<UseQueryOptions<T, Error>, 'queryKey' | 'queryFn'>
) {
  return useQuery({
    queryKey: key,
    queryFn,
    retry: (failureCount, error) => {
      // Don't retry on 4xx errors
      if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
        return false;
      }
      return failureCount < 3;
    },
    staleTime: 5 * 60 * 1000, // 5 minutes
    ...options,
  });
}

// Generic mutation hook with invalidation
export function useApiMutation<TData, TVariables, TError = Error, TContext = unknown>(
  mutationFn: (variables: TVariables) => Promise<TData>,
  options?: UseMutationOptions<TData, TError, TVariables, TContext>
) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn,
    onSuccess: (data, variables, context) => {
      options?.onSuccess?.(data, variables, context);
    },
    onError: (error, variables, context) => {
      options?.onError?.(error, variables, context);
    },
    ...options,
  });
}

// Helper to invalidate queries by prefix
export function useInvalidateQueries() {
  const queryClient = useQueryClient();

  return (prefix: readonly unknown[]) => {
    queryClient.invalidateQueries({ queryKey: prefix });
  };
}

// Hook for handling form submissions with API
export function useFormSubmit<TData, TVariables>(
  mutationFn: (variables: TVariables) => Promise<TData>,
  onSuccess?: (data: TData) => void,
  onError?: (error: ApiError) => void
) {
  return useApiMutation(mutationFn, {
    onSuccess: (data) => {
      onSuccess?.(data);
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        onError?.(error);
      } else {
        onError?.(new ApiError(error.message, 'UNKNOWN_ERROR', 0));
      }
    },
  });
}

// Polling hook for long-running operations
export function usePollingQuery<T>(
  key: readonly unknown[],
  queryFn: () => Promise<T>,
  options: {
    enabled?: boolean;
    interval?: number;
    stopCondition?: (data: T) => boolean;
  } = {}
) {
  const { enabled = true, interval = 3000, stopCondition } = options;

  return useApiQuery(key, queryFn, {
    enabled,
    refetchInterval: enabled && stopCondition ? false : interval,
    refetchIntervalInBackground: false,
  });
}
