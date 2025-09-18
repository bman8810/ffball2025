"""Unit tests for data model validation with Pandera schemas."""

import pytest
import pandas as pd
import pandera as pa
from datetime import datetime, date
from typing import Dict, Any

from src.models.team import teams_to_dataframe, TeamSchema
from src.models.player import players_to_dataframe, PlayerSchema
from src.models.game import games_to_dataframe, GameSchema
from src.models.player_statistics import player_statistics_to_dataframe, PlayerStatisticsSchema
from src.models.vegas_line import vegas_lines_to_dataframe, VegasLineSchema
from src.models.injury_report import injury_reports_to_dataframe, InjuryReportSchema, Severity, PracticeStatus, GameStatus
from src.models.weather import weather_conditions_to_dataframe, WeatherConditionSchema


class TestTeamValidation:
    """Test team data model validation."""

    def test_valid_team_data(self):
        """Test validation of valid team data."""
        valid_data = [
            {
                "team_id": "KC",
                "team_name": "Kansas City Chiefs",
                "conference": "AFC",
                "division": "West",
                "season": 2024
            },
            {
                "team_id": "BUF",
                "team_name": "Buffalo Bills",
                "conference": "AFC",
                "division": "East",
                "season": 2024
            }
        ]

        df = teams_to_dataframe(valid_data)
        validated_df = TeamSchema.validate(df)

        assert len(validated_df) == 2
        assert all(validated_df["team_id"].isin(["KC", "BUF"]))
        assert all(validated_df["conference"] == "AFC")

    def test_invalid_team_conference(self):
        """Test validation fails with invalid conference."""
        invalid_data = [
            {
                "team_id": "KC",
                "team_name": "Kansas City Chiefs",
                "conference": "INVALID",  # Invalid conference
                "division": "West",
                "season": 2024
            }
        ]

        df = teams_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            TeamSchema.validate(df)

    def test_missing_required_team_fields(self):
        """Test validation fails with missing required fields."""
        invalid_data = [
            {
                "team_id": "KC",
                # Missing team_name
                "conference": "AFC",
                "division": "West",
                "season": 2024
            }
        ]

        df = teams_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            TeamSchema.validate(df)

    def test_duplicate_team_ids(self):
        """Test validation fails with duplicate team IDs."""
        invalid_data = [
            {
                "team_id": "KC",
                "team_name": "Kansas City Chiefs",
                "conference": "AFC",
                "division": "West",
                "season": 2024
            },
            {
                "team_id": "KC",  # Duplicate team_id
                "team_name": "Another KC Team",
                "conference": "NFC",
                "division": "East",
                "season": 2024
            }
        ]

        df = teams_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            TeamSchema.validate(df)


class TestPlayerValidation:
    """Test player data model validation."""

    def test_valid_player_data(self):
        """Test validation of valid player data."""
        valid_data = [
            {
                "player_id": "player_123",
                "full_name": "Patrick Mahomes",
                "position": "QB",
                "position_group": "QB",
                "team_id": "KC",
                "season": 2024
            },
            {
                "player_id": "player_456",
                "full_name": "Travis Kelce",
                "position": "TE",
                "position_group": "TE",
                "team_id": "KC",
                "season": 2024
            }
        ]

        df = players_to_dataframe(valid_data)
        validated_df = PlayerSchema.validate(df)

        assert len(validated_df) == 2
        assert all(validated_df["team_id"] == "KC")
        assert validated_df["position_group"].tolist() == ["QB", "TE"]

    def test_invalid_position_group(self):
        """Test validation fails with invalid position group."""
        invalid_data = [
            {
                "player_id": "player_123",
                "full_name": "Test Player",
                "position": "QB",
                "position_group": "INVALID",  # Invalid position group
                "team_id": "KC",
                "season": 2024
            }
        ]

        df = players_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            PlayerSchema.validate(df)

    def test_duplicate_player_ids(self):
        """Test validation fails with duplicate player IDs."""
        invalid_data = [
            {
                "player_id": "player_123",
                "full_name": "Player One",
                "position": "QB",
                "position_group": "QB",
                "team_id": "KC",
                "season": 2024
            },
            {
                "player_id": "player_123",  # Duplicate player_id
                "full_name": "Player Two",
                "position": "RB",
                "position_group": "RB",
                "team_id": "BUF",
                "season": 2024
            }
        ]

        df = players_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            PlayerSchema.validate(df)


class TestGameValidation:
    """Test game data model validation."""

    def test_valid_game_data(self):
        """Test validation of valid game data."""
        valid_data = [
            {
                "game_id": "game_123",
                "home_team_id": "KC",
                "away_team_id": "BUF",
                "game_date": datetime(2024, 9, 15, 13, 0),
                "week": 1,
                "season": 2024
            }
        ]

        df = games_to_dataframe(valid_data)
        validated_df = GameSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["home_team_id"] == "KC"
        assert validated_df.iloc[0]["away_team_id"] == "BUF"
        assert validated_df.iloc[0]["week"] == 1

    def test_team_playing_itself(self):
        """Test validation fails when team plays itself."""
        invalid_data = [
            {
                "game_id": "game_123",
                "home_team_id": "KC",
                "away_team_id": "KC",  # Same as home_team_id
                "game_date": datetime(2024, 9, 15, 13, 0),
                "week": 1,
                "season": 2024
            }
        ]

        df = games_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            GameSchema.validate(df)

    def test_invalid_week(self):
        """Test validation fails with invalid week."""
        invalid_data = [
            {
                "game_id": "game_123",
                "home_team_id": "KC",
                "away_team_id": "BUF",
                "game_date": datetime(2024, 9, 15, 13, 0),
                "week": 25,  # Invalid week (>18)
                "season": 2024
            }
        ]

        df = games_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            GameSchema.validate(df)


class TestPlayerStatisticsValidation:
    """Test player statistics data model validation."""

    def test_valid_player_stats(self):
        """Test validation of valid player statistics."""
        valid_data = [
            {
                "player_id": "player_123",
                "week": 1,
                "season": 2024,
                "fantasy_points": 25.5,
                "passing_yards": 350,
                "passing_touchdowns": 3,
                "interceptions": 0,
                "rushing_yards": 15,
                "rushing_touchdowns": 0,
                "receiving_yards": 0,
                "receiving_touchdowns": 0,
                "receptions": 0,
                "targets": 0
            }
        ]

        df = player_statistics_to_dataframe(valid_data)
        validated_df = PlayerStatisticsSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["fantasy_points"] == 25.5
        assert validated_df.iloc[0]["passing_touchdowns"] == 3

    def test_negative_fantasy_points(self):
        """Test validation allows negative fantasy points."""
        valid_data = [
            {
                "player_id": "player_123",
                "week": 1,
                "season": 2024,
                "fantasy_points": -2.0,  # Negative is allowed
                "passing_yards": 0,
                "passing_touchdowns": 0,
                "interceptions": 3,  # Lots of picks = negative points
                "rushing_yards": 0,
                "rushing_touchdowns": 0,
                "receiving_yards": 0,
                "receiving_touchdowns": 0,
                "receptions": 0,
                "targets": 0
            }
        ]

        df = player_statistics_to_dataframe(valid_data)
        validated_df = PlayerStatisticsSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["fantasy_points"] == -2.0

    def test_invalid_week_stats(self):
        """Test validation fails with invalid week in stats."""
        invalid_data = [
            {
                "player_id": "player_123",
                "week": 0,  # Invalid week
                "season": 2024,
                "fantasy_points": 25.5,
                "passing_yards": 350,
                "passing_touchdowns": 3,
                "interceptions": 0,
                "rushing_yards": 15,
                "rushing_touchdowns": 0,
                "receiving_yards": 0,
                "receiving_touchdowns": 0,
                "receptions": 0,
                "targets": 0
            }
        ]

        df = player_statistics_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            PlayerStatisticsSchema.validate(df)


class TestVegasLineValidation:
    """Test Vegas line data model validation."""

    def test_valid_vegas_lines(self):
        """Test validation of valid Vegas lines."""
        valid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "market_type": "spreads",
                "line_value": -3.5,
                "american_odds": -110,
                "decimal_odds": 1.91,
                "implied_probability": 52.4,
                "timestamp": datetime.now(),
                "season": 2024,
                "week": 1
            }
        ]

        df = vegas_lines_to_dataframe(valid_data)
        validated_df = VegasLineSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["market_type"] == "spreads"
        assert validated_df.iloc[0]["american_odds"] == -110

    def test_invalid_market_type(self):
        """Test validation fails with invalid market type."""
        invalid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "market_type": "invalid_market",  # Invalid market type
                "line_value": -3.5,
                "american_odds": -110,
                "decimal_odds": 1.91,
                "implied_probability": 52.4,
                "timestamp": datetime.now(),
                "season": 2024,
                "week": 1
            }
        ]

        df = vegas_lines_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            VegasLineSchema.validate(df)

    def test_invalid_probability_range(self):
        """Test validation fails with invalid probability range."""
        invalid_data = [
            {
                "line_id": "line_123",
                "game_id": "game_123",
                "sportsbook": "DraftKings",
                "market_type": "spreads",
                "line_value": -3.5,
                "american_odds": -110,
                "decimal_odds": 1.91,
                "implied_probability": 150.0,  # Invalid probability > 100
                "timestamp": datetime.now(),
                "season": 2024,
                "week": 1
            }
        ]

        df = vegas_lines_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            VegasLineSchema.validate(df)


class TestInjuryReportValidation:
    """Test injury report data model validation."""

    def test_valid_injury_report(self):
        """Test validation of valid injury report."""
        valid_data = [
            {
                "report_id": "injury_123",
                "player_id": "player_123",
                "report_date": date(2024, 9, 15),
                "injury_type": "knee",
                "injury_detail": "sprained MCL",
                "practice_status": PracticeStatus.LIMITED,
                "game_status": GameStatus.QUESTIONABLE,
                "week": 1,
                "season": 2024,
                "severity": Severity.MODERATE,
                "source": "official"
            }
        ]

        df = injury_reports_to_dataframe(valid_data)
        validated_df = InjuryReportSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["severity"] == "moderate"
        assert validated_df.iloc[0]["practice_status"] == "limited"

    def test_invalid_severity(self):
        """Test validation fails with invalid severity."""
        invalid_data = [
            {
                "report_id": "injury_123",
                "player_id": "player_123",
                "report_date": date(2024, 9, 15),
                "injury_type": "knee",
                "injury_detail": "sprained MCL",
                "practice_status": PracticeStatus.LIMITED,
                "game_status": GameStatus.QUESTIONABLE,
                "week": 1,
                "season": 2024,
                "severity": "invalid_severity",  # Invalid severity
                "source": "official"
            }
        ]

        df = injury_reports_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            InjuryReportSchema.validate(df)

    def test_all_injury_enum_values(self):
        """Test all valid enum values for injury report."""
        valid_data = []

        # Test all severity levels
        for i, severity in enumerate([Severity.MINOR, Severity.MODERATE, Severity.MAJOR]):
            valid_data.append({
                "report_id": f"injury_{i}",
                "player_id": f"player_{i}",
                "report_date": date(2024, 9, 15),
                "injury_type": "test",
                "injury_detail": "test injury",
                "practice_status": PracticeStatus.FULL,
                "game_status": GameStatus.PROBABLE,
                "week": 1,
                "season": 2024,
                "severity": severity,
                "source": "official"
            })

        df = injury_reports_to_dataframe(valid_data)
        validated_df = InjuryReportSchema.validate(df)

        assert len(validated_df) == 3
        assert set(validated_df["severity"]) == {"minor", "moderate", "major"}


class TestWeatherConditionValidation:
    """Test weather condition data model validation."""

    def test_valid_weather_conditions(self):
        """Test validation of valid weather conditions."""
        valid_data = [
            {
                "weather_id": "weather_123",
                "game_id": "game_123",
                "stadium_location": "KC",
                "game_time": datetime(2024, 9, 15, 13, 0),
                "temperature_f": 72,
                "humidity_pct": 65,
                "wind_speed_mph": 8,
                "wind_direction": "NW",
                "precipitation_type": "none",
                "precipitation_chance": 10,
                "visibility_miles": 10,
                "conditions": "clear",
                "week": 1,
                "season": 2024
            }
        ]

        df = weather_conditions_to_dataframe(valid_data)
        validated_df = WeatherConditionSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["temperature_f"] == 72
        assert validated_df.iloc[0]["conditions"] == "clear"

    def test_extreme_temperature_values(self):
        """Test validation with extreme but valid temperature values."""
        valid_data = [
            {
                "weather_id": "weather_cold",
                "game_id": "game_123",
                "stadium_location": "GB",
                "game_time": datetime(2024, 12, 15, 13, 0),
                "temperature_f": -10,  # Very cold but valid
                "humidity_pct": 80,
                "wind_speed_mph": 25,
                "wind_direction": "N",
                "precipitation_type": "snow",
                "precipitation_chance": 90,
                "visibility_miles": 2,
                "conditions": "snowy",
                "week": 15,
                "season": 2024
            },
            {
                "weather_id": "weather_hot",
                "game_id": "game_456",
                "stadium_location": "MIA",
                "game_time": datetime(2024, 9, 15, 13, 0),
                "temperature_f": 95,  # Very hot but valid
                "humidity_pct": 95,
                "wind_speed_mph": 5,
                "wind_direction": "SE",
                "precipitation_type": "none",
                "precipitation_chance": 5,
                "visibility_miles": 10,
                "conditions": "clear",
                "week": 1,
                "season": 2024
            }
        ]

        df = weather_conditions_to_dataframe(valid_data)
        validated_df = WeatherConditionSchema.validate(df)

        assert len(validated_df) == 2
        assert validated_df["temperature_f"].min() == -10
        assert validated_df["temperature_f"].max() == 95

    def test_invalid_humidity_percentage(self):
        """Test validation fails with invalid humidity percentage."""
        invalid_data = [
            {
                "weather_id": "weather_123",
                "game_id": "game_123",
                "stadium_location": "KC",
                "game_time": datetime(2024, 9, 15, 13, 0),
                "temperature_f": 72,
                "humidity_pct": 150,  # Invalid humidity > 100%
                "wind_speed_mph": 8,
                "wind_direction": "NW",
                "precipitation_type": "none",
                "precipitation_chance": 10,
                "visibility_miles": 10,
                "conditions": "clear",
                "week": 1,
                "season": 2024
            }
        ]

        df = weather_conditions_to_dataframe(invalid_data)

        with pytest.raises(pa.errors.SchemaError):
            WeatherConditionSchema.validate(df)


class TestCrossModelValidation:
    """Test validation scenarios involving multiple models."""

    def test_player_stats_without_player(self):
        """Test that we can validate stats independently of players."""
        # This tests that our schemas are designed to be independently validatable
        stats_data = [
            {
                "player_id": "nonexistent_player",  # This player doesn't exist in our player data
                "week": 1,
                "season": 2024,
                "fantasy_points": 15.5,
                "passing_yards": 0,
                "passing_touchdowns": 0,
                "interceptions": 0,
                "rushing_yards": 75,
                "rushing_touchdowns": 1,
                "receiving_yards": 0,
                "receiving_touchdowns": 0,
                "receptions": 0,
                "targets": 0
            }
        ]

        df = player_statistics_to_dataframe(stats_data)
        validated_df = PlayerStatisticsSchema.validate(df)

        # Schema validation should pass even though the player doesn't exist
        # (referential integrity is handled at a higher level)
        assert len(validated_df) == 1
        assert validated_df.iloc[0]["player_id"] == "nonexistent_player"

    def test_empty_dataframe_validation(self):
        """Test that empty DataFrames are handled correctly."""
        # Test empty team DataFrame
        empty_teams_df = teams_to_dataframe([])
        validated_teams = TeamSchema.validate(empty_teams_df)
        assert len(validated_teams) == 0

        # Test empty player DataFrame
        empty_players_df = players_to_dataframe([])
        validated_players = PlayerSchema.validate(empty_players_df)
        assert len(validated_players) == 0

        # Test empty stats DataFrame
        empty_stats_df = player_statistics_to_dataframe([])
        validated_stats = PlayerStatisticsSchema.validate(empty_stats_df)
        assert len(validated_stats) == 0

    def test_schema_column_order_independence(self):
        """Test that column order doesn't affect validation."""
        # Create data with columns in different order
        team_data = {
            "season": [2024],
            "division": ["West"],
            "team_name": ["Kansas City Chiefs"],
            "conference": ["AFC"],
            "team_id": ["KC"]
        }

        df = pd.DataFrame(team_data)
        validated_df = TeamSchema.validate(df)

        assert len(validated_df) == 1
        assert validated_df.iloc[0]["team_id"] == "KC"


if __name__ == "__main__":
    pytest.main([__file__])