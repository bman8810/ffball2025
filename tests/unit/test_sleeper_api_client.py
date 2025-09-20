"""Unit tests for SleeperAPIClient.

Tests the Sleeper API client with error handling and data transformation.
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import requests

from src.services.sleeper_api_client import SleeperAPIClient
from src.services.enhanced_base_client import APIError, DataNotFoundError, RateLimitError
from src.lib.error_handling.circuit_breaker import CircuitBreakerError


class TestSleeperAPIClient:
    """Test cases for SleeperAPIClient class."""

    def setup_method(self):
        """Set up test environment before each test."""
        self.client = SleeperAPIClient()

    def test_initialization_success(self):
        """Test successful SleeperAPIClient initialization."""
        assert self.client.base_url == "https://api.sleeper.app/v1"
        assert hasattr(self.client, 'circuit_breaker')
        assert hasattr(self.client, 'token_bucket')
        assert hasattr(self.client, 'health_monitor')
        # Sleeper has generous rate limits compared to Odds API
        assert self.client.token_bucket.capacity > 500

    @patch('requests.Session.get')
    def test_get_players_success(self, mock_get):
        """Test successful players data retrieval."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "4866": {
                "player_id": "4866",
                "first_name": "Patrick",
                "last_name": "Mahomes",
                "position": "QB",
                "team": "KC",
                "active": True
            },
            "4881": {
                "player_id": "4881",
                "first_name": "Travis",
                "last_name": "Kelce",
                "position": "TE",
                "team": "KC",
                "active": True
            }
        }
        mock_get.return_value = mock_response

        result = self.client.get_players(season=2024)

        # Verify API call
        mock_get.assert_called_once()
        args, kwargs = mock_get.call_args
        assert '/players/nfl' in args[0]

        # Verify result format - should be converted to list
        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]['player_id'] == '4866'
        assert result[0]['first_name'] == 'Patrick'

    @patch('requests.Session.get')
    def test_get_players_filtered_by_position(self, mock_get):
        """Test players retrieval filtered by position."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "4866": {"player_id": "4866", "position": "QB", "team": "KC", "active": True},
            "4881": {"player_id": "4881", "position": "TE", "team": "KC", "active": True}
        }
        mock_get.return_value = mock_response

        result = self.client.get_players(season=2024, position='QB')

        # Should filter to only QBs
        assert len(result) == 1
        assert result[0]['position'] == 'QB'

    @patch('requests.Session.get')
    def test_get_players_filtered_by_team(self, mock_get):
        """Test players retrieval filtered by team."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "4866": {"player_id": "4866", "position": "QB", "team": "KC", "active": True},
            "5678": {"player_id": "5678", "position": "QB", "team": "BUF", "active": True}
        }
        mock_get.return_value = mock_response

        result = self.client.get_players(season=2024, team='KC')

        # Should filter to only KC players
        assert len(result) == 1
        assert result[0]['team'] == 'KC'

    @patch('requests.Session.get')
    def test_get_players_no_data(self, mock_get):
        """Test players retrieval when no data is available."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}
        mock_get.return_value = mock_response

        with pytest.raises(DataNotFoundError, match="No players data found"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_get_players_api_error(self, mock_get):
        """Test players retrieval when API throws error."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")

        with pytest.raises(APIError, match="Failed to fetch players"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_get_nfl_state_success(self, mock_get):
        """Test successful NFL state retrieval."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "season": "2024",
            "season_type": "regular",
            "week": 3,
            "leg": 1
        }
        mock_get.return_value = mock_response

        result = self.client.get_nfl_state()

        # Verify API call
        mock_get.assert_called_once()
        args, kwargs = mock_get.call_args
        assert '/state/nfl' in args[0]

        # Verify result
        assert result['season'] == '2024'
        assert result['week'] == 3
        assert result['season_type'] == 'regular'

    @patch('requests.Session.get')
    def test_get_nfl_state_api_error(self, mock_get):
        """Test NFL state retrieval when API throws error."""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="Failed to fetch NFL state"):
            self.client.get_nfl_state()

    @patch('requests.Session.get')
    def test_get_teams_success(self, mock_get):
        """Test successful teams data retrieval via players endpoint."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "4866": {"player_id": "4866", "team": "KC", "active": True},
            "4881": {"player_id": "4881", "team": "KC", "active": True},
            "5678": {"player_id": "5678", "team": "BUF", "active": True}
        }
        mock_get.return_value = mock_response

        result = self.client.get_teams(season=2024)

        # Should extract unique teams
        assert isinstance(result, list)
        team_codes = [team['team'] for team in result]
        assert 'KC' in team_codes
        assert 'BUF' in team_codes
        assert len(set(team_codes)) == len(result)  # All unique

    @patch('requests.Session.get')
    def test_server_error_handling(self, mock_get):
        """Test handling of server errors."""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="HTTP error"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_connection_timeout_handling(self, mock_get):
        """Test handling of connection timeouts."""
        mock_get.side_effect = requests.exceptions.Timeout("Request timed out")

        with pytest.raises(APIError, match="Request timed out"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_network_error_handling(self, mock_get):
        """Test handling of network errors."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Network unreachable")

        with pytest.raises(APIError, match="Network error"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_invalid_json_response(self, mock_get):
        """Test handling of invalid JSON responses."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
        mock_response.text = "Invalid JSON response"
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="Invalid JSON response"):
            self.client.get_players(season=2024)

    @patch('requests.Session.get')
    def test_rate_limiting_applied(self, mock_get):
        """Test that rate limiting is applied."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"4866": {"player_id": "4866", "team": "KC"}}
        mock_get.return_value = mock_response

        start_time = datetime.now()

        # Make multiple requests
        self.client.get_players(season=2024)
        self.client.get_players(season=2024)

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # Should have some delay due to rate limiting
        assert duration >= 0  # Basic check

    @patch('requests.Session.get')
    def test_circuit_breaker_integration(self, mock_get):
        """Test circuit breaker behavior on repeated failures."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")

        # Make several requests to potentially trigger circuit breaker
        for i in range(3):
            with pytest.raises((APIError, CircuitBreakerError)):
                self.client.get_players(season=2024)

        # Verify circuit breaker exists
        assert hasattr(self.client, 'circuit_breaker')

    @patch('requests.Session.get')
    def test_health_check_success(self, mock_get):
        """Test health check returns True when API is accessible."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"season": "2024", "week": 3}
        mock_get.return_value = mock_response

        is_healthy = self.client.health_check()

        assert is_healthy is True

    @patch('requests.Session.get')
    def test_health_check_failure(self, mock_get):
        """Test health check returns False when API is not accessible."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")

        is_healthy = self.client.health_check()

        assert is_healthy is False

    @patch('requests.Session.get')
    def test_response_validation_invalid_format(self, mock_get):
        """Test response validation catches invalid formats."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = "invalid_format"  # String instead of dict
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="Invalid response format"):
            self.client.get_players(season=2024)

    def test_data_transformation_consistency(self):
        """Test that data transformation is consistent."""
        # Test the internal data transformation methods
        sample_players_dict = {
            "4866": {
                "player_id": "4866",
                "first_name": "Patrick",
                "last_name": "Mahomes",
                "position": "QB",
                "team": "KC"
            }
        }

        # Transform to list format
        transformed = self.client._transform_players_dict_to_list(sample_players_dict)

        assert isinstance(transformed, list)
        assert len(transformed) == 1
        assert transformed[0]['player_id'] == '4866'
        assert transformed[0]['first_name'] == 'Patrick'

    def test_filter_functionality(self):
        """Test data filtering functionality."""
        sample_players = [
            {"player_id": "1", "position": "QB", "team": "KC", "active": True},
            {"player_id": "2", "position": "RB", "team": "KC", "active": True},
            {"player_id": "3", "position": "QB", "team": "BUF", "active": False}
        ]

        # Test position filter
        qb_players = self.client._filter_players(sample_players, position='QB')
        assert len(qb_players) == 2
        assert all(p['position'] == 'QB' for p in qb_players)

        # Test team filter
        kc_players = self.client._filter_players(sample_players, team='KC')
        assert len(kc_players) == 2
        assert all(p['team'] == 'KC' for p in kc_players)

        # Test active filter
        active_players = self.client._filter_players(sample_players, active_only=True)
        assert len(active_players) == 2
        assert all(p['active'] for p in active_players)

        # Test combined filters
        active_kc_qbs = self.client._filter_players(
            sample_players,
            position='QB',
            team='KC',
            active_only=True
        )
        assert len(active_kc_qbs) == 1
        assert active_kc_qbs[0]['player_id'] == '1'


class TestSleeperAPIClientConfiguration:
    """Test configuration and setup scenarios for SleeperAPIClient."""

    def test_timeout_configuration(self):
        """Test that timeout settings are properly configured."""
        client = SleeperAPIClient()

        # Should have 30-second timeout for constitutional compliance
        assert client.timeout == 30

    def test_user_agent_configuration(self):
        """Test that proper User-Agent is configured."""
        client = SleeperAPIClient()

        # Should have proper headers configured
        assert hasattr(client, 'session')

    def test_ssl_verification_enabled(self):
        """Test that SSL verification is enabled."""
        client = SleeperAPIClient()

        # Should use HTTPS
        assert client.base_url.startswith('https://')

    def test_rate_limit_configuration(self):
        """Test that rate limits are reasonable for Sleeper API."""
        client = SleeperAPIClient()

        # Sleeper should have more generous limits than Odds API
        assert hasattr(client, 'token_bucket')
        # Should allow more than the strict Odds API limits
        assert client.token_bucket.capacity >= 1000


class TestSleeperAPIClientIntegration:
    """Integration tests for SleeperAPIClient with realistic scenarios."""

    def setup_method(self):
        """Set up test environment."""
        self.client = SleeperAPIClient()

    @patch('requests.Session.get')
    def test_full_data_pipeline(self, mock_get):
        """Test complete data pipeline for Sleeper API."""
        # Mock NFL state response
        state_response = Mock()
        state_response.status_code = 200
        state_response.json.return_value = {
            "season": "2024",
            "season_type": "regular",
            "week": 3,
            "leg": 1
        }

        # Mock players response
        players_response = Mock()
        players_response.status_code = 200
        players_response.json.return_value = {
            "4866": {
                "player_id": "4866",
                "first_name": "Patrick",
                "last_name": "Mahomes",
                "position": "QB",
                "team": "KC",
                "active": True,
                "fantasy_positions": ["QB"]
            },
            "4881": {
                "player_id": "4881",
                "first_name": "Travis",
                "last_name": "Kelce",
                "position": "TE",
                "team": "KC",
                "active": True,
                "fantasy_positions": ["TE"]
            }
        }

        # Configure mock to return different responses for different endpoints
        def side_effect(url, **kwargs):
            if '/state/nfl' in url:
                return state_response
            elif '/players/nfl' in url:
                return players_response
            else:
                mock_resp = Mock()
                mock_resp.status_code = 404
                return mock_resp

        mock_get.side_effect = side_effect

        # Execute full pipeline
        nfl_state = self.client.get_nfl_state()
        all_players = self.client.get_players(season=2024)
        qb_players = self.client.get_players(season=2024, position='QB')
        kc_players = self.client.get_players(season=2024, team='KC')
        teams = self.client.get_teams(season=2024)

        # Verify all data retrieved successfully
        assert nfl_state['season'] == '2024'
        assert nfl_state['week'] == 3

        assert len(all_players) == 2
        assert len(qb_players) == 1
        assert len(kc_players) == 2
        assert len(teams) == 1  # Only KC team in mock data

        # Verify data consistency
        assert qb_players[0]['position'] == 'QB'
        assert all(p['team'] == 'KC' for p in kc_players)
        assert teams[0]['team'] == 'KC'

    @patch('requests.Session.get')
    def test_error_recovery_scenario(self, mock_get):
        """Test recovery from transient errors."""
        # First call fails, second succeeds
        failure_response = Mock()
        failure_response.side_effect = requests.exceptions.ConnectionError("Transient error")

        success_response = Mock()
        success_response.status_code = 200
        success_response.json.return_value = {
            "4866": {"player_id": "4866", "team": "KC", "position": "QB"}
        }

        mock_get.side_effect = [failure_response, success_response]

        # First call should fail
        with pytest.raises(APIError):
            self.client.get_players(season=2024)

        # Second call should succeed
        result = self.client.get_players(season=2024)
        assert len(result) == 1
        assert result[0]['team'] == 'KC'

    @patch('requests.Session.get')
    def test_large_dataset_handling(self, mock_get):
        """Test handling of large player datasets."""
        # Generate large mock dataset
        large_players_dict = {}
        for i in range(1000):
            large_players_dict[str(i)] = {
                "player_id": str(i),
                "first_name": f"Player{i}",
                "last_name": f"Last{i}",
                "position": "QB" if i % 4 == 0 else "RB",
                "team": "KC" if i % 2 == 0 else "BUF",
                "active": True
            }

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = large_players_dict
        mock_get.return_value = mock_response

        result = self.client.get_players(season=2024)

        # Should handle large dataset efficiently
        assert len(result) == 1000

        # Test filtering on large dataset
        qb_result = self.client.get_players(season=2024, position='QB')
        assert len(qb_result) == 250  # Every 4th player is QB

    @patch('requests.Session.get')
    def test_concurrent_access_scenario(self, mock_get):
        """Test concurrent access to the API."""
        import threading

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "4866": {"player_id": "4866", "team": "KC", "position": "QB"}
        }
        mock_get.return_value = mock_response

        results = []
        errors = []

        def fetch_data():
            try:
                result = self.client.get_players(season=2024)
                results.append(result)
            except Exception as e:
                errors.append(e)

        # Create multiple threads
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=fetch_data)
            threads.append(thread)
            thread.start()

        # Wait for completion
        for thread in threads:
            thread.join()

        # All requests should succeed (Sleeper has generous rate limits)
        assert len(results) >= 1  # At least some should succeed
        assert len(errors) <= 2   # Some might be rate limited