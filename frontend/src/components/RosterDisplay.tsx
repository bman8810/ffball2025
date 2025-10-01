/**
 * RosterDisplay component for Feature 007.
 *
 * Displays team roster organized by starters, bench, and IR slots.
 */

'use client';

import type { RosterData } from '../types/dashboard';

interface RosterDisplayProps {
  roster: RosterData | null;
}

export function RosterDisplay({ roster }: RosterDisplayProps) {
  if (!roster) {
    return <p className="text-gray-500">No roster data available</p>;
  }

  return (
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
  );
}
