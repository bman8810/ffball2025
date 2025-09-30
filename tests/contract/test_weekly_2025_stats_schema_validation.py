"""Contract tests for Weekly 2025 Stats Schema Validation.

These tests validate the contract defined in:
specs/002-2025-weekly-data/contracts/weekly_2025_stats_schema_validation.md

CRITICAL: These tests MUST FAIL initially to follow TDD principles.
"""

import pytest
import pandas as pd
import numpy as np
from pydantic import ValidationError
from src.models.weekly_2025_stats import (
    Weekly2025Stats, Weekly2025StatsSchema, HISTORICAL_COLUMN_ORDER,
    HISTORICAL_DTYPES, weekly_2025_stats_to_dataframe, ensure_historical_compatibility
)


class TestWeekly2025StatsSchemaValidation:
    """Contract tests for Weekly 2025 stats schema validation."""

    def test_required_columns_contract(self):
        """Test that all 22 required columns are present and correctly defined."""
        # This test should FAIL initially because the schema isn't fully implemented

        expected_columns = [
            'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
            'passing_yards', 'passing_tds', 'passing_interceptions',
            'passing_attempts', 'passing_completions',
            'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
            'receiving_yards', 'receiving_tds', 'receptions', 'targets',
            'fantasy_points', 'fantasy_points_ppr', 'games_played'
        ]

        # Verify HISTORICAL_COLUMN_ORDER matches contract
        assert HISTORICAL_COLUMN_ORDER == expected_columns
        assert len(HISTORICAL_COLUMN_ORDER) == 22

    def test_data_type_contract_compliance(self):
        """Test that data types match historical format exactly."""
        # This test should FAIL initially if data types aren't properly defined

        expected_dtypes = {
            'player_id': 'string',
            'player_name': 'string',
            'position': 'string',
            'team_id': 'string',
            'week': 'int64',
            'season': 'int64',
            'passing_yards': 'float64',
            'passing_tds': 'int64',
            'passing_interceptions': 'int64',
            'passing_attempts': 'int64',
            'passing_completions': 'int64',
            'rushing_yards': 'float64',
            'rushing_tds': 'int64',
            'rushing_attempts': 'int64',
            'rushing_fumbles': 'int64',
            'receiving_yards': 'float64',
            'receiving_tds': 'int64',
            'receptions': 'int64',
            'targets': 'int64',
            'fantasy_points': 'float64',
            'fantasy_points_ppr': 'float64',
            'games_played': 'int64'
        }

        # Verify HISTORICAL_DTYPES matches contract
        assert HISTORICAL_DTYPES == expected_dtypes

    def test_valid_complete_record_validation(self):
        """Test that a valid complete record passes all validations."""
        # This test should FAIL initially if the Pydantic model isn't properly implemented

        valid_record = {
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

        # Should create model successfully
        model = Weekly2025Stats(**valid_record)
        assert model.player_id == '2449'
        assert model.season == 2025
        assert model.fantasy_points == 23.1

    def test_week_range_validation(self):
        """Test that week values outside 1-22 range are rejected."""
        # This test should FAIL initially if validation isn't implemented

        invalid_week_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 25,  # Invalid - outside 1-22 range
            'season': 2025,
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_week_data)

    def test_season_must_be_2025(self):
        """Test that season must be exactly 2025 for this model."""
        # This test should FAIL initially if season validation isn't implemented

        invalid_season_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2024,  # Invalid - must be 2025
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_season_data)

    def test_position_validation_fantasy_only(self):
        """Test that only fantasy positions (QB, RB, WR, TE, K) are accepted."""
        # This test should FAIL initially if position validation isn't implemented

        invalid_position_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'LB',  # Invalid - not a fantasy position
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_position_data)

    def test_negative_stats_validation(self):
        """Test that negative statistical values are rejected."""
        # This test should FAIL initially if validation constraints aren't implemented

        negative_stats_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'passing_yards': -10.0,  # Invalid - negative yards
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**negative_stats_data)

    def test_completions_vs_attempts_validation(self):
        """Test that completions cannot exceed attempts."""
        # This test should FAIL initially if cross-field validation isn't implemented

        invalid_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'passing_attempts': 20,
            'passing_completions': 25,  # Invalid - more than attempts
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_data)

    def test_receptions_vs_targets_validation(self):
        """Test that receptions cannot exceed targets."""
        # This test should FAIL initially if cross-field validation isn't implemented

        invalid_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'WR',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'targets': 5,
            'receptions': 8,  # Invalid - more than targets
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_data)

    def test_ppr_vs_standard_points_validation(self):
        """Test that PPR points must be >= standard points."""
        # This test should FAIL initially if validation logic isn't implemented

        invalid_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'WR',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'fantasy_points': 15.0,
            'fantasy_points_ppr': 12.0,  # Invalid - PPR less than standard
            'games_played': 1
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_data)

    def test_bye_week_validation(self):
        """Test that bye week logic (games_played = 0) is enforced."""
        # This test should FAIL initially if bye week validation isn't implemented

        invalid_bye_week_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'games_played': 0,  # Bye week
            'passing_yards': 200.0,  # Invalid - stats shouldn't be > 0 on bye
        }

        with pytest.raises(ValidationError):
            Weekly2025Stats(**invalid_bye_week_data)

    def test_dataframe_schema_validation(self):
        """Test that Pandera DataFrame schema validation works."""
        # This test should FAIL initially if Pandera schema isn't properly implemented

        valid_data = [
            {
                'player_id': '123',
                'player_name': 'Test Player',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'passing_yards': 200.0,
                'passing_tds': 2,
                'fantasy_points': 15.0,
                'fantasy_points_ppr': 15.0,
                'games_played': 1
            }
        ]

        models = [Weekly2025Stats(**data) for data in valid_data]
        df = weekly_2025_stats_to_dataframe(models)

        # Should pass schema validation
        validated_df = Weekly2025StatsSchema.validate(df)
        assert len(validated_df) == 1

    def test_duplicate_player_week_detection(self):
        """Test that duplicate player_id + week combinations are detected."""
        # This test should FAIL initially if uniqueness validation isn't implemented

        duplicate_data = [
            {
                'player_id': '123',
                'player_name': 'Test Player',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'games_played': 1
            },
            {
                'player_id': '123',  # Same player
                'player_name': 'Test Player',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,  # Same week - should be invalid
                'season': 2025,
                'games_played': 1
            }
        ]

        models = [Weekly2025Stats(**data) for data in duplicate_data]
        df = weekly_2025_stats_to_dataframe(models)

        # Should fail schema validation due to duplicates
        with pytest.raises(Exception):  # Pandera will raise schema validation error
            Weekly2025StatsSchema.validate(df)

    def test_historical_compatibility_enforcement(self):
        """Test that data format matches historical compatibility requirements."""
        # This test should FAIL initially if compatibility function isn't implemented

        test_data = [
            {
                'player_id': '123',
                'player_name': 'Test Player',
                'position': 'QB',
                'team_id': 'BUF',
                'week': 3,
                'season': 2025,
                'games_played': 1
            }
        ]

        models = [Weekly2025Stats(**test_data[0])]
        df = weekly_2025_stats_to_dataframe(models)

        # Apply historical compatibility
        compatible_df = ensure_historical_compatibility(df)

        # Should have correct column order
        assert list(compatible_df.columns) == HISTORICAL_COLUMN_ORDER

        # Should have correct data types
        for col, expected_dtype in HISTORICAL_DTYPES.items():
            if col in compatible_df.columns:
                actual_dtype = str(compatible_df[col].dtype)
                assert actual_dtype == expected_dtype or actual_dtype.startswith(expected_dtype.split('[')[0])

    def test_empty_dataframe_handling(self):
        """Test that empty DataFrames are handled correctly."""
        # This test should FAIL initially if empty DataFrame handling isn't implemented

        empty_df = weekly_2025_stats_to_dataframe([])

        # Should return valid empty DataFrame with correct schema
        assert isinstance(empty_df, pd.DataFrame)
        assert len(empty_df) == 0
        assert list(empty_df.columns) == HISTORICAL_COLUMN_ORDER

    def test_missing_optional_fields_handling(self):
        """Test that missing optional statistical fields are handled properly."""
        # This test should FAIL initially if optional field handling isn't implemented

        minimal_data = {
            'player_id': '123',
            'player_name': 'Test Player',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'games_played': 0  # Bye week - minimal stats
            # All other stats are None/missing
        }

        # Should create model successfully with minimal data
        model = Weekly2025Stats(**minimal_data)
        assert model.player_id == '123'
        assert model.games_played == 0
        assert model.passing_yards is None