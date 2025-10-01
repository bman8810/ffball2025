"""Integration test for breakout detection with realistic scenarios."""

import pytest
from src.services.breakout_detector import BreakoutDetector


class TestBreakoutDetectionIntegration:
    """Integration tests for end-to-end breakout detection."""

    @pytest.fixture
    def detector(self):
        """Fixture providing BreakoutDetector instance."""
        return BreakoutDetector()

    def test_snap_breakout_emerging_player(self, detector):
        """
        Test snap breakout for emerging player.

        Scenario: Player increased from 30% snaps to 65% snaps (+116% change)
        Expected: Breakout detected (meets 25% increase + 50% minimum)
        """
        is_breakout = detector.detect_snap_breakout(
            current_snap_pct=0.65,
            previous_snap_pct=0.30
        )

        assert is_breakout is True, "Should detect snap breakout for 116% increase"

    def test_snap_breakout_high_volume_stable(self, detector):
        """
        Test no breakout for stable high-volume player.

        Scenario: Player at 80% snaps, previously at 75% (+6.7% change)
        Expected: No breakout (increase too small)
        """
        is_breakout = detector.detect_snap_breakout(
            current_snap_pct=0.80,
            previous_snap_pct=0.75
        )

        assert is_breakout is False, "Should not detect breakout for small stable increase"

    def test_snap_breakout_low_current_snaps(self, detector):
        """
        Test no breakout for player still not playing enough.

        Scenario: Player increased from 10% to 35% snaps (+250% change)
        Expected: No breakout (current snaps < 50% threshold)
        """
        is_breakout = detector.detect_snap_breakout(
            current_snap_pct=0.35,
            previous_snap_pct=0.10
        )

        assert is_breakout is False, "Should not detect breakout if current snaps < 50%"

    def test_target_breakout_wr_emergence(self, detector):
        """
        Test target breakout for emerging WR.

        Scenario: WR went from 12% target share to 35% (+23pp increase), 9 targets/game
        Expected: Breakout detected (meets 20pp + volume criteria)
        """
        is_breakout = detector.detect_target_breakout(
            current_share=0.35,
            prev_share=0.12,
            current_targets=9.0,
            prev_targets=4.0
        )

        assert is_breakout is True, "Should detect target breakout for 23pp increase"

    def test_target_breakout_small_increase(self, detector):
        """
        Test no breakout for marginal target share increase.

        Scenario: WR went from 20% to 32% target share (+12pp), 8 targets/game
        Expected: No breakout (increase < 20pp threshold)
        """
        is_breakout = detector.detect_target_breakout(
            current_share=0.32,
            prev_share=0.20,
            current_targets=8.0,
            prev_targets=6.0
        )

        assert is_breakout is False, "Should not detect breakout for 12pp increase"

    def test_target_breakout_low_volume(self, detector):
        """
        Test no breakout for share increase without volume.

        Scenario: WR went from 10% to 32% target share (+22pp), but only 5 targets/game
        Expected: No breakout (volume too low despite share increase)
        """
        is_breakout = detector.detect_target_breakout(
            current_share=0.32,
            prev_share=0.10,
            current_targets=5.0,
            prev_targets=2.0
        )

        assert is_breakout is False, "Should not detect breakout with low volume"

    def test_carry_breakout_rb_workhorse(self, detector):
        """
        Test carry breakout for emerging workhorse RB.

        Scenario: RB went from 20% touch share to 42% (+22pp), 18 carries/game
        Expected: Breakout detected (meets 15pp + volume criteria)
        """
        is_breakout = detector.detect_carry_breakout(
            current_carry_share=0.42,
            prev_carry_share=0.20,
            current_carries=18.0,
            prev_carries=8.0
        )

        assert is_breakout is True, "Should detect carry breakout for 22pp increase"

    def test_carry_breakout_committee_rb(self, detector):
        """
        Test no breakout for RB in committee.

        Scenario: RB went from 15% to 28% touch share (+13pp), 10 carries/game
        Expected: No breakout (increase < 15pp threshold)
        """
        is_breakout = detector.detect_carry_breakout(
            current_carry_share=0.28,
            prev_carry_share=0.15,
            current_carries=10.0,
            prev_carries=5.0
        )

        assert is_breakout is False, "Should not detect breakout for 13pp increase"

    def test_trend_direction_classification(self, detector):
        """
        Test trend direction classification logic.

        Scenarios: up (+10%), stable (+2%), down (-8%)
        Expected: Correct classification based on ±5% thresholds
        """
        assert detector.classify_trend_direction(0.10) == "up"
        assert detector.classify_trend_direction(0.02) == "stable"
        assert detector.classify_trend_direction(-0.08) == "down"
        assert detector.classify_trend_direction(None) == "stable"

    def test_is_breakout_candidate_wr_snap_based(self, detector):
        """
        Test overall breakout candidate detection for WR (snap-based).

        Scenario: WR with snap breakout (40% → 70%) but moderate target share
        Expected: Breakout candidate (snap increase alone triggers)
        """
        is_candidate = detector.is_breakout_candidate(
            position="WR",
            current_snap_pct=0.70,
            prev_snap_pct=0.40,
            current_target_share=0.22,
            prev_target_share=0.18,
            current_targets=7.0,
            prev_targets=5.0
        )

        assert is_candidate is True, "Should detect breakout from snap increase"

    def test_is_breakout_candidate_wr_target_based(self, detector):
        """
        Test overall breakout candidate detection for WR (target-based).

        Scenario: WR with target share breakout (15% → 38%) but stable snaps
        Expected: Breakout candidate (target increase alone triggers)
        """
        is_candidate = detector.is_breakout_candidate(
            position="WR",
            current_snap_pct=0.68,
            prev_snap_pct=0.65,
            current_target_share=0.38,
            prev_target_share=0.15,
            current_targets=10.0,
            prev_targets=4.0
        )

        assert is_candidate is True, "Should detect breakout from target increase"

    def test_is_breakout_candidate_rb_dual_criteria(self, detector):
        """
        Test RB breakout with both snap and carry increases.

        Scenario: RB with snap breakout (35% → 62%) AND carry breakout (18% → 45%)
        Expected: Breakout candidate (meets both criteria)
        """
        is_candidate = detector.is_breakout_candidate(
            position="RB",
            current_snap_pct=0.62,
            prev_snap_pct=0.35,
            current_touch_share=0.45,
            prev_touch_share=0.18,
            current_carries=16.0,
            prev_carries=6.0
        )

        assert is_candidate is True, "Should detect RB breakout with dual criteria"

    def test_is_breakout_candidate_no_data(self, detector):
        """
        Test no breakout when data unavailable.

        Scenario: Only current snap data, no previous data
        Expected: Not a breakout candidate (can't calculate trends)
        """
        is_candidate = detector.is_breakout_candidate(
            position="WR",
            current_snap_pct=0.75,
            prev_snap_pct=None
        )

        assert is_candidate is False, "Should not detect breakout without trend data"

    def test_is_breakout_candidate_stable_player(self, detector):
        """
        Test no breakout for stable established player.

        Scenario: WR with high usage but minimal change (25% → 28% targets, 75% snaps stable)
        Expected: Not a breakout candidate (no significant increases)
        """
        is_candidate = detector.is_breakout_candidate(
            position="WR",
            current_snap_pct=0.76,
            prev_snap_pct=0.75,
            current_target_share=0.28,
            prev_target_share=0.25,
            current_targets=8.5,
            prev_targets=8.0
        )

        assert is_candidate is False, "Should not detect breakout for stable player"
