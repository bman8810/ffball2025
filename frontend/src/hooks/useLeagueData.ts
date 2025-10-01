/**
 * League data hook for Feature 007.
 *
 * Combines roster, waiver wire, and league stats queries with auto-refresh.
 */

'use client';

import { useAutoRefresh } from './useAutoRefresh';
import {
  fetchRoster,
  fetchWaiverWire,
  fetchLeagueStats,
} from '../services/dashboardAPI';
import type { DashboardView, FilterState } from '../types/dashboard';

interface UseLeagueDataOptions {
  leagueId: string;
  userTeamId: string;
  waiverFilters?: Partial<FilterState>;
}

interface UseLeagueDataReturn {
  dashboardView: Partial<DashboardView>;
  isLoading: boolean;
  error: string | null;
  lastRefreshTime: Date | null;
}

/**
 * Hook that fetches and combines all dashboard data for a league.
 *
 * Uses auto-refresh for roster, waiver wire, and league stats.
 *
 * @param options - League ID, team ID, and optional waiver filters
 * @returns Combined dashboard view with loading/error states
 */
export function useLeagueData({
  leagueId,
  userTeamId,
  waiverFilters = {},
}: UseLeagueDataOptions): UseLeagueDataReturn {
  // Fetch roster data
  const {
    data: rosterData,
    isLoading: rosterLoading,
    error: rosterError,
    lastRefreshTime: rosterRefreshTime,
  } = useAutoRefresh({
    queryKey: ['roster', leagueId, userTeamId],
    queryFn: () => fetchRoster(leagueId, userTeamId),
    enabled: !!leagueId && !!userTeamId,
  });

  // Fetch waiver wire data
  const {
    data: waiverData,
    isLoading: waiverLoading,
    error: waiverError,
    lastRefreshTime: waiverRefreshTime,
  } = useAutoRefresh({
    queryKey: ['waiver-wire', leagueId, waiverFilters],
    queryFn: () => fetchWaiverWire(leagueId, waiverFilters),
    enabled: !!leagueId,
  });

  // Fetch league stats data
  const {
    data: leagueStats,
    isLoading: statsLoading,
    error: statsError,
    lastRefreshTime: statsRefreshTime,
  } = useAutoRefresh({
    queryKey: ['league-stats', leagueId],
    queryFn: () => fetchLeagueStats(leagueId),
    enabled: !!leagueId,
  });

  // Combine loading states
  const isLoading = rosterLoading || waiverLoading || statsLoading;

  // Combine error states (prioritize first error)
  const error =
    rosterError?.message ||
    waiverError?.message ||
    statsError?.message ||
    null;

  // Get most recent refresh time
  const lastRefreshTime =
    [rosterRefreshTime, waiverRefreshTime, statsRefreshTime]
      .filter((time): time is Date => time !== null)
      .sort((a, b) => b.getTime() - a.getTime())[0] || null;

  // Combine dashboard view
  const dashboardView: Partial<DashboardView> = {
    selectedLeagueId: leagueId,
    roster: rosterData,
    waiverWirePlayers: waiverData?.players || [],
    leagueStats,
    lastRefreshTime: lastRefreshTime || new Date(),
    isLoading,
    error,
  };

  return {
    dashboardView,
    isLoading,
    error,
    lastRefreshTime,
  };
}
