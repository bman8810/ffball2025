/**
 * WaiverFilters Component (Feature 006)
 *
 * Position and priority filter controls for waiver recommendations.
 */

'use client';

// ============================================================================
// Types
// ============================================================================

export interface WaiverFiltersState {
  positions: string[];
  priorities: string[];
}

interface WaiverFiltersProps {
  filters: WaiverFiltersState;
  onChange: (filters: WaiverFiltersState) => void;
}

// ============================================================================
// Constants
// ============================================================================

const POSITIONS = ['QB', 'RB', 'WR', 'TE', 'FLEX', 'K', 'DEF'];
const PRIORITIES = ['High', 'Medium', 'Low'];

// ============================================================================
// Component
// ============================================================================

export default function WaiverFilters({ filters, onChange }: WaiverFiltersProps) {
  const activeFilterCount = filters.positions.length + filters.priorities.length;

  const togglePosition = (position: string) => {
    const newPositions = filters.positions.includes(position)
      ? filters.positions.filter(p => p !== position)
      : [...filters.positions, position];

    onChange({ ...filters, positions: newPositions });
  };

  const togglePriority = (priority: string) => {
    const newPriorities = filters.priorities.includes(priority)
      ? filters.priorities.filter(p => p !== priority)
      : [...filters.priorities, priority];

    onChange({ ...filters, priorities: newPriorities });
  };

  const clearAll = () => {
    onChange({ positions: [], priorities: [] });
  };

  return (
    <div className="bg-white rounded-lg border p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-gray-900">Filters</h3>
        {activeFilterCount > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-gray-600">
              {activeFilterCount} active
            </span>
            <button
              onClick={clearAll}
              className="text-sm text-blue-600 hover:text-blue-700 font-medium"
            >
              Clear all
            </button>
          </div>
        )}
      </div>

      {/* Position Filters */}
      <div>
        <h4 className="text-sm font-medium text-gray-700 mb-2">Position</h4>
        <div className="flex flex-wrap gap-2">
          {POSITIONS.map(position => (
            <label
              key={position}
              className="flex items-center gap-2 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={filters.positions.includes(position)}
                onChange={() => togglePosition(position)}
                className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              <span className="text-sm text-gray-700">{position}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Priority Filters */}
      <div>
        <h4 className="text-sm font-medium text-gray-700 mb-2">Priority</h4>
        <div className="flex flex-wrap gap-2">
          {PRIORITIES.map(priority => (
            <label
              key={priority}
              className="flex items-center gap-2 cursor-pointer"
            >
              <input
                type="checkbox"
                checked={filters.priorities.includes(priority)}
                onChange={() => togglePriority(priority)}
                className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              <span className="text-sm text-gray-700">{priority}</span>
            </label>
          ))}
        </div>
      </div>
    </div>
  );
}
