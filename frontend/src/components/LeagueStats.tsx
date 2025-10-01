/**
 * LeagueStats component for Feature 007.
 *
 * Displays league standings and statistics.
 */

'use client';

import type { LeagueStatisticsData } from '../types/dashboard';

interface LeagueStatsProps {
  leagueStats: LeagueStatisticsData | null;
}

export function LeagueStats({ leagueStats }: LeagueStatsProps) {
  if (!leagueStats) {
    return <p className="text-gray-500">No league stats available</p>;
  }

  return (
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
  );
}
