/**
 * ScheduleDisplay Component (Feature 006)
 *
 * Displays 4-week opponent schedule with color-coded matchup difficulty.
 */

'use client';

import type { Schedule } from './WaiverRecommendationCard';

// ============================================================================
// Types
// ============================================================================

interface ScheduleDisplayProps {
  schedule: Schedule;
}

// ============================================================================
// Helper Functions
// ============================================================================

function getMatchupColor(label: string | null): string {
  if (label === 'Favorable') return 'bg-green-100 text-green-800 border-green-300';
  if (label === 'Average') return 'bg-yellow-100 text-yellow-800 border-yellow-300';
  if (label === 'Tough') return 'bg-red-100 text-red-800 border-red-300';
  return 'bg-gray-100 text-gray-800 border-gray-300';
}

function getScheduleStrengthColor(score: number): string {
  if (score >= 65) return 'text-green-600';
  if (score >= 35) return 'text-yellow-600';
  return 'text-red-600';
}

// ============================================================================
// Component
// ============================================================================

export default function ScheduleDisplay({ schedule }: ScheduleDisplayProps) {
  const { matchups, schedule_strength_score } = schedule;

  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-sm text-gray-700">Upcoming Schedule (4 weeks)</h4>
        <div className="text-sm">
          <span className="text-gray-600">Strength: </span>
          <span className={`font-semibold ${getScheduleStrengthColor(schedule_strength_score)}`}>
            {schedule_strength_score.toFixed(0)}/100
          </span>
        </div>
      </div>

      <div className="grid grid-cols-4 gap-2">
        {matchups.map((matchup, idx) => (
          <div
            key={idx}
            className={`p-2 rounded border ${getMatchupColor(matchup.matchup_label)} text-center`}
          >
            <div className="text-xs font-medium mb-1">Week {matchup.week}</div>
            {matchup.is_bye_week ? (
              <div className="font-bold text-lg">BYE</div>
            ) : (
              <>
                <div className="font-semibold text-sm">{matchup.opponent_team || 'TBD'}</div>
                {matchup.defensive_ranking !== null && (
                  <div className="text-xs mt-1">
                    Rank: {matchup.defensive_ranking}
                  </div>
                )}
                {matchup.matchup_label && (
                  <div className="text-xs font-medium mt-1">
                    {matchup.matchup_label}
                  </div>
                )}
              </>
            )}
          </div>
        ))}
      </div>

      <div className="mt-2 flex justify-end gap-4 text-xs">
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded bg-green-100 border border-green-300"></div>
          <span className="text-gray-600">Favorable</span>
        </div>
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded bg-yellow-100 border border-yellow-300"></div>
          <span className="text-gray-600">Average</span>
        </div>
        <div className="flex items-center gap-1">
          <div className="w-3 h-3 rounded bg-red-100 border border-red-300"></div>
          <span className="text-gray-600">Tough</span>
        </div>
      </div>
    </div>
  );
}
