"""End-to-end integration tests for complete NFL data pipeline."""

import pytest
import pandas as pd
from unittest.mock import Mock, patch
from dagster import materialize, build_asset_context

from src.assets.teams_asset import nfl_teams_asset, teams_validation_summary
from src.assets.rosters_asset import current_rosters_asset, roster_validation_summary
from src.assets.schedule_asset import weekly_schedule_asset, schedule_validation_summary
from src.services.data_source_factory import get_primary_data_client


class TestE2EDataFlow:
    """Test complete data flow from teams -> rosters -> schedule with validation."""

    @pytest.fixture
    def mock_teams_data(self):
        """Mock valid NFL teams data."""
        return pd.DataFrame({
            "team_id": ["BUF", "MIA", "NE", "NYJ", "BAL", "CIN", "CLE", "PIT"],
            "team_name": ["Bills", "Dolphins", "Patriots", "Jets", "Ravens", "Bengals", "Browns", "Steelers"],
            "city": ["Buffalo", "Miami", "Foxborough", "East Rutherford", "Baltimore", "Cincinnati", "Cleveland", "Pittsburgh"],
            "conference": ["AFC", "AFC", "AFC", "AFC", "AFC", "AFC", "AFC", "AFC"],
            "division": ["East", "East", "East", "East", "North", "North", "North", "North"],
            "stadium": ["Highmark Stadium", "Hard Rock Stadium", "Gillette Stadium", "MetLife Stadium",
                       "M&T Bank Stadium", "Paycor Stadium", "FirstEnergy Stadium", "Acrisure Stadium"],
            "bye_week": [12, 6, 14, 11, 14, 12, 5, 9]
        })

    @pytest.fixture
    def mock_players_data(self):
        """Mock valid NFL players data."""
        return pd.DataFrame({
            "player_id": [f"player_{i}" for i in range(1, 25)],
            "player_name": [f"Player {i}" for i in range(1, 25)],
            "team_id": ["BUF"] * 3 + ["MIA"] * 3 + ["NE"] * 3 + ["NYJ"] * 3 +
                      ["BAL"] * 3 + ["CIN"] * 3 + ["CLE"] * 3 + ["PIT"] * 3,
            "position": ["QB", "RB", "WR"] * 8,
            "position_group": ["QB", "RB", "WR"] * 8,
            "jersey_number": list(range(1, 25)),
            "years_exp": [3] * 24,
            "college": ["University"] * 24,
            "height": ["6-0"] * 24,
            "weight": [200] * 24,
            "birth_date": ["1995-01-01"] * 24,
            "rookie_year": [2020] * 24
        })

    @pytest.fixture
    def mock_schedule_data(self):
        """Mock valid NFL schedule data."""
        return pd.DataFrame({
            "game_id": [f"2024_week1_game_{i}" for i in range(1, 5)],
            "season": [2024] * 4,
            "week": [1] * 4,
            "game_date": pd.to_datetime([
                "2024-09-08 13:00:00", "2024-09-08 13:00:00",
                "2024-09-08 16:25:00", "2024-09-09 20:20:00"
            ]),
            "home_team_id": ["BUF", "CIN", "MIA", "BAL"],
            "away_team_id": ["NYJ", "NE", "CLE", "PIT"],
            "week_type": ["REG"] * 4,
            "season_type": ["REG"] * 4
        })

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.rosters_asset.get_primary_data_client')
    @patch('src.assets.schedule_asset.get_primary_data_client')
    def test_complete_data_flow_success(self, mock_schedule_client, mock_rosters_client,
                                      mock_teams_client, mock_teams_data,
                                      mock_players_data, mock_schedule_data):
        """Test successful end-to-end data flow from teams through rosters to schedule."""
        # Setup mock clients
        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_rosters_client_instance = Mock()
        mock_rosters_client_instance.get_players.return_value = mock_players_data
        mock_rosters_client.return_value = mock_rosters_client_instance

        mock_schedule_client_instance = Mock()
        mock_schedule_client_instance.get_schedule.return_value = mock_schedule_data
        mock_schedule_client.return_value = mock_schedule_client_instance

        # Step 1: Materialize teams asset
        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)

        # Validate teams data
        assert len(teams_df) == 8
        assert set(teams_df["team_id"]) == {"BUF", "MIA", "NE", "NYJ", "BAL", "CIN", "CLE", "PIT"}
        assert teams_df["conference"].unique().tolist() == ["AFC"]

        # Step 2: Materialize teams validation
        teams_validation = teams_validation_summary(teams_context, teams_df)
        assert teams_validation["total_teams"] == 8
        assert teams_validation["conferences"]["AFC"] == 8
        assert teams_validation["data_quality"]["no_duplicates"] is True
        # With only 8 teams and AFC only, overall validation should fail
        assert teams_validation["overall_valid"] is False

        # Step 3: Materialize rosters asset (depends on teams)
        rosters_context = build_asset_context()
        rosters_df = current_rosters_asset(rosters_context, teams_df)

        # Validate rosters data
        assert len(rosters_df) == 24  # 3 players per team * 8 teams
        assert set(rosters_df["team_id"]) <= set(teams_df["team_id"])  # All players on valid teams
        assert set(rosters_df["position_group"]) == {"QB", "RB", "WR"}

        # Step 4: Materialize roster validation
        roster_validation = roster_validation_summary(rosters_context, rosters_df, teams_df)
        assert roster_validation["total_players"] == 24
        assert roster_validation["teams_with_players"] == 8
        assert roster_validation["team_coverage_percentage"] == 100.0
        # With only 8 teams (instead of 32), validation should fail
        assert roster_validation["overall_valid"] is False

        # Step 5: Materialize schedule asset (depends on teams)
        schedule_context = build_asset_context(partition_key="2024-09-08")
        schedule_df = weekly_schedule_asset(schedule_context, teams_df)

        # Validate schedule data
        assert len(schedule_df) == 4
        assert set(schedule_df["home_team_id"]) <= set(teams_df["team_id"])
        assert set(schedule_df["away_team_id"]) <= set(teams_df["team_id"])
        assert schedule_df["season"].unique().tolist() == [2024]

        # Step 6: Materialize schedule validation
        schedule_validation = schedule_validation_summary(schedule_context, schedule_df, teams_df)
        assert schedule_validation["total_games"] == 4
        assert schedule_validation["teams_playing"] == 8  # All teams playing
        assert schedule_validation["bye_week_count"] == 0
        assert schedule_validation["data_quality"]["no_duplicate_games"] is True

        # Verify data consistency across assets
        teams_in_rosters = set(rosters_df["team_id"])
        teams_in_schedule = set(schedule_df["home_team_id"]) | set(schedule_df["away_team_id"])
        teams_in_teams_asset = set(teams_df["team_id"])

        assert teams_in_rosters <= teams_in_teams_asset, "All roster teams should be in teams asset"
        assert teams_in_schedule <= teams_in_teams_asset, "All schedule teams should be in teams asset"

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.rosters_asset.get_primary_data_client')
    def test_data_flow_with_missing_team_in_rosters(self, mock_rosters_client,
                                                   mock_teams_client, mock_teams_data,
                                                   mock_players_data, mock_schedule_data):
        """Test data flow resilience when some teams have no players."""
        # Remove players for one team
        filtered_players = mock_players_data[mock_players_data["team_id"] != "PIT"].copy()

        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_rosters_client_instance = Mock()
        mock_rosters_client_instance.get_players.return_value = filtered_players
        mock_rosters_client.return_value = mock_rosters_client_instance

        # Materialize assets
        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)

        rosters_context = build_asset_context()
        rosters_df = current_rosters_asset(rosters_context, teams_df)

        # Validate roster data handles missing team
        roster_validation = roster_validation_summary(rosters_context, rosters_df, teams_df)
        assert roster_validation["teams_with_players"] == 7  # PIT missing
        assert roster_validation["team_coverage_percentage"] == 87.5  # 7/8 * 100
        assert "PIT" in roster_validation["teams_without_players"]

        # Validation should fail due to incomplete coverage
        assert roster_validation["overall_valid"] is False

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.schedule_asset.get_primary_data_client')
    def test_data_flow_with_invalid_team_references(self, mock_schedule_client,
                                                   mock_teams_client, mock_teams_data,
                                                   mock_schedule_data):
        """Test data flow when schedule references teams not in teams asset."""
        # Add invalid team to schedule
        invalid_schedule = mock_schedule_data.copy()
        invalid_schedule.loc[0, "away_team_id"] = "INVALID"

        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_schedule_client_instance = Mock()
        mock_schedule_client_instance.get_schedule.return_value = invalid_schedule
        mock_schedule_client.return_value = mock_schedule_client_instance

        # Materialize assets
        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)

        schedule_context = build_asset_context(partition_key="2024-09-08")
        schedule_df = weekly_schedule_asset(schedule_context, teams_df)

        # Schedule asset should filter out invalid team references
        assert len(schedule_df) == 3  # One game filtered out
        assert "INVALID" not in schedule_df["away_team_id"].values
        assert "INVALID" not in schedule_df["home_team_id"].values

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.rosters_asset.get_primary_data_client')
    def test_data_flow_error_handling(self, mock_rosters_client, mock_teams_client, mock_teams_data):
        """Test error handling in data flow when API calls fail."""
        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_rosters_client_instance = Mock()
        mock_rosters_client_instance.get_players.side_effect = Exception("API Error")
        mock_rosters_client.return_value = mock_rosters_client_instance

        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)

        # Rosters asset should fail gracefully
        rosters_context = build_asset_context()
        with pytest.raises(Exception, match="API Error"):
            current_rosters_asset(rosters_context, teams_df)

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.rosters_asset.get_primary_data_client')
    @patch('src.assets.schedule_asset.get_primary_data_client')
    def test_cross_asset_data_consistency(self, mock_schedule_client, mock_rosters_client,
                                        mock_teams_client, mock_teams_data,
                                        mock_players_data, mock_schedule_data):
        """Test data consistency across all assets in the pipeline."""
        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_rosters_client_instance = Mock()
        mock_rosters_client_instance.get_players.return_value = mock_players_data
        mock_rosters_client.return_value = mock_rosters_client_instance

        mock_schedule_client_instance = Mock()
        mock_schedule_client_instance.get_schedule.return_value = mock_schedule_data
        mock_schedule_client.return_value = mock_schedule_client_instance

        # Materialize all assets
        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)

        rosters_context = build_asset_context()
        rosters_df = current_rosters_asset(rosters_context, teams_df)

        schedule_context = build_asset_context(partition_key="2024-09-08")
        schedule_df = weekly_schedule_asset(schedule_context, teams_df)

        # Extract all team references across assets
        teams_in_teams_asset = set(teams_df["team_id"])
        teams_in_rosters = set(rosters_df["team_id"])
        teams_in_schedule_home = set(schedule_df["home_team_id"])
        teams_in_schedule_away = set(schedule_df["away_team_id"])
        teams_in_schedule = teams_in_schedule_home | teams_in_schedule_away

        # Verify referential integrity
        assert teams_in_rosters <= teams_in_teams_asset, "Rosters reference invalid teams"
        assert teams_in_schedule <= teams_in_teams_asset, "Schedule references invalid teams"

        # Verify each team appears in expected places
        for team_id in teams_in_teams_asset:
            # Team should appear in rosters (assuming full data)
            if len(teams_in_rosters) == len(teams_in_teams_asset):
                assert team_id in teams_in_rosters, f"Team {team_id} missing from rosters"

        # Verify data types and required fields
        assert teams_df["team_id"].dtype == "object"
        assert rosters_df["player_id"].dtype == "object"
        assert schedule_df["game_id"].dtype == "object"

        # Verify no null values in key fields
        assert teams_df["team_id"].notna().all()
        assert rosters_df["player_id"].notna().all()
        assert rosters_df["team_id"].notna().all()
        assert schedule_df["home_team_id"].notna().all()
        assert schedule_df["away_team_id"].notna().all()

    @patch('src.assets.teams_asset.get_primary_data_client')
    @patch('src.assets.rosters_asset.get_primary_data_client')
    @patch('src.assets.schedule_asset.get_primary_data_client')
    def test_validation_summaries_comprehensive(self, mock_schedule_client, mock_rosters_client,
                                              mock_teams_client, mock_teams_data,
                                              mock_players_data, mock_schedule_data):
        """Test that all validation summaries provide comprehensive data quality checks."""
        mock_teams_client_instance = Mock()
        mock_teams_client_instance.get_teams.return_value = mock_teams_data
        mock_teams_client.return_value = mock_teams_client_instance

        mock_rosters_client_instance = Mock()
        mock_rosters_client_instance.get_players.return_value = mock_players_data
        mock_rosters_client.return_value = mock_rosters_client_instance

        mock_schedule_client_instance = Mock()
        mock_schedule_client_instance.get_schedule.return_value = mock_schedule_data
        mock_schedule_client.return_value = mock_schedule_client_instance

        # Materialize assets and validations
        teams_context = build_asset_context()
        teams_df = nfl_teams_asset(teams_context)
        teams_validation = teams_validation_summary(teams_context, teams_df)

        rosters_context = build_asset_context()
        rosters_df = current_rosters_asset(rosters_context, teams_df)
        roster_validation = roster_validation_summary(rosters_context, rosters_df, teams_df)

        schedule_context = build_asset_context(partition_key="2024-09-08")
        schedule_df = weekly_schedule_asset(schedule_context, teams_df)
        schedule_validation = schedule_validation_summary(schedule_context, schedule_df, teams_df)

        # Verify teams validation structure
        required_teams_keys = ["total_teams", "expected_teams", "teams_valid",
                              "conferences", "divisions", "data_quality", "overall_valid"]
        assert all(key in teams_validation for key in required_teams_keys)
        assert isinstance(teams_validation["data_quality"], dict)
        assert isinstance(teams_validation["overall_valid"], bool)

        # Verify roster validation structure
        required_roster_keys = ["total_players", "teams_with_players", "team_coverage_percentage",
                               "position_groups", "roster_sizes", "data_quality", "overall_valid"]
        assert all(key in roster_validation for key in required_roster_keys)
        assert isinstance(roster_validation["data_quality"], dict)
        assert isinstance(roster_validation["overall_valid"], bool)

        # Verify schedule validation structure
        required_schedule_keys = ["nfl_week", "total_games", "teams_playing", "bye_week_count",
                                 "data_quality", "overall_valid"]
        assert all(key in schedule_validation for key in required_schedule_keys)
        assert isinstance(schedule_validation["data_quality"], dict)
        assert isinstance(schedule_validation["overall_valid"], bool)

        # Verify validation logic
        assert teams_validation["overall_valid"] == (
            teams_validation["teams_valid"] and
            teams_validation["conferences_balanced"] and
            teams_validation["divisions_balanced"] and
            all(teams_validation["data_quality"].values())
        )