/**
 * BreakoutBadge Component (Feature 006)
 *
 * Displays a breakout alert badge with tooltip explaining the snap/target increase.
 */

'use client';

import { useState } from 'react';
import type { PlayerTrend } from './WaiverRecommendationCard';

// ============================================================================
// Types
// ============================================================================

interface BreakoutBadgeProps {
  trends: PlayerTrend[];
}

// ============================================================================
// Component
// ============================================================================

export default function BreakoutBadge({ trends }: BreakoutBadgeProps) {
  const [showTooltip, setShowTooltip] = useState(false);

  // Find breakout trends
  const breakoutTrends = trends.filter(t => t.is_breakout);

  if (breakoutTrends.length === 0) {
    return null;
  }

  // Format tooltip content
  const tooltipText = breakoutTrends
    .map(t => {
      if (t.metric_name.toLowerCase().includes('snap')) {
        return `Snap %: ${(t.previous_value * 100).toFixed(0)}% → ${(t.current_value * 100).toFixed(0)}%`;
      } else if (t.metric_name.toLowerCase().includes('target')) {
        return `Target Share: ${(t.previous_value * 100).toFixed(0)}% → ${(t.current_value * 100).toFixed(0)}%`;
      } else {
        return `${t.metric_name}: ${t.previous_value.toFixed(1)} → ${t.current_value.toFixed(1)}`;
      }
    })
    .join(', ');

  return (
    <div className="relative inline-block">
      <div
        className="px-2 py-1 bg-red-500 text-white text-xs rounded font-semibold cursor-help flex items-center gap-1"
        onMouseEnter={() => setShowTooltip(true)}
        onMouseLeave={() => setShowTooltip(false)}
      >
        <span>🚨</span>
        <span>Breakout Alert</span>
      </div>

      {/* Tooltip */}
      {showTooltip && (
        <div className="absolute z-10 bottom-full left-1/2 transform -translate-x-1/2 mb-2 px-3 py-2 bg-gray-900 text-white text-xs rounded whitespace-nowrap shadow-lg">
          {tooltipText}
          {/* Arrow */}
          <div className="absolute top-full left-1/2 transform -translate-x-1/2 w-0 h-0 border-l-4 border-r-4 border-t-4 border-transparent border-t-gray-900"></div>
        </div>
      )}
    </div>
  );
}
