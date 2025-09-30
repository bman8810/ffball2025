/**
 * TradeList Component
 *
 * Displays list of trade recommendations with sorting options.
 * Shows players in/out, fairness score, and mutual benefits.
 */

'use client';

import { useState, useMemo } from 'react';
import RecommendationCard from './RecommendationCard';
import type { TradeRecommendation } from '../services/api-client';

// ============================================================================
// Types
// ============================================================================

export interface TradeListProps {
  recommendations: TradeRecommendation[];
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

type SortOption = 'user_value' | 'fairness' | 'positional_fit' | 'partner_name';

// ============================================================================
// Component
// ============================================================================

export default function TradeList({
  recommendations,
  loading = false,
  error = null,
  onRefresh,
}: TradeListProps) {
  const [sortBy, setSortBy] = useState<SortOption>('user_value');
  const [filterType, setFilterType] = useState<string>('ALL');

  // Get unique trade types
  const tradeTypes = useMemo(() => {
    const typeSet = new Set<string>();
    recommendations.forEach((rec) => typeSet.add(rec.trade_type));
    return Array.from(typeSet).sort();
  }, [recommendations]);

  // Filter and sort recommendations
  const filteredAndSorted = useMemo(() => {
    let result = [...recommendations];

    // Apply trade type filter
    if (filterType !== 'ALL') {
      result = result.filter((rec) => rec.trade_type === filterType);
    }

    // Apply sorting
    result.sort((a, b) => {
      switch (sortBy) {
        case 'user_value':
          return b.user_value_gain - a.user_value_gain;
        case 'fairness':
          return b.fairness_score - a.fairness_score;
        case 'positional_fit':
          return b.positional_fit_score - a.positional_fit_score;
        case 'partner_name':
          return a.partner_team_name.localeCompare(b.partner_team_name);
        default:
          return 0;
      }
    });

    return result;
  }, [recommendations, filterType, sortBy]);

  // Loading state
  if (loading) {
    return (
      <div className="flex justify-center items-center py-12">
        <div className="text-gray-500">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mb-4"></div>
          <div>Loading trade recommendations...</div>
        </div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="border border-red-300 rounded-lg p-6 bg-red-50 text-red-700">
        <h3 className="font-semibold mb-2">Error Loading Trade Recommendations</h3>
        <p className="text-sm">{error}</p>
        {onRefresh && (
          <button
            onClick={onRefresh}
            className="mt-4 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 text-sm"
          >
            Try Again
          </button>
        )}
      </div>
    );
  }

  // Empty state
  if (recommendations.length === 0) {
    return (
      <div className="border border-gray-300 rounded-lg p-12 bg-gray-50 text-center text-gray-500">
        <div className="text-4xl mb-4">🤝</div>
        <h3 className="font-semibold mb-2">No Trade Recommendations Available</h3>
        <p className="text-sm mb-4">
          We couldn't find any mutually beneficial trades for this league.
          {onRefresh && ' Try refreshing to check for new opportunities.'}
        </p>
        {onRefresh && (
          <button
            onClick={onRefresh}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm"
          >
            Refresh Recommendations
          </button>
        )}
      </div>
    );
  }

  // Main render
  return (
    <div>
      {/* Controls */}
      <div className="flex flex-wrap gap-4 mb-6">
        {/* Trade Type Filter */}
        <div className="flex items-center gap-2">
          <label htmlFor="type-filter" className="text-sm font-medium text-gray-700">
            Trade Type:
          </label>
          <select
            id="type-filter"
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="px-3 py-1.5 border rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="ALL">All Types</option>
            {tradeTypes.map((type) => (
              <option key={type} value={type}>
                {formatTradeType(type)}
              </option>
            ))}
          </select>
        </div>

        {/* Sort By */}
        <div className="flex items-center gap-2">
          <label htmlFor="sort-by" className="text-sm font-medium text-gray-700">
            Sort By:
          </label>
          <select
            id="sort-by"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortOption)}
            className="px-3 py-1.5 border rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="user_value">Your Value Gain</option>
            <option value="fairness">Fairness Score</option>
            <option value="positional_fit">Positional Fit</option>
            <option value="partner_name">Partner Team</option>
          </select>
        </div>

        {/* Results Count */}
        <div className="flex-1 flex items-center justify-end text-sm text-gray-600">
          {filteredAndSorted.length} {filteredAndSorted.length === 1 ? 'trade' : 'trades'}
          {filterType !== 'ALL' && ` (${formatTradeType(filterType)})`}
        </div>
      </div>

      {/* Trade Statistics Summary */}
      {filteredAndSorted.length > 0 && (
        <div className="grid grid-cols-3 gap-4 mb-6">
          <StatCard
            label="Avg Value Gain"
            value={`+${calculateAverage(filteredAndSorted.map((r) => r.user_value_gain)).toFixed(1)} pts`}
            color="text-green-600"
          />
          <StatCard
            label="Avg Fairness"
            value={`${(calculateAverage(filteredAndSorted.map((r) => r.fairness_score)) * 100).toFixed(0)}%`}
            color="text-blue-600"
          />
          <StatCard
            label="Highest Gain"
            value={`+${Math.max(...filteredAndSorted.map((r) => r.user_value_gain)).toFixed(1)} pts`}
            color="text-purple-600"
          />
        </div>
      )}

      {/* Recommendations List */}
      {filteredAndSorted.length === 0 ? (
        <div className="border border-gray-300 rounded-lg p-8 bg-gray-50 text-center text-gray-500">
          <p>No trades match the selected filters.</p>
          <button
            onClick={() => setFilterType('ALL')}
            className="mt-4 text-blue-600 hover:text-blue-800 text-sm font-medium"
          >
            Clear Filters
          </button>
        </div>
      ) : (
        <div>
          {filteredAndSorted.map((rec) => (
            <RecommendationCard
              key={rec.id}
              type="trade"
              recommendation={rec}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Helper Components
// ============================================================================

function StatCard({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div className="border rounded-lg p-4 bg-white text-center">
      <div className="text-xs text-gray-600 mb-1">{label}</div>
      <div className={`text-xl font-bold ${color}`}>{value}</div>
    </div>
  );
}

// ============================================================================
// Helper Functions
// ============================================================================

function formatTradeType(type: string): string {
  const labels: Record<string, string> = {
    win_now: 'Win Now',
    sell_high: 'Sell High',
    buy_low: 'Buy Low',
    balanced: 'Balanced',
  };
  return labels[type] || type;
}

function calculateAverage(values: number[]): number {
  if (values.length === 0) return 0;
  return values.reduce((sum, val) => sum + val, 0) / values.length;
}

// ============================================================================
// Compact Version
// ============================================================================

export function TradeListCompact({ recommendations }: { recommendations: TradeRecommendation[] }) {
  if (recommendations.length === 0) {
    return <div className="text-sm text-gray-500 text-center py-4">No trade recommendations</div>;
  }

  return (
    <div className="space-y-2">
      {recommendations.slice(0, 3).map((rec) => (
        <div key={rec.id} className="border rounded p-2 text-sm">
          <div className="font-medium text-xs mb-1">vs {rec.partner_team_name}</div>
          <div className="text-xs text-gray-600">
            Value: +{rec.user_value_gain.toFixed(1)} pts
            {' • '}
            Fair: {(rec.fairness_score * 100).toFixed(0)}%
          </div>
        </div>
      ))}
      {recommendations.length > 3 && (
        <div className="text-xs text-gray-500 text-center">
          +{recommendations.length - 3} more
        </div>
      )}
    </div>
  );
}
