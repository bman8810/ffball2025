"""Breakout detection service for identifying emerging fantasy players."""

from typing import Literal, Optional


class BreakoutDetector:
    """
    Detect breakout candidates based on snap and volume trends.

    Uses conservative thresholds to minimize false positives:
    - Snap-based: 25% increase + current snap >= 50%
    - Target-based (WR/TE): 20pp increase + volume conditions
    """

    # Breakout thresholds (from research.md)
    SNAP_INCREASE_THRESHOLD = 0.25  # 25% increase
    SNAP_MINIMUM_CURRENT = 0.50  # Must be playing at least 50% of snaps
    TARGET_SHARE_INCREASE_THRESHOLD = 0.20  # 20 percentage points
    TARGET_VOLUME_MINIMUM = 7.0  # At least 7 targets/game
    TARGET_INCREASE_MINIMUM = 3.5  # Or 3.5+ target increase

    def detect_snap_breakout(
        self, current_snap_pct: float, previous_snap_pct: Optional[float]
    ) -> bool:
        """
        Detect snap-based breakout (all offensive positions).

        Args:
            current_snap_pct: Current week snap percentage (0-1)
            previous_snap_pct: Previous week snap percentage (0-1)

        Returns:
            True if meets snap breakout criteria
        """
        if previous_snap_pct is None or previous_snap_pct <= 0:
            # No previous data, can't detect breakout
            return False

        if current_snap_pct < self.SNAP_MINIMUM_CURRENT:
            # Not playing enough snaps to be considered breakout
            return False

        # Calculate percent change
        percent_change = (current_snap_pct - previous_snap_pct) / previous_snap_pct

        return percent_change >= self.SNAP_INCREASE_THRESHOLD

    def detect_target_breakout(
        self,
        current_share: float,
        prev_share: Optional[float],
        current_targets: float,
        prev_targets: Optional[float],
    ) -> bool:
        """
        Detect target-based breakout (WR/TE only).

        Args:
            current_share: Current week target share (0-1)
            prev_share: Previous week target share (0-1)
            current_targets: Current targets per game
            prev_targets: Previous targets per game

        Returns:
            True if meets target breakout criteria
        """
        if prev_share is None:
            # No previous data, can't detect breakout
            return False

        # Calculate absolute change in target share (percentage points)
        share_increase = current_share - prev_share

        if share_increase < self.TARGET_SHARE_INCREASE_THRESHOLD:
            # Target share didn't increase enough
            return False

        # Additional volume condition: must have high current volume OR large increase
        volume_condition = current_targets > self.TARGET_VOLUME_MINIMUM

        if not volume_condition and prev_targets is not None:
            targets_increase = current_targets - prev_targets
            volume_condition = targets_increase > self.TARGET_INCREASE_MINIMUM

        return volume_condition

    def classify_trend_direction(
        self, percent_change: Optional[float]
    ) -> Literal["up", "stable", "down"]:
        """
        Classify trend direction based on percent change.

        Args:
            percent_change: Percent change in metric (-1 to +inf)

        Returns:
            Trend direction: "up", "stable", or "down"
        """
        if percent_change is None:
            return "stable"

        # Thresholds: >5% = up, <-5% = down, else stable
        if percent_change > 0.05:
            return "up"
        elif percent_change < -0.05:
            return "down"
        else:
            return "stable"

    def detect_carry_breakout(
        self,
        current_carry_share: float,
        prev_carry_share: Optional[float],
        current_carries: float,
        prev_carries: Optional[float],
    ) -> bool:
        """
        Detect carry-based breakout (RB only).

        Uses similar logic to target breakout but with RB-specific thresholds.

        Args:
            current_carry_share: Current week touch share (0-1)
            prev_carry_share: Previous week touch share (0-1)
            current_carries: Current carries per game
            prev_carries: Previous carries per game

        Returns:
            True if meets carry breakout criteria
        """
        if prev_carry_share is None:
            return False

        # RB breakout: 15pp touch share increase (slightly lower than WR targets)
        CARRY_SHARE_THRESHOLD = 0.15
        CARRY_VOLUME_MINIMUM = 12.0  # At least 12 carries/game
        CARRY_INCREASE_MINIMUM = 5.0  # Or 5+ carry increase

        share_increase = current_carry_share - prev_carry_share

        if share_increase < CARRY_SHARE_THRESHOLD:
            return False

        # Volume condition
        volume_condition = current_carries > CARRY_VOLUME_MINIMUM

        if not volume_condition and prev_carries is not None:
            carries_increase = current_carries - prev_carries
            volume_condition = carries_increase > CARRY_INCREASE_MINIMUM

        return volume_condition

    def is_breakout_candidate(
        self,
        position: str,
        current_snap_pct: Optional[float] = None,
        prev_snap_pct: Optional[float] = None,
        current_target_share: Optional[float] = None,
        prev_target_share: Optional[float] = None,
        current_targets: Optional[float] = None,
        prev_targets: Optional[float] = None,
        current_touch_share: Optional[float] = None,
        prev_touch_share: Optional[float] = None,
        current_carries: Optional[float] = None,
        prev_carries: Optional[float] = None,
    ) -> bool:
        """
        Determine if player is a breakout candidate (position-aware).

        Args:
            position: Player position (QB/RB/WR/TE)
            current_snap_pct: Current snap percentage
            prev_snap_pct: Previous snap percentage
            current_target_share: Current target share (WR/TE)
            prev_target_share: Previous target share (WR/TE)
            current_targets: Current targets per game (WR/TE)
            prev_targets: Previous targets per game (WR/TE)
            current_touch_share: Current touch share (RB)
            prev_touch_share: Previous touch share (RB)
            current_carries: Current carries per game (RB)
            prev_carries: Previous carries per game (RB)

        Returns:
            True if player meets any breakout criteria
        """
        # Check snap-based breakout (universal)
        if current_snap_pct is not None and prev_snap_pct is not None:
            if self.detect_snap_breakout(current_snap_pct, prev_snap_pct):
                return True

        # Position-specific volume breakouts
        if position in ["WR", "TE"]:
            if (
                current_target_share is not None
                and prev_target_share is not None
                and current_targets is not None
            ):
                if self.detect_target_breakout(
                    current_target_share,
                    prev_target_share,
                    current_targets,
                    prev_targets,
                ):
                    return True

        elif position == "RB":
            if (
                current_touch_share is not None
                and prev_touch_share is not None
                and current_carries is not None
            ):
                if self.detect_carry_breakout(
                    current_touch_share, prev_touch_share, current_carries, prev_carries
                ):
                    return True

        return False
