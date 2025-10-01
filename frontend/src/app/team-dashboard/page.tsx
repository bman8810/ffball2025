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
            {leagues && leagues.length > 0 ? (
              <div className="mt-4">
                <h3 className="font-semibold mb-2">Available Leagues:</h3>
                <ul className="space-y-2">
                  {leagues.map((league) => (
                    <li key={league.leagueId}>
                      <a
                        href={`/team-dashboard?league_id=${league.leagueId}&user_team_id=${league.userTeamId}`}
                        className="text-blue-600 hover:underline"
                      >
                        {league.leagueName} ({league.platform})
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="text-sm text-gray-600 mt-4">
                No leagues configured. Please add a league in the settings.
              </p>
            )}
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
            {roster ? (
              <div className="space-y-6">
                {/* Starters */}
                <div>
                  <h3 className="font-semibold text-gray-700 mb-3">Starters</h3>
                  <div className="space-y-2">
                    {roster.starters.map((slot, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded"
                      >
                        <span className="font-medium text-sm text-gray-600 w-16">
                          {slot.position}
                        </span>
                        {slot.player ? (
                          <div className="flex-1">
                            <span className="font-medium">{slot.player.fullName}</span>
                            <span className="text-sm text-gray-500 ml-2">
                              {slot.player.nflTeam} - {slot.player.position}
                            </span>
                            <span className="text-sm text-gray-900 ml-4">
                              {slot.player.fantasyPoints.toFixed(1)} pts
                            </span>
                          </div>
                        ) : (
                          <span className="text-gray-400 flex-1">Empty</span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* Bench */}
                <div>
                  <h3 className="font-semibold text-gray-700 mb-3">Bench</h3>
                  <div className="space-y-2">
                    {roster.bench.map((slot, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded"
                      >
                        <span className="font-medium text-sm text-gray-600 w-16">BN</span>
                        {slot.player ? (
                          <div className="flex-1">
                            <span className="font-medium">{slot.player.fullName}</span>
                            <span className="text-sm text-gray-500 ml-2">
                              {slot.player.nflTeam} - {slot.player.position}
                            </span>
                            <span className="text-sm text-gray-900 ml-4">
                              {slot.player.fantasyPoints.toFixed(1)} pts
                            </span>
                          </div>
                        ) : (
                          <span className="text-gray-400 flex-1">Empty</span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                {/* IR (conditional) */}
                {roster.ir && roster.ir.length > 0 && (
                  <div>
                    <h3 className="font-semibold text-gray-700 mb-3">Injured Reserve</h3>
                    <div className="space-y-2">
                      {roster.ir.map((slot, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between p-3 bg-red-50 rounded"
                        >
                          <span className="font-medium text-sm text-red-600 w-16">IR</span>
                          {slot.player ? (
                            <div className="flex-1">
                              <span className="font-medium">{slot.player.fullName}</span>
                              <span className="text-sm text-gray-500 ml-2">
                                {slot.player.nflTeam} - {slot.player.position}
                              </span>
                              <span className="text-sm text-red-600 ml-4">
                                {slot.player.injuryStatus}
                              </span>
                            </div>
                          ) : (
                            <span className="text-gray-400 flex-1">Empty</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-gray-500">No roster data available</p>
            )}
          </div>
        </section>

        {/* Waiver Wire Section */}
        <section className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Waiver Wire</h2>
          <div className="bg-white rounded-lg shadow p-6">
            {waiverWirePlayers && waiverWirePlayers.length > 0 ? (
              <div className="space-y-2">
                {waiverWirePlayers.slice(0, 10).map((player) => (
                  <div
                    key={player.playerId}
                    className="flex items-center justify-between p-3 bg-gray-50 rounded hover:bg-gray-100"
                  >
                    <div className="flex-1">
                      <span className="font-medium">{player.fullName}</span>
                      <span className="text-sm text-gray-500 ml-2">
                        {player.nflTeam} - {player.position}
                      </span>
                    </div>
                    <div className="text-sm text-gray-900">
                      {player.fantasyPoints.toFixed(1)} pts
                    </div>
                    <div className="text-sm text-gray-500 ml-4">
                      {player.percentOwned.toFixed(0)}% owned
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-gray-500">No waiver wire data available</p>
            )}
          </div>
        </section>

        {/* League Stats Section */}
        <section>
          <h2 className="text-xl font-semibold text-gray-900 mb-4">League Statistics</h2>
          <div className="bg-white rounded-lg shadow p-6">
            {leagueStats ? (
              <div className="space-y-6">
                <div>
                  <h3 className="font-semibold text-gray-700 mb-3">Standings</h3>
                  <div className="space-y-2">
                    {leagueStats.standings.map((team) => (
                      <div
                        key={team.teamId}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded"
                      >
                        <span className="font-medium w-8">{team.rank}.</span>
                        <span className="flex-1">{team.teamName}</span>
                        <span className="text-sm text-gray-600">
                          {team.wins}-{team.losses}-{team.ties}
                        </span>
                        <span className="text-sm text-gray-900 ml-4">
                          {team.pointsFor.toFixed(1)} PF
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-gray-500">No league stats available</p>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
