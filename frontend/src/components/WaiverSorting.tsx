/**
 * WaiverSorting Component (Feature 006)
 *
 * Sort order dropdown for waiver recommendations.
 */

'use client';

// ============================================================================
// Types
// ============================================================================

export type SortOption =
  | 'recommendation_score'
  | 'opportunity_score'
  | 'projected_points_4wk'
  | 'trend_score'
  | 'player_name';

interface WaiverSortingProps {
  sortBy: SortOption;
  onChange: (sortBy: SortOption) => void;
}

// ============================================================================
// Constants
// ============================================================================

const SORT_OPTIONS: { value: SortOption; label: string }[] = [
  { value: 'recommendation_score', label: 'Recommendation Score' },
  { value: 'opportunity_score', label: 'Opportunity Score' },
  { value: 'projected_points_4wk', label: 'Projected Points' },
  { value: 'trend_score', label: 'Trend Score' },
  { value: 'player_name', label: 'Player Name' },
];

// ============================================================================
// Component
// ============================================================================

export default function WaiverSorting({ sortBy, onChange }: WaiverSortingProps) {
  const currentOption = SORT_OPTIONS.find(opt => opt.value === sortBy);

  return (
    <div className="flex items-center gap-2">
      <label htmlFor="sort-select" className="text-sm font-medium text-gray-700">
        Sort by:
      </label>
      <select
        id="sort-select"
        value={sortBy}
        onChange={(e) => onChange(e.target.value as SortOption)}
        className="px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 text-sm"
      >
        {SORT_OPTIONS.map(option => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <span className="text-xs text-gray-500">
        (showing: {currentOption?.label})
      </span>
    </div>
  );
}
