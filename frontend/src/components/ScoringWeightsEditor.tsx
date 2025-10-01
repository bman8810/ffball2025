/**
 * ScoringWeightsEditor Component (Feature 006)
 *
 * Scoring weight configuration sliders with real-time validation.
 */

'use client';

import { useState, useEffect } from 'react';

// ============================================================================
// Types
// ============================================================================

export interface ScoringConfiguration {
  user_id: string;
  league_id?: string | null;
  opportunity_weight_pct: number;
  efficiency_weight_pct: number;
  schedule_weight_pct: number;
  trend_weight_pct: number;
  positional_need_weight_pct: number;
  is_custom: boolean;
  updated_at?: string | null;
}

interface ScoringWeightsEditorProps {
  config: ScoringConfiguration;
  onSave: (config: ScoringConfiguration) => void;
  onCancel?: () => void;
}

// ============================================================================
// Constants
// ============================================================================

const DEFAULT_WEIGHTS: Omit<ScoringConfiguration, 'user_id' | 'league_id' | 'is_custom' | 'updated_at'> = {
  opportunity_weight_pct: 35,
  efficiency_weight_pct: 25,
  schedule_weight_pct: 20,
  trend_weight_pct: 15,
  positional_need_weight_pct: 5,
};

// ============================================================================
// Component
// ============================================================================

export default function ScoringWeightsEditor({ config, onSave, onCancel }: ScoringWeightsEditorProps) {
  const [weights, setWeights] = useState({
    opportunity_weight_pct: config.opportunity_weight_pct,
    efficiency_weight_pct: config.efficiency_weight_pct,
    schedule_weight_pct: config.schedule_weight_pct,
    trend_weight_pct: config.trend_weight_pct,
    positional_need_weight_pct: config.positional_need_weight_pct,
  });

  const [hasChanges, setHasChanges] = useState(false);

  // Calculate total and validation
  const total = Object.values(weights).reduce((sum, val) => sum + val, 0);
  const isValid = Math.abs(total - 100) < 0.01;
  const isCustom = Object.keys(DEFAULT_WEIGHTS).some(
    key => Math.abs(weights[key as keyof typeof weights] - DEFAULT_WEIGHTS[key as keyof typeof DEFAULT_WEIGHTS]) > 0.01
  );

  useEffect(() => {
    const changed = Object.keys(weights).some(
      key => Math.abs(weights[key as keyof typeof weights] - config[key as keyof typeof config]) > 0.01
    );
    setHasChanges(changed);
  }, [weights, config]);

  const updateWeight = (key: keyof typeof weights, value: number) => {
    setWeights(prev => ({ ...prev, [key]: value }));
  };

  const handleReset = () => {
    setWeights(DEFAULT_WEIGHTS);
  };

  const handleSave = () => {
    if (!isValid) return;

    onSave({
      ...config,
      ...weights,
      is_custom: isCustom,
      updated_at: new Date().toISOString(),
    });
  };

  return (
    <div className="bg-white rounded-lg border p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-lg text-gray-900">Scoring Weights</h3>
          <p className="text-sm text-gray-600 mt-1">
            Customize how recommendations are scored
          </p>
        </div>
        {isCustom && (
          <span className="px-3 py-1 bg-blue-100 text-blue-700 text-sm rounded-full font-medium">
            Custom
          </span>
        )}
      </div>

      {/* Sliders */}
      <div className="space-y-4">
        <WeightSlider
          label="Opportunity"
          description="Snap %, targets, carries, red zone usage"
          value={weights.opportunity_weight_pct}
          onChange={val => updateWeight('opportunity_weight_pct', val)}
        />
        <WeightSlider
          label="Efficiency"
          description="Yards per touch, TD rate"
          value={weights.efficiency_weight_pct}
          onChange={val => updateWeight('efficiency_weight_pct', val)}
        />
        <WeightSlider
          label="Schedule"
          description="Upcoming 4-week defensive matchups"
          value={weights.schedule_weight_pct}
          onChange={val => updateWeight('schedule_weight_pct', val)}
        />
        <WeightSlider
          label="Trend"
          description="Usage trends, breakout detection"
          value={weights.trend_weight_pct}
          onChange={val => updateWeight('trend_weight_pct', val)}
        />
        <WeightSlider
          label="Positional Need"
          description="Roster gaps and depth"
          value={weights.positional_need_weight_pct}
          onChange={val => updateWeight('positional_need_weight_pct', val)}
        />
      </div>

      {/* Total Validation */}
      <div className="pt-4 border-t">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-gray-700">Total</span>
          <span
            className={`text-lg font-bold ${
              isValid ? 'text-green-600' : 'text-red-600'
            }`}
          >
            {total.toFixed(1)}%
          </span>
        </div>
        {!isValid && (
          <div className="text-sm text-red-600 bg-red-50 p-2 rounded">
            Weights must sum to 100% (currently {total.toFixed(1)}%)
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center justify-between pt-4 border-t">
        <button
          onClick={handleReset}
          className="px-4 py-2 text-sm font-medium text-gray-700 hover:text-gray-900"
        >
          Reset to Defaults
        </button>
        <div className="flex gap-2">
          {onCancel && (
            <button
              onClick={onCancel}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 hover:bg-gray-200 rounded"
            >
              Cancel
            </button>
          )}
          <button
            onClick={handleSave}
            disabled={!isValid || !hasChanges}
            className={`px-4 py-2 text-sm font-medium rounded ${
              isValid && hasChanges
                ? 'bg-blue-600 text-white hover:bg-blue-700'
                : 'bg-gray-300 text-gray-500 cursor-not-allowed'
            }`}
          >
            Save Changes
          </button>
        </div>
      </div>
    </div>
  );
}

// ============================================================================
// Sub-Components
// ============================================================================

interface WeightSliderProps {
  label: string;
  description: string;
  value: number;
  onChange: (value: number) => void;
}

function WeightSlider({ label, description, value, onChange }: WeightSliderProps) {
  return (
    <div>
      <div className="flex items-center justify-between mb-2">
        <div className="flex-1">
          <div className="font-medium text-sm text-gray-900">{label}</div>
          <div className="text-xs text-gray-500">{description}</div>
        </div>
        <div className="text-sm font-semibold text-gray-900 w-16 text-right">
          {value.toFixed(0)}%
        </div>
      </div>
      <input
        type="range"
        min="0"
        max="100"
        step="1"
        value={value}
        onChange={e => onChange(parseFloat(e.target.value))}
        className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer slider"
      />
    </div>
  );
}
