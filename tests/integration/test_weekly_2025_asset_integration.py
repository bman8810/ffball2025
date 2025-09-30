"""Integration tests for 2025 weekly data asset materialization.

These tests validate that the 2025 weekly data assets integrate properly
with the existing Dagster pipeline and produce expected results.

CRITICAL: These tests MUST FAIL initially to follow TDD principles.
"""

import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import patch, Mock
from dagster import materialize, DagsterExecutionContext
from src.assets.weekly_2025_asset import weekly_2025_asset
from src.assets.weekly_validation_2025_asset import weekly_validation_2025_asset
from src.services.sleeper_api_client import SleeperAPIClient


class TestWeekly2025AssetIntegration:
    """Integration tests for 2025 weekly data asset materialization."""

    def setup_method(self):
        """Set up test fixtures."""
        # Create test data directory structure
        test_data_dir = Path("data/weekly_stats/season=2025")
        test_data_dir.mkdir(parents=True, exist_ok=True)

    def test_weekly_2025_asset_materialization_success(self):
        """Test successful materialization of weekly 2025 asset."""
        # This test should FAIL initially because the asset isn't implemented

        mock_player_data = pd.DataFrame([
            {
                'player_id': '2449',
                'player_name': 'Josh Allen',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'passing_yards': 297.0,
                'passing_tds': 2,
                'passing_interceptions': 0,
                'passing_attempts': 33,
                'passing_completions': 22,
                'rushing_yards': 54.0,
                'rushing_tds': 1,
                'rushing_attempts': 8,
                'rushing_fumbles': 0,
                'receiving_yards': 0.0,
                'receiving_tds': 0,
                'receptions': 0,
                'targets': 0,
                'fantasy_points': 23.1,
                'fantasy_points_ppr': 23.1,
                'games_played': 1
            }
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=mock_player_data):
            # This should fail because weekly_2025_asset doesn't exist yet
            result = materialize([weekly_2025_asset], partition_key="2025_W03")

            assert result.success
            assert len(result.asset_materializations) == 1

            # Verify asset metadata includes expected stats
            materialization = result.asset_materializations[0]
            metadata = materialization.metadata

            assert 'player_count' in metadata
            assert 'total_fantasy_points' in metadata
            assert 'data_freshness' in metadata

    def test_weekly_2025_asset_handles_empty_data(self):
        """Test that weekly 2025 asset handles empty data gracefully."""
        # This test should FAIL initially because error handling isn't implemented

        empty_data = pd.DataFrame()

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=empty_data):
            # Should handle empty data without failing
            result = materialize([weekly_2025_asset], partition_key="2025_W04")

            assert result.success

            # Should log appropriate warnings
            materialization = result.asset_materializations[0]
            metadata = materialization.metadata
            assert metadata['player_count'].value == 0

    def test_weekly_2025_asset_data_validation_integration(self):
        """Test that 2025 asset data goes through proper validation."""
        # This test should FAIL initially because validation integration isn't implemented

        mock_invalid_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Invalid Player',
                'position': 'INVALID',  # Invalid position
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'games_played': 1
            }
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=mock_invalid_data):
            # Should fail due to validation errors
            result = materialize([weekly_2025_asset], partition_key="2025_W03")

            # Depending on implementation, this might succeed but log errors
            # or fail with validation error
            if result.success:
                # If successful, should have validation warnings in metadata
                materialization = result.asset_materializations[0]
                metadata = materialization.metadata
                assert 'validation_errors' in metadata or 'validation_warnings' in metadata

    def test_weekly_2025_asset_partitioning(self):
        """Test that weekly 2025 asset properly handles week-based partitioning."""
        # This test should FAIL initially because partitioning isn't implemented

        week1_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Player A',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 1,
                'season': 2025,
                'fantasy_points': 15.0,
                'fantasy_points_ppr': 15.0,
                'games_played': 1
            }
        ])

        week2_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Player A',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 2,
                'season': 2025,
                'fantasy_points': 18.0,
                'fantasy_points_ppr': 18.0,
                'games_played': 1
            }
        ])

        # Mock different data for different weeks
        def mock_weekly_stats(week):
            if week == 1:
                return week1_data
            elif week == 2:
                return week2_data
            else:
                return pd.DataFrame()

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', side_effect=mock_weekly_stats):
            # Materialize Week 1
            result_w1 = materialize([weekly_2025_asset], partition_key="2025_W01")
            assert result_w1.success

            # Materialize Week 2
            result_w2 = materialize([weekly_2025_asset], partition_key="2025_W02")
            assert result_w2.success

            # Verify files are created in correct partition structure
            week1_file = Path("data/weekly_stats/season=2025/week=01/weekly_stats.parquet")
            week2_file = Path("data/weekly_stats/season=2025/week=02/weekly_stats.parquet")

            assert week1_file.exists()
            assert week2_file.exists()

            # Verify data is different between weeks
            df_w1 = pd.read_parquet(week1_file)
            df_w2 = pd.read_parquet(week2_file)

            assert df_w1.iloc[0]['week'] == 1
            assert df_w2.iloc[0]['week'] == 2
            assert df_w1.iloc[0]['fantasy_points'] != df_w2.iloc[0]['fantasy_points']

    def test_weekly_2025_asset_circuit_breaker_integration(self):
        """Test that weekly 2025 asset integrates with circuit breaker pattern."""
        # This test should FAIL initially because circuit breaker integration isn't implemented

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats') as mock_stats:
            # Simulate API failure that should trigger circuit breaker
            mock_stats.side_effect = Exception("Sleeper API unavailable")

            result = materialize([weekly_2025_asset], partition_key="2025_W03")

            # Depending on circuit breaker implementation:
            # - Might fail gracefully with logged error
            # - Might succeed with cached/fallback data
            # - Might fail hard but be caught by Dagster error handling

            # At minimum, should not hang indefinitely
            assert result is not None

    def test_weekly_2025_asset_metadata_generation(self):
        """Test that weekly 2025 asset generates appropriate metadata."""
        # This test should FAIL initially because metadata generation isn't implemented

        mock_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Player A',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'fantasy_points': 15.0,
                'fantasy_points_ppr': 18.0,
                'games_played': 1
            },
            {
                'player_id': '456',
                'player_name': 'Player B',
                'position': 'RB',
                'team_id': 'DAL',
                'week': 3,
                'season': 2025,
                'fantasy_points': 22.0,
                'fantasy_points_ppr': 25.0,
                'games_played': 1
            }
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=mock_data):
            result = materialize([weekly_2025_asset], partition_key="2025_W03")

            assert result.success
            materialization = result.asset_materializations[0]
            metadata = materialization.metadata

            # Expected metadata fields
            expected_fields = [
                'player_count',
                'total_fantasy_points',
                'avg_fantasy_points',
                'top_scorer',
                'data_freshness',
                'validation_status',
                'positions_breakdown'
            ]

            for field in expected_fields:
                assert field in metadata, f"Missing metadata field: {field}"

            # Verify metadata values
            assert metadata['player_count'].value == 2
            assert metadata['total_fantasy_points'].value == 37.0  # 15 + 22
            assert 'Player' in str(metadata['top_scorer'].value)

    def test_weekly_validation_2025_asset_integration(self):
        """Test that weekly validation 2025 asset works with main asset."""
        # This test should FAIL initially because validation asset isn't implemented

        mock_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Player A',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'fantasy_points': 15.0,
                'fantasy_points_ppr': 15.0,
                'games_played': 1
            }
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=mock_data):
            # Materialize both assets together
            result = materialize([weekly_2025_asset, weekly_validation_2025_asset],
                               partition_key="2025_W03")

            assert result.success
            assert len(result.asset_materializations) == 2

            # Validation asset should depend on main asset
            materializations = {m.asset_key.path[-1]: m for m in result.asset_materializations}

            assert 'weekly_2025_asset' in materializations
            assert 'weekly_validation_2025_asset' in materializations

            # Validation should report on data quality
            validation_metadata = materializations['weekly_validation_2025_asset'].metadata
            assert 'validation_status' in validation_metadata
            assert 'error_count' in validation_metadata
            assert 'total_records' in validation_metadata

    def test_weekly_2025_asset_performance_requirements(self):
        """Test that weekly 2025 asset meets performance requirements."""
        # This test should FAIL initially because performance optimization isn't implemented

        # Create larger dataset to test performance
        large_mock_data = pd.DataFrame([
            {
                'player_id': f'player_{i}',
                'player_name': f'Player {i}',
                'position': 'QB' if i % 4 == 0 else 'RB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'fantasy_points': float(i % 30),
                'fantasy_points_ppr': float(i % 30) + 2,
                'games_played': 1
            } for i in range(1000)  # 1000 players
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=large_mock_data):
            import time
            start_time = time.time()

            result = materialize([weekly_2025_asset], partition_key="2025_W03")

            end_time = time.time()
            materialization_time = end_time - start_time

            assert result.success

            # Performance requirement: <30 minutes (1800 seconds)
            # For testing, use much smaller threshold
            assert materialization_time < 30.0  # 30 seconds for test

            # Verify performance metadata is tracked
            materialization = result.asset_materializations[0]
            metadata = materialization.metadata
            assert 'materialization_time_seconds' in metadata

    def test_weekly_2025_asset_historical_data_compatibility(self):
        """Test that 2025 asset output is compatible with historical data queries."""
        # This test should FAIL initially because compatibility isn't ensured

        mock_2025_data = pd.DataFrame([
            {
                'player_id': '123',
                'player_name': 'Player A',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'passing_yards': 250.0,
                'passing_tds': 2,
                'fantasy_points': 15.0,
                'fantasy_points_ppr': 15.0,
                'games_played': 1
            }
        ])

        with patch.object(SleeperAPIClient, 'get_2025_weekly_stats', return_value=mock_2025_data):
            result = materialize([weekly_2025_asset], partition_key="2025_W03")
            assert result.success

            # Read the generated file
            output_file = Path("data/weekly_stats/season=2025/week=03/weekly_stats.parquet")
            assert output_file.exists()

            df_2025 = pd.read_parquet(output_file)

            # Verify compatibility with historical data structure
            from src.models.weekly_2025_stats import HISTORICAL_COLUMN_ORDER, HISTORICAL_DTYPES

            # Should have all required columns in correct order
            assert list(df_2025.columns) == HISTORICAL_COLUMN_ORDER

            # Data types should match historical format
            for col, expected_dtype in HISTORICAL_DTYPES.items():
                if col in df_2025.columns:
                    actual_dtype = str(df_2025[col].dtype)
                    assert actual_dtype == expected_dtype or actual_dtype.startswith(expected_dtype.split('[')[0])

            # Should be queryable with multi-season patterns
            # This simulates how existing analytics code would use the data
            season_summary = df_2025.groupby('season').agg({
                'fantasy_points': 'mean',
                'player_id': 'nunique'
            })

            assert len(season_summary) == 1
            assert 2025 in season_summary.index