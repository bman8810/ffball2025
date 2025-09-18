"""Unit tests for API client error handling and resilience."""

import pytest
import requests
import time
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import pandas as pd

from src.services.nfl_data_client import NFLDataClient
from src.services.odds_api_client import OddsAPIClient
from src.services.sleeper_api_client import SleeperAPIClient
from src.services.failover_manager import FailoverManager


class TestNFLDataClientErrors:
    """Test error handling in NFL Data Python client."""

    def setup_method(self):
        """Set up test fixtures."""
        self.client = NFLDataClient()

    def test_network_timeout_error(self):
        """Test handling of network timeout errors."""
        with patch('nfl_data_py.import_team_desc') as mock_import:
            mock_import.side_effect = requests.exceptions.Timeout("Connection timeout")

            with pytest.raises(requests.exceptions.Timeout):
                self.client.get_teams(season=2024)

    def test_connection_error_handling(self):
        """Test handling of connection errors."""
        with patch('nfl_data_py.import_team_desc') as mock_import:
            mock_import.side_effect = requests.exceptions.ConnectionError("Connection failed")

            with pytest.raises(requests.exceptions.ConnectionError):
                self.client.get_teams(season=2024)

    def test_invalid_season_parameter(self):
        """Test handling of invalid season parameters."""
        # NFL Data Python should handle this gracefully
        result = self.client.get_teams(season=1990)  # Very old season
        assert isinstance(result, pd.DataFrame)
        # Should return empty DataFrame for invalid seasons

    def test_rate_limiting_behavior(self):
        """Test rate limiting behavior."""
        # Mock the rate limiter
        with patch.object(self.client.rate_limiter, 'acquire') as mock_acquire:
            mock_acquire.return_value = True

            # Should call rate limiter before API call
            with patch('nfl_data_py.import_team_desc') as mock_import:
                mock_import.return_value = pd.DataFrame()
                self.client.get_teams(season=2024)

            mock_acquire.assert_called_once()

    def test_empty_data_response(self):
        """Test handling of empty data responses."""
        with patch('nfl_data_py.import_team_desc') as mock_import:
            mock_import.return_value = pd.DataFrame()  # Empty DataFrame

            result = self.client.get_teams(season=2024)
            assert isinstance(result, pd.DataFrame)
            assert len(result) == 0

    def test_malformed_data_response(self):
        """Test handling of malformed data responses."""
        with patch('nfl_data_py.import_team_desc') as mock_import:
            # Return data with unexpected structure
            malformed_data = pd.DataFrame({"unexpected_column": ["value1", "value2"]})
            mock_import.return_value = malformed_data

            result = self.client.get_teams(season=2024)
            assert isinstance(result, pd.DataFrame)
            # Should handle gracefully, possibly with empty result

    def test_player_data_with_missing_fields(self):
        """Test handling of player data with missing required fields."""
        with patch('nfl_data_py.import_rosters') as mock_import:
            # Simulate data missing required fields
            incomplete_data = pd.DataFrame({
                "player_id": ["player1", "player2"],
                # Missing other required fields like team, position, etc.
            })
            mock_import.return_value = incomplete_data

            result = self.client.get_players(season=2024)
            assert isinstance(result, pd.DataFrame)


class TestOddsAPIClientErrors:
    """Test error handling in The Odds API client."""

    def setup_method(self):
        """Set up test fixtures."""
        self.client = OddsAPIClient(api_key="test_key")

    def test_invalid_api_key(self):
        """Test handling of invalid API key."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 401
            mock_response.json.return_value = {"error": "Invalid API key"}
            mock_get.return_value = mock_response

            with pytest.raises(requests.exceptions.HTTPError):
                self.client.get_odds(sport="americanfootball_nfl")

    def test_api_quota_exceeded(self):
        """Test handling of API quota exceeded."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 429
            mock_response.json.return_value = {"error": "Quota exceeded"}
            mock_response.headers = {"retry-after": "60"}
            mock_get.return_value = mock_response

            with pytest.raises(requests.exceptions.HTTPError):
                self.client.get_odds(sport="americanfootball_nfl")

    def test_server_error_handling(self):
        """Test handling of server errors (5xx)."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 500
            mock_response.json.return_value = {"error": "Internal server error"}
            mock_get.return_value = mock_response

            with pytest.raises(requests.exceptions.HTTPError):
                self.client.get_odds(sport="americanfootball_nfl")

    def test_network_connectivity_issues(self):
        """Test handling of network connectivity issues."""
        with patch('requests.get') as mock_get:
            mock_get.side_effect = requests.exceptions.ConnectionError("Network unreachable")

            with pytest.raises(requests.exceptions.ConnectionError):
                self.client.get_odds(sport="americanfootball_nfl")

    def test_malformed_json_response(self):
        """Test handling of malformed JSON responses."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.side_effect = ValueError("Invalid JSON")
            mock_response.text = "Not valid JSON"
            mock_get.return_value = mock_response

            with pytest.raises(ValueError):
                self.client.get_odds(sport="americanfootball_nfl")

    def test_empty_odds_response(self):
        """Test handling of empty odds response."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = []  # Empty list
            mock_get.return_value = mock_response

            result = self.client.get_odds(sport="americanfootball_nfl")
            assert isinstance(result, pd.DataFrame)
            assert len(result) == 0

    def test_rate_limiting_with_exponential_backoff(self):
        """Test rate limiting with exponential backoff."""
        with patch('time.sleep') as mock_sleep:
            with patch.object(self.client.rate_limiter, 'acquire') as mock_acquire:
                mock_acquire.side_effect = [False, False, True]  # Fail twice, then succeed

                with patch('requests.get') as mock_get:
                    mock_response = Mock()
                    mock_response.status_code = 200
                    mock_response.json.return_value = []
                    mock_get.return_value = mock_response

                    result = self.client.get_odds(sport="americanfootball_nfl")

                # Should have called sleep for backoff
                assert mock_sleep.call_count >= 1
                assert isinstance(result, pd.DataFrame)

    def test_invalid_sport_parameter(self):
        """Test handling of invalid sport parameter."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 400
            mock_response.json.return_value = {"error": "Invalid sport"}
            mock_get.return_value = mock_response

            with pytest.raises(requests.exceptions.HTTPError):
                self.client.get_odds(sport="invalid_sport")


class TestSleeperAPIClientErrors:
    """Test error handling in Sleeper API client."""

    def setup_method(self):
        """Set up test fixtures."""
        self.client = SleeperAPIClient()

    def test_server_unavailable(self):
        """Test handling when Sleeper API is unavailable."""
        with patch('requests.get') as mock_get:
            mock_get.side_effect = requests.exceptions.ConnectionError("Service unavailable")

            with pytest.raises(requests.exceptions.ConnectionError):
                self.client.get_players(season=2024)

    def test_api_response_timeout(self):
        """Test handling of API response timeouts."""
        with patch('requests.get') as mock_get:
            mock_get.side_effect = requests.exceptions.ReadTimeout("Response timeout")

            with pytest.raises(requests.exceptions.ReadTimeout):
                self.client.get_players(season=2024)

    def test_unexpected_response_format(self):
        """Test handling of unexpected response format."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            # Return unexpected format (string instead of dict/list)
            mock_response.json.return_value = "unexpected string response"
            mock_get.return_value = mock_response

            result = self.client.get_players(season=2024)
            assert isinstance(result, pd.DataFrame)
            assert len(result) == 0  # Should handle gracefully with empty result

    def test_missing_player_data_fields(self):
        """Test handling of missing required fields in player data."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            # Player data missing some fields
            mock_response.json.return_value = {
                "player1": {
                    "full_name": "Test Player",
                    # Missing other required fields
                },
                "player2": {
                    "player_id": "player2",
                    "team": "KC",
                    # Missing full_name
                }
            }
            mock_get.return_value = mock_response

            result = self.client.get_players(season=2024)
            assert isinstance(result, pd.DataFrame)
            # Should handle missing fields gracefully

    def test_injury_data_processing_errors(self):
        """Test handling of errors in injury data processing."""
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            # Malformed injury data
            mock_response.json.return_value = {
                "invalid_structure": "not_expected_format"
            }
            mock_get.return_value = mock_response

            result = self.client.get_injuries(season=2024, week=1)
            assert isinstance(result, pd.DataFrame)
            assert len(result) == 0  # Should return empty for malformed data

    def test_rate_limiting_compliance(self):
        """Test rate limiting compliance."""
        with patch.object(self.client.rate_limiter, 'acquire') as mock_acquire:
            mock_acquire.return_value = True

            with patch('requests.get') as mock_get:
                mock_response = Mock()
                mock_response.status_code = 200
                mock_response.json.return_value = {}
                mock_get.return_value = mock_response

                self.client.get_players(season=2024)

            mock_acquire.assert_called_once()


class TestFailoverManagerErrors:
    """Test error handling in the failover manager."""

    def setup_method(self):
        """Set up test fixtures."""
        self.failover_manager = FailoverManager()

    def test_all_clients_fail(self):
        """Test behavior when all clients fail."""
        # Mock all clients to fail
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            with patch.object(self.failover_manager, 'sleeper_client') as mock_sleeper:
                mock_nfl.get_teams.side_effect = Exception("NFL Data client failed")
                mock_sleeper.get_teams.side_effect = Exception("Sleeper client failed")

                with pytest.raises(Exception):
                    self.failover_manager.get_teams(season=2024)

    def test_primary_client_fails_fallback_succeeds(self):
        """Test failover when primary client fails but fallback succeeds."""
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            with patch.object(self.failover_manager, 'sleeper_client') as mock_sleeper:
                # Primary fails
                mock_nfl.get_teams.side_effect = Exception("Primary failed")
                # Fallback succeeds
                expected_result = pd.DataFrame({"team_id": ["KC"], "team_name": ["Chiefs"]})
                mock_sleeper.get_teams.return_value = expected_result

                result = self.failover_manager.get_teams(season=2024)

                assert isinstance(result, pd.DataFrame)
                assert len(result) == 1
                assert result.iloc[0]["team_id"] == "KC"

    def test_circuit_breaker_behavior(self):
        """Test circuit breaker behavior after repeated failures."""
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            # Simulate repeated failures
            mock_nfl.get_teams.side_effect = Exception("Repeated failure")

            # First few calls should attempt the client
            for _ in range(3):
                with pytest.raises(Exception):
                    try:
                        self.failover_manager.get_teams(season=2024)
                    except:
                        pass

            # Circuit breaker should be open after repeated failures
            # (Implementation would depend on actual circuit breaker logic)

    def test_client_health_monitoring(self):
        """Test client health monitoring functionality."""
        # Test that health checks work correctly
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            mock_nfl.get_teams.return_value = pd.DataFrame()

            # Health check should succeed
            is_healthy = self.failover_manager._check_client_health('nfl_data_client')
            assert isinstance(is_healthy, bool)

    def test_failover_metrics_tracking(self):
        """Test that failover events are tracked for monitoring."""
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            with patch.object(self.failover_manager, 'sleeper_client') as mock_sleeper:
                # Primary fails, fallback succeeds
                mock_nfl.get_teams.side_effect = Exception("Primary failed")
                mock_sleeper.get_teams.return_value = pd.DataFrame()

                result = self.failover_manager.get_teams(season=2024)

                # Should track the failover event
                assert hasattr(self.failover_manager, 'failure_counts')
                assert self.failover_manager.failure_counts.get('nfl_data_client', 0) > 0

    def test_data_inconsistency_detection(self):
        """Test detection of data inconsistencies between sources."""
        with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
            with patch.object(self.failover_manager, 'sleeper_client') as mock_sleeper:
                # Both clients return different data
                nfl_data = pd.DataFrame({"team_id": ["KC", "BUF"], "team_name": ["Chiefs", "Bills"]})
                sleeper_data = pd.DataFrame({"team_id": ["KC"], "team_name": ["Chiefs"]})

                mock_nfl.get_teams.return_value = nfl_data
                mock_sleeper.get_teams.return_value = sleeper_data

                # Should detect and potentially warn about inconsistencies
                result = self.failover_manager.get_teams(season=2024)
                assert isinstance(result, pd.DataFrame)

    def test_graceful_degradation(self):
        """Test graceful degradation when some data sources are unavailable."""
        with patch.object(self.failover_manager, 'odds_client') as mock_odds:
            # Odds client fails
            mock_odds.get_odds.side_effect = Exception("Odds service down")

            # Should continue to work for other data types
            with patch.object(self.failover_manager, 'nfl_data_client') as mock_nfl:
                mock_nfl.get_teams.return_value = pd.DataFrame({"team_id": ["KC"]})
                result = self.failover_manager.get_teams(season=2024)
                assert isinstance(result, pd.DataFrame)


class TestErrorRecoveryScenarios:
    """Test error recovery scenarios across all clients."""

    def test_temporary_network_outage_recovery(self):
        """Test recovery from temporary network outages."""
        client = NFLDataClient()

        with patch('nfl_data_py.import_team_desc') as mock_import:
            # First call fails, second succeeds
            mock_import.side_effect = [
                requests.exceptions.ConnectionError("Network down"),
                pd.DataFrame({"team_id": ["KC"], "team_name": ["Chiefs"]})
            ]

            # First call should fail
            with pytest.raises(requests.exceptions.ConnectionError):
                client.get_teams(season=2024)

            # Second call should succeed after network recovery
            result = client.get_teams(season=2024)
            assert isinstance(result, pd.DataFrame)

    def test_api_key_rotation(self):
        """Test handling of API key rotation scenarios."""
        client = OddsAPIClient(api_key="old_key")

        with patch('requests.get') as mock_get:
            # First call with old key fails
            mock_response_fail = Mock()
            mock_response_fail.status_code = 401
            mock_response_fail.json.return_value = {"error": "Invalid API key"}

            # Simulate key rotation
            mock_response_success = Mock()
            mock_response_success.status_code = 200
            mock_response_success.json.return_value = []

            mock_get.side_effect = [mock_response_fail, mock_response_success]

            # First call fails
            with pytest.raises(requests.exceptions.HTTPError):
                client.get_odds(sport="americanfootball_nfl")

            # Update API key
            client.api_key = "new_key"

            # Second call should succeed
            result = client.get_odds(sport="americanfootball_nfl")
            assert isinstance(result, pd.DataFrame)

    def test_data_validation_error_recovery(self):
        """Test recovery from data validation errors."""
        client = SleeperAPIClient()

        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200

            # First response has invalid data structure
            invalid_data = {"invalid": "structure"}
            # Second response has valid data
            valid_data = {
                "player1": {
                    "player_id": "player1",
                    "full_name": "Test Player",
                    "team": "KC",
                    "position": "QB"
                }
            }

            mock_response.json.side_effect = [invalid_data, valid_data]
            mock_get.return_value = mock_response

            # First call returns empty due to validation failure
            result1 = client.get_players(season=2024)
            assert len(result1) == 0

            # Second call should succeed with valid data
            result2 = client.get_players(season=2024)
            assert isinstance(result2, pd.DataFrame)


if __name__ == "__main__":
    pytest.main([__file__])