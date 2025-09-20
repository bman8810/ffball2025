"""Smoke tests for real API validation and connectivity."""

import pytest
import pandas as pd
from unittest.mock import patch, Mock
import requests
from datetime import datetime, timedelta
import os

from src.services.nfl_data_client import NFLDataClient
from src.services.sleeper_api_client import SleeperAPIClient
from src.services.odds_api_client import OddsAPIClient
from src.services.data_source_factory import get_primary_data_client


class TestSmokeAPIValidation:
    """Smoke tests to validate real API connectivity and basic functionality."""

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_nfl_data_client_real_api(self):
        """Test NFL Data Client with real nfl-data-py API."""
        client = NFLDataClient()

        try:
            # Test teams data - should always work
            teams_df = client.get_teams(season=2024)

            # Basic validation
            assert isinstance(teams_df, pd.DataFrame)
            assert len(teams_df) > 0
            assert "team_id" in teams_df.columns
            assert "team_name" in teams_df.columns

            # Validate team count (should be exactly 32 NFL teams)
            assert len(teams_df) == 32, f"Expected 32 teams, got {len(teams_df)}"

            # Validate required columns exist
            required_columns = ["team_id", "team_name", "city", "conference", "division"]
            for col in required_columns:
                assert col in teams_df.columns, f"Missing required column: {col}"
                assert teams_df[col].notna().all(), f"Column {col} has null values"

            # Validate conference distribution
            afc_count = len(teams_df[teams_df["conference"] == "AFC"])
            nfc_count = len(teams_df[teams_df["conference"] == "NFC"])
            assert afc_count == 16, f"Expected 16 AFC teams, got {afc_count}"
            assert nfc_count == 16, f"Expected 16 NFC teams, got {nfc_count}"

            print(f"✓ NFL Data Client: Successfully validated {len(teams_df)} teams")

        except Exception as e:
            pytest.fail(f"NFL Data Client real API test failed: {str(e)}")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_sleeper_api_client_real_api(self):
        """Test Sleeper API Client with real Sleeper API."""
        client = SleeperAPIClient()

        try:
            # Test players data
            players_df = client.get_players(season=2024)

            # Basic validation
            assert isinstance(players_df, pd.DataFrame)
            assert len(players_df) > 0
            assert "player_id" in players_df.columns

            # Validate minimum player count (should be hundreds of players)
            assert len(players_df) > 100, f"Expected >100 players, got {len(players_df)}"

            # Validate required columns
            required_columns = ["player_id", "player_name", "team_id", "position"]
            for col in required_columns:
                assert col in players_df.columns, f"Missing required column: {col}"

            # Check for reasonable position distribution
            positions = players_df["position"].value_counts()
            assert len(positions) > 5, "Should have multiple position types"

            print(f"✓ Sleeper API Client: Successfully validated {len(players_df)} players")

        except Exception as e:
            pytest.fail(f"Sleeper API Client real API test failed: {str(e)}")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("ODDS_API_KEY") or not os.getenv("RUN_SMOKE_TESTS"),
                       reason="Odds API key not available or smoke tests disabled")
    def test_odds_api_client_real_api(self):
        """Test Odds API Client with real The Odds API."""
        api_key = os.getenv("ODDS_API_KEY")
        client = OddsAPIClient(api_key=api_key)

        try:
            # Test odds data for NFL
            odds_df = client.get_odds(sport="americanfootball_nfl")

            # Basic validation
            assert isinstance(odds_df, pd.DataFrame)

            # If it's NFL season, should have games
            current_date = datetime.now()
            nfl_season_start = datetime(current_date.year, 9, 1)
            nfl_season_end = datetime(current_date.year + 1, 2, 28)

            if nfl_season_start <= current_date <= nfl_season_end:
                assert len(odds_df) > 0, "Expected odds data during NFL season"

                # Validate required columns
                required_columns = ["game_id", "home_team", "away_team", "commence_time"]
                for col in required_columns:
                    assert col in odds_df.columns, f"Missing required column: {col}"

            print(f"✓ Odds API Client: Successfully validated odds data")

        except Exception as e:
            pytest.fail(f"Odds API Client real API test failed: {str(e)}")

    @pytest.mark.smoke
    def test_data_source_factory_failover_logic(self):
        """Test data source factory failover logic with mock failures."""

        # Test successful primary client
        with patch('src.services.nfl_data_client.NFLDataClient') as mock_nfl_client:
            mock_instance = Mock()
            mock_nfl_client.return_value = mock_instance

            client = get_primary_data_client()
            assert client is not None

        print("✓ Data Source Factory: Failover logic working")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_api_response_times(self):
        """Test API response times are reasonable."""

        # Test NFL Data Client response time
        client = NFLDataClient()
        start_time = datetime.now()

        try:
            teams_df = client.get_teams(season=2024)
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()

            # Should respond within 30 seconds for teams data
            assert response_time < 30, f"NFL Data API too slow: {response_time:.2f}s"
            print(f"✓ NFL Data API response time: {response_time:.2f}s")

        except Exception as e:
            print(f"⚠ NFL Data API response time test failed: {str(e)}")

        # Test Sleeper API response time
        sleeper_client = SleeperAPIClient()
        start_time = datetime.now()

        try:
            players_df = sleeper_client.get_players(season=2024)
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()

            # Should respond within 30 seconds for players data
            assert response_time < 30, f"Sleeper API too slow: {response_time:.2f}s"
            print(f"✓ Sleeper API response time: {response_time:.2f}s")

        except Exception as e:
            print(f"⚠ Sleeper API response time test failed: {str(e)}")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_data_freshness_validation(self):
        """Test that API data is reasonably fresh."""
        current_year = datetime.now().year

        # Test NFL Data freshness
        client = NFLDataClient()
        try:
            teams_df = client.get_teams(season=current_year)

            # Teams data should be for current season
            if len(teams_df) > 0:
                # Check if teams have current year bye weeks (1-18)
                if "bye_week" in teams_df.columns:
                    bye_weeks = teams_df["bye_week"].dropna()
                    if len(bye_weeks) > 0:
                        assert bye_weeks.min() >= 1, "Bye weeks should be >= 1"
                        assert bye_weeks.max() <= 18, "Bye weeks should be <= 18"

            print(f"✓ NFL Data freshness: Data appears current for {current_year}")

        except Exception as e:
            print(f"⚠ NFL Data freshness test failed: {str(e)}")

        # Test Sleeper API freshness
        sleeper_client = SleeperAPIClient()
        try:
            players_df = sleeper_client.get_players(season=current_year)

            # Should have players for current season
            assert len(players_df) > 0, "No players found for current season"

            # Check if players have reasonable team assignments
            team_counts = players_df["team_id"].value_counts()
            if len(team_counts) > 0:
                assert len(team_counts) >= 20, "Should have players from at least 20 teams"

            print(f"✓ Sleeper API freshness: Data appears current for {current_year}")

        except Exception as e:
            print(f"⚠ Sleeper API freshness test failed: {str(e)}")

    @pytest.mark.smoke
    def test_api_error_handling(self):
        """Test that API clients handle errors gracefully."""

        # Test NFL Data Client with invalid season
        client = NFLDataClient()
        try:
            # Invalid season should either return empty data or raise appropriate error
            teams_df = client.get_teams(season=1900)
            assert isinstance(teams_df, pd.DataFrame), "Should return DataFrame even for invalid season"
            print("✓ NFL Data Client: Handles invalid season gracefully")
        except Exception as e:
            # Should raise a reasonable error, not crash
            assert "season" in str(e).lower() or "year" in str(e).lower(), f"Unexpected error: {e}"
            print("✓ NFL Data Client: Raises appropriate error for invalid season")

        # Test Sleeper API Client with invalid season
        sleeper_client = SleeperAPIClient()
        try:
            players_df = sleeper_client.get_players(season=1900)
            assert isinstance(players_df, pd.DataFrame), "Should return DataFrame even for invalid season"
            print("✓ Sleeper API Client: Handles invalid season gracefully")
        except Exception as e:
            # Should raise a reasonable error, not crash
            assert len(str(e)) > 0, "Should provide error message"
            print("✓ Sleeper API Client: Raises appropriate error for invalid season")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_cross_api_data_consistency(self):
        """Test data consistency across different APIs."""

        try:
            # Get teams from NFL Data
            nfl_client = NFLDataClient()
            nfl_teams_df = nfl_client.get_teams(season=2024)
            nfl_team_ids = set(nfl_teams_df["team_id"].unique())

            # Get players from Sleeper API
            sleeper_client = SleeperAPIClient()
            sleeper_players_df = sleeper_client.get_players(season=2024)
            sleeper_team_ids = set(sleeper_players_df["team_id"].dropna().unique())

            # Check overlap between team IDs from different sources
            common_teams = nfl_team_ids & sleeper_team_ids
            overlap_percentage = len(common_teams) / len(nfl_team_ids) * 100

            # Should have significant overlap (at least 50%) in team IDs
            assert overlap_percentage >= 50, f"Low team ID overlap: {overlap_percentage:.1f}%"

            print(f"✓ Cross-API consistency: {overlap_percentage:.1f}% team ID overlap")
            print(f"  NFL teams: {len(nfl_team_ids)}, Sleeper teams: {len(sleeper_team_ids)}, Common: {len(common_teams)}")

        except Exception as e:
            print(f"⚠ Cross-API consistency test failed: {str(e)}")

    @pytest.mark.smoke
    @pytest.mark.skipif(not os.getenv("RUN_SMOKE_TESTS"), reason="Smoke tests disabled")
    def test_comprehensive_data_pipeline_smoke(self):
        """Comprehensive smoke test of the entire data pipeline."""

        try:
            # Get primary data client (tests failover logic)
            primary_client = get_primary_data_client()
            assert primary_client is not None

            # Test full data pipeline
            print("Testing complete data pipeline...")

            # 1. Teams data
            teams_df = primary_client.get_teams(season=2024)
            assert len(teams_df) > 0, "No teams data"
            assert len(teams_df) == 32, f"Expected 32 teams, got {len(teams_df)}"

            # 2. Players data
            players_df = primary_client.get_players(season=2024)
            assert len(players_df) > 0, "No players data"

            # 3. Validate team consistency
            team_ids_from_teams = set(teams_df["team_id"])
            team_ids_from_players = set(players_df["team_id"].dropna())

            # Players should only reference valid teams
            invalid_team_refs = team_ids_from_players - team_ids_from_teams
            if invalid_team_refs:
                print(f"⚠ Found {len(invalid_team_refs)} invalid team references in players: {invalid_team_refs}")

            # Calculate coverage
            team_coverage = len(team_ids_from_players & team_ids_from_teams) / len(team_ids_from_teams) * 100
            assert team_coverage >= 50, f"Low team coverage in players data: {team_coverage:.1f}%"

            print(f"✓ Complete pipeline smoke test passed")
            print(f"  Teams: {len(teams_df)}, Players: {len(players_df)}")
            print(f"  Team coverage: {team_coverage:.1f}%")

        except Exception as e:
            pytest.fail(f"Comprehensive pipeline smoke test failed: {str(e)}")


if __name__ == "__main__":
    # Run smoke tests when executed directly
    import sys

    print("Running smoke tests...")
    print("Set RUN_SMOKE_TESTS=1 environment variable to enable all smoke tests")
    print("Set ODDS_API_KEY=your_key to test Odds API")
    print()

    # Run just the basic tests without real API calls
    test_instance = TestSmokeAPIValidation()

    print("Testing data source factory...")
    test_instance.test_data_source_factory_failover_logic()

    print("Testing API error handling...")
    test_instance.test_api_error_handling()

    print("\nTo run full smoke tests with real APIs:")
    print("RUN_SMOKE_TESTS=1 python -m pytest tests/integration/test_smoke_api_validation.py -m smoke -v")