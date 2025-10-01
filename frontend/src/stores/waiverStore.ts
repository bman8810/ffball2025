/**
 * Waiver Store (Feature 006)
 *
 * Global state for waiver recommendations, filters, and sorting using Zustand.
 */

import { create } from 'zustand';
import type { EnhancedWaiverRecommendation } from '../components/WaiverRecommendationCard';
import type { WaiverFiltersState } from '../components/WaiverFilters';
import type { SortOption } from '../components/WaiverSorting';

// ============================================================================
// Types
// ============================================================================

interface WaiverStore {
  // State
  recommendations: EnhancedWaiverRecommendation[];
  filters: WaiverFiltersState;
  sortBy: SortOption;
  loading: boolean;
  error: string | null;
  lastUpdated: string | null;

  // Actions
  setRecommendations: (recommendations: EnhancedWaiverRecommendation[]) => void;
  setFilter: (filters: WaiverFiltersState) => void;
  setSortBy: (sortBy: SortOption) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  refresh: () => void;
  clearFilters: () => void;
}

// ============================================================================
// Store
// ============================================================================

export const useWaiverStore = create<WaiverStore>((set, get) => ({
  // Initial State
  recommendations: [],
  filters: {
    positions: [],
    priorities: [],
  },
  sortBy: 'recommendation_score',
  loading: false,
  error: null,
  lastUpdated: null,

  // Actions
  setRecommendations: (recommendations) =>
    set({
      recommendations,
      lastUpdated: new Date().toISOString(),
      error: null,
    }),

  setFilter: (filters) => set({ filters }),

  setSortBy: (sortBy) => set({ sortBy }),

  setLoading: (loading) => set({ loading }),

  setError: (error) => set({ error, loading: false }),

  refresh: () => {
    // Trigger re-fetch (will be implemented in page component)
    set({ loading: true, error: null });
  },

  clearFilters: () =>
    set({
      filters: {
        positions: [],
        priorities: [],
      },
    }),
}));

// ============================================================================
// Selectors
// ============================================================================

/**
 * Get filtered and sorted recommendations
 */
export const selectFilteredRecommendations = (state: WaiverStore): EnhancedWaiverRecommendation[] => {
  let filtered = [...state.recommendations];

  // Apply position filter
  if (state.filters.positions.length > 0) {
    filtered = filtered.filter(rec => state.filters.positions.includes(rec.position));
  }

  // Apply priority filter
  if (state.filters.priorities.length > 0) {
    filtered = filtered.filter(rec => state.filters.priorities.includes(rec.priority_level));
  }

  // Apply sorting
  filtered.sort((a, b) => {
    const aVal = a[state.sortBy];
    const bVal = b[state.sortBy];

    if (state.sortBy === 'player_name') {
      return (aVal as string).localeCompare(bVal as string);
    }

    return (bVal as number) - (aVal as number);
  });

  return filtered;
};

/**
 * Check if data is stale (>48 hours)
 */
export const selectIsStale = (state: WaiverStore): boolean => {
  if (!state.lastUpdated) return true;

  const lastUpdate = new Date(state.lastUpdated);
  const now = new Date();
  const hoursDiff = (now.getTime() - lastUpdate.getTime()) / (1000 * 60 * 60);

  return hoursDiff > 48;
};
