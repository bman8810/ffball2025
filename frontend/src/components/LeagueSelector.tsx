/**
 * LeagueSelector Component
 *
 * Dropdown component for switching between multiple fantasy leagues.
 * Fetches leagues from GET /api/v1/leagues and displays active ones.
 */

'use client';

import { useEffect, useState } from 'react';
import { getLeagues, type LeagueConfig } from '../services/api-client';

// ============================================================================
// Types
// ============================================================================

export interface LeagueSelectorProps {
  selectedLeagueId: string | null;
  onSelectLeague: (league: LeagueConfig) => void;
  className?: string;
}

// ============================================================================
// Component
// ============================================================================

export default function LeagueSelector({
  selectedLeagueId,
  onSelectLeague,
  className = '',
}: LeagueSelectorProps) {
  const [leagues, setLeagues] = useState<LeagueConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Fetch leagues on mount
  useEffect(() => {
    async function fetchLeagues() {
      try {
        setLoading(true);
        setError(null);
        const response = await getLeagues({ activeOnly: true });
        setLeagues(response.leagues);

        // Auto-select first league if none selected
        if (!selectedLeagueId && response.leagues.length > 0) {
          onSelectLeague(response.leagues[0]);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load leagues');
      } finally {
        setLoading(false);
      }
    }

    fetchLeagues();
  }, []);

  // Handle league selection change
  const handleChange = (event: React.ChangeEvent<HTMLSelectElement>) => {
    const leagueId = event.target.value;
    const league = leagues.find((l) => l.id === leagueId);
    if (league) {
      onSelectLeague(league);
    }
  };

  // Loading state
  if (loading) {
    return (
      <div className={`inline-block ${className}`}>
        <select disabled className="px-4 py-2 border rounded-lg bg-gray-100 text-gray-500 cursor-not-allowed">
          <option>Loading leagues...</option>
        </select>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className={`inline-block ${className}`}>
        <div className="px-4 py-2 border border-red-300 rounded-lg bg-red-50 text-red-700 text-sm">
          Error: {error}
        </div>
      </div>
    );
  }

  // No leagues configured
  if (leagues.length === 0) {
    return (
      <div className={`inline-block ${className}`}>
        <div className="px-4 py-2 border border-yellow-300 rounded-lg bg-yellow-50 text-yellow-700 text-sm">
          No leagues configured. <a href="/leagues" className="underline font-medium">Add a league</a>
        </div>
      </div>
    );
  }

  // League selector dropdown
  return (
    <div className={`inline-block ${className}`}>
      <select
        value={selectedLeagueId || ''}
        onChange={handleChange}
        className="px-4 py-2 border rounded-lg bg-white hover:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer"
      >
        {leagues.map((league) => (
          <option key={league.id} value={league.id}>
            {league.league_name || `${league.platform} League ${league.league_id}`}
            {' '}({league.platform.toUpperCase()})
          </option>
        ))}
      </select>
    </div>
  );
}

// ============================================================================
// Compact Version (For Mobile)
// ============================================================================

export function LeagueSelectorCompact({
  selectedLeagueId,
  onSelectLeague,
  className = '',
}: LeagueSelectorProps) {
  const [leagues, setLeagues] = useState<LeagueConfig[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchLeagues() {
      try {
        const response = await getLeagues({ activeOnly: true });
        setLeagues(response.leagues);

        if (!selectedLeagueId && response.leagues.length > 0) {
          onSelectLeague(response.leagues[0]);
        }
      } catch (err) {
        console.error('Failed to load leagues:', err);
      } finally {
        setLoading(false);
      }
    }

    fetchLeagues();
  }, []);

  if (loading || leagues.length === 0) {
    return null;
  }

  const selectedLeague = leagues.find((l) => l.id === selectedLeagueId);

  return (
    <div className={`inline-block ${className}`}>
      <select
        value={selectedLeagueId || ''}
        onChange={(e) => {
          const league = leagues.find((l) => l.id === e.target.value);
          if (league) onSelectLeague(league);
        }}
        className="text-sm px-2 py-1 border rounded bg-white"
      >
        {leagues.map((league) => (
          <option key={league.id} value={league.id}>
            {league.league_name || league.league_id}
          </option>
        ))}
      </select>
    </div>
  );
}
