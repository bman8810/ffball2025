"""Waiver scorer service for opportunity-weighted recommendation scoring."""

from typing import Dict, Optional
import numpy as np
from src.models.scoring_configuration import ScoringConfiguration


class WaiverScorer:
    """
    Calculate opportunity-weighted scores for waiver wire recommendations.

    Uses percentile-based scoring (0-100) with position-specific weights
    to identify high-opportunity players before they produce fantasy points.
    """

    # Position-specific opportunity weights
    POSITION_WEIGHTS = {
        "QB": {"snap_pct": 0.30, "attempts": 0.40, "redzone": 0.30},
        "RB": {"snap_pct": 0.25, "carries": 0.35, "touch_share": 0.25, "redzone": 0.15},
        "WR": {
            "snap_pct": 0.20,
            "targets": 0.35,
            "target_share": 0.30,
            "redzone": 0.15,
        },
        "TE": {
            "snap_pct": 0.25,
            "targets": 0.35,
            "target_share": 0.25,
            "redzone": 0.15,
        },
    }

    def calculate_opportunity_score(
        self,
        position: str,
        targets: Optional[float] = None,
        carries: Optional[float] = None,
        snap_pct: Optional[float] = None,
        target_share: Optional[float] = None,
        touch_share: Optional[float] = None,
        redzone_touches: Optional[int] = None,
        redzone_targets: Optional[int] = None,
        league_percentiles: Optional[Dict[str, float]] = None,
    ) -> float:
        """
        Calculate opportunity score for a player.

        Args:
            position: Player position (QB/RB/WR/TE)
            targets: Targets per game (WR/TE)
            carries: Carries per game (RB)
            snap_pct: Snap percentage (0-1)
            target_share: Team target share (0-1, WR/TE)
            touch_share: Team touch share (0-1, RB)
            redzone_touches: Red zone touches (RB)
            redzone_targets: Red zone targets (WR/TE)
            league_percentiles: Pre-calculated percentiles for normalization

        Returns:
            Opportunity score (0-100)
        """
        if position not in self.POSITION_WEIGHTS:
            return 50.0  # Default for unsupported positions

        weights = self.POSITION_WEIGHTS[position]
        score_components = []

        # Snap percentage (universal)
        if snap_pct is not None and "snap_pct" in weights:
            snap_score = self._percentile_score(snap_pct, 0.0, 1.0)
            score_components.append(snap_score * weights["snap_pct"])

        # Position-specific volume metrics
        if position == "QB":
            # QB uses passing attempts as proxy (not provided, use snap_pct as proxy)
            if snap_pct is not None:
                score_components.append(snap_score * weights.get("attempts", 0.4))

        elif position == "RB":
            if carries is not None and "carries" in weights:
                carries_score = self._percentile_score(carries, 0.0, 25.0)
                score_components.append(carries_score * weights["carries"])
            if touch_share is not None and "touch_share" in weights:
                touch_score = self._percentile_score(touch_share, 0.0, 0.5)
                score_components.append(touch_score * weights["touch_share"])

        elif position in ["WR", "TE"]:
            if targets is not None and "targets" in weights:
                targets_score = self._percentile_score(
                    targets, 0.0, 12.0 if position == "WR" else 8.0
                )
                score_components.append(targets_score * weights["targets"])
            if target_share is not None and "target_share" in weights:
                share_score = self._percentile_score(target_share, 0.0, 0.35)
                score_components.append(share_score * weights["target_share"])

        # Red zone usage
        redzone_metric = redzone_targets if position in ["WR", "TE"] else redzone_touches
        if redzone_metric is not None and "redzone" in weights:
            redzone_score = self._percentile_score(redzone_metric, 0.0, 5.0)
            score_components.append(redzone_score * weights["redzone"])

        # Calculate weighted average
        if not score_components:
            return 0.0

        total_score = sum(score_components) * 100.0
        return min(100.0, max(0.0, total_score))

    def calculate_efficiency_score(
        self, yards_per_touch: Optional[float] = None, td_rate: Optional[float] = None
    ) -> float:
        """
        Calculate efficiency score based on production per opportunity.

        Args:
            yards_per_touch: Yards per touch (all positions)
            td_rate: Touchdowns per touch/target

        Returns:
            Efficiency score (0-100)
        """
        components = []

        if yards_per_touch is not None:
            # Normalize yards per touch (0-10 yards scale)
            yards_score = self._percentile_score(yards_per_touch, 0.0, 10.0)
            components.append(yards_score * 0.6)

        if td_rate is not None:
            # Normalize TD rate (0-0.15 scale, 15% is elite)
            td_score = self._percentile_score(td_rate, 0.0, 0.15)
            components.append(td_score * 0.4)

        if not components:
            return 50.0  # Default if no data

        return sum(components) * 100.0

    def calculate_trend_score(
        self, snap_trend: Optional[float] = None, volume_trend: Optional[float] = None
    ) -> float:
        """
        Calculate trend score based on week-over-week changes.

        Args:
            snap_trend: Snap percentage change (-1 to 1, e.g., 0.25 = +25%)
            volume_trend: Target/carry volume change (-1 to 1)

        Returns:
            Trend score (0-100)
        """
        components = []

        if snap_trend is not None:
            # Normalize snap trend (-0.5 to +0.5 range)
            snap_score = self._percentile_score(snap_trend, -0.5, 0.5)
            components.append(snap_score * 0.5)

        if volume_trend is not None:
            # Normalize volume trend (-0.5 to +0.5 range)
            volume_score = self._percentile_score(volume_trend, -0.5, 0.5)
            components.append(volume_score * 0.5)

        if not components:
            return 50.0  # Neutral if no trend data

        return sum(components) * 100.0

    def calculate_overall_score(
        self, scores: Dict[str, float], config: ScoringConfiguration
    ) -> float:
        """
        Calculate overall weighted recommendation score.

        Args:
            scores: Dictionary with keys: opportunity_score, efficiency_score,
                    schedule_strength_score, trend_score, positional_need_score
            config: User's scoring configuration with weight percentages

        Returns:
            Overall recommendation score (0-100)
        """
        # Extract weights (convert from percentage to decimal)
        weights = {
            "opportunity": config.opportunity_weight_pct / 100.0,
            "efficiency": config.efficiency_weight_pct / 100.0,
            "schedule": config.schedule_weight_pct / 100.0,
            "trend": config.trend_weight_pct / 100.0,
            "positional_need": config.positional_need_weight_pct / 100.0,
        }

        # Calculate weighted sum
        overall = (
            scores.get("opportunity_score", 0.0) * weights["opportunity"]
            + scores.get("efficiency_score", 0.0) * weights["efficiency"]
            + scores.get("schedule_strength_score", 0.0) * weights["schedule"]
            + scores.get("trend_score", 0.0) * weights["trend"]
            + scores.get("positional_need_score", 0.0) * weights["positional_need"]
        )

        return min(100.0, max(0.0, overall))

    @staticmethod
    def _percentile_score(value: float, min_val: float, max_val: float) -> float:
        """
        Convert a value to a percentile score (0-1).

        Args:
            value: The value to score
            min_val: Minimum expected value (0th percentile)
            max_val: Maximum expected value (100th percentile)

        Returns:
            Percentile score (0-1)
        """
        if max_val <= min_val:
            return 0.5

        # Linear interpolation
        normalized = (value - min_val) / (max_val - min_val)
        return min(1.0, max(0.0, normalized))
