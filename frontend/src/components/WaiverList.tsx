/**
 * WaiverList Component
 *
 * Displays list of waiver wire recommendations with filtering and sorting.
 * Supports position filter and sort by score.
 */

'use client';

import { useState, useMemo } from 'react';
import RecommendationCard from './RecommendationCard';
import type { WaiverRecommendation } from '../services/api-client';

// ============================================================================
// Types
// ============================================================================

export interface WaiverListProps {
  recommendations: WaiverRecommendation[];
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
}

type SortOption = 'score' | 'projected_points' | 'position' | 'name';

// ============================================================================
// Component
// ============================================================================

export default function WaiverList({
  recommendations,
  loading = false,
  error = null,
  onRefresh,
}: WaiverListProps) {
  const [positionFilter, setPositionFilter] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<SortOption>('score');

  // Get unique positions from recommendations
  const positions = useMemo(() => {
    const posSet = new Set<string>();
    recommendations.forEach((rec) => posSet.add(rec.position));
    return Array.from(posSet).sort();
  }, [recommendations]);

  // Filter and sort recommendations
  const filteredAndSorted = useMemo(() => {
    let result = [...recommendations];

    // Apply position filter
    if (positionFilter !== 'ALL') {
      result = result.filter((rec) => rec.position === positionFilter);
    }

    // Apply sorting
    result.sort((a, b) => {
      switch (sortBy) {
        case 'score':
          return b.recommendation_score - a.recommendation_score;
        case 'projected_points':
          return b.projected_points_4wk - a.projected_points_4wk;
        case 'position':
          return a.position.localeCompare(b.position);
        case 'name':
          return a.player_name.localeCompare(b.player_name);
        default:
          return 0;
      }
    });

    return result;
  }, [recommendations, positionFilter, sortBy]);

  // Loading state
  if (loading) {
    return (
      <div className="flex justify-center items-center py-12">
        <div className="text-gray-500">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mb-4"></div>
          <div>Loading waiver recommendations...</div>
        </div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="border border-red-300 rounded-lg p-6 bg-red-50 text-red-700">
        <h3 className="font-semibold mb-2">Error Loading Recommendations</h3>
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
        <div className="text-4xl mb-4">🏈</div>
        <h3 className="font-semibold mb-2">No Recommendations Available</h3>
        <p className="text-sm mb-4">
          We couldn't find any waiver wire recommendations for this league.
          {onRefresh && ' Try refreshing to generate new recommendations.'}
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
        {/* Position Filter */}
        <div className="flex items-center gap-2">
          <label htmlFor="position-filter" className="text-sm font-medium text-gray-700">
            Position:
          </label>
          <select
            id="position-filter"
            value={positionFilter}
            onChange={(e) => setPositionFilter(e.target.value)}
            className="px-3 py-1.5 border rounded-lg bg-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="ALL">All Positions</option>
            {positions.map((pos) => (
              <option key={pos} value={pos}>
                {pos}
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
            <option value="score">Recommendation Score</option>
            <option value="projected_points">Projected Points</option>
            <option value="position">Position</option>
            <option value="name">Player Name</option>
          </select>
        </div>

        {/* Results Count */}
        <div className="flex-1 flex items-center justify-end text-sm text-gray-600">
          {filteredAndSorted.length} {filteredAndSorted.length === 1 ? 'recommendation' : 'recommendations'}
          {positionFilter !== 'ALL' && ` (${positionFilter})`}
        </div>
      </div>

      {/* Recommendations List */}
      {filteredAndSorted.length === 0 ? (
        <div className="border border-gray-300 rounded-lg p-8 bg-gray-50 text-center text-gray-500">
          <p>No recommendations match the selected filters.</p>
          <button
            onClick={() => setPositionFilter('ALL')}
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
              type="waiver"
              recommendation={rec}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ============================================================================
// Compact Version (For Mobile/Sidebar)
// ============================================================================

export function WaiverListCompact({ recommendations }: { recommendations: WaiverRecommendation[] }) {
  if (recommendations.length === 0) {
    return <div className="text-sm text-gray-500 text-center py-4">No recommendations</div>;
  }

  return (
    <div className="space-y-2">
      {recommendations.slice(0, 5).map((rec) => (
        <div key={rec.id} className="border rounded p-2 text-sm">
          <div className="font-medium">{rec.player_name}</div>
          <div className="text-xs text-gray-600">
            {rec.position} - {rec.nfl_team} • Score: {rec.recommendation_score.toFixed(1)}
          </div>
        </div>
      ))}
      {recommendations.length > 5 && (
        <div className="text-xs text-gray-500 text-center">
          +{recommendations.length - 5} more
        </div>
      )}
    </div>
  );
}
