/**
 * Team Dashboard Page for Feature 007.
 *
 * Displays user's team roster, waiver wire, and league statistics.
 */

'use client';

import { useSearchParams } from 'next/navigation';
import { useLeagueData } from '../../hooks/useLeagueData';
import { useWaiverFilters } from '../../hooks/useWaiverFilters';
import { fetchLeagues } from '../../services/dashboardAPI';
import { useAutoRefresh } from '../../hooks/useAutoRefresh';
import { RosterDisplay } from '../../components/RosterDisplay';
import { WaiverWire } from '../../components/WaiverWire';
import { LeagueStats } from '../../components/LeagueStats';
import { LeagueSelector } from '../../components/LeagueSelector';

export default function TeamDashboard() {
  const searchParams = useSearchParams();
  const leagueId = searchParams.get('league_id') || '';
  const userTeamId = searchParams.get('user_team_id') || '';

  // Fetch available leagues
  const { data: leagues, isLoading: leaguesLoading } = useAutoRefresh({
    queryKey: ['leagues'],
    queryFn: () => fetchLeagues(),
  });

  // Waiver filters
  const { filters, updateFilters, resetFilters } = useWaiverFilters();

  // Dashboard data
  const { dashboardView, isLoading, error, lastRefreshTime } = useLeagueData({
    leagueId,
    userTeamId,
    waiverFilters: filters,
  });

  // Loading state
  if (leaguesLoading || isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 p-8">
        <div className="max-w-7xl mx-auto">
          <div className="animate-pulse">
            <div className="h-8 bg-gray-300 rounded w-1/4 mb-8"></div>
            <div className="h-64 bg-gray-300 rounded mb-4"></div>
            <div className="h-64 bg-gray-300 rounded"></div>
          </div>
        </div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 p-8">
        <div className="max-w-7xl mx-auto">
          <div className="bg-red-50 border border-red-200 rounded-lg p-6">
            <h2 className="text-xl font-bold text-red-800 mb-2">Error Loading Dashboard</h2>
            <p className="text-red-600">{error}</p>
            <p className="text-sm text-gray-600 mt-4">
              Please check that you have a valid league_id and user_team_id in the URL.
            </p>
          </div>
        </div>
      </div>
    );
  }

  // No league selected
  if (!leagueId || !userTeamId) {
    return (
      <div className="min-h-screen bg-gray-50 p-8">
        <div className="max-w-7xl mx-auto">
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-6">
            <h2 className="text-xl font-bold text-blue-800 mb-2">Welcome to Team Dashboard</h2>
            <p className="text-blue-600 mb-4">
              Please select a league to view your team roster and statistics.
            </p>
            <LeagueSelector leagues={leagues || null} />
          </div>
        </div>
      </div>
    );
  }

  const { roster, waiverWirePlayers, leagueStats } = dashboardView;

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex justify-between items-center">
            <h1 className="text-2xl font-bold text-gray-900">
              {roster?.teamName || 'Team Dashboard'}
            </h1>
            <div className="text-sm text-gray-500">
              Last updated: {lastRefreshTime?.toLocaleTimeString() || 'Never'}
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Roster Section */}
        <section className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Team Roster</h2>
          <div className="bg-white rounded-lg shadow p-6">
            <RosterDisplay roster={roster} />
          </div>
        </section>

        {/* Waiver Wire Section */}
        <section className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Waiver Wire</h2>
          <div className="bg-white rounded-lg shadow p-6">
            <WaiverWire players={waiverWirePlayers} limit={10} />
          </div>
        </section>

        {/* League Stats Section */}
        <section>
          <h2 className="text-xl font-semibold text-gray-900 mb-4">League Statistics</h2>
          <div className="bg-white rounded-lg shadow p-6">
            <LeagueStats leagueStats={leagueStats} />
          </div>
        </section>
      </main>
    </div>
  );
}
