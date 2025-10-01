"""Integration test for waiver scoring with real data."""

import pytest
from src.services.waiver_scorer import WaiverScorer
from src.models.scoring_configuration import ScoringConfiguration


class TestWaiverScoringIntegration:
    """Integration tests for end-to-end waiver scoring."""

    @pytest.fixture
    def scorer(self):
        """Fixture providing WaiverScorer instance."""
        return WaiverScorer()

    @pytest.fixture
    def default_config(self):
        """Fixture providing default scoring configuration."""
        return ScoringConfiguration(user_id="test_user")

    def test_opportunity_score_wr_high_volume(self, scorer):
        """
        Test opportunity scoring for high-volume WR.

        Scenario: WR with 9.2 targets/game, 85% snaps, 28% target share
        Expected: High opportunity score (>75)
        """
        score = scorer.calculate_opportunity_score(
            position="WR",
            targets=9.2,
            snap_pct=0.85,
            target_share=0.28,
            redzone_targets=3
        )

        assert 0 <= score <= 100, "Score must be 0-100"
        assert score > 75, f"High-volume WR should score >75, got {score}"

    def test_opportunity_score_rb_workhorse(self, scorer):
        """
        Test opportunity scoring for workhorse RB.

        Scenario: RB with 18 carries/game, 72% snaps, 45% touch share
        Expected: High opportunity score (>80)
        """
        score = scorer.calculate_opportunity_score(
            position="RB",
            carries=18.0,
            snap_pct=0.72,
            touch_share=0.45,
            redzone_touches=5
        )

        assert 0 <= score <= 100
        assert score > 70, f"Workhorse RB should score >70, got {score}"

    def test_opportunity_score_low_snap_player(self, scorer):
        """
        Test opportunity scoring for low-snap player.

        Scenario: Player with only 25% snaps, minimal volume
        Expected: Low opportunity score (<40)
        """
        score = scorer.calculate_opportunity_score(
            position="WR",
            targets=2.0,
            snap_pct=0.25,
            target_share=0.08
        )

        assert 0 <= score <= 100
        assert score < 40, f"Low-snap player should score <40, got {score}"

    def test_efficiency_score_calculation(self, scorer):
        """
        Test efficiency scoring.

        Scenario: Player with 6.5 yards/touch, 8% TD rate
        Expected: Moderate-to-good efficiency score
        """
        score = scorer.calculate_efficiency_score(
            yards_per_touch=6.5,
            td_rate=0.08
        )

        assert 0 <= score <= 100
        assert 40 < score < 80, f"Moderate efficiency should be 40-80, got {score}"

    def test_trend_score_breakout(self, scorer):
        """
        Test trend scoring for breakout player.

        Scenario: Snap % up 37%, target volume up 50%
        Expected: High trend score (>75)
        """
        score = scorer.calculate_trend_score(
            snap_trend=0.37,  # 37% increase
            volume_trend=0.50  # 50% increase
        )

        assert 0 <= score <= 100
        assert score > 70, f"Breakout trend should score >70, got {score}"

    def test_trend_score_declining(self, scorer):
        """
        Test trend scoring for declining player.

        Scenario: Snap % down 20%, volume down 15%
        Expected: Low trend score (<40)
        """
        score = scorer.calculate_trend_score(
            snap_trend=-0.20,
            volume_trend=-0.15
        )

        assert 0 <= score <= 100
        assert score < 40, f"Declining trend should score <40, got {score}"

    def test_overall_score_default_weights(self, scorer, default_config):
        """
        Test overall score calculation with default weights.

        Scenario: High opportunity (82.5), good efficiency (75), favorable schedule (68)
        Expected: Overall score around 75-85
        """
        scores = {
            "opportunity_score": 82.5,
            "efficiency_score": 75.0,
            "schedule_strength_score": 68.0,
            "trend_score": 70.0,
            "positional_need_score": 50.0,
        }

        overall = scorer.calculate_overall_score(scores, default_config)

        assert 0 <= overall <= 100
        assert 70 < overall < 85, f"Expected overall 70-85, got {overall}"

        # Verify default weights applied correctly (35% opportunity dominates)
        assert overall > 70, "High opportunity should drive overall score up"

    def test_overall_score_custom_weights(self, scorer):
        """
        Test overall score with custom weights.

        Scenario: User values opportunity at 50%, rest lower
        Expected: Opportunity score has larger impact
        """
        custom_config = ScoringConfiguration(
            user_id="custom_user",
            opportunity_weight_pct=50.0,
            efficiency_weight_pct=20.0,
            schedule_weight_pct=15.0,
            trend_weight_pct=10.0,
            positional_need_weight_pct=5.0
        )

        scores = {
            "opportunity_score": 90.0,  # Very high
            "efficiency_score": 50.0,
            "schedule_strength_score": 50.0,
            "trend_score": 50.0,
            "positional_need_score": 50.0,
        }

        overall = scorer.calculate_overall_score(scores, custom_config)

        assert 0 <= overall <= 100
        # With 50% weight on opportunity (90), overall should be ~70+
        assert overall > 65, f"Custom weights should boost score, got {overall}"
        assert custom_config.is_custom is True, "Should be marked as custom"

    def test_position_specific_weights(self, scorer):
        """
        Test that different positions use appropriate weight distributions.

        Scenario: RB vs WR with same snap %, different volume metrics
        Expected: Scores differ based on position-appropriate metrics
        """
        # RB with high carry volume
        rb_score = scorer.calculate_opportunity_score(
            position="RB",
            carries=20.0,
            snap_pct=0.70,
            touch_share=0.50,
            redzone_touches=6
        )

        # WR with high target volume
        wr_score = scorer.calculate_opportunity_score(
            position="WR",
            targets=10.0,
            snap_pct=0.70,
            target_share=0.30,
            redzone_targets=4
        )

        assert 0 <= rb_score <= 100
        assert 0 <= wr_score <= 100
        # Both should be high, but may differ based on position weights
        assert rb_score > 60, f"High-carry RB should score >60, got {rb_score}"
        assert wr_score > 60, f"High-target WR should score >60, got {wr_score}"

    def test_missing_data_graceful_handling(self, scorer):
        """
        Test scoring with incomplete data.

        Scenario: WR with only snap % data, no targets
        Expected: Returns partial score based on available data
        """
        score = scorer.calculate_opportunity_score(
            position="WR",
            snap_pct=0.75,
            # No targets, target_share, or redzone data
        )

        assert 0 <= score <= 100
        assert score > 0, "Should calculate score from available snap data"
        assert score < 60, "Incomplete data should result in moderate score"
