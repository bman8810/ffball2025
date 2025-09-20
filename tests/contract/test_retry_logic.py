"""Contract tests for exponential backoff retry logic.

These tests validate the retry behavior in API clients and MUST FAIL
before implementation (TDD RED phase).
"""

import pytest
import time
import requests
from unittest.mock import Mock, patch
from datetime import datetime

# These imports will fail until the implementation exists (RED phase of TDD)
from src.services.base_client import BaseAPIClient  # May exist but missing retry methods
from src.lib.error_handling.retry_config import RetryConfig  # Will fail - not implemented yet


class TestAPIClient(BaseAPIClient):
    """Concrete test implementation of BaseAPIClient for testing."""

    def health_check(self) -> bool:
        """Test implementation of health check."""
        return True


class TestRetryLogicContract:
    """Test suite for exponential backoff retry logic contract compliance."""

    def test_retry_config_model_validation(self):
        """Test that RetryConfig model validates retry parameters."""
        # Test valid configuration
        config = RetryConfig(
            max_attempts=5,
            base_delay=1.0,
            max_delay=60.0,
            exponential_base=2.0,
            jitter=True,
            retry_on_status=[429, 500, 502, 503, 504],
            retry_on_exceptions=["ConnectionError", "Timeout", "HTTPError"]
        )

        assert config.max_attempts == 5
        assert config.base_delay == 1.0
        assert config.max_delay == 60.0
        assert config.exponential_base == 2.0
        assert config.jitter is True

        # Test invalid configuration
        with pytest.raises(ValueError):
            RetryConfig(max_attempts=0)  # Should be >= 1

        with pytest.raises(ValueError):
            RetryConfig(base_delay=0.0)  # Should be > 0

        with pytest.raises(ValueError):
            RetryConfig(max_delay=0.5, base_delay=1.0)  # max_delay should be >= base_delay

    def test_base_client_has_retry_decorator(self):
        """Test that BaseAPIClient methods have retry functionality."""
        client = TestAPIClient("https://api.example.com")

        # Check that client has retry-related methods/attributes
        assert hasattr(client, '_make_request_with_retry'), "BaseAPIClient should have _make_request_with_retry method"
        assert hasattr(client, 'retry_config'), "BaseAPIClient should have retry_config attribute"

        # Verify retry config is instance of RetryConfig
        assert isinstance(client.retry_config, RetryConfig), "retry_config should be RetryConfig instance"

    def test_exponential_backoff_timing(self):
        """Test that retry delays follow exponential backoff pattern."""
        client = TestAPIClient("https://api.example.com")

        # Mock requests to always fail
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network unreachable")

            # Track timing of retry attempts
            start_time = time.time()

            with pytest.raises(requests.ConnectionError):
                client._make_request_with_retry("GET", "/test")

            end_time = time.time()
            total_time = end_time - start_time

            # Should have taken time for multiple retry attempts
            # With exponential backoff: 1s + 2s + 4s + 8s + 16s = 31s minimum
            assert total_time >= 10.0, f"Retry timing too short: {total_time:.2f}s"
            assert total_time <= 120.0, f"Retry timing too long: {total_time:.2f}s"

    def test_retry_attempt_tracking(self):
        """Test that retry attempts are properly tracked and logged."""
        client = TestAPIClient("https://api.example.com")

        retry_attempts = []

        def mock_request_with_tracking(*args, **kwargs):
            retry_attempts.append(time.time())
            raise requests.ConnectionError("Connection failed")

        with patch('requests.Session.request', side_effect=mock_request_with_tracking):
            with pytest.raises(requests.ConnectionError):
                client._make_request_with_retry("GET", "/test")

        # Should have made multiple attempts (default: 5)
        assert len(retry_attempts) == client.retry_config.max_attempts, f"Expected {client.retry_config.max_attempts} attempts, got {len(retry_attempts)}"

        # Verify exponential backoff timing between attempts
        if len(retry_attempts) > 1:
            delays = []
            for i in range(1, len(retry_attempts)):
                delay = retry_attempts[i] - retry_attempts[i-1]
                delays.append(delay)

            # Each delay should be roughly double the previous (exponential backoff)
            # Allow for jitter which can reduce the ratio slightly
            for i in range(1, len(delays)):
                ratio = delays[i] / delays[i-1]
                assert 1.4 <= ratio <= 3.0, f"Delay ratio not exponential: {ratio} between delays {delays[i-1]:.2f}s and {delays[i]:.2f}s"

    def test_retry_on_specific_exceptions(self):
        """Test that retry only occurs for specified exception types."""
        client = TestAPIClient("https://api.example.com")

        # Test that ConnectionError triggers retry
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            with pytest.raises(requests.ConnectionError):
                client._make_request_with_retry("GET", "/test")

            # Should have made multiple attempts
            assert mock_request.call_count == client.retry_config.max_attempts

        # Test that non-retryable exception doesn't trigger retry
        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = ValueError("Invalid input")

            with pytest.raises(ValueError):
                client._make_request_with_retry("GET", "/test")

            # Should have made only 1 attempt (no retry)
            assert mock_request.call_count == 1

    def test_retry_on_specific_status_codes(self):
        """Test that retry occurs for specified HTTP status codes."""
        client = TestAPIClient("https://api.example.com")

        # Test that 500 status triggers retry
        with patch('requests.Session.request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 500
            mock_response.raise_for_status.side_effect = requests.HTTPError("Internal Server Error")
            mock_request.return_value = mock_response

            with pytest.raises(requests.HTTPError):
                client._make_request_with_retry("GET", "/test")

            # Should have made multiple attempts
            assert mock_request.call_count == client.retry_config.max_attempts

        # Test that 404 status doesn't trigger retry (not in retry_on_status)
        with patch('requests.Session.request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_response.raise_for_status.side_effect = requests.HTTPError("Not Found")
            mock_request.return_value = mock_response

            # Import DataNotFoundError to catch the correct exception
            from src.services.base_client import DataNotFoundError
            with pytest.raises(DataNotFoundError):
                client._make_request_with_retry("GET", "/test")

            # Should have made only 1 attempt (no retry for 404)
            assert mock_request.call_count == 1

    def test_successful_request_no_retry(self):
        """Test that successful requests don't trigger retry logic."""
        client = TestAPIClient("https://api.example.com")

        with patch('requests.Session.request') as mock_request:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"success": True}
            mock_response.raise_for_status.return_value = None
            mock_request.return_value = mock_response

            result = client._make_request_with_retry("GET", "/test")

            # Should have made only 1 attempt (successful)
            assert mock_request.call_count == 1
            assert result == {"success": True}

    def test_retry_with_jitter(self):
        """Test that jitter is applied to retry delays."""
        client = TestAPIClient("https://api.example.com")

        # Enable jitter in configuration
        client.retry_config.jitter = True

        delays = []

        def mock_request_with_timing(*args, **kwargs):
            if len(delays) > 0:
                # Calculate delay since last attempt
                current_time = time.time()
                delay = current_time - delays[-1]
                delays.append(current_time)
            else:
                delays.append(time.time())
            raise requests.ConnectionError("Connection failed")

        with patch('requests.Session.request', side_effect=mock_request_with_timing):
            with patch('time.sleep') as mock_sleep:
                with pytest.raises(requests.ConnectionError):
                    client._make_request_with_retry("GET", "/test")

                # Verify that sleep was called with jittered delays
                sleep_calls = [call[0][0] for call in mock_sleep.call_args_list]

                # With jitter, delays should vary slightly from perfect exponential
                for i, delay in enumerate(sleep_calls):
                    expected_base = client.retry_config.base_delay * (client.retry_config.exponential_base ** i)
                    # Jitter should keep delay within reasonable bounds
                    assert 0.5 * expected_base <= delay <= 1.5 * expected_base, f"Jittered delay {delay} not within bounds of base {expected_base}"

    def test_max_delay_enforcement(self):
        """Test that delays don't exceed max_delay setting."""
        client = TestAPIClient("https://api.example.com")
        client.retry_config.max_delay = 10.0  # Low max for testing

        with patch('requests.Session.request') as mock_request:
            mock_request.side_effect = requests.ConnectionError("Network error")

            with patch('time.sleep') as mock_sleep:
                with pytest.raises(requests.ConnectionError):
                    client._make_request_with_retry("GET", "/test")

                # Verify that no sleep call exceeded max_delay
                sleep_calls = [call[0][0] for call in mock_sleep.call_args_list]
                for delay in sleep_calls:
                    assert delay <= client.retry_config.max_delay, f"Delay {delay} exceeded max_delay {client.retry_config.max_delay}"


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])