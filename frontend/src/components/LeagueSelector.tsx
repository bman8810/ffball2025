/**
 * LeagueSelector component for Feature 007.
 *
 * Displays available leagues for selection.
 */

'use client';

import type { LeagueOption } from '../types/dashboard';

interface LeagueSelectorProps {
  leagues: LeagueOption[] | null;
}

export function LeagueSelector({ leagues }: LeagueSelectorProps) {
  if (!leagues || leagues.length === 0) {
    return (
      <p className="text-sm text-gray-600 mt-4">
        No leagues configured. Please add a league in the settings.
      </p>
    );
  }

  return (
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
  );
}

export default LeagueSelector;