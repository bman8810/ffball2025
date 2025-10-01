/**
 * WaiverRecommendationCard Component (Feature 006)
 *
 * Enhanced waiver recommendation card with opportunity metrics,
 * breakout detection, and schedule analysis.
 */

'use client';

import { useState } from 'react';
import BreakoutBadge from './BreakoutBadge';
import ScheduleDisplay from './ScheduleDisplay';

// ============================================================================
// Types
// ============================================================================

export interface OpportunityMetrics {
  player_id: string;
  season: number;
  week: number;
  targets_per_game: number | null;
  carries_per_game: number | null;
  snap_count: number | null;
  snap_percentage: number | null;
  target_share: number | null;
  touch_share: number | null;
  red_zone_touches: number | null;
  red_zone_targets: number | null;
  opportunity_score: number;
  data_quality_score: number;
}

export interface PlayerTrend {
  player_id: string;
  metric_name: string;
  week_previous: number;
  week_current: number;
  previous_value: number;
  current_value: number;
  percent_change: number;
  trend_direction: 'up' | 'stable' | 'down';
  is_breakout: boolean;
}

export interface ScheduleMatchup {
  week: number;
  opponent_team: string | null;
  is_bye_week: boolean;
  defensive_ranking: number | null;
  matchup_label: 'Favorable' | 'Average' | 'Tough' | null;
}

export interface Schedule {
  player_id: string;
  matchups: ScheduleMatchup[];
  schedule_strength_score: number;
}

export interface EnhancedWaiverRecommendation {
  id: string;
  league_id: string;
  user_id: string;
  platform: 'sleeper' | 'espn';
  player_id: string;
  player_name: string;
  position: string;
  nfl_team: string;

  // Scores
  opportunity_score: number;
  efficiency_score: number;
  schedule_strength_score: number;
  trend_score: number;
  recommendation_score: number;
  positional_need_score: number;

  // Classification
  priority_level: 'High' | 'Medium' | 'Low';
  is_breakout_candidate: boolean;
  is_monitor_candidate: boolean;

  // Details
  rationale: string;
  trend_indicators: PlayerTrend[];
  opportunity_metrics: OpportunityMetrics;
  schedule: Schedule | null;
  projected_points_4wk: number;
  available_on_waiver: boolean;

  // Metadata
  generated_at?: string;
  is_stale?: boolean;
}

interface WaiverRecommendationCardProps {
  recommendation: EnhancedWaiverRecommendation;
  isExpanded?: boolean;
  onToggle?: () => void;
}

// ============================================================================
// Helper Functions
// ============================================================================

function getScoreColor(score: number): string {
  if (score >= 75) return 'text-green-600 bg-green-50';
  if (score >= 50) return 'text-yellow-600 bg-yellow-50';
  return 'text-gray-600 bg-gray-50';
}

function getPriorityColor(priority: string): string {
  if (priority === 'High') return 'bg-red-500 text-white';
  if (priority === 'Medium') return 'bg-yellow-500 text-white';
  return 'bg-gray-500 text-white';
}

// ============================================================================
// Component
// ============================================================================

export default function WaiverRecommendationCard({
  recommendation,
  isExpanded: controlledExpanded,
  onToggle,
}: WaiverRecommendationCardProps) {
  const [internalExpanded, setInternalExpanded] = useState(false);

  // Use controlled state if provided, otherwise use internal state
  const isExpanded = controlledExpanded !== undefined ? controlledExpanded : internalExpanded;
  const handleToggle = onToggle || (() => setInternalExpanded(!internalExpanded));

  const {
    player_name,
    position,
    nfl_team,
    opportunity_score,
    priority_level,
    is_breakout_candidate,
    is_monitor_candidate,
    opportunity_metrics,
    trend_indicators,
    schedule,
    rationale,
    efficiency_score,
    trend_score,
  } = recommendation;

  return (
    <div className="border rounded-lg shadow-sm hover:shadow-md transition-shadow bg-white">
      {/* Collapsed View */}
      <button
        onClick={handleToggle}
        className="w-full p-4 flex items-center justify-between text-left hover:bg-gray-50"
      >
        <div className="flex items-center gap-4 flex-1">
          {/* Player Info */}
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <h3 className="font-semibold text-lg">{player_name}</h3>
              <span className="text-sm text-gray-600">
                {position} - {nfl_team}
              </span>
            </div>
          </div>

          {/* Badges */}
          <div className="flex items-center gap-2">
            {is_breakout_candidate && <BreakoutBadge trends={trend_indicators} />}
            {is_monitor_candidate && (
              <span className="px-2 py-1 bg-blue-100 text-blue-700 text-xs rounded">
                Monitor
              </span>
            )}
            <span className={`px-3 py-1 rounded-full text-xs font-semibold ${getPriorityColor(priority_level)}`}>
              {priority_level}
            </span>
          </div>

          {/* Opportunity Score */}
          <div className={`px-4 py-2 rounded-lg ${getScoreColor(opportunity_score)}`}>
            <div className="text-xs font-medium">Opportunity</div>
            <div className="text-2xl font-bold">{opportunity_score.toFixed(0)}</div>
          </div>

          {/* Expand Icon */}
          <svg
            className={`w-5 h-5 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </div>
      </button>

      {/* Expanded View */}
      {isExpanded && (
        <div className="px-4 pb-4 space-y-4 border-t">
          {/* Rationale */}
          <div className="pt-4">
            <h4 className="font-semibold text-sm text-gray-700 mb-1">Rationale</h4>
            <p className="text-sm text-gray-600">{rationale}</p>
          </div>

          {/* Score Breakdown */}
          <div className="grid grid-cols-3 gap-4">
            <ScoreBox label="Opportunity" score={opportunity_score} />
            <ScoreBox label="Efficiency" score={efficiency_score} />
            <ScoreBox label="Trend" score={trend_score} />
          </div>

          {/* Opportunity Metrics */}
          {opportunity_metrics && (
            <div>
              <h4 className="font-semibold text-sm text-gray-700 mb-2">Opportunity Metrics</h4>
              <div className="grid grid-cols-2 gap-2 text-sm">
                {opportunity_metrics.snap_percentage !== null && (
                  <MetricRow
                    label="Snap %"
                    value={`${(opportunity_metrics.snap_percentage * 100).toFixed(1)}%`}
                  />
                )}
                {opportunity_metrics.target_share !== null && (
                  <MetricRow
                    label="Target Share"
                    value={`${(opportunity_metrics.target_share * 100).toFixed(1)}%`}
                  />
                )}
                {opportunity_metrics.targets_per_game !== null && (
                  <MetricRow label="Targets/Game" value={opportunity_metrics.targets_per_game.toFixed(1)} />
                )}
                {opportunity_metrics.carries_per_game !== null && (
                  <MetricRow label="Carries/Game" value={opportunity_metrics.carries_per_game.toFixed(1)} />
                )}
                {opportunity_metrics.red_zone_touches !== null && (
                  <MetricRow label="RZ Touches" value={opportunity_metrics.red_zone_touches.toString()} />
                )}
              </div>
            </div>
          )}

          {/* Trend Indicators */}
          {trend_indicators && trend_indicators.length > 0 && (
            <div>
              <h4 className="font-semibold text-sm text-gray-700 mb-2">Trends</h4>
              <div className="space-y-1">
                {trend_indicators.map((trend, idx) => (
                  <TrendIndicator key={idx} trend={trend} />
                ))}
              </div>
            </div>
          )}

          {/* Schedule */}
          {schedule && <ScheduleDisplay schedule={schedule} />}
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Sub-Components
// ============================================================================

function ScoreBox({ label, score }: { label: string; score: number }) {
  return (
    <div className={`p-3 rounded-lg ${getScoreColor(score)}`}>
      <div className="text-xs font-medium mb-1">{label}</div>
      <div className="text-xl font-bold">{score.toFixed(0)}</div>
    </div>
  );
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between py-1 border-b border-gray-100">
      <span className="text-gray-600">{label}:</span>
      <span className="font-medium">{value}</span>
    </div>
  );
}

function TrendIndicator({ trend }: { trend: PlayerTrend }) {
  const arrowIcon = trend.trend_direction === 'up' ? '↑' : trend.trend_direction === 'down' ? '↓' : '→';
  const colorClass =
    trend.trend_direction === 'up' ? 'text-green-600' : trend.trend_direction === 'down' ? 'text-red-600' : 'text-gray-600';

  return (
    <div className="text-sm flex items-center gap-2">
      <span className={`font-semibold ${colorClass}`}>{arrowIcon}</span>
      <span className="text-gray-700">{trend.metric_name}:</span>
      <span className="text-gray-600">
        {trend.previous_value.toFixed(1)} → {trend.current_value.toFixed(1)}
      </span>
      <span className={`${colorClass} font-medium`}>({trend.percent_change >= 0 ? '+' : ''}{trend.percent_change.toFixed(0)}%)</span>
      {trend.is_breakout && <span className="text-xs bg-red-100 text-red-700 px-1 rounded">BREAKOUT</span>}
    </div>
  );
}
