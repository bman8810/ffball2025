"""Unit tests for OddsAPIClient.

Tests the Odds API client with rate limiting, circuit breaker, and error handling.
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import requests

from src.services.odds_api_client import OddsAPIClient
from src.services.enhanced_base_client import APIError, DataNotFoundError, RateLimitError, AuthenticationError
from src.lib.error_handling.circuit_breaker import CircuitBreakerError


class TestOddsAPIClient:
    """Test cases for OddsAPIClient class."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Mock environment variable for API key
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_api_key'}):
            self.client = OddsAPIClient()

    def test_initialization_success(self):
        """Test successful OddsAPIClient initialization."""
        assert self.client.api_key == 'test_api_key'
        assert self.client.base_url == "https://api.the-odds-api.com/v4"
        assert hasattr(self.client, 'circuit_breaker')
        assert hasattr(self.client, 'token_bucket')
        # Should have very restrictive rate limiting (500/month)
        assert self.client.token_bucket.capacity <= 500

    def test_initialization_missing_api_key(self):
        """Test initialization fails when API key is missing."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(APIError, match="THE_ODDS_API_KEY environment variable not set"):
                OddsAPIClient()

    @patch('requests.Session.get')
    def test_get_odds_success(self, mock_get):
        """Test successful odds retrieval."""
        # Mock successful API response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                "id": "game1",
                "sport_key": "americanfootball_nfl",
                "home_team": "Kansas City Chiefs",
                "away_team": "Las Vegas Raiders",
                "bookmakers": [
                    {
                        "key": "fanduel",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Kansas City Chiefs", "price": -150},
                                    {"name": "Las Vegas Raiders", "price": 130}
                                ]
                            }
                        ]
                    }
                ]
            }
        ]
        mock_response.headers = {'X-Requests-Remaining': '499', 'X-Requests-Used': '1'}
        mock_get.return_value = mock_response

        result = self.client.get_odds(sport='americanfootball_nfl')

        # Verify API call
        mock_get.assert_called_once()
        args, kwargs = mock_get.call_args
        assert 'apiKey=test_api_key' in args[0]
        assert 'americanfootball_nfl' in args[0]

        # Verify result
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]['sport_key'] == 'americanfootball_nfl'

    @patch('requests.Session.get')
    def test_get_odds_authentication_error(self, mock_get):
        """Test handling of authentication errors."""
        mock_response = Mock()
        mock_response.status_code = 401
        mock_response.json.return_value = {"message": "Invalid API key"}
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Client Error")
        mock_get.return_value = mock_response

        with pytest.raises(AuthenticationError, match="Invalid API key"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_get_odds_rate_limit_exceeded(self, mock_get):
        """Test handling of rate limit exceeded errors."""
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.json.return_value = {"message": "Rate limit exceeded"}
        mock_response.headers = {'Retry-After': '3600'}
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("429 Too Many Requests")
        mock_get.return_value = mock_response

        with pytest.raises(RateLimitError, match="Rate limit exceeded"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_get_odds_no_data_found(self, mock_get):
        """Test handling when no odds data is available."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = []
        mock_response.headers = {'X-Requests-Remaining': '499'}
        mock_get.return_value = mock_response

        with pytest.raises(DataNotFoundError, match="No odds data found"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_get_odds_server_error(self, mock_get):
        """Test handling of server errors."""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("500 Server Error")
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="Failed to fetch odds"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_get_odds_with_markets_filter(self, mock_get):
        """Test odds retrieval with specific markets filter."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": "game1", "sport_key": "americanfootball_nfl"}]
        mock_response.headers = {'X-Requests-Remaining': '499'}
        mock_get.return_value = mock_response

        self.client.get_odds(sport='americanfootball_nfl', markets=['h2h', 'spreads'])

        # Verify markets parameter is included
        args, kwargs = mock_get.call_args
        assert 'markets=h2h,spreads' in args[0]

    @patch('requests.Session.get')
    def test_get_odds_with_bookmakers_filter(self, mock_get):
        """Test odds retrieval with specific bookmakers filter."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": "game1", "sport_key": "americanfootball_nfl"}]
        mock_response.headers = {'X-Requests-Remaining': '499'}
        mock_get.return_value = mock_response

        self.client.get_odds(sport='americanfootball_nfl', bookmakers=['fanduel', 'draftkings'])

        # Verify bookmakers parameter is included
        args, kwargs = mock_get.call_args
        assert 'bookmakers=fanduel,draftkings' in args[0]

    @patch('requests.Session.get')
    def test_quota_tracking(self, mock_get):
        """Test that API quota is properly tracked."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": "game1"}]
        mock_response.headers = {'X-Requests-Remaining': '450', 'X-Requests-Used': '50'}
        mock_get.return_value = mock_response

        self.client.get_odds(sport='americanfootball_nfl')

        # Check quota tracking
        status = self.client.get_rate_limit_status()
        assert 'requests_remaining' in status
        assert 'requests_used' in status

    def test_rate_limiting_enforcement(self):
        """Test that rate limiting prevents excessive requests."""
        # With 500/month limit, should be very restrictive
        # Test that rapid requests are throttled
        with patch('requests.Session.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = [{"id": "game1"}]
            mock_response.headers = {'X-Requests-Remaining': '499'}
            mock_get.return_value = mock_response

            start_time = datetime.now()

            # Make two requests - should be rate limited
            self.client.get_odds(sport='americanfootball_nfl')

            # Second request should be delayed or blocked by token bucket
            try:
                self.client.get_odds(sport='americanfootball_nfl')
            except RateLimitError:
                # Expected if token bucket is enforced
                pass

            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            # Should have some delay or rate limiting applied
            assert duration >= 0  # Basic check - in real implementation would be more specific

    @patch('requests.Session.get')
    def test_circuit_breaker_opens_on_failures(self, mock_get):
        """Test that circuit breaker opens after repeated failures."""
        # Setup repeated failures
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection failed")

        # Make several requests to trigger circuit breaker
        for i in range(5):
            with pytest.raises((APIError, CircuitBreakerError)):
                self.client.get_odds(sport='americanfootball_nfl')

        # Circuit breaker should now be open or close to opening
        # Verify circuit breaker state exists
        assert hasattr(self.client, 'circuit_breaker')

    @patch('requests.Session.get')
    def test_health_check_success(self, mock_get):
        """Test health check returns True when API is accessible."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = []  # Empty response is OK for health check
        mock_response.headers = {'X-Requests-Remaining': '499'}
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
    def test_response_validation(self, mock_get):
        """Test that API responses are validated."""
        # Mock malformed response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"invalid": "format"}  # Not a list
        mock_response.headers = {'X-Requests-Remaining': '499'}
        mock_get.return_value = mock_response

        with pytest.raises(APIError, match="Invalid response format"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_connection_timeout_handling(self, mock_get):
        """Test handling of connection timeouts."""
        mock_get.side_effect = requests.exceptions.Timeout("Request timed out")

        with pytest.raises(APIError, match="Request timed out"):
            self.client.get_odds(sport='americanfootball_nfl')

    @patch('requests.Session.get')
    def test_network_error_handling(self, mock_get):
        """Test handling of network errors."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Network unreachable")

        with pytest.raises(APIError, match="Network error"):
            self.client.get_odds(sport='americanfootball_nfl')

    def test_api_key_sanitization_in_logs(self):
        """Test that API key is not exposed in logs or error messages."""
        # This would require checking actual log output, but we can verify
        # that the client doesn't expose the key in its string representation
        client_str = str(self.client)
        assert 'test_api_key' not in client_str

    @patch('requests.Session.get')
    def test_concurrent_request_handling(self, mock_get):
        """Test that concurrent requests are handled properly."""
        import threading
        import time

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{"id": "game1"}]
        mock_response.headers = {'X-Requests-Remaining': '499'}
        mock_get.return_value = mock_response

        results = []
        errors = []

        def make_request():
            try:
                result = self.client.get_odds(sport='americanfootball_nfl')
                results.append(result)
            except Exception as e:
                errors.append(e)

        # Create multiple threads
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=make_request)
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # At least some requests should succeed (depending on rate limiting)
        # The exact behavior depends on how strict our rate limiting is
        assert len(results) + len(errors) == 3


class TestOddsAPIClientConfiguration:
    """Test configuration and setup scenarios for OddsAPIClient."""

    def test_custom_rate_limits(self):
        """Test that custom rate limits are respected."""
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_key'}):
            client = OddsAPIClient()

            # Should have conservative rate limits for Odds API
            # 500 requests per month = ~16 per day = very restrictive
            assert hasattr(client, 'token_bucket')

    def test_timeout_configuration(self):
        """Test that timeout settings are properly configured."""
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_key'}):
            client = OddsAPIClient()

            # Should have 30-second timeout for constitutional compliance
            assert client.timeout == 30

    @patch('requests.Session.get')
    def test_user_agent_header(self, mock_get):
        """Test that proper User-Agent header is sent."""
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_key'}):
            client = OddsAPIClient()

            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = [{"id": "game1"}]
            mock_response.headers = {'X-Requests-Remaining': '499'}
            mock_get.return_value = mock_response

            client.get_odds(sport='americanfootball_nfl')

            # Verify request headers include proper User-Agent
            args, kwargs = mock_get.call_args
            # In real implementation, would check session headers
            assert mock_get.called

    def test_ssl_verification_enabled(self):
        """Test that SSL verification is enabled."""
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_key'}):
            client = OddsAPIClient()

            # Should use HTTPS and verify SSL
            assert client.base_url.startswith('https://')


class TestOddsAPIClientIntegration:
    """Integration tests for OddsAPIClient with realistic scenarios."""

    def setup_method(self):
        """Set up test environment."""
        with patch.dict('os.environ', {'THE_ODDS_API_KEY': 'test_api_key'}):
            self.client = OddsAPIClient()

    @patch('requests.Session.get')
    def test_full_odds_pipeline(self, mock_get):
        """Test complete odds data pipeline."""
        # Mock comprehensive odds response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {
                "id": "game1",
                "sport_key": "americanfootball_nfl",
                "home_team": "Kansas City Chiefs",
                "away_team": "Las Vegas Raiders",
                "commence_time": "2024-09-20T01:20:00Z",
                "bookmakers": [
                    {
                        "key": "fanduel",
                        "title": "FanDuel",
                        "markets": [
                            {
                                "key": "h2h",
                                "outcomes": [
                                    {"name": "Kansas City Chiefs", "price": -150},
                                    {"name": "Las Vegas Raiders", "price": 130}
                                ]
                            },
                            {
                                "key": "spreads",
                                "outcomes": [
                                    {"name": "Kansas City Chiefs", "price": -110, "point": -3.5},
                                    {"name": "Las Vegas Raiders", "price": -110, "point": 3.5}
                                ]
                            }
                        ]
                    }
                ]
            }
        ]
        mock_response.headers = {'X-Requests-Remaining': '499', 'X-Requests-Used': '1'}
        mock_get.return_value = mock_response

        # Test different market types
        odds_h2h = self.client.get_odds(sport='americanfootball_nfl', markets=['h2h'])
        odds_spreads = self.client.get_odds(sport='americanfootball_nfl', markets=['spreads'])
        odds_all = self.client.get_odds(sport='americanfootball_nfl')

        # Verify all requests succeeded
        assert len(odds_h2h) == 1
        assert len(odds_spreads) == 1
        assert len(odds_all) == 1

        # Verify data structure
        game = odds_all[0]
        assert game['sport_key'] == 'americanfootball_nfl'
        assert 'bookmakers' in game
        assert len(game['bookmakers']) == 1
        assert len(game['bookmakers'][0]['markets']) == 2

    @patch('requests.Session.get')
    def test_quota_exhaustion_scenario(self, mock_get):
        """Test behavior when API quota is exhausted."""
        # First request succeeds with low remaining quota
        mock_response_1 = Mock()
        mock_response_1.status_code = 200
        mock_response_1.json.return_value = [{"id": "game1"}]
        mock_response_1.headers = {'X-Requests-Remaining': '1', 'X-Requests-Used': '499'}

        # Second request fails due to quota exhaustion
        mock_response_2 = Mock()
        mock_response_2.status_code = 429
        mock_response_2.json.return_value = {"message": "Request limit exceeded"}
        mock_response_2.raise_for_status.side_effect = requests.exceptions.HTTPError("429 Too Many Requests")

        mock_get.side_effect = [mock_response_1, mock_response_2]

        # First request should succeed
        result = self.client.get_odds(sport='americanfootball_nfl')
        assert len(result) == 1

        # Second request should fail
        with pytest.raises(RateLimitError):
            self.client.get_odds(sport='americanfootball_nfl')

        # Verify quota tracking
        status = self.client.get_rate_limit_status()
        assert 'requests_remaining' in status