"""Contract tests for 2025 Historical Consistency.

These tests validate the contract defined in:
specs/002-2025-weekly-data/contracts/historical_consistency_contract.md

CRITICAL: These tests MUST FAIL initially to follow TDD principles.
"""

import pytest
import pandas as pd
import duckdb
from pathlib import Path
from src.models.weekly_2025_stats import (
    Weekly2025Stats, ensure_historical_compatibility, HISTORICAL_COLUMN_ORDER, HISTORICAL_DTYPES
)


class TestHistoricalConsistencyContract:
    """Contract tests for 2025 historical consistency."""

    def test_schema_compatibility_across_seasons(self):
        """Test that 2025 data schema is identical to historical data."""
        # This test should FAIL initially because historical compatibility isn't implemented

        # Create sample 2025 data
        sample_2025_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'passing_yards': 250.0,
            'passing_tds': 2,
            'passing_interceptions': 1,
            'passing_attempts': 30,
            'passing_completions': 20,
            'rushing_yards': 25.0,
            'rushing_tds': 0,
            'rushing_attempts': 3,
            'rushing_fumbles': 0,
            'receiving_yards': 0.0,
            'receiving_tds': 0,
            'receptions': 0,
            'targets': 0,
            'fantasy_points': 15.5,
            'fantasy_points_ppr': 15.5,
            'games_played': 1
        }

        model = Weekly2025Stats(**sample_2025_data)
        df_2025 = pd.DataFrame([model.model_dump()])

        # Apply historical compatibility
        compatible_df = ensure_historical_compatibility(df_2025)

        # Check column order matches exactly
        assert list(compatible_df.columns) == HISTORICAL_COLUMN_ORDER

        # Check data types match exactly
        for col, expected_dtype in HISTORICAL_DTYPES.items():
            if col in compatible_df.columns:
                actual_dtype = str(compatible_df[col].dtype)
                assert actual_dtype == expected_dtype, f"Column {col}: expected {expected_dtype}, got {actual_dtype}"

    def test_multi_season_query_compatibility(self):
        """Test that multi-season queries work with 2025 data."""
        # This test should FAIL initially because multi-season compatibility isn't proven

        # Simulate historical data structure
        historical_data = {
            'player_id': ['123', '456'],
            'player_name': ['Player A', 'Player B'],
            'position': ['QB', 'RB'],
            'team_id': ['BUF', 'DAL'],
            'week': [3, 3],
            'season': [2024, 2024],
            'passing_yards': [200.0, 0.0],
            'passing_tds': [1, 0],
            'passing_interceptions': [0, 0],
            'passing_attempts': [25, 0],
            'passing_completions': [18, 0],
            'rushing_yards': [10.0, 85.0],
            'rushing_tds': [0, 1],
            'rushing_attempts': [2, 15],
            'rushing_fumbles': [0, 0],
            'receiving_yards': [0.0, 25.0],
            'receiving_tds': [0, 0],
            'receptions': [0, 3],
            'targets': [0, 5],
            'fantasy_points': [12.0, 14.5],
            'fantasy_points_ppr': [12.0, 17.5],
            'games_played': [1, 1]
        }

        # Create 2025 data with same structure
        data_2025 = {
            'player_id': ['123', '456'],
            'player_name': ['Player A', 'Player B'],
            'position': ['QB', 'RB'],
            'team_id': ['BUF', 'DAL'],
            'week': [3, 3],
            'season': [2025, 2025],
            'passing_yards': [225.0, 0.0],
            'passing_tds': [2, 0],
            'passing_interceptions': [1, 0],
            'passing_attempts': [30, 0],
            'passing_completions': [22, 0],
            'rushing_yards': [15.0, 95.0],
            'rushing_tds': [0, 2],
            'rushing_attempts': [3, 18],
            'rushing_fumbles': [0, 1],
            'receiving_yards': [0.0, 30.0],
            'receiving_tds': [0, 0],
            'receptions': [0, 4],
            'targets': [0, 6],
            'fantasy_points': [15.0, 20.0],
            'fantasy_points_ppr': [15.0, 24.0],
            'games_played': [1, 1]
        }

        df_historical = pd.DataFrame(historical_data)
        df_2025 = pd.DataFrame(data_2025)

        # Ensure both have identical schemas
        df_2025 = ensure_historical_compatibility(df_2025)

        # Schemas must be identical for query compatibility
        assert df_historical.dtypes.equals(df_2025.dtypes)
        assert df_historical.columns.equals(df_2025.columns)

        # Test multi-season query
        combined_df = pd.concat([df_historical, df_2025], ignore_index=True)

        # This query should work identically for both seasons
        result = combined_df.groupby(['season', 'week', 'position']).agg({
            'fantasy_points': 'mean',
            'player_id': 'count'
        }).reset_index()

        # Should have data for both seasons
        seasons = result['season'].unique()
        assert 2024 in seasons
        assert 2025 in seasons

    def test_fantasy_points_calculation_consistency(self):
        """Test that fantasy points calculations are identical across seasons."""
        # This test should FAIL initially if calculation consistency isn't implemented

        test_stats = {
            'passing_yards': 250,
            'passing_tds': 2,
            'passing_interceptions': 1,
            'rushing_yards': 25,
            'rushing_tds': 1,
            'receiving_yards': 0,
            'receiving_tds': 0,
            'receptions': 0,
            'rushing_fumbles': 0
        }

        # Calculate using historical formula (from contract)
        expected_standard = (
            test_stats['passing_yards'] * 0.04 +
            test_stats['passing_tds'] * 4 +
            test_stats['passing_interceptions'] * -2 +
            test_stats['rushing_yards'] * 0.1 +
            test_stats['rushing_tds'] * 6 +
            test_stats['rushing_fumbles'] * -2 +
            test_stats['receiving_yards'] * 0.1 +
            test_stats['receiving_tds'] * 6
        )

        expected_ppr = expected_standard + test_stats['receptions'] * 1.0

        # Create 2025 model with calculated points
        model_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'fantasy_points': expected_standard,
            'fantasy_points_ppr': expected_ppr,
            'games_played': 1,
            **test_stats
        }

        model = Weekly2025Stats(**model_data)

        # Verify calculated points match historical formula
        assert abs(model.fantasy_points - expected_standard) < 0.1
        assert abs(model.fantasy_points_ppr - expected_ppr) < 0.1

    def test_file_path_structure_consistency(self):
        """Test that 2025 data follows existing file path structure."""
        # This test should FAIL initially if file structure isn't implemented

        # Expected pattern: data/weekly_stats/season=YYYY/week=WW/weekly_stats.parquet
        expected_2025_paths = [
            "data/weekly_stats/season=2025/week=01/weekly_stats.parquet",
            "data/weekly_stats/season=2025/week=02/weekly_stats.parquet",
            "data/weekly_stats/season=2025/week=03/weekly_stats.parquet"
        ]

        # Verify directory structure can be created
        base_path = Path("data/weekly_stats/season=2025")
        assert base_path.exists()

        # Check that path pattern matches historical format
        for week in range(1, 4):
            week_path = base_path / f"week={week:02d}"
            week_path.mkdir(exist_ok=True)

            expected_file = week_path / "weekly_stats.parquet"
            # File might not exist yet, but path structure should be consistent
            assert "season=2025" in str(expected_file)
            assert f"week={week:02d}" in str(expected_file)

    def test_null_handling_consistency(self):
        """Test that null/missing value handling matches historical patterns."""
        # This test should FAIL initially if null handling isn't implemented

        # Historical pattern: missing stats → 0.0 (not NULL)
        data_with_nulls = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'games_played': 0,  # Bye week
            # All stats should be None/null for bye week
        }

        model = Weekly2025Stats(**data_with_nulls)
        df = pd.DataFrame([model.model_dump()])

        # Apply historical compatibility
        compatible_df = ensure_historical_compatibility(df)

        # Missing stats should become 0.0, not NaN
        stat_columns = [
            'passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds',
            'receiving_yards', 'receiving_tds', 'fantasy_points', 'fantasy_points_ppr'
        ]

        for col in stat_columns:
            if col in compatible_df.columns:
                assert not compatible_df[col].isna().any()
                assert (compatible_df[col] == 0.0).all()

    def test_performance_consistency(self):
        """Test that query performance doesn't degrade with 2025 data."""
        # This test should FAIL initially if performance optimization isn't implemented

        # Create sample datasets simulating historical and 2025 data
        historical_size = 1000
        new_2025_size = 100

        # Generate historical data
        historical_data = []
        for i in range(historical_size):
            historical_data.append({
                'player_id': f'player_{i}',
                'player_name': f'Player {i}',
                'position': 'QB',
                'team_id': 'BUF',
                'week': (i % 18) + 1,
                'season': 2024,
                'fantasy_points': float(i % 30),
                'fantasy_points_ppr': float(i % 30) + 2,
                'games_played': 1
            })

        # Generate 2025 data
        data_2025 = []
        for i in range(new_2025_size):
            data_2025.append({
                'player_id': f'player_{i}',
                'player_name': f'Player {i}',
                'position': 'QB',
                'team_id': 'BUF',
                'week': (i % 18) + 1,
                'season': 2025,
                'fantasy_points': float(i % 30),
                'fantasy_points_ppr': float(i % 30) + 2,
                'games_played': 1
            })

        df_historical = pd.DataFrame(historical_data)
        df_2025 = pd.DataFrame(data_2025)
        df_2025 = ensure_historical_compatibility(df_2025)

        combined_df = pd.concat([df_historical, df_2025], ignore_index=True)

        # Performance test: query should complete quickly
        import time
        start_time = time.time()

        # Simulate typical analytics query
        result = combined_df.groupby(['season', 'week']).agg({
            'fantasy_points': ['mean', 'max', 'count'],
            'fantasy_points_ppr': ['mean', 'max']
        }).reset_index()

        end_time = time.time()
        query_time = end_time - start_time

        # Should complete in reasonable time (< 1 second for this size)
        assert query_time < 1.0
        assert len(result) > 0

    def test_backward_compatibility_guarantee(self):
        """Test that existing code continues working with 2025 data added."""
        # This test should FAIL initially if backward compatibility isn't maintained

        # Simulate existing analytics code that should work with 2025 data
        def existing_analytics_function(df):
            """Simulate existing analytics that must continue working."""
            # Common analytics operations that existing code might use
            season_summary = df.groupby('season').agg({
                'fantasy_points': 'mean',
                'player_id': 'nunique'
            })

            position_analysis = df.groupby(['position', 'week']).agg({
                'fantasy_points_ppr': 'mean'
            })

            return season_summary, position_analysis

        # Create test data that includes both historical and 2025
        test_data = [
            # Historical data
            {
                'player_id': '123', 'player_name': 'Player A', 'position': 'QB',
                'team_id': 'BUF', 'week': 3, 'season': 2024,
                'fantasy_points': 15.0, 'fantasy_points_ppr': 15.0, 'games_played': 1
            },
            # 2025 data
            {
                'player_id': '456', 'player_name': 'Player B', 'position': 'RB',
                'team_id': 'DAL', 'week': 3, 'season': 2025,
                'fantasy_points': 18.0, 'fantasy_points_ppr': 21.0, 'games_played': 1
            }
        ]

        df = pd.DataFrame(test_data)
        df = ensure_historical_compatibility(df)

        # Existing function should work without modification
        season_summary, position_analysis = existing_analytics_function(df)

        # Should include both seasons
        assert 2024 in season_summary.index
        assert 2025 in season_summary.index

        # Should not fail on any operations
        assert len(season_summary) == 2
        assert len(position_analysis) > 0

    def test_data_export_compatibility(self):
        """Test that data export processes work with 2025 data."""
        # This test should FAIL initially if export compatibility isn't implemented

        # Create 2025 data
        sample_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'fantasy_points': 15.0,
            'fantasy_points_ppr': 15.0,
            'games_played': 1
        }

        model = Weekly2025Stats(**sample_data)
        df = pd.DataFrame([model.model_dump()])
        compatible_df = ensure_historical_compatibility(df)

        # Test CSV export (common format)
        csv_export = compatible_df.to_csv(index=False)
        assert '2025' in csv_export
        assert 'Test Player' in csv_export

        # Test that reimporting works
        import io
        reimported_df = pd.read_csv(io.StringIO(csv_export))
        assert len(reimported_df) == 1
        assert reimported_df.iloc[0]['season'] == 2025

        # Column order should be preserved
        assert list(reimported_df.columns) == HISTORICAL_COLUMN_ORDER