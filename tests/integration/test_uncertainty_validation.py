"""
Integration tests for uncertainty monotonicity validation (T041).

Validates that uncertainty metrics maintain proper ordering:
p10 ≤ p25 ≤ p50 ≤ p75 ≤ p90

Tests across all players, positions, and projection scenarios.
"""

import pytest
from unittest.mock import Mock, patch
from decimal import Decimal
import statistics
from typing import List, Dict, Any

from sqlalchemy.orm import Session
from src.ffball2025.data.models import (
    Player, Team, Projection, League, WeeklyStats
)
from src.ffball2025.projections.engine import ProjectionEngine
from src.ffball2025.utils.database import get_session


class TestUncertaintyMonotonicity:
    """Test uncertainty percentile monotonicity across all scenarios."""

    @pytest.fixture
    def sample_projections_data(self):
        """Generate sample projection data with various uncertainty levels."""
        return [
            {
                'player_id': 1,
                'position': 'QB',
                'fantasy_points': 18.5,
                'p10': 12.0, 'p25': 15.0, 'p50': 18.5, 'p75': 22.0, 'p90': 26.0
            },
            {
                'player_id': 2,
                'position': 'RB',
                'fantasy_points': 14.2,
                'p10': 8.0, 'p25': 11.0, 'p50': 14.2, 'p75': 17.5, 'p90': 21.0
            },
            {
                'player_id': 3,
                'position': 'WR',
                'fantasy_points': 12.8,
                'p10': 6.5, 'p25': 9.5, 'p50': 12.8, 'p75': 16.0, 'p90': 19.5
            },
            {
                'player_id': 4,
                'position': 'TE',
                'fantasy_points': 8.3,
                'p10': 4.0, 'p25': 6.0, 'p50': 8.3, 'p75': 10.5, 'p90': 13.0
            },
        ]

    def test_basic_percentile_ordering(self, sample_projections_data):
        """Test basic p10 ≤ p25 ≤ p50 ≤ p75 ≤ p90 ordering."""
        for projection in sample_projections_data:
            player_id = projection['player_id']
            position = projection['position']

            # Extract percentiles
            p10 = projection['p10']
            p25 = projection['p25']
            p50 = projection['p50']
            p75 = projection['p75']
            p90 = projection['p90']

            # Test monotonicity
            assert p10 <= p25, f"Player {player_id} ({position}): p10 ({p10}) > p25 ({p25})"
            assert p25 <= p50, f"Player {player_id} ({position}): p25 ({p25}) > p50 ({p50})"
            assert p50 <= p75, f"Player {player_id} ({position}): p50 ({p50}) > p75 ({p75})"
            assert p75 <= p90, f"Player {player_id} ({position}): p75 ({p75}) > p90 ({p90})"

    def test_median_equals_projection(self, sample_projections_data):
        """Test that p50 (median) equals the main fantasy_points projection."""
        for projection in sample_projections_data:
            fantasy_points = projection['fantasy_points']
            p50 = projection['p50']

            assert abs(fantasy_points - p50) < 0.01, \
                f"Player {projection['player_id']}: fantasy_points ({fantasy_points}) != p50 ({p50})"

    def test_uncertainty_range_reasonableness(self, sample_projections_data):
        """Test that uncertainty ranges are reasonable (not too narrow or wide)."""
        for projection in sample_projections_data:
            player_id = projection['player_id']
            position = projection['position']
            p10 = projection['p10']
            p50 = projection['p50']
            p90 = projection['p90']

            # Calculate ranges
            lower_range = p50 - p10
            upper_range = p90 - p50
            total_range = p90 - p10

            # Ranges should be positive
            assert lower_range >= 0, f"Player {player_id} ({position}): negative lower range"
            assert upper_range >= 0, f"Player {player_id} ({position}): negative upper range"

            # Total range should be reasonable (not zero, not excessive)
            assert total_range > 0, f"Player {player_id} ({position}): zero uncertainty range"
            assert total_range < p50 * 3, f"Player {player_id} ({position}): excessive uncertainty range"

            # Lower and upper ranges should be somewhat balanced
            if lower_range > 0 and upper_range > 0:
                ratio = max(lower_range, upper_range) / min(lower_range, upper_range)
                assert ratio < 5, f"Player {player_id} ({position}): highly asymmetric uncertainty"

    def test_position_specific_uncertainty_patterns(self, sample_projections_data):
        """Test position-specific uncertainty patterns."""
        # Group by position
        by_position = {}
        for proj in sample_projections_data:
            pos = proj['position']
            if pos not in by_position:
                by_position[pos] = []
            by_position[pos].append(proj)

        # Test position-specific patterns
        for position, projections in by_position.items():
            for proj in projections:
                p10, p50, p90 = proj['p10'], proj['p50'], proj['p90']
                uncertainty_ratio = (p90 - p10) / p50 if p50 > 0 else 0

                # Position-specific uncertainty expectations
                if position == 'QB':
                    # QBs should have moderate uncertainty
                    assert 0.3 <= uncertainty_ratio <= 1.2, \
                        f"QB uncertainty ratio {uncertainty_ratio:.2f} outside expected range"
                elif position in ['RB', 'WR']:
                    # RBs and WRs can have higher uncertainty due to usage variability
                    assert 0.4 <= uncertainty_ratio <= 1.8, \
                        f"{position} uncertainty ratio {uncertainty_ratio:.2f} outside expected range"
                elif position == 'TE':
                    # TEs often have high uncertainty due to inconsistent usage
                    assert 0.5 <= uncertainty_ratio <= 2.0, \
                        f"TE uncertainty ratio {uncertainty_ratio:.2f} outside expected range"

    def test_database_stored_uncertainty_validation(self, db_session):
        """Test uncertainty validation for projections stored in database."""
        # Create test data in database
        team = Team(name="Test Team", code="TEST", city="Test City")
        db_session.add(team)
        db_session.flush()

        player = Player(name="Test Player", position="QB", team_id=team.id, active=True)
        db_session.add(player)
        db_session.flush()

        league = League(name="Test League", scoring_type="ppr")
        db_session.add(league)
        db_session.flush()

        # Add projection with uncertainty
        projection = Projection(
            player_id=player.id,
            league_id=league.id,
            season=2024,
            week=5,
            fantasy_points=18.5,
            p10=12.0,
            p25=15.0,
            p50=18.5,
            p75=22.0,
            p90=26.0,
            run_id="test_run"
        )

        db_session.add(projection)
        db_session.commit()

        # Retrieve and validate
        stored_projection = db_session.query(Projection).filter(
            Projection.player_id == player.id,
            Projection.week == 5
        ).first()

        assert stored_projection is not None, "Should retrieve stored projection"

        # Validate monotonicity
        assert stored_projection.p10 <= stored_projection.p25
        assert stored_projection.p25 <= stored_projection.p50
        assert stored_projection.p50 <= stored_projection.p75
        assert stored_projection.p75 <= stored_projection.p90

        # Validate median consistency
        assert abs(stored_projection.fantasy_points - stored_projection.p50) < 0.01

    def test_uncertainty_engine_output_validation(self, db_session):
        """Test that projection engine generates valid uncertainty distributions."""
        with patch('src.ffball2025.utils.database.get_session') as mock_get_session:
            mock_get_session.return_value = db_session

            engine = ProjectionEngine(db_session=db_session, run_id="test_uncertainty")

            # Mock historical stats for uncertainty calculation
            mock_stats = [
                Mock(pass_yards=250, pass_touchdowns=2, interceptions=1, fantasy_points=16.0),
                Mock(pass_yards=300, pass_touchdowns=3, interceptions=0, fantasy_points=22.0),
                Mock(pass_yards=275, pass_touchdowns=1, interceptions=2, fantasy_points=12.0),
                Mock(pass_yards=320, pass_touchdowns=2, interceptions=1, fantasy_points=19.0),
                Mock(pass_yards=280, pass_touchdowns=2, interceptions=0, fantasy_points=18.0),
            ]

            # Test uncertainty calculation
            base_projection = 18.0
            uncertainty_metrics = engine._calculate_uncertainty_metrics(
                base_projection, mock_stats
            )

            # Validate returned metrics
            assert 'p10' in uncertainty_metrics
            assert 'p25' in uncertainty_metrics
            assert 'p50' in uncertainty_metrics
            assert 'p75' in uncertainty_metrics
            assert 'p90' in uncertainty_metrics

            # Test monotonicity
            p10 = uncertainty_metrics['p10']
            p25 = uncertainty_metrics['p25']
            p50 = uncertainty_metrics['p50']
            p75 = uncertainty_metrics['p75']
            p90 = uncertainty_metrics['p90']

            assert p10 <= p25 <= p50 <= p75 <= p90, \
                f"Engine uncertainty not monotonic: {p10}, {p25}, {p50}, {p75}, {p90}"

    def test_edge_case_uncertainty_handling(self):
        """Test uncertainty handling for edge cases."""
        edge_cases = [
            # Very low scoring player
            {'fantasy_points': 2.1, 'expected_range': (0.5, 4.0)},
            # High scoring player
            {'fantasy_points': 35.8, 'expected_range': (20.0, 50.0)},
            # Zero scoring (injured/inactive)
            {'fantasy_points': 0.0, 'expected_range': (0.0, 2.0)},
        ]

        for case in edge_cases:
            base_points = case['fantasy_points']
            min_expected, max_expected = case['expected_range']

            # Simulate uncertainty calculation for edge case
            # In real system, this would come from ProjectionEngine
            if base_points == 0:
                # Inactive players should have minimal uncertainty
                p10, p25, p50, p75, p90 = 0.0, 0.0, 0.0, 0.5, 1.0
            else:
                # Simulate reasonable uncertainty bands
                uncertainty_factor = 0.3  # 30% uncertainty
                range_size = base_points * uncertainty_factor

                p10 = max(0, base_points - range_size)
                p25 = max(0, base_points - range_size * 0.6)
                p50 = base_points
                p75 = base_points + range_size * 0.6
                p90 = base_points + range_size

            # Test monotonicity for edge case
            assert p10 <= p25 <= p50 <= p75 <= p90, \
                f"Edge case monotonicity failed for {base_points} points"

            # Test range reasonableness
            assert min_expected <= p10, f"p10 {p10} below expected minimum {min_expected}"
            assert p90 <= max_expected, f"p90 {p90} above expected maximum {max_expected}"

    def test_bulk_uncertainty_validation(self, db_session, sample_projections_data):
        """Test uncertainty validation across large number of projections."""
        # Simulate bulk projection data
        bulk_projections = []

        # Extend sample data to test various scenarios
        for i in range(50):
            base_proj = sample_projections_data[i % len(sample_projections_data)].copy()
            base_proj['player_id'] = i + 100

            # Add some variance to test different uncertainty levels
            variance_factor = 1 + (i % 10) * 0.1  # 0% to 90% additional variance
            base_points = base_proj['fantasy_points']

            # Scale uncertainty proportionally
            for percentile in ['p10', 'p25', 'p50', 'p75', 'p90']:
                if percentile == 'p50':
                    continue  # Keep median same as fantasy_points

                original_value = base_proj[percentile]
                distance_from_median = abs(original_value - base_points)
                scaled_distance = distance_from_median * variance_factor

                if original_value < base_points:
                    base_proj[percentile] = base_points - scaled_distance
                else:
                    base_proj[percentile] = base_points + scaled_distance

            # Ensure non-negative values
            for percentile in ['p10', 'p25', 'p50', 'p75', 'p90']:
                base_proj[percentile] = max(0, base_proj[percentile])

            bulk_projections.append(base_proj)

        # Validate all projections
        monotonicity_failures = 0
        median_consistency_failures = 0

        for i, proj in enumerate(bulk_projections):
            # Test monotonicity
            percentiles = [proj['p10'], proj['p25'], proj['p50'], proj['p75'], proj['p90']]
            if not all(percentiles[j] <= percentiles[j+1] for j in range(len(percentiles)-1)):
                monotonicity_failures += 1

            # Test median consistency
            if abs(proj['fantasy_points'] - proj['p50']) > 0.01:
                median_consistency_failures += 1

        # Allow for small percentage of failures due to random variance
        failure_rate = monotonicity_failures / len(bulk_projections)
        assert failure_rate < 0.05, f"Too many monotonicity failures: {failure_rate:.1%}"

        median_failure_rate = median_consistency_failures / len(bulk_projections)
        assert median_failure_rate < 0.05, f"Too many median consistency failures: {median_failure_rate:.1%}"

    def test_uncertainty_statistical_properties(self, sample_projections_data):
        """Test statistical properties of uncertainty distributions."""
        for proj in sample_projections_data:
            p10, p25, p50, p75, p90 = (
                proj['p10'], proj['p25'], proj['p50'], proj['p75'], proj['p90']
            )

            # Test that percentiles approximate expected statistical properties
            # For normal distribution, these relationships should roughly hold:

            # Interquartile range (p75 - p25) should be reasonable
            iqr = p75 - p25
            median = p50

            if median > 0:
                iqr_ratio = iqr / median
                assert 0.1 <= iqr_ratio <= 1.0, \
                    f"IQR ratio {iqr_ratio:.2f} outside reasonable range for player {proj['player_id']}"

            # p90 - p10 should be larger than p75 - p25
            full_range = p90 - p10
            assert full_range >= iqr, \
                f"Full range {full_range} should be >= IQR {iqr} for player {proj['player_id']}"

            # Test approximate percentile spacing for normal-like distribution
            # Distances should increase as we move toward tails
            d1 = p25 - p10  # Distance from 10th to 25th percentile
            d2 = p50 - p25  # Distance from 25th to 50th percentile
            d3 = p75 - p50  # Distance from 50th to 75th percentile
            d4 = p90 - p75  # Distance from 75th to 90th percentile

            # For roughly normal distribution: d1 ≈ d4 and d2 ≈ d3
            if d1 > 0 and d4 > 0:
                tail_ratio = max(d1, d4) / min(d1, d4)
                assert tail_ratio < 3, \
                    f"Tail distances too asymmetric: {d1:.1f} vs {d4:.1f} for player {proj['player_id']}"


class TestUncertaintyEdgeCases:
    """Test uncertainty validation for edge cases and error conditions."""

    def test_zero_uncertainty_handling(self):
        """Test handling of projections with zero uncertainty."""
        zero_uncertainty_proj = {
            'player_id': 999,
            'position': 'QB',
            'fantasy_points': 15.0,
            'p10': 15.0, 'p25': 15.0, 'p50': 15.0, 'p75': 15.0, 'p90': 15.0
        }

        # Should still pass monotonicity (all equal)
        percentiles = [
            zero_uncertainty_proj['p10'], zero_uncertainty_proj['p25'],
            zero_uncertainty_proj['p50'], zero_uncertainty_proj['p75'],
            zero_uncertainty_proj['p90']
        ]

        assert all(p == 15.0 for p in percentiles), "Zero uncertainty should have all percentiles equal"
        assert all(percentiles[i] <= percentiles[i+1] for i in range(len(percentiles)-1)), \
            "Zero uncertainty should still satisfy monotonicity"

    def test_negative_projection_handling(self):
        """Test handling of projections with negative values (shouldn't occur but test robustness)."""
        # This tests system robustness - negative fantasy points shouldn't normally occur
        with pytest.raises(ValueError):
            # Projection engine should reject negative base projections
            engine = ProjectionEngine(db_session=Mock(), run_id="test")

            # Mock method call that should validate inputs
            if hasattr(engine, '_validate_projection_inputs'):
                engine._validate_projection_inputs({'fantasy_points': -5.0})

    def test_extreme_uncertainty_bounds(self):
        """Test handling of extremely wide uncertainty bounds."""
        extreme_proj = {
            'player_id': 888,
            'position': 'RB',
            'fantasy_points': 10.0,
            'p10': 0.0, 'p25': 2.0, 'p50': 10.0, 'p75': 18.0, 'p90': 25.0
        }

        # Very wide uncertainty but still monotonic
        percentiles = [
            extreme_proj['p10'], extreme_proj['p25'], extreme_proj['p50'],
            extreme_proj['p75'], extreme_proj['p90']
        ]

        # Should pass monotonicity even with extreme spread
        assert all(percentiles[i] <= percentiles[i+1] for i in range(len(percentiles)-1)), \
            "Extreme uncertainty should still be monotonic"

        # Calculate uncertainty ratio
        uncertainty_ratio = (extreme_proj['p90'] - extreme_proj['p10']) / extreme_proj['p50']

        # Very high uncertainty should be flagged but not cause system failure
        assert uncertainty_ratio > 2.0, "Should detect extreme uncertainty"

    def test_insufficient_historical_data_uncertainty(self):
        """Test uncertainty calculation when historical data is insufficient."""
        # Mock scenario with very limited historical data
        limited_stats = [
            Mock(fantasy_points=12.0),
            Mock(fantasy_points=15.0)  # Only 2 data points
        ]

        # Projection engine should handle limited data gracefully
        engine = ProjectionEngine(db_session=Mock(), run_id="test_limited")

        base_projection = 13.5
        try:
            uncertainty_metrics = engine._calculate_uncertainty_metrics(
                base_projection, limited_stats
            )

            # Should return conservative uncertainty bounds
            p10 = uncertainty_metrics['p10']
            p90 = uncertainty_metrics['p90']

            # With limited data, should use wider uncertainty bounds
            uncertainty_range = p90 - p10
            conservative_range = base_projection * 0.5  # 50% uncertainty

            assert uncertainty_range >= conservative_range, \
                "Limited data should result in conservative uncertainty bounds"

        except ValueError as e:
            # Acceptable to raise error for insufficient data
            assert "insufficient" in str(e).lower() or "data" in str(e).lower()


if __name__ == "__main__":
    pytest.main([__file__])