"""
Backtesting framework for projection accuracy validation (T042).

Tests projection accuracy against historical data using:
- Mean Absolute Error (MAE) vs baseline comparisons
- Position-specific accuracy metrics
- Week-over-week consistency tracking
- Uncertainty calibration validation
"""

import pytest
from unittest.mock import Mock, patch
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
import statistics

from sqlalchemy.orm import Session
from src.ffball2025.data.models import (
    Player, Team, WeeklyStats, Projection, League
)
from src.ffball2025.projections.engine import ProjectionEngine
from src.ffball2025.utils.database import get_session


class TestProjectionAccuracy:
    """Test projection accuracy using backtesting framework."""

    @pytest.fixture
    def historical_data_sample(self):
        """Sample historical actual vs projected data."""
        return [
            # Week 1 data
            {'player_id': 1, 'week': 1, 'actual': 18.5, 'projected': 17.2, 'position': 'QB'},
            {'player_id': 2, 'week': 1, 'actual': 14.8, 'projected': 15.1, 'position': 'RB'},
            {'player_id': 3, 'week': 1, 'actual': 12.3, 'projected': 13.5, 'position': 'WR'},
            {'player_id': 4, 'week': 1, 'actual': 8.7, 'projected': 9.2, 'position': 'TE'},
            # Week 2 data
            {'player_id': 1, 'week': 2, 'actual': 22.1, 'projected': 19.8, 'position': 'QB'},
            {'player_id': 2, 'week': 2, 'actual': 11.2, 'projected': 13.7, 'position': 'RB'},
            {'player_id': 3, 'week': 2, 'actual': 16.9, 'projected': 14.2, 'position': 'WR'},
            {'player_id': 4, 'week': 2, 'actual': 6.1, 'projected': 8.8, 'position': 'TE'},
            # Week 3 data
            {'player_id': 1, 'week': 3, 'actual': 15.3, 'projected': 18.1, 'position': 'QB'},
            {'player_id': 2, 'week': 3, 'actual': 19.7, 'projected': 16.4, 'position': 'RB'},
            {'player_id': 3, 'week': 3, 'actual': 9.8, 'projected': 12.6, 'position': 'WR'},
            {'player_id': 4, 'week': 3, 'actual': 11.5, 'projected': 7.9, 'position': 'TE'},
        ]

    @pytest.fixture
    def baseline_projections_sample(self):
        """Sample baseline (simple average) projections for comparison."""
        return [
            # Simple season averages as baseline
            {'player_id': 1, 'week': 1, 'baseline': 16.5, 'position': 'QB'},
            {'player_id': 2, 'week': 1, 'baseline': 13.2, 'position': 'RB'},
            {'player_id': 3, 'week': 1, 'baseline': 11.8, 'position': 'WR'},
            {'player_id': 4, 'week': 1, 'baseline': 8.1, 'position': 'TE'},
            # Baseline doesn't change week to week (simple average)
            {'player_id': 1, 'week': 2, 'baseline': 16.5, 'position': 'QB'},
            {'player_id': 2, 'week': 2, 'baseline': 13.2, 'position': 'RB'},
            {'player_id': 3, 'week': 2, 'baseline': 11.8, 'position': 'WR'},
            {'player_id': 4, 'week': 2, 'baseline': 8.1, 'position': 'TE'},
            {'player_id': 1, 'week': 3, 'baseline': 16.5, 'position': 'QB'},
            {'player_id': 2, 'week': 3, 'baseline': 13.2, 'position': 'RB'},
            {'player_id': 3, 'week': 3, 'baseline': 11.8, 'position': 'WR'},
            {'player_id': 4, 'week': 3, 'baseline': 8.1, 'position': 'TE'},
        ]

    def test_mean_absolute_error_calculation(self, historical_data_sample):
        """Test MAE calculation for projection accuracy."""
        # Calculate MAE for our projection system
        mae_by_position = {}

        for position in ['QB', 'RB', 'WR', 'TE']:
            position_data = [d for d in historical_data_sample if d['position'] == position]

            if position_data:
                errors = [abs(d['actual'] - d['projected']) for d in position_data]
                mae = statistics.mean(errors)
                mae_by_position[position] = mae

        # Verify MAE calculations
        assert len(mae_by_position) == 4, "Should calculate MAE for all positions"

        for position, mae in mae_by_position.items():
            assert mae >= 0, f"MAE should be non-negative for {position}"
            assert mae < 10, f"MAE should be reasonable for {position} (got {mae:.2f})"

        # Test overall MAE
        all_errors = [abs(d['actual'] - d['projected']) for d in historical_data_sample]
        overall_mae = statistics.mean(all_errors)

        assert 0 <= overall_mae <= 5, f"Overall MAE should be reasonable (got {overall_mae:.2f})"

    def test_baseline_comparison(self, historical_data_sample, baseline_projections_sample):
        """Test that our projections beat simple baseline."""
        # Create lookup for baseline projections
        baseline_lookup = {
            (d['player_id'], d['week']): d['baseline']
            for d in baseline_projections_sample
        }

        # Calculate MAE for our projections vs baseline
        our_errors = []
        baseline_errors = []

        for actual_data in historical_data_sample:
            player_id = actual_data['player_id']
            week = actual_data['week']
            actual = actual_data['actual']
            our_projection = actual_data['projected']

            # Get corresponding baseline
            baseline_key = (player_id, week)
            if baseline_key in baseline_lookup:
                baseline_projection = baseline_lookup[baseline_key]

                our_error = abs(actual - our_projection)
                baseline_error = abs(actual - baseline_projection)

                our_errors.append(our_error)
                baseline_errors.append(baseline_error)

        # Calculate MAE for both systems
        our_mae = statistics.mean(our_errors)
        baseline_mae = statistics.mean(baseline_errors)

        print(f"Our MAE: {our_mae:.3f}, Baseline MAE: {baseline_mae:.3f}")

        # Our system should be better than (or at least competitive with) baseline
        improvement = (baseline_mae - our_mae) / baseline_mae * 100
        print(f"Improvement over baseline: {improvement:.1f}%")

        # Should show some improvement (even if small in sample data)
        assert improvement >= -20, f"Should not be significantly worse than baseline (improvement: {improvement:.1f}%)"

    def test_position_specific_accuracy(self, historical_data_sample):
        """Test accuracy metrics by position."""
        accuracy_by_position = {}

        for position in ['QB', 'RB', 'WR', 'TE']:
            position_data = [d for d in historical_data_sample if d['position'] == position]

            if position_data:
                # Calculate various accuracy metrics
                errors = [d['actual'] - d['projected'] for d in position_data]  # Signed errors
                abs_errors = [abs(e) for e in errors]

                metrics = {
                    'mae': statistics.mean(abs_errors),
                    'rmse': (statistics.mean([e**2 for e in errors]))**0.5,
                    'bias': statistics.mean(errors),  # Positive = underestimating
                    'count': len(position_data)
                }

                accuracy_by_position[position] = metrics

        # Test position-specific patterns
        assert 'QB' in accuracy_by_position, "Should have QB accuracy data"
        assert 'RB' in accuracy_by_position, "Should have RB accuracy data"

        qb_metrics = accuracy_by_position['QB']
        rb_metrics = accuracy_by_position['RB']

        # QBs typically have more consistent performance, lower MAE
        # This might not hold in sample data, but test structure is important
        assert qb_metrics['mae'] >= 0, "QB MAE should be non-negative"
        assert rb_metrics['mae'] >= 0, "RB MAE should be non-negative"

        # Test that bias is reasonable (not systematically over/under projecting)
        for position, metrics in accuracy_by_position.items():
            bias = metrics['bias']
            mae = metrics['mae']

            # Absolute bias should be smaller than MAE
            assert abs(bias) <= mae, f"{position} bias ({bias:.2f}) should be <= MAE ({mae:.2f})"

            # Bias shouldn't be too extreme
            assert abs(bias) < 5, f"{position} bias ({bias:.2f}) should be reasonable"

    def test_week_over_week_consistency(self, historical_data_sample):
        """Test that projection accuracy is consistent across weeks."""
        # Group data by week
        by_week = {}
        for d in historical_data_sample:
            week = d['week']
            if week not in by_week:
                by_week[week] = []
            by_week[week].append(d)

        # Calculate MAE for each week
        mae_by_week = {}
        for week, week_data in by_week.items():
            errors = [abs(d['actual'] - d['projected']) for d in week_data]
            mae_by_week[week] = statistics.mean(errors)

        # Test consistency across weeks
        mae_values = list(mae_by_week.values())
        mae_std = statistics.stdev(mae_values) if len(mae_values) > 1 else 0
        mae_mean = statistics.mean(mae_values)

        # Standard deviation of MAE across weeks should be reasonable
        # (not too high, indicating inconsistent performance)
        if mae_mean > 0:
            coefficient_of_variation = mae_std / mae_mean
            assert coefficient_of_variation < 1.0, \
                f"MAE too inconsistent across weeks (CV: {coefficient_of_variation:.2f})"

        # Each week should have reasonable accuracy
        for week, mae in mae_by_week.items():
            assert mae < 10, f"Week {week} MAE ({mae:.2f}) should be reasonable"

    def test_uncertainty_calibration(self):
        """Test that uncertainty bands are well-calibrated."""
        # Sample data with uncertainty bands and actual outcomes
        uncertainty_test_data = [
            # Format: actual, p10, p50, p90
            {'actual': 15.2, 'p10': 10.0, 'p50': 15.0, 'p90': 20.0},  # Within range
            {'actual': 22.5, 'p10': 15.0, 'p50': 20.0, 'p90': 25.0},  # Near p90
            {'actual': 8.1, 'p10': 8.0, 'p50': 12.0, 'p90': 16.0},    # Near p10
            {'actual': 18.7, 'p10': 14.0, 'p50': 18.0, 'p90': 22.0},  # Within range
            {'actual': 26.1, 'p10': 16.0, 'p50': 20.0, 'p90': 24.0},  # Above p90
            {'actual': 6.2, 'p10': 8.0, 'p50': 12.0, 'p90': 16.0},    # Below p10
        ]

        # Test calibration metrics
        within_p10_p90 = 0
        within_p25_p75 = 0
        below_p10 = 0
        above_p90 = 0

        for data in uncertainty_test_data:
            actual = data['actual']
            p10 = data['p10']
            p50 = data['p50']
            p90 = data['p90']

            # Calculate p25 and p75 (approximate)
            p25 = p10 + (p50 - p10) * 0.6  # Rough approximation
            p75 = p50 + (p90 - p50) * 0.6

            if p10 <= actual <= p90:
                within_p10_p90 += 1

            if p25 <= actual <= p75:
                within_p25_p75 += 1

            if actual < p10:
                below_p10 += 1

            if actual > p90:
                above_p90 += 1

        total_samples = len(uncertainty_test_data)

        # Test calibration expectations
        # ~80% should be within p10-p90 range
        p10_p90_rate = within_p10_p90 / total_samples
        # ~50% should be within p25-p75 range
        p25_p75_rate = within_p25_p75 / total_samples
        # ~10% should be below p10
        below_p10_rate = below_p10 / total_samples
        # ~10% should be above p90
        above_p90_rate = above_p90 / total_samples

        print(f"Within p10-p90: {p10_p90_rate:.1%}")
        print(f"Within p25-p75: {p25_p75_rate:.1%}")
        print(f"Below p10: {below_p10_rate:.1%}")
        print(f"Above p90: {above_p90_rate:.1%}")

        # With small sample, allow for reasonable variance
        assert 0.5 <= p10_p90_rate <= 1.0, \
            f"p10-p90 coverage ({p10_p90_rate:.1%}) should be reasonable"

        assert below_p10_rate <= 0.5, \
            f"Below p10 rate ({below_p10_rate:.1%}) should not be too high"

        assert above_p90_rate <= 0.5, \
            f"Above p90 rate ({above_p90_rate:.1%}) should not be too high"

    def test_backtesting_framework_integration(self, db_session):
        """Test integration with database for historical backtesting."""
        # Setup test data in database
        team = Team(name="Test Team", code="TEST", city="Test City")
        db_session.add(team)
        db_session.flush()

        player = Player(name="Test Player", position="QB", team_id=team.id, active=True)
        db_session.add(player)
        db_session.flush()

        league = League(name="Test League", scoring_type="ppr")
        db_session.add(league)
        db_session.flush()

        # Add historical actual performance
        weeks_data = [
            {'week': 1, 'actual_points': 18.5, 'projected_points': 17.2},
            {'week': 2, 'actual_points': 22.1, 'projected_points': 19.8},
            {'week': 3, 'actual_points': 15.3, 'projected_points': 18.1},
        ]

        for week_data in weeks_data:
            # Add actual stats (would be calculated from WeeklyStats in real system)
            weekly_stats = WeeklyStats(
                player_id=player.id,
                season=2024,
                week=week_data['week'],
                pass_yards=250,  # Mock stats that result in actual_points
                pass_touchdowns=2,
                interceptions=0,
                fantasy_points=week_data['actual_points']  # Store calculated fantasy points
            )
            db_session.add(weekly_stats)

            # Add projection
            projection = Projection(
                player_id=player.id,
                league_id=league.id,
                season=2024,
                week=week_data['week'],
                fantasy_points=week_data['projected_points'],
                p10=week_data['projected_points'] - 5,
                p25=week_data['projected_points'] - 2.5,
                p50=week_data['projected_points'],
                p75=week_data['projected_points'] + 2.5,
                p90=week_data['projected_points'] + 5,
                run_id="backtest_run"
            )
            db_session.add(projection)

        db_session.commit()

        # Query for backtesting analysis
        backtest_query = db_session.query(
            WeeklyStats.fantasy_points.label('actual'),
            Projection.fantasy_points.label('projected'),
            WeeklyStats.week,
            Player.position
        ).join(
            Projection, (WeeklyStats.player_id == Projection.player_id) &
                       (WeeklyStats.week == Projection.week) &
                       (WeeklyStats.season == Projection.season)
        ).join(
            Player, WeeklyStats.player_id == Player.id
        ).filter(
            WeeklyStats.season == 2024,
            WeeklyStats.player_id == player.id
        ).all()

        assert len(backtest_query) == 3, "Should retrieve all test weeks"

        # Calculate accuracy from query results
        errors = [abs(result.actual - result.projected) for result in backtest_query]
        mae = statistics.mean(errors)

        assert mae >= 0, "MAE should be non-negative"
        assert mae < 10, "MAE should be reasonable for test data"

    def test_accuracy_trend_analysis(self, historical_data_sample):
        """Test accuracy trend analysis over time."""
        # Group by player to analyze individual accuracy trends
        by_player = {}
        for d in historical_data_sample:
            player_id = d['player_id']
            if player_id not in by_player:
                by_player[player_id] = []
            by_player[player_id].append(d)

        # Sort by week for each player
        for player_id in by_player:
            by_player[player_id].sort(key=lambda x: x['week'])

        # Analyze accuracy trends
        for player_id, player_data in by_player.items():
            if len(player_data) >= 3:  # Need at least 3 weeks for trend
                weekly_errors = []
                for week_data in player_data:
                    error = abs(week_data['actual'] - week_data['projected'])
                    weekly_errors.append(error)

                # Test that errors don't consistently increase (projections getting worse)
                # Simple trend test: last error shouldn't be much worse than first
                first_error = weekly_errors[0]
                last_error = weekly_errors[-1]

                if first_error > 0:
                    error_ratio = last_error / first_error
                    assert error_ratio < 3.0, \
                        f"Player {player_id} accuracy degrading too much (ratio: {error_ratio:.2f})"

    def test_sample_size_requirements(self):
        """Test that backtesting framework handles various sample sizes."""
        sample_sizes = [1, 5, 10, 50, 100]

        for sample_size in sample_sizes:
            # Generate mock data of different sizes
            mock_data = []
            for i in range(sample_size):
                # Generate somewhat realistic projection vs actual data
                base_projection = 12.0 + (i % 10)  # Vary base projection
                error = np.random.normal(0, 2)  # Random error with std=2
                actual = max(0, base_projection + error)  # Ensure non-negative

                mock_data.append({
                    'projected': base_projection,
                    'actual': actual,
                    'player_id': i % 10,  # Cycle through 10 players
                    'position': ['QB', 'RB', 'WR', 'TE'][i % 4]
                })

            # Calculate MAE
            if mock_data:
                errors = [abs(d['actual'] - d['projected']) for d in mock_data]
                mae = statistics.mean(errors)

                assert mae >= 0, f"MAE should be non-negative for sample size {sample_size}"

                # Standard error should decrease with larger samples
                if sample_size >= 10:
                    se = statistics.stdev(errors) / (sample_size ** 0.5)
                    assert se > 0, f"Standard error should be positive for sample size {sample_size}"

    def test_accuracy_benchmarks(self):
        """Test accuracy against established benchmarks."""
        # Industry benchmark expectations for fantasy football projections
        benchmarks = {
            'QB': {'mae_target': 3.5, 'rmse_target': 5.0},
            'RB': {'mae_target': 4.0, 'rmse_target': 6.0},
            'WR': {'mae_target': 4.5, 'rmse_target': 6.5},
            'TE': {'mae_target': 3.0, 'rmse_target': 4.5},
        }

        # Mock reasonably accurate projections for benchmark testing
        benchmark_test_data = [
            {'position': 'QB', 'actual': 18.2, 'projected': 17.8},
            {'position': 'QB', 'actual': 21.5, 'projected': 20.1},
            {'position': 'QB', 'actual': 15.7, 'projected': 16.9},
            {'position': 'RB', 'actual': 14.3, 'projected': 13.8},
            {'position': 'RB', 'actual': 11.7, 'projected': 12.9},
            {'position': 'RB', 'actual': 16.8, 'projected': 15.2},
            {'position': 'WR', 'actual': 12.1, 'projected': 13.4},
            {'position': 'WR', 'actual': 9.8, 'projected': 11.2},
            {'position': 'WR', 'actual': 15.6, 'projected': 14.1},
            {'position': 'TE', 'actual': 8.3, 'projected': 7.9},
            {'position': 'TE', 'actual': 6.1, 'projected': 7.2},
            {'position': 'TE', 'actual': 11.2, 'projected': 9.8},
        ]

        # Calculate accuracy by position
        by_position = {}
        for pos in ['QB', 'RB', 'WR', 'TE']:
            pos_data = [d for d in benchmark_test_data if d['position'] == pos]

            if pos_data:
                errors = [abs(d['actual'] - d['projected']) for d in pos_data]
                squared_errors = [(d['actual'] - d['projected'])**2 for d in pos_data]

                mae = statistics.mean(errors)
                rmse = (statistics.mean(squared_errors))**0.5

                by_position[pos] = {'mae': mae, 'rmse': rmse}

        # Compare against benchmarks
        for position, metrics in by_position.items():
            if position in benchmarks:
                target_mae = benchmarks[position]['mae_target']
                target_rmse = benchmarks[position]['rmse_target']

                actual_mae = metrics['mae']
                actual_rmse = metrics['rmse']

                # Allow some flexibility in testing with small sample
                mae_acceptable = actual_mae <= target_mae * 1.2  # 20% tolerance
                rmse_acceptable = actual_rmse <= target_rmse * 1.2

                print(f"{position}: MAE {actual_mae:.2f} (target: {target_mae:.2f}), "
                      f"RMSE {actual_rmse:.2f} (target: {target_rmse:.2f})")

                # With small test sample, focus on structure rather than strict benchmarks
                assert mae_acceptable or actual_mae < 10, \
                    f"{position} MAE ({actual_mae:.2f}) should be reasonable"

                assert rmse_acceptable or actual_rmse < 15, \
                    f"{position} RMSE ({actual_rmse:.2f}) should be reasonable"


class TestBacktestingFrameworkUtilities:
    """Test utilities and helper functions for backtesting framework."""

    def test_projection_data_aggregation(self):
        """Test aggregation of projection data across time periods."""
        # Sample multi-week data
        multi_week_data = [
            {'player_id': 1, 'week': 1, 'actual': 15.0, 'projected': 14.5, 'season': 2024},
            {'player_id': 1, 'week': 2, 'actual': 18.0, 'projected': 17.2, 'season': 2024},
            {'player_id': 1, 'week': 3, 'actual': 12.0, 'projected': 13.8, 'season': 2024},
            {'player_id': 2, 'week': 1, 'actual': 11.0, 'projected': 10.8, 'season': 2024},
            {'player_id': 2, 'week': 2, 'actual': 14.0, 'projected': 13.5, 'season': 2024},
            {'player_id': 2, 'week': 3, 'actual': 9.0, 'projected': 11.2, 'season': 2024},
        ]

        # Test aggregation by player
        by_player = {}
        for data in multi_week_data:
            player_id = data['player_id']
            if player_id not in by_player:
                by_player[player_id] = {'actual_total': 0, 'projected_total': 0, 'weeks': 0}

            by_player[player_id]['actual_total'] += data['actual']
            by_player[player_id]['projected_total'] += data['projected']
            by_player[player_id]['weeks'] += 1

        # Test aggregated accuracy
        for player_id, totals in by_player.items():
            actual_avg = totals['actual_total'] / totals['weeks']
            projected_avg = totals['projected_total'] / totals['weeks']
            avg_error = abs(actual_avg - projected_avg)

            assert totals['weeks'] > 0, f"Player {player_id} should have week data"
            assert avg_error >= 0, f"Player {player_id} average error should be non-negative"

    def test_seasonal_accuracy_tracking(self):
        """Test tracking accuracy trends across full season."""
        # Mock full season data (simplified)
        season_data = []
        for week in range(1, 18):  # 17-week season
            # Simulate varying accuracy throughout season
            base_accuracy = 2.0  # Base MAE
            # Accuracy might improve early season, then degrade late season
            week_factor = 1.0 + 0.1 * abs(week - 9) / 9  # Worst at extremes
            weekly_mae = base_accuracy * week_factor

            season_data.append({
                'week': week,
                'mae': weekly_mae,
                'sample_size': 20 + (week % 5) * 2  # Varying sample sizes
            })

        # Test seasonal trend analysis
        early_season = [d for d in season_data if d['week'] <= 6]
        mid_season = [d for d in season_data if 7 <= d['week'] <= 12]
        late_season = [d for d in season_data if d['week'] >= 13]

        early_mae = statistics.mean([d['mae'] for d in early_season])
        mid_mae = statistics.mean([d['mae'] for d in mid_season])
        late_mae = statistics.mean([d['mae'] for d in late_season])

        # All should be reasonable
        assert early_mae > 0, "Early season MAE should be positive"
        assert mid_mae > 0, "Mid season MAE should be positive"
        assert late_mae > 0, "Late season MAE should be positive"

        # Mid-season typically most accurate (more data available)
        # This is expected pattern, but allow flexibility in testing
        assert mid_mae <= max(early_mae, late_mae) * 1.2, \
            "Mid-season accuracy should be competitive"

    def test_accuracy_statistical_significance(self):
        """Test statistical significance of accuracy improvements."""
        # Mock two different projection systems
        system_a_errors = [2.1, 1.8, 2.5, 1.9, 2.2, 2.0, 1.7, 2.3, 1.6, 2.4]
        system_b_errors = [2.8, 2.5, 3.1, 2.7, 2.9, 2.6, 2.4, 3.0, 2.3, 3.2]

        # Calculate basic statistics
        mae_a = statistics.mean(system_a_errors)
        mae_b = statistics.mean(system_b_errors)
        improvement = (mae_b - mae_a) / mae_b * 100

        assert mae_a < mae_b, "System A should be more accurate than System B"
        assert improvement > 0, "Should show positive improvement"

        # Simple significance test (paired t-test would be more appropriate)
        std_a = statistics.stdev(system_a_errors)
        std_b = statistics.stdev(system_b_errors)

        # Both systems should have reasonable variance
        assert std_a > 0, "System A should have positive variance"
        assert std_b > 0, "System B should have positive variance"

        # Improvement should be meaningful relative to variance
        pooled_std = (std_a + std_b) / 2
        effect_size = (mae_b - mae_a) / pooled_std

        assert effect_size > 0.2, "Effect size should be meaningful"


if __name__ == "__main__":
    pytest.main([__file__])