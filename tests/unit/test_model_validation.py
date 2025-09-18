"""Unit tests for data model validation with Pandera schemas."""

import pytest
import pandas as pd
import pandera as pa
from datetime import datetime, date
from typing import Dict, Any

from src.models.team import teams_to_dataframe, TeamSchema, validate_teams_data
from src.models.player import players_to_dataframe, PlayerSchema, validate_players_data
from src.models.game import games_to_dataframe, GameSchema, validate_games_data
from src.models.player_statistics import player_statistics_to_dataframe, PlayerStatisticsSchema, validate_player_statistics_data
from src.models.vegas_line import vegas_lines_to_dataframe, VegasLineSchema, validate_vegas_lines_data
from src.models.injury_report import injury_reports_to_dataframe, InjuryReportSchema, validate_injury_reports_data, Severity, PracticeStatus, GameStatus, Source
from src.models.weather_condition import weather_conditions_to_dataframe, WeatherConditionSchema, validate_weather_conditions_data


class TestTeamValidation:
    """Test team data model validation."""

    def test_valid_team_data(self):
        """Test validation of valid team data."""
        valid_data = [
            {
                "team_id": "KC",
                "full_name": "Kansas City Chiefs",
                "short_name": "Chiefs",
                "conference": "AFC",
                "division": "West",
                "city": "Kansas City",
                "stadium": "Arrowhead Stadium",
                "bye_week": 6,
                "founded_year": 1960
            },
            {
                "team_id": "BUF",
                "full_name": "Buffalo Bills",
                "short_name": "Bills",
                "conference": "AFC",
                "division": "East",
                "city": "Buffalo",
                "stadium": "Highmark Stadium",
                "bye_week": 12,
                "founded_year": 1960
            }
        ]

        validated_df = validate_teams_data(valid_data)

        assert len(validated_df) == 2
        assert all(validated_df["team_id"].isin(["KC", "BUF"]))
        assert all(validated_df["conference"] == "AFC")

    def test_invalid_team_conference(self):
        """Test validation fails with invalid conference."""
        invalid_data = [
            {
                "team_id": "KC",
                "full_name": "Kansas City Chiefs",
                "short_name": "Chiefs",
                "conference": "INVALID",  # Invalid conference
                "division": "West",
                "city": "Kansas City",
                "stadium": "Arrowhead Stadium",
                "bye_week": 6
            }
        ]

        with pytest.raises(ValueError):  # Pydantic validation error
            validate_teams_data(invalid_data)

    def test_missing_required_team_fields(self):
        """Test validation fails with missing required fields."""
        invalid_data = [
            {
                "team_id": "KC",
                # Missing full_name (required field)
                "conference": "AFC",
                "division": "West",
                "city": "Kansas City",
                "stadium": "Arrowhead Stadium",
                "bye_week": 6,
                "founded_year": 1960
            }
        ]

        with pytest.raises(ValueError):
            validate_teams_data(invalid_data)

    def test_duplicate_team_ids(self):
        """Test validation fails with duplicate team IDs."""
        invalid_data = [
            {
                "team_id": "KC",
                "full_name": "Kansas City Chiefs",
                "short_name": "Chiefs",
                "conference": "AFC",
                "division": "West",
                "city": "Kansas City",
                "stadium": "Arrowhead Stadium",
                "bye_week": 6,
                "founded_year": 1960
            },
            {
                "team_id": "KC",  # Duplicate team_id
                "full_name": "Another KC Team",
                "short_name": "Other",
                "conference": "NFC",
                "division": "East",
                "city": "Other City",
                "stadium": "Other Stadium",
                "bye_week": 8,
                "founded_year": 1950
            }
        ]

        # Pydantic validates individual models, Pandera validates DataFrame uniqueness
        df = validate_teams_data(invalid_data)
        with pytest.raises(pa.errors.SchemaError):
            from src.models.team import TeamSchema
            TeamSchema.validate(df)


class TestPlayerValidation:
    """Test player data model validation."""

    def test_valid_player_data(self):
        """Test validation of valid player data."""
        valid_data = [
            {
                "player_id": "player_123",
                "full_name": "Patrick Mahomes",
                "first_name": "Patrick",
                "last_name": "Mahomes",
                "position": "QB",
                "position_group": "QB",
                "team_id": "KC",
                "status": "Active",
                "updated_at": datetime(2024, 9, 15, 12, 0),
                "jersey_number": 15
            },
            {
                "player_id": "player_456",
                "full_name": "Travis Kelce",
                "first_name": "Travis",
                "last_name": "Kelce",
                "position": "TE",
                "position_group": "TE",
                "team_id": "KC",
                "status": "Active",
                "updated_at": datetime(2024, 9, 15, 12, 0),
                "jersey_number": 87
            }
        ]

        validated_df = validate_players_data(valid_data)

        assert len(validated_df) == 2
        assert all(validated_df["team_id"] == "KC")
        assert set(validated_df["position"]) == {"QB", "TE"}

    def test_invalid_position(self):
        """Test validation fails with invalid position."""
        invalid_data = [
            {
                "player_id": "player_123",
                "full_name": "Test Player",
                "first_name": "Test",
                "last_name": "Player",
                "position": "INVALID",  # Invalid position
                "position_group": "QB",
                "team_id": "KC",
                "status": "Active",
                "updated_at": datetime(2024, 9, 15, 12, 0),
                "jersey_number": 99
            }
        ]

        with pytest.raises(ValueError):
            validate_players_data(invalid_data)

    def test_duplicate_player_ids(self):
        """Test validation fails with duplicate player IDs."""
        invalid_data = [
            {
                "player_id": "player_123",
                "full_name": "Player One",
                "first_name": "Player",
                "last_name": "One",
                "position": "QB",
                "position_group": "QB",
                "team_id": "KC",
                "status": "Active",
                "updated_at": datetime(2024, 9, 15, 12, 0),
                "jersey_number": 15
            },
            {
                "player_id": "player_123",  # Duplicate player_id
                "full_name": "Player Two",
                "first_name": "Player",
                "last_name": "Two",
                "position": "RB",
                "position_group": "RB",
                "team_id": "BUF",
                "status": "Active",
                "updated_at": datetime(2024, 9, 15, 12, 0),
                "jersey_number": 24
            }
        ]

        # Pydantic validates individual models, Pandera validates DataFrame uniqueness
        df = validate_players_data(invalid_data)
        with pytest.raises(pa.errors.SchemaError):
            PlayerSchema.validate(df)


class TestGameValidation:
    """Test game data model validation."""

    def test_valid_game_data(self):
        """Test validation of valid game data."""
        valid_data = [
            {
                "game_id": "2024_1_BUF_KC",
                "season": 2024,
                "week": 1,
                "game_date": date(2024, 9, 15),
                "home_team_id": "KC",
                "away_team_id": "BUF",
                "game_status": "Scheduled",
                "stadium": "Arrowhead Stadium"
            }
        ]

        validated_df = validate_games_data(valid_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["home_team_id"] == "KC"
        assert validated_df.iloc[0]["away_team_id"] == "BUF"
        assert validated_df.iloc[0]["week"] == 1

    def test_team_playing_itself(self):
        """Test validation fails when team plays itself."""
        invalid_data = [
            {
                "game_id": "2024_1_KC_KC",
                "season": 2024,
                "week": 1,
                "game_date": date(2024, 9, 15),
                "home_team_id": "KC",
                "away_team_id": "KC",  # Same as home_team_id
                "game_status": "Scheduled",
                "stadium": "Arrowhead Stadium"
            }
        ]

        with pytest.raises(ValueError):
            validate_games_data(invalid_data)

    def test_invalid_week(self):
        """Test validation fails with invalid week."""
        invalid_data = [
            {
                "game_id": "2024_25_BUF_KC",
                "season": 2024,
                "week": 25,  # Invalid week (>22)
                "game_date": date(2024, 9, 15),
                "home_team_id": "KC",
                "away_team_id": "BUF",
                "game_status": "Scheduled",
                "stadium": "Arrowhead Stadium"
            }
        ]

        with pytest.raises(ValueError):
            validate_games_data(invalid_data)


class TestPlayerStatisticsValidation:
    """Test player statistics data model validation."""

    def test_valid_player_stats(self):
        """Test validation of valid player statistics."""
        valid_data = [
            {
                "stat_id": "stat_123",
                "player_id": "player_123",
                "game_id": "game_123",
                "week": 1,
                "season": 2024,
                "position": "QB",
                "team_id": "KC",
                "fantasy_points_ppr": 25.5,
                "passing_yards": 350,
                "passing_touchdowns": 3,
                "interceptions": 0,
                "rushing_yards": 15,
                "rushing_touchdowns": 0
            }
        ]

        validated_df = validate_player_statistics_data(valid_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["fantasy_points_ppr"] == 25.5
        assert validated_df.iloc[0]["passing_touchdowns"] == 3

    def test_negative_fantasy_points_rejected(self):
        """Test validation rejects negative fantasy points."""
        invalid_data = [
            {
                "stat_id": "stat_456",
                "player_id": "player_123",
                "game_id": "game_123",
                "week": 1,
                "season": 2024,
                "position": "QB",
                "team_id": "KC",
                "fantasy_points_standard": -2.0,  # Negative should be rejected
                "passing_yards": 150,
                "passing_touchdowns": 0,
                "interceptions": 3
            }
        ]

        with pytest.raises(ValueError):
            validate_player_statistics_data(invalid_data)

    def test_invalid_week_stats(self):
        """Test validation fails with invalid week in stats."""
        invalid_data = [
            {
                "stat_id": "stat_789",
                "player_id": "player_123",
                "game_id": "game_123",
                "week": 0,  # Invalid week
                "season": 2024,
                "position": "QB",
                "team_id": "KC",
                "fantasy_points_ppr": 25.5,
                "passing_yards": 350,
                "passing_touchdowns": 3,
                "interceptions": 0
            }
        ]

        with pytest.raises(ValueError):
            validate_player_statistics_data(invalid_data)


class TestVegasLineValidation:
    """Test Vegas line data model validation."""

    def test_valid_vegas_lines(self):
        """Test validation of valid Vegas lines."""
        valid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "line_type": "spread",
                "home_line": -3.5,
                "away_line": 3.5,
                "home_odds": -110,
                "away_odds": -110,
                "timestamp": datetime.now(),
                "is_live": False
            }
        ]

        validated_df = validate_vegas_lines_data(valid_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["line_type"] == "spread"
        assert validated_df.iloc[0]["home_odds"] == -110

    def test_invalid_line_type(self):
        """Test validation fails with invalid line type."""
        invalid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "line_type": "invalid_type",  # Invalid line type
                "home_line": -3.5,
                "away_line": 3.5,
                "home_odds": -110,
                "away_odds": -110,
                "timestamp": datetime.now(),
                "is_live": False
            }
        ]

        with pytest.raises(ValueError):
            validate_vegas_lines_data(invalid_data)

    def test_invalid_spread_consistency(self):
        """Test validation fails with inconsistent spread lines."""
        invalid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "line_type": "spread",
                "home_line": -3.5,
                "away_line": 4.0,  # Should be +3.5, not +4.0
                "home_odds": -110,
                "away_odds": -110,
                "timestamp": datetime.now(),
                "is_live": False
            }
        ]

        with pytest.raises(ValueError):
            validate_vegas_lines_data(invalid_data)


class TestInjuryReportValidation:
    """Test injury report data model validation."""

    def test_valid_injury_report(self):
        """Test validation of valid injury report."""
        valid_data = [
            {
                "report_id": "injury_123",
                "player_id": "player_123",
                "report_date": date(2024, 9, 15),
                "injury_type": "Knee",
                "injury_detail": "Sprained MCL",
                "practice_status": PracticeStatus.LIMITED,
                "game_status": GameStatus.QUESTIONABLE,
                "week": 1,
                "season": 2024,
                "severity": Severity.MODERATE,
                "source": Source.NFL
            }
        ]

        validated_df = validate_injury_reports_data(valid_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["severity"] == "Moderate"
        assert validated_df.iloc[0]["practice_status"] == "Limited"

    def test_invalid_severity(self):
        """Test validation fails with invalid severity."""
        invalid_data = [
            {
                "report_id": "injury_123",
                "player_id": "player_123",
                "report_date": date(2024, 9, 15),
                "injury_type": "Knee",
                "injury_detail": "Sprained MCL",
                "practice_status": PracticeStatus.LIMITED,
                "game_status": GameStatus.QUESTIONABLE,
                "week": 1,
                "season": 2024,
                "severity": "invalid_severity",  # Invalid severity
                "source": Source.NFL
            }
        ]

        with pytest.raises(ValueError):
            validate_injury_reports_data(invalid_data)

    def test_all_injury_enum_values(self):
        """Test all valid enum values for injury report."""
        valid_data = []

        # Test all severity levels
        for i, severity in enumerate([Severity.MINOR, Severity.MODERATE, Severity.MAJOR]):
            valid_data.append({
                "report_id": f"injury_{i}",
                "player_id": f"player_{i}",
                "report_date": date(2024, 9, 15),
                "injury_type": "Test",
                "injury_detail": "Test injury",
                "practice_status": PracticeStatus.FULL,
                "game_status": GameStatus.PROBABLE,
                "week": 1,
                "season": 2024,
                "severity": severity,
                "source": Source.NFL
            })

        validated_df = validate_injury_reports_data(valid_data)

        assert len(validated_df) == 3
        assert set(validated_df["severity"]) == {"Minor", "Moderate", "Major"}


class TestWeatherConditionValidation:
    """Test weather condition data model validation."""

    def test_valid_weather_conditions(self):
        """Test validation of valid weather conditions."""
        valid_data = [
            {
                "weather_id": "weather_123",
                "game_id": "game_123",
                "temperature": 72,
                "feels_like": 75,
                "humidity": 65,
                "wind_speed": 8,
                "wind_direction": "NW",
                "precipitation_type": "None",
                "precipitation_chance": 10,
                "visibility": 10,
                "weather_description": "Clear skies",
                "is_dome": False,
                "forecast_time": datetime(2024, 9, 15, 13, 0)
            }
        ]

        validated_df = validate_weather_conditions_data(valid_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["temperature"] == 72
        assert validated_df.iloc[0]["weather_description"] == "Clear skies"

    def test_extreme_temperature_values(self):
        """Test validation with extreme but valid temperature values."""
        valid_data = [
            {
                "weather_id": "weather_cold",
                "game_id": "game_123",
                "temperature": -10,  # Very cold but valid
                "feels_like": -15,
                "humidity": 80,
                "wind_speed": 25,
                "wind_direction": "N",
                "precipitation_type": "Snow",
                "precipitation_chance": 90,
                "visibility": 2,
                "weather_description": "Heavy snow",
                "is_dome": False,
                "forecast_time": datetime(2024, 12, 15, 13, 0)
            },
            {
                "weather_id": "weather_hot",
                "game_id": "game_456",
                "temperature": 95,  # Very hot but valid
                "feels_like": 105,
                "humidity": 95,
                "wind_speed": 5,
                "wind_direction": "SE",
                "precipitation_type": "None",
                "precipitation_chance": 5,
                "visibility": 10,
                "weather_description": "Clear and hot",
                "is_dome": False,
                "forecast_time": datetime(2024, 9, 15, 13, 0)
            }
        ]

        validated_df = validate_weather_conditions_data(valid_data)

        assert len(validated_df) == 2
        assert validated_df["temperature"].min() == -10
        assert validated_df["temperature"].max() == 95

    def test_invalid_humidity_percentage(self):
        """Test validation fails with invalid humidity percentage."""
        invalid_data = [
            {
                "weather_id": "weather_123",
                "game_id": "game_123",
                "temperature": 72,
                "feels_like": 75,
                "humidity": 150,  # Invalid humidity > 100%
                "wind_speed": 8,
                "wind_direction": "NW",
                "precipitation_type": "None",
                "precipitation_chance": 10,
                "visibility": 10,
                "weather_description": "Clear skies",
                "is_dome": False,
                "forecast_time": datetime(2024, 9, 15, 13, 0)
            }
        ]

        with pytest.raises(ValueError):
            validate_weather_conditions_data(invalid_data)


class TestCrossModelValidation:
    """Test validation scenarios involving multiple models."""

    def test_player_stats_without_player(self):
        """Test that we can validate stats independently of players."""
        # This tests that our schemas are designed to be independently validatable
        stats_data = [
            {
                "stat_id": "stat_orphan",
                "player_id": "nonexistent_player",  # This player doesn't exist in our player data
                "game_id": "game_123",
                "week": 1,
                "season": 2024,
                "position": "RB",
                "team_id": "KC",
                "fantasy_points_ppr": 15.5,
                "rushing_yards": 75,
                "rushing_touchdowns": 1
            }
        ]

        validated_df = validate_player_statistics_data(stats_data)

        # Schema validation should pass even though the player doesn't exist
        # (referential integrity is handled at a higher level)
        assert len(validated_df) == 1
        assert validated_df.iloc[0]["player_id"] == "nonexistent_player"

    def test_empty_dataframe_validation(self):
        """Test that empty DataFrames are handled correctly."""
        # Test empty team DataFrame
        validated_teams = validate_teams_data([])
        assert len(validated_teams) == 0

        # Test empty player DataFrame
        validated_players = validate_players_data([])
        assert len(validated_players) == 0

        # Test empty stats DataFrame
        validated_stats = validate_player_statistics_data([])
        assert len(validated_stats) == 0

    def test_schema_column_order_independence(self):
        """Test that column order doesn't affect validation."""
        # Create data with columns in different order
        team_data = [
            {
                "founded_year": 1960,
                "division": "West",
                "full_name": "Kansas City Chiefs",
                "short_name": "Chiefs",
                "conference": "AFC",
                "team_id": "KC",
                "city": "Kansas City",
                "stadium": "Arrowhead Stadium",
                "bye_week": 6
            }
        ]

        validated_df = validate_teams_data(team_data)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["team_id"] == "KC"


if __name__ == "__main__":
    pytest.main([__file__])