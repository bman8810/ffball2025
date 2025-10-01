/**
 * Config Store (Feature 006)
 *
 * Global state for scoring configuration using Zustand.
 */

import { create } from 'zustand';
import type { ScoringConfiguration } from '../components/ScoringWeightsEditor';

// ============================================================================
// Types
// ============================================================================

interface ConfigStore {
  // State
  scoringWeights: ScoringConfiguration | null;
  loading: boolean;
  error: string | null;

  // Actions
  setScoringWeights: (config: ScoringConfiguration) => void;
  updateWeight: (key: keyof Omit<ScoringConfiguration, 'user_id' | 'league_id' | 'is_custom' | 'updated_at'>, value: number) => void;
  resetToDefaults: (userId: string, leagueId?: string | null) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  saveConfig: (config: ScoringConfiguration) => Promise<void>;
}

// ============================================================================
// Constants
// ============================================================================

const DEFAULT_WEIGHTS = {
  opportunity_weight_pct: 35,
  efficiency_weight_pct: 25,
  schedule_weight_pct: 20,
  trend_weight_pct: 15,
  positional_need_weight_pct: 5,
};

// ============================================================================
// Store
// ============================================================================

export const useConfigStore = create<ConfigStore>((set, get) => ({
  // Initial State
  scoringWeights: null,
  loading: false,
  error: null,

  // Actions
  setScoringWeights: (config) =>
    set({
      scoringWeights: config,
      error: null,
    }),

  updateWeight: (key, value) => {
    const current = get().scoringWeights;
    if (!current) return;

    set({
      scoringWeights: {
        ...current,
        [key]: value,
        is_custom: true,
        updated_at: new Date().toISOString(),
      },
    });
  },

  resetToDefaults: (userId, leagueId = null) => {
    set({
      scoringWeights: {
        user_id: userId,
        league_id: leagueId,
        ...DEFAULT_WEIGHTS,
        is_custom: false,
        updated_at: new Date().toISOString(),
      },
    });
  },

  setLoading: (loading) => set({ loading }),

  setError: (error) => set({ error, loading: false }),

  saveConfig: async (config) => {
    set({ loading: true, error: null });

    try {
      const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
      const response = await fetch(`${API_BASE}/api/config/scoring-weights/${config.user_id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          league_id: config.league_id,
          opportunity_weight_pct: config.opportunity_weight_pct,
          efficiency_weight_pct: config.efficiency_weight_pct,
          schedule_weight_pct: config.schedule_weight_pct,
          trend_weight_pct: config.trend_weight_pct,
          positional_need_weight_pct: config.positional_need_weight_pct,
        }),
      });

      if (!response.ok) {
        throw new Error(`Failed to save configuration: ${response.statusText}`);
      }

      const savedConfig = await response.json();
      set({ scoringWeights: savedConfig, loading: false, error: null });
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to save configuration';
      set({ error: errorMessage, loading: false });
      throw error;
    }
  },
}));

// ============================================================================
// Selectors
// ============================================================================

/**
 * Check if current config is custom (differs from defaults)
 */
export const selectIsCustomConfig = (state: ConfigStore): boolean => {
  if (!state.scoringWeights) return false;
  return state.scoringWeights.is_custom;
};

/**
 * Get weights as array for visualization
 */
export const selectWeightsArray = (state: ConfigStore): { label: string; value: number }[] => {
  if (!state.scoringWeights) return [];

  return [
    { label: 'Opportunity', value: state.scoringWeights.opportunity_weight_pct },
    { label: 'Efficiency', value: state.scoringWeights.efficiency_weight_pct },
    { label: 'Schedule', value: state.scoringWeights.schedule_weight_pct },
    { label: 'Trend', value: state.scoringWeights.trend_weight_pct },
    { label: 'Positional Need', value: state.scoringWeights.positional_need_weight_pct },
  ];
};
