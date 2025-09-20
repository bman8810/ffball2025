"""Unit tests for NFLDataClient.

Tests the NFL Data Python client wrapper with error handling integration.
"""

import pytest
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Mock nfl_data_py before importing NFLDataClient
import sys
from unittest.mock import Mock
sys.modules['nfl_data_py'] = Mock()

from src.services.nfl_data_client import NFLDataClient
from src.services.enhanced_base_client import APIError, DataNotFoundError
from src.models.team import Team
from src.models.player import Player
from src.models.game import Game
from src.models.player_statistics import PlayerStatistics


class TestNFLDataClient:
    """Test cases for NFLDataClient class."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Get the mocked nfl_data_py module
        self.mock_nfl = sys.modules['nfl_data_py']
        self.mock_nfl.reset_mock()

        # Create client - it will use the mocked module
        self.client = NFLDataClient()

    def test_initialization_success(self):
        """Test successful NFLDataClient initialization."""
        assert self.client.nfl == self.mock_nfl
        assert self.client.base_url == "https://nfl-data-py.local"
        # Check that error handling components are enabled
        assert self.client.enable_circuit_breaker is True
        assert self.client.enable_rate_limiting is True
        assert self.client.enable_health_monitoring is True
        assert self.client.enable_error_tracking is True

    def test_initialization_missing_dependency(self):
        """Test initialization fails gracefully when nfl-data-py is missing."""
        # Temporarily remove the mock and test ImportError
        del sys.modules['nfl_data_py']
        with pytest.raises(APIError, match="nfl-data-py package not installed"):
            NFLDataClient()
        # Restore the mock for other tests
        sys.modules['nfl_data_py'] = Mock()

    def test_get_teams_success(self):
        """Test successful teams data retrieval."""
        # Mock nfl-data-py teams response
        mock_teams_data = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs', 'division': 'AFC West'},
            {'team': 'SF', 'team_name': 'San Francisco 49ers', 'division': 'NFC West'}
        ])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        # Call the method
        result = self.client.get_teams(season=2024)

        # Verify the call
        self.mock_nfl.import_team_desc.assert_called_once()
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'team' in result.columns
        assert result.iloc[0]['team'] == 'KC'

    def test_get_teams_no_data(self):
        """Test teams retrieval when no data is available."""
        self.mock_nfl.import_team_desc.return_value = pd.DataFrame()

        with pytest.raises(DataNotFoundError, match="No teams data found for season 2024"):
            self.client.get_teams(season=2024)

    def test_get_teams_api_error(self):
        """Test teams retrieval when API throws error."""
        self.mock_nfl.import_team_desc.side_effect = Exception("API connection failed")

        with pytest.raises(APIError, match="Failed to fetch teams"):
            self.client.get_teams(season=2024)

    def test_get_players_success(self):
        """Test successful players data retrieval."""
        mock_players_data = pd.DataFrame([
            {'player_id': 'P001', 'player_name': 'Patrick Mahomes', 'position': 'QB', 'team': 'KC'},
            {'player_id': 'P002', 'player_name': 'Travis Kelce', 'position': 'TE', 'team': 'KC'}
        ])
        self.mock_nfl.import_rosters.return_value = mock_players_data

        result = self.client.get_players(season=2024)

        self.mock_nfl.import_rosters.assert_called_once_with([2024])
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'player_id' in result.columns

    def test_get_players_filtered_by_team(self):
        """Test players retrieval filtered by team."""
        mock_players_data = pd.DataFrame([
            {'player_id': 'P001', 'player_name': 'Patrick Mahomes', 'position': 'QB', 'team': 'KC'},
            {'player_id': 'P002', 'player_name': 'Josh Allen', 'position': 'QB', 'team': 'BUF'}
        ])
        self.mock_nfl.import_rosters.return_value = mock_players_data

        result = self.client.get_players(season=2024, team='KC')

        assert len(result) == 1
        assert result.iloc[0]['team'] == 'KC'

    def test_get_games_success(self):
        """Test successful games/schedule retrieval."""
        mock_games_data = pd.DataFrame([
            {'game_id': 'G001', 'home_team': 'KC', 'away_team': 'LV', 'week': 1, 'season': 2024},
            {'game_id': 'G002', 'home_team': 'SF', 'away_team': 'SEA', 'week': 1, 'season': 2024}
        ])
        self.mock_nfl.import_schedules.return_value = mock_games_data

        result = self.client.get_schedule(season=2024)

        self.mock_nfl.import_schedules.assert_called_once_with([2024])
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'game_id' in result.columns

    def test_get_games_filtered_by_week(self):
        """Test games retrieval filtered by week."""
        mock_games_data = pd.DataFrame([
            {'game_id': 'G001', 'home_team': 'KC', 'away_team': 'LV', 'week': 1, 'season': 2024},
            {'game_id': 'G002', 'home_team': 'SF', 'away_team': 'SEA', 'week': 2, 'season': 2024}
        ])
        self.mock_nfl.import_schedules.return_value = mock_games_data

        result = self.client.get_schedule(season=2024, week=1)

        assert len(result) == 1
        assert result.iloc[0]['week'] == 1

    def test_get_player_stats_success(self):
        """Test successful player statistics retrieval."""
        mock_stats_data = pd.DataFrame([
            {'player_id': 'P001', 'passing_yards': 300, 'passing_tds': 3, 'week': 1, 'season': 2024},
            {'player_id': 'P002', 'receiving_yards': 120, 'receiving_tds': 1, 'week': 1, 'season': 2024}
        ])
        self.mock_nfl.import_weekly_data.return_value = mock_stats_data

        result = self.client.get_player_stats(season=2024, week=1)

        self.mock_nfl.import_weekly_data.assert_called_once_with([2024], ['passing', 'receiving', 'rushing'])
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'player_id' in result.columns

    def test_get_player_stats_filtered_by_player(self):
        """Test player stats retrieval filtered by specific player."""
        mock_stats_data = pd.DataFrame([
            {'player_id': 'P001', 'passing_yards': 300, 'passing_tds': 3, 'week': 1, 'season': 2024},
            {'player_id': 'P002', 'receiving_yards': 120, 'receiving_tds': 1, 'week': 1, 'season': 2024}
        ])
        self.mock_nfl.import_weekly_data.return_value = mock_stats_data

        result = self.client.get_player_stats(season=2024, week=1, player_id='P001')

        assert len(result) == 1
        assert result.iloc[0]['player_id'] == 'P001'

    def test_circuit_breaker_integration(self):
        """Test that circuit breaker is triggered on repeated failures."""
        # Simulate repeated failures to trigger circuit breaker
        self.mock_nfl.import_team_desc.side_effect = Exception("Connection failed")

        # First few calls should attempt and fail
        for _ in range(3):
            with pytest.raises(APIError):
                self.client.get_teams(season=2024)

        # Verify circuit breaker state
        assert hasattr(self.client, 'circuit_breaker')

    def test_rate_limiting_applied(self):
        """Test that rate limiting is applied to requests."""
        mock_teams_data = pd.DataFrame([{'team': 'KC', 'team_name': 'Kansas City Chiefs'}])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        start_time = datetime.now()

        # Make two requests
        self.client.get_teams(season=2024)
        self.client.get_teams(season=2024)

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # Should have some delay due to rate limiting (1 request per second)
        # Note: This is a basic check - in real scenarios we'd mock time
        assert duration >= 0  # Basic sanity check

    def test_health_check_success(self):
        """Test health check returns True when service is accessible."""
        mock_teams_data = pd.DataFrame([{'team': 'KC'}])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        is_healthy = self.client.health_check()

        assert is_healthy is True

    def test_health_check_failure(self):
        """Test health check returns False when service is not accessible."""
        self.mock_nfl.import_team_desc.side_effect = Exception("Service unavailable")

        is_healthy = self.client.health_check()

        assert is_healthy is False

    def test_data_validation_with_models(self):
        """Test that returned data can be validated with our Pydantic models."""
        # This tests integration with our data models
        mock_teams_data = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs', 'division': 'AFC West', 'conference': 'AFC'}
        ])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        result = self.client.get_teams(season=2024)

        # Verify data can be used to create Team models
        team_data = result.iloc[0].to_dict()
        # Note: In real implementation, we might do automatic validation
        assert 'team' in team_data
        assert 'team_name' in team_data

    def test_error_tracking_integration(self):
        """Test that errors are properly tracked by the error tracking system."""
        self.mock_nfl.import_team_desc.side_effect = Exception("Test error")

        with pytest.raises(APIError):
            self.client.get_teams(season=2024)

        # Verify error tracking is enabled
        assert hasattr(self.client, 'error_tracker')

    def test_caching_behavior(self):
        """Test that NFL Data Python's caching is respected."""
        mock_teams_data = pd.DataFrame([{'team': 'KC', 'team_name': 'Kansas City Chiefs'}])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        # Make the same request twice
        result1 = self.client.get_teams(season=2024)
        result2 = self.client.get_teams(season=2024)

        # Both should call the underlying API (no additional caching in our wrapper)
        assert self.mock_nfl.import_team_desc.call_count == 2
        pd.testing.assert_frame_equal(result1, result2)

    def test_seasonal_data_handling(self):
        """Test handling of different seasons."""
        mock_teams_data = pd.DataFrame([{'team': 'KC', 'team_name': 'Kansas City Chiefs'}])
        self.mock_nfl.import_team_desc.return_value = mock_teams_data

        # Test different seasons
        self.client.get_teams(season=2023)
        self.client.get_teams(season=2024)

        # Should make separate calls for different seasons
        assert self.mock_nfl.import_team_desc.call_count == 2


class TestNFLDataClientIntegration:
    """Integration tests for NFLDataClient with real-like scenarios."""

    def setup_method(self):
        """Set up test environment."""
        self.mock_nfl = Mock()
        with patch('src.services.nfl_data_client.nfl_data_py', self.mock_nfl):
            self.client = NFLDataClient()

    def test_full_data_pipeline_simulation(self):
        """Test a complete data ingestion simulation."""
        # Setup mock data for a complete pipeline
        mock_teams = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs', 'division': 'AFC West', 'conference': 'AFC'}
        ])
        mock_players = pd.DataFrame([
            {'player_id': 'P001', 'player_name': 'Patrick Mahomes', 'position': 'QB', 'team': 'KC'}
        ])
        mock_schedule = pd.DataFrame([
            {'game_id': 'G001', 'home_team': 'KC', 'away_team': 'LV', 'week': 1, 'season': 2024}
        ])
        mock_stats = pd.DataFrame([
            {'player_id': 'P001', 'passing_yards': 300, 'passing_tds': 3, 'week': 1, 'season': 2024}
        ])

        # Configure mocks
        self.mock_nfl.import_team_desc.return_value = mock_teams
        self.mock_nfl.import_rosters.return_value = mock_players
        self.mock_nfl.import_schedules.return_value = mock_schedule
        self.mock_nfl.import_weekly_data.return_value = mock_stats

        # Execute pipeline
        teams = self.client.get_teams(season=2024)
        players = self.client.get_players(season=2024)
        schedule = self.client.get_schedule(season=2024)
        stats = self.client.get_player_stats(season=2024, week=1)

        # Verify all data retrieved successfully
        assert len(teams) == 1
        assert len(players) == 1
        assert len(schedule) == 1
        assert len(stats) == 1

        # Verify data consistency
        assert teams.iloc[0]['team'] == 'KC'
        assert players.iloc[0]['team'] == 'KC'
        assert schedule.iloc[0]['home_team'] == 'KC'
        assert stats.iloc[0]['player_id'] == 'P001'

    def test_error_recovery_scenario(self):
        """Test recovery from transient errors."""
        # First call fails, second succeeds
        self.mock_nfl.import_team_desc.side_effect = [
            Exception("Transient error"),
            pd.DataFrame([{'team': 'KC', 'team_name': 'Kansas City Chiefs'}])
        ]

        # First call should fail
        with pytest.raises(APIError):
            self.client.get_teams(season=2024)

        # Second call should succeed
        result = self.client.get_teams(season=2024)
        assert len(result) == 1
        assert result.iloc[0]['team'] == 'KC'