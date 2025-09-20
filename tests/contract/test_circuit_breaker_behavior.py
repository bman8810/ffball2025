"""Contract tests for circuit breaker behavior in API clients.

These tests validate the circuit breaker functionality and MUST FAIL
before implementation (TDD RED phase).
"""

import pytest
import time
import requests
from unittest.mock import Mock, patch

# These imports will fail until the implementation exists (RED phase of TDD)
from src.services.base_client import BaseAPIClient
from src.lib.error_handling.circuit_breaker import CircuitBreaker  # Will fail - not implemented yet
from src.lib.error_handling.circuit_breaker import CircuitBreakerError  # Will fail - not implemented yet


class TestCircuitBreakerBehaviorContract:
    """Test suite for circuit breaker behavior contract compliance."""

    def test_base_client_has_circuit_breaker(self):
        """Test that BaseAPIClient has circuit breaker functionality."""
        client = BaseAPIClient("https://api.example.com")

        # Check that client has circuit breaker
        assert hasattr(client, 'circuit_breaker'), "BaseAPIClient should have circuit_breaker attribute"
        assert isinstance(client.circuit_breaker, CircuitBreaker), "circuit_breaker should be CircuitBreaker instance"

    def test_circuit_breaker_closed_state_allows_requests(self):
        """Test that circuit breaker in CLOSED state allows requests."""
        client = BaseAPIClient("https://api.example.com")

        # Ensure circuit starts in CLOSED state
        assert client.circuit_breaker.current_state == 'closed', "Circuit breaker should start in CLOSED state"

        # Mock successful response
        with patch('requests.Session.request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"success": True}
            mock_response.raise_for_status.return_value = None
            mock_request.return_value = mock_response

            # Request should succeed
            result = client._make_request("GET", "/test")
            assert result == {"success": True}
            assert mock_request.call_count == 1

    def test_circuit_breaker_opens_after_failures(self):
        """Test that circuit breaker opens after consecutive failures."""
        client = BaseAPIClient("https://api.example.com")

        # Configure for quick opening (low failure threshold)
        client.circuit_breaker.failure_threshold = 3

        # Mock failing responses
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network unreachable")

            # Make requests until circuit opens
            for i in range(client.circuit_breaker.failure_threshold):
                with pytest.raises(requests.ConnectionError):
                    client._make_request("GET", "/test")

            # Circuit should now be OPEN
            assert client.circuit_breaker.current_state == 'open', "Circuit breaker should be OPEN after failures"

            # Next request should immediately fail with CircuitBreakerError
            with pytest.raises(CircuitBreakerError, match="Circuit breaker is open"):
                client._make_request("GET", "/test")

            # Verify no additional API call was made (circuit breaker prevented it)
            assert mock_request.call_count == client.circuit_breaker.failure_threshold

    def test_circuit_breaker_half_open_after_timeout(self):
        """Test that circuit breaker transitions to HALF_OPEN after recovery timeout."""
        client = BaseAPIClient("https://api.example.com")

        # Configure for quick testing
        client.circuit_breaker.failure_threshold = 2
        client.circuit_breaker.recovery_timeout = 1  # 1 second for testing

        # Force circuit to OPEN state
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            for i in range(client.circuit_breaker.failure_threshold):
                with pytest.raises(requests.ConnectionError):
                    client._make_request("GET", "/test")

        # Circuit should be OPEN
        assert client.circuit_breaker.current_state == 'open'

        # Wait for recovery timeout
        time.sleep(client.circuit_breaker.recovery_timeout + 0.1)

        # Check if circuit allows a test request (HALF_OPEN behavior)
        with patch('requests.Session.request') as mock_request_2:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"success": True}
            mock_response.raise_for_status.return_value = None
            mock_request_2.return_value = mock_response

            # First request after timeout should be allowed (HALF_OPEN)
            result = client._make_request("GET", "/test")
            assert result == {"success": True}

            # Circuit should now be CLOSED again
            assert client.circuit_breaker.current_state == 'closed'

    def test_circuit_breaker_success_threshold_in_half_open(self):
        """Test that circuit breaker requires success threshold in HALF_OPEN state."""
        client = BaseAPIClient("https://api.example.com")

        # Configure circuit breaker
        client.circuit_breaker.failure_threshold = 2
        client.circuit_breaker.success_threshold = 3
        client.circuit_breaker.recovery_timeout = 1

        # Force to OPEN state
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            for i in range(client.circuit_breaker.failure_threshold):
                with pytest.raises(requests.ConnectionError):
                    client._make_request("GET", "/test")

        # Wait for recovery
        time.sleep(client.circuit_breaker.recovery_timeout + 0.1)

        # Mock successful responses
        with patch('requests.Session.request') as mock_request_2:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"success": True}
            mock_response.raise_for_status.return_value = None
            mock_request_2.return_value = mock_response

            # Make successful requests equal to success threshold
            for i in range(client.circuit_breaker.success_threshold):
                result = client._make_request("GET", "/test")
                assert result == {"success": True}

            # Circuit should now be CLOSED
            assert client.circuit_breaker.current_state == 'closed'

    def test_circuit_breaker_failure_in_half_open_returns_to_open(self):
        """Test that failure in HALF_OPEN state returns circuit to OPEN."""
        client = BaseAPIClient("https://api.example.com")

        # Configure circuit breaker
        client.circuit_breaker.failure_threshold = 2
        client.circuit_breaker.recovery_timeout = 1

        # Force to OPEN state
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            for i in range(client.circuit_breaker.failure_threshold):
                with pytest.raises(requests.ConnectionError):
                    client._make_request("GET", "/test")

        # Wait for recovery
        time.sleep(client.circuit_breaker.recovery_timeout + 0.1)

        # Mock failure on first HALF_OPEN attempt
        with patch('requests.Session.request') as mock_request_2:
            mock_request_2.side_effect = requests.ConnectionError("Still failing")

            with pytest.raises(requests.ConnectionError):
                client._make_request("GET", "/test")

            # Circuit should be OPEN again
            assert client.circuit_breaker.current_state == 'open'

    def test_circuit_breaker_state_persistence(self):
        """Test that circuit breaker state persists across requests."""
        client = BaseAPIClient("https://api.example.com")

        # Get initial state
        initial_state = client.circuit_breaker.get_state()

        # Verify state has required fields
        assert 'client_name' in initial_state
        assert 'state' in initial_state
        assert 'failure_count' in initial_state
        assert 'success_count' in initial_state
        assert 'failure_threshold' in initial_state

        # Make a request and verify state is updated
        with patch('requests.Session.request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"success": True}
            mock_response.raise_for_status.return_value = None
            mock_request.return_value = mock_response

            client._make_request("GET", "/test")

            # State should reflect the successful request
            updated_state = client.circuit_breaker.get_state()
            assert updated_state != initial_state, "Circuit breaker state should be updated after request"

    def test_circuit_breaker_metrics_tracking(self):
        """Test that circuit breaker tracks metrics correctly."""
        client = BaseAPIClient("https://api.example.com")

        initial_state = client.circuit_breaker.get_state()
        initial_failures = initial_state['failure_count']

        # Make a failing request
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            with pytest.raises(requests.ConnectionError):
                client._make_request("GET", "/test")

            # Failure count should be incremented
            updated_state = client.circuit_breaker.get_state()
            assert updated_state['failure_count'] == initial_failures + 1

    def test_circuit_breaker_error_contains_context(self):
        """Test that CircuitBreakerError contains useful context."""
        client = BaseAPIClient("https://api.example.com")

        # Force circuit to OPEN
        client.circuit_breaker.failure_threshold = 1
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            with pytest.raises(requests.ConnectionError):
                client._make_request("GET", "/test")

        # Next request should raise CircuitBreakerError with context
        try:
            client._make_request("GET", "/test")
            pytest.fail("Should have raised CircuitBreakerError")
        except CircuitBreakerError as e:
            assert hasattr(e, 'context'), "CircuitBreakerError should have context"
            assert 'client_name' in e.context
            assert 'failure_count' in e.context
            assert 'recovery_timeout' in e.context


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])