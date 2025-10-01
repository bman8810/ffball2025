/**
 * Auto-refresh hook for Feature 007.
 *
 * Wraps React Query useQuery with 5-minute auto-refresh and window focus refetch.
 */

'use client';

import { useQuery, type UseQueryOptions } from '@tanstack/react-query';
import { useState, useEffect } from 'react';

interface UseAutoRefreshOptions<TData> extends Omit<UseQueryOptions<TData>, 'queryKey' | 'queryFn'> {
  queryKey: any[];
  queryFn: () => Promise<TData>;
}

interface UseAutoRefreshReturn<TData> {
  data: TData | undefined;
  isLoading: boolean;
  error: Error | null;
  lastRefreshTime: Date | null;
}

/**
 * Hook that wraps React Query's useQuery with auto-refresh configuration.
 *
 * Configuration:
 * - Refetch interval: 5 minutes (300000ms)
 * - Refetch on window focus: true
 * - Refetch in background: false (battery efficiency)
 *
 * @param options - React Query options with queryKey and queryFn
 * @returns Data, loading state, error, and last refresh timestamp
 */
export function useAutoRefresh<TData>({
  queryKey,
  queryFn,
  ...options
}: UseAutoRefreshOptions<TData>): UseAutoRefreshReturn<TData> {
  const [lastRefreshTime, setLastRefreshTime] = useState<Date | null>(null);

  const query = useQuery<TData>({
    queryKey,
    queryFn,
    refetchInterval: 5 * 60 * 1000, // 5 minutes
    refetchOnWindowFocus: true,
    refetchIntervalInBackground: false,
    staleTime: 5 * 60 * 1000, // 5 minutes
    retry: 3,
    ...options,
  });

  // Update last refresh time when data changes
  useEffect(() => {
    if (query.data) {
      setLastRefreshTime(new Date());
    }
  }, [query.data, query.dataUpdatedAt]);

  return {
    data: query.data,
    isLoading: query.isLoading,
    error: query.error as Error | null,
    lastRefreshTime,
  };
}
