/**
 * Waiver Wire Page (Feature 006)
 *
 * Main page for enhanced waiver wire recommendations with opportunity metrics,
 * breakout detection, and schedule analysis.
 */

'use client';

import { useEffect, useState } from 'react';
import WaiverRecommendationCard from '../../components/WaiverRecommendationCard';
import WaiverFilters from '../../components/WaiverFilters';
import WaiverSorting from '../../components/WaiverSorting';
import { useWaiverStore, selectFilteredRecommendations, selectIsStale } from '../../stores/waiverStore';
import type { EnhancedWaiverRecommendation } from '../../components/WaiverRecommendationCard';

// ============================================================================
// Constants
// ============================================================================

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001';

// Temporary user/league IDs (would come from auth/context in production)
const TEST_USER_ID = 'test_user';
const TEST_LEAGUE_ID = 'test_league';

// ============================================================================
// Component
// ============================================================================

export default function WaiverWirePage() {
  const {
    recommendations,
    filters,
    sortBy,
    loading,
    error,
    lastUpdated,
    setRecommendations,
    setFilter,
    setSortBy,
    setLoading,
    setError,
  } = useWaiverStore();

  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Get filtered and sorted recommendations
  const filteredRecommendations = selectFilteredRecommendations(useWaiverStore.getState());
  const isStale = selectIsStale(useWaiverStore.getState());

  // Fetch recommendations on mount
  useEffect(() => {
    fetchRecommendations();
  }, []);

  const fetchRecommendations = async () => {
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams({
        league_id: TEST_LEAGUE_ID,
        user_id: TEST_USER_ID,
        limit: '50',
      });

      const response = await fetch(`${API_BASE}/api/waiver/recommendations?${params}`);

      if (!response.ok) {
        throw new Error(`Failed to fetch recommendations: ${response.statusText}`);
      }

      const data = await response.json();
      setRecommendations(data.recommendations || []);
      setLoading(false);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to fetch recommendations';
      setError(errorMessage);
      setLoading(false);
    }
  };

  const handleRefresh = () => {
    fetchRecommendations();
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b">
        <div className="max-w-7xl mx-auto px-4 py-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Waiver Wire</h1>
              <p className="text-gray-600 mt-1">
                Opportunity-based recommendations with breakout detection
              </p>
            </div>
            <button
              onClick={handleRefresh}
              disabled={loading}
              className={`px-4 py-2 rounded-lg font-medium ${
                loading
                  ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                  : 'bg-blue-600 text-white hover:bg-blue-700'
              }`}
            >
              {loading ? 'Loading...' : 'Refresh'}
            </button>
          </div>

          {/* Staleness Warning */}
          {isStale && lastUpdated && !loading && (
            <div className="mt-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
              <div className="flex items-center gap-2">
                <svg
                  className="w-5 h-5 text-yellow-600"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
                  />
                </svg>
                <span className="text-sm text-yellow-800">
                  Data is more than 48 hours old. Click Refresh to update.
                </span>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-4 py-6">
        <div className="grid grid-cols-12 gap-6">
          {/* Sidebar - Filters & Sorting */}
          <div className="col-span-12 lg:col-span-3 space-y-4">
            <WaiverFilters filters={filters} onChange={setFilter} />
            <div className="bg-white rounded-lg border p-4">
              <WaiverSorting sortBy={sortBy} onChange={setSortBy} />
            </div>
          </div>

          {/* Main - Recommendations List */}
          <div className="col-span-12 lg:col-span-9">
            {/* Loading State */}
            {loading && (
              <div className="bg-white rounded-lg border p-12 text-center">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
                <p className="text-gray-600 mt-4">Loading recommendations...</p>
              </div>
            )}

            {/* Error State */}
            {error && !loading && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-6">
                <div className="flex items-center gap-2 text-red-800">
                  <svg
                    className="w-5 h-5"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                    />
                  </svg>
                  <span className="font-medium">Error loading recommendations</span>
                </div>
                <p className="text-red-700 mt-2 text-sm">{error}</p>
              </div>
            )}

            {/* Empty State */}
            {!loading && !error && filteredRecommendations.length === 0 && (
              <div className="bg-white rounded-lg border p-12 text-center">
                <svg
                  className="w-16 h-16 text-gray-400 mx-auto mb-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"
                  />
                </svg>
                <h3 className="text-lg font-medium text-gray-900 mb-2">No recommendations found</h3>
                <p className="text-gray-600">
                  {recommendations.length === 0
                    ? 'No waiver recommendations available. Try refreshing or check back later.'
                    : 'No players match your current filters. Try adjusting your filter settings.'}
                </p>
              </div>
            )}

            {/* Recommendations List */}
            {!loading && !error && filteredRecommendations.length > 0 && (
              <div className="space-y-4">
                {/* Results Summary */}
                <div className="text-sm text-gray-600">
                  Showing {filteredRecommendations.length} of {recommendations.length} recommendations
                </div>

                {/* Cards */}
                {filteredRecommendations.map((rec) => (
                  <WaiverRecommendationCard
                    key={rec.id}
                    recommendation={rec}
                    isExpanded={expandedId === rec.id}
                    onToggle={() => setExpandedId(expandedId === rec.id ? null : rec.id)}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Last Updated Footer */}
      {lastUpdated && !loading && (
        <div className="max-w-7xl mx-auto px-4 py-4">
          <div className="text-center text-sm text-gray-500">
            Last updated: {new Date(lastUpdated).toLocaleString()}
          </div>
        </div>
      )}
    </div>
  );
}
