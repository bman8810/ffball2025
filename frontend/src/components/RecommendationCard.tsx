/**
 * RecommendationCard Component
 *
 * Displays a single waiver or trade recommendation with expandable details.
 * Shows player info, scores, and rationale.
 */

'use client';

import { useState } from 'react';
import type { WaiverRecommendation, TradeRecommendation, TradePlayer } from '../services/api-client';

// ============================================================================
// Types
// ============================================================================

type RecommendationCardProps =
  | { type: 'waiver'; recommendation: WaiverRecommendation }
  | { type: 'trade'; recommendation: TradeRecommendation };

// ============================================================================
// Component
// ============================================================================

export default function RecommendationCard(props: RecommendationCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  if (props.type === 'waiver') {
    return <WaiverCard recommendation={props.recommendation} isExpanded={isExpanded} onToggle={() => setIsExpanded(!isExpanded)} />;
  } else {
    return <TradeCard recommendation={props.recommendation} isExpanded={isExpanded} onToggle={() => setIsExpanded(!isExpanded)} />;
  }
}

// ============================================================================
// Waiver Card
// ============================================================================

function WaiverCard({
  recommendation,
  isExpanded,
  onToggle,
}: {
  recommendation: WaiverRecommendation;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const scoreColor = getScoreColor(recommendation.recommendation_score);
  const priorityTier = getPriorityTier(recommendation.recommendation_score);

  return (
    <div className="border rounded-lg p-4 mb-3 bg-white shadow-sm hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="flex justify-between items-start mb-2">
        <div className="flex-1">
          <h3 className="text-lg font-semibold">
            {recommendation.player_name}
            <span className="ml-2 text-sm text-gray-600">
              {recommendation.position} - {recommendation.nfl_team}
            </span>
          </h3>
          <p className="text-sm text-gray-500">
            Priority: <span className={`font-medium ${priorityTier.color}`}>{priorityTier.label}</span>
          </p>
        </div>
        <div className="flex flex-col items-end">
          <div className={`text-2xl font-bold ${scoreColor}`}>
            {recommendation.recommendation_score.toFixed(1)}
          </div>
          <div className="text-xs text-gray-500">Score</div>
        </div>
      </div>

      {/* Rationale */}
      <p className="text-sm text-gray-700 mb-3">{recommendation.rationale}</p>

      {/* Quick Stats */}
      <div className="grid grid-cols-2 gap-2 mb-3 text-xs">
        <div>
          <span className="text-gray-600">Projected 4wk:</span>
          <span className="ml-1 font-medium">{recommendation.projected_points_4wk.toFixed(1)} pts</span>
        </div>
        <div>
          <span className="text-gray-600">Positional Need:</span>
          <span className="ml-1 font-medium">{(recommendation.positional_need_score * 100).toFixed(0)}%</span>
        </div>
      </div>

      {/* Expand/Collapse Button */}
      <button
        onClick={onToggle}
        className="text-sm text-blue-600 hover:text-blue-800 font-medium"
      >
        {isExpanded ? '▼ Hide Details' : '► Show Details'}
      </button>

      {/* Expanded Details */}
      {isExpanded && (
        <div className="mt-3 pt-3 border-t grid grid-cols-2 gap-2 text-xs">
          <div>
            <span className="text-gray-600">Schedule Strength:</span>
            <span className="ml-1 font-medium">{(recommendation.schedule_strength_score * 100).toFixed(0)}%</span>
          </div>
          <div>
            <span className="text-gray-600">Injury Risk:</span>
            <span className="ml-1 font-medium">{(recommendation.injury_risk_score * 100).toFixed(0)}%</span>
          </div>
          <div>
            <span className="text-gray-600">Recent Trend:</span>
            <span className="ml-1 font-medium">{(recommendation.recent_trend_score * 100).toFixed(0)}%</span>
          </div>
          <div>
            <span className="text-gray-600">Player ID:</span>
            <span className="ml-1 font-mono text-xs">{recommendation.player_id}</span>
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Trade Card
// ============================================================================

function TradeCard({
  recommendation,
  isExpanded,
  onToggle,
}: {
  recommendation: TradeRecommendation;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const fairnessColor = getFairnessColor(recommendation.fairness_score);
  const tradeTypeLabel = getTradeTypeLabel(recommendation.trade_type);

  return (
    <div className="border rounded-lg p-4 mb-3 bg-white shadow-sm hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="flex justify-between items-start mb-2">
        <div className="flex-1">
          <h3 className="text-lg font-semibold">
            Trade with {recommendation.partner_team_name}
          </h3>
          <p className="text-sm text-gray-500">
            Type: <span className="font-medium">{tradeTypeLabel}</span>
          </p>
        </div>
        <div className="flex flex-col items-end">
          <div className={`text-xl font-bold ${fairnessColor}`}>
            {(recommendation.fairness_score * 100).toFixed(0)}%
          </div>
          <div className="text-xs text-gray-500">Fairness</div>
        </div>
      </div>

      {/* Trade Details */}
      <div className="grid grid-cols-2 gap-4 mb-3">
        {/* You Give */}
        <div>
          <div className="text-sm font-semibold text-red-600 mb-1">You Give:</div>
          {recommendation.players_out.map((player) => (
            <PlayerBadge key={player.player_id} player={player} type="out" />
          ))}
        </div>

        {/* You Get */}
        <div>
          <div className="text-sm font-semibold text-green-600 mb-1">You Get:</div>
          {recommendation.players_in.map((player) => (
            <PlayerBadge key={player.player_id} player={player} type="in" />
          ))}
        </div>
      </div>

      {/* Value Analysis */}
      <div className="bg-gray-50 rounded p-2 mb-3 text-xs">
        <div className="flex justify-between mb-1">
          <span className="text-gray-600">Your Value Gain:</span>
          <span className={`font-medium ${recommendation.user_value_gain > 0 ? 'text-green-600' : 'text-red-600'}`}>
            {recommendation.user_value_gain > 0 ? '+' : ''}{recommendation.user_value_gain.toFixed(1)} pts
          </span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-600">Positional Fit:</span>
          <span className="font-medium">{(recommendation.positional_fit_score * 100).toFixed(0)}%</span>
        </div>
      </div>

      {/* Benefits */}
      <p className="text-sm text-gray-700 mb-2">
        <span className="font-medium">Your Benefit:</span> {recommendation.user_benefit}
      </p>

      {/* Expand/Collapse Button */}
      <button
        onClick={onToggle}
        className="text-sm text-blue-600 hover:text-blue-800 font-medium"
      >
        {isExpanded ? '▼ Hide Details' : '► Show Details'}
      </button>

      {/* Expanded Details */}
      {isExpanded && (
        <div className="mt-3 pt-3 border-t text-xs">
          <p className="text-gray-700 mb-2">
            <span className="font-medium">Partner Benefit:</span> {recommendation.partner_benefit}
          </p>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <span className="text-gray-600">Partner Value Gain:</span>
              <span className="ml-1 font-medium">
                {recommendation.partner_value_gain > 0 ? '+' : ''}{recommendation.partner_value_gain.toFixed(1)} pts
              </span>
            </div>
            <div>
              <span className="text-gray-600">Schedule Optimization:</span>
              <span className="ml-1 font-medium">{(recommendation.schedule_optimization_score * 100).toFixed(0)}%</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Helper Components
// ============================================================================

function PlayerBadge({ player, type }: { player: TradePlayer; type: 'in' | 'out' }) {
  return (
    <div className={`text-xs p-1 rounded mb-1 ${type === 'out' ? 'bg-red-50' : 'bg-green-50'}`}>
      <div className="font-medium">{player.player_name}</div>
      <div className="text-gray-600">
        {player.position} • {player.projected_points_ros.toFixed(1)} ROS pts
      </div>
    </div>
  );
}

// ============================================================================
// Helper Functions
// ============================================================================

function getScoreColor(score: number): string {
  if (score >= 80) return 'text-green-600';
  if (score >= 60) return 'text-yellow-600';
  return 'text-gray-600';
}

function getPriorityTier(score: number): { label: string; color: string } {
  if (score >= 80) return { label: 'High', color: 'text-green-600' };
  if (score >= 60) return { label: 'Medium', color: 'text-yellow-600' };
  return { label: 'Low', color: 'text-gray-600' };
}

function getFairnessColor(fairness: number): string {
  if (fairness >= 0.8) return 'text-green-600';
  if (fairness >= 0.6) return 'text-yellow-600';
  return 'text-red-600';
}

function getTradeTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    win_now: 'Win Now',
    sell_high: 'Sell High',
    buy_low: 'Buy Low',
    balanced: 'Balanced',
  };
  return labels[type] || type;
}
