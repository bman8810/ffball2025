/**
 * WaiverWire component for Feature 007.
 *
 * Displays available waiver wire players with their stats.
 */

'use client';

import type { WaiverPlayerData } from '../types/dashboard';

interface WaiverWireProps {
  players: WaiverPlayerData[] | null;
  limit?: number;
}

export function WaiverWire({ players, limit = 10 }: WaiverWireProps) {
  if (!players || players.length === 0) {
    return <p className="text-gray-500">No waiver wire data available</p>;
  }

  const displayPlayers = players.slice(0, limit);

  return (
    <div className="space-y-2">
      {displayPlayers.map((player) => (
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
  );
}
