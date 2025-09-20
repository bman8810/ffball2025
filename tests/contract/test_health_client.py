"""Contract tests for GET /health/client/{client_name} endpoint.

These tests validate the health monitoring API contract and MUST FAIL
before implementation (TDD RED phase).
"""

import pytest
from datetime import datetime
from typing import Dict, Any

# These imports will fail until the API is implemented (RED phase of TDD)
from src.api.health import get_client_health  # Will fail - not implemented yet
from src.models.client_health_status import ClientHealthStatus  # Will fail - not implemented yet


class TestHealthClientEndpointContract:
    """Test suite for GET /health/client/{client_name} endpoint contract compliance."""

    def test_get_client_health_structure(self):
        """Test that health endpoint returns required fields with correct types."""
        # Expected schema based on OpenAPI specification
        expected_fields = {
            'client_name',
            'status',
            'success_rate',
            'avg_response_time',
            'total_requests',
            'successful_requests',
            'failed_requests',
            'circuit_breaker_state',
            'last_success',
            'last_failure',
            'rate_limit_remaining'
        }

        # Call the health endpoint (will fail - function doesn't exist)
        response = get_client_health('nfl_data_client')

        # Validate response is a dictionary
        assert isinstance(response, dict), "Health response must be a dictionary"

        # Check all required fields are present
        assert set(response.keys()) >= expected_fields, f"Missing required fields. Expected: {expected_fields}, Got: {set(response.keys())}"

        # Validate field types
        assert response['client_name'] == 'nfl_data_client', f"Invalid client_name: {response['client_name']}"
        assert response['status'] in ['healthy', 'degraded', 'unhealthy'], f"Invalid status: {response['status']}"
        assert isinstance(response['success_rate'], float), "success_rate must be float"
        assert 0.0 <= response['success_rate'] <= 1.0, "success_rate must be between 0.0 and 1.0"
        assert isinstance(response['avg_response_time'], (int, float)), "avg_response_time must be numeric"
        assert response['avg_response_time'] >= 0, "avg_response_time must be non-negative"
        assert isinstance(response['total_requests'], int), "total_requests must be integer"
        assert isinstance(response['successful_requests'], int), "successful_requests must be integer"
        assert isinstance(response['failed_requests'], int), "failed_requests must be integer"
        assert response['circuit_breaker_state'] in ['closed', 'open', 'half_open'], f"Invalid circuit breaker state: {response['circuit_breaker_state']}"

    def test_get_client_health_valid_clients(self):
        """Test health endpoint with all valid client names."""
        valid_clients = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']

        for client_name in valid_clients:
            response = get_client_health(client_name)
            assert response['client_name'] == client_name, f"Client name mismatch for {client_name}"
            assert 'status' in response, f"Missing status for {client_name}"

    def test_get_client_health_invalid_client(self):
        """Test health endpoint with invalid client name."""
        with pytest.raises(ValueError, match="Invalid client name"):
            get_client_health('invalid_client')

    def test_get_client_health_model_validation(self):
        """Test that health response passes Pydantic model validation."""
        response = get_client_health('nfl_data_client')

        # Validate with Pydantic model (will fail - model not implemented)
        health_status = ClientHealthStatus(**response)

        # Verify model attributes
        assert hasattr(health_status, 'client_name')
        assert hasattr(health_status, 'status')
        assert hasattr(health_status, 'success_rate')
        assert hasattr(health_status, 'avg_response_time')
        assert hasattr(health_status, 'circuit_breaker_state')

    def test_get_client_health_performance(self):
        """Test that health endpoint responds quickly."""
        import time

        start_time = time.time()
        response = get_client_health('nfl_data_client')
        end_time = time.time()

        response_time = end_time - start_time

        # Health check should be fast (under 1 second)
        assert response_time < 1.0, f"Health check too slow: {response_time:.2f}s"

        # Response should not be None
        assert response is not None, "Health endpoint should return a response"

    def test_get_client_health_success_rate_calculation(self):
        """Test that success rate is correctly calculated."""
        response = get_client_health('nfl_data_client')

        total = response['total_requests']
        successful = response['successful_requests']
        failed = response['failed_requests']
        success_rate = response['success_rate']

        # Validate basic math
        assert total == successful + failed, "Total requests should equal successful + failed"

        if total > 0:
            expected_rate = successful / total
            assert abs(success_rate - expected_rate) < 0.001, f"Success rate calculation error: expected {expected_rate}, got {success_rate}"
        else:
            assert success_rate == 0.0, "Success rate should be 0.0 when no requests made"

    def test_get_client_health_timestamp_validation(self):
        """Test that timestamp fields are properly formatted."""
        response = get_client_health('nfl_data_client')

        # Check last_success and last_failure are either None or valid timestamps
        if response['last_success'] is not None:
            # Should be ISO format string or datetime object
            if isinstance(response['last_success'], str):
                datetime.fromisoformat(response['last_success'].replace('Z', '+00:00'))
            elif isinstance(response['last_success'], datetime):
                pass  # Valid datetime object
            else:
                pytest.fail(f"Invalid last_success type: {type(response['last_success'])}")

        if response['last_failure'] is not None:
            if isinstance(response['last_failure'], str):
                datetime.fromisoformat(response['last_failure'].replace('Z', '+00:00'))
            elif isinstance(response['last_failure'], datetime):
                pass  # Valid datetime object
            else:
                pytest.fail(f"Invalid last_failure type: {type(response['last_failure'])}")


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])