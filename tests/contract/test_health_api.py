"""Contract tests for health check API endpoint.

These tests validate that the health endpoint returns the expected data structure
as defined in our OpenAPI specification and data models.
"""

import pytest
from datetime import datetime
from typing import Dict, Any

# These imports will fail until the API is implemented (RED phase of TDD)
from src.api.health import get_health_status  # Will fail - not implemented yet
from src.models.health import HealthStatus  # Will fail - not implemented yet


class TestHealthEndpointContract:
    """Test suite for GET /health endpoint contract compliance."""

    def test_health_endpoint_structure(self):
        """Test that health endpoint returns required fields with correct types."""
        # Expected schema based on OpenAPI specification
        expected_fields = {
            'status',
            'timestamp',
            'last_refresh',
            'data_freshness'
        }

        # Call the health endpoint (will fail - function doesn't exist)
        response = get_health_status()

        # Validate response is a dictionary
        assert isinstance(response, dict), "Health response must be a dictionary"

        # Check all required fields are present
        assert set(response.keys()) >= expected_fields, f"Missing required fields. Expected: {expected_fields}, Got: {set(response.keys())}"

        # Validate field types
        assert response['status'] in ['healthy', 'unhealthy'], f"Invalid status: {response['status']}"
        assert isinstance(response['timestamp'], (str, datetime)), "timestamp must be string or datetime"
        assert isinstance(response['last_refresh'], (str, datetime)), "last_refresh must be string or datetime"
        assert isinstance(response['data_freshness'], dict), "data_freshness must be a dictionary"

    def test_health_status_enum_values(self):
        """Test that status field contains only valid enum values."""
        response = get_health_status()

        valid_statuses = {'healthy', 'unhealthy'}
        assert response['status'] in valid_statuses, f"Status must be one of {valid_statuses}"

    def test_data_freshness_structure(self):
        """Test that data_freshness contains all required data domains."""
        response = get_health_status()

        # Expected data domains based on our system design
        expected_domains = {
            'teams',
            'players',
            'games',
            'stats',
            'vegas_lines',
            'injuries'
        }

        data_freshness = response['data_freshness']

        # Check all domains are present
        for domain in expected_domains:
            assert domain in data_freshness, f"Missing data_freshness for domain: {domain}"

            # Each domain should have a timestamp
            domain_timestamp = data_freshness[domain]
            assert isinstance(domain_timestamp, (str, datetime)), f"Domain {domain} timestamp must be string or datetime"

    def test_health_response_when_healthy(self):
        """Test health response structure when system is healthy."""
        response = get_health_status()

        if response['status'] == 'healthy':
            # When healthy, all timestamps should be recent
            assert response['last_refresh'] is not None, "last_refresh should not be None when healthy"
            assert response['data_freshness'] is not None, "data_freshness should not be None when healthy"

            # All data domains should have recent updates
            for domain, timestamp in response['data_freshness'].items():
                assert timestamp is not None, f"Domain {domain} should have timestamp when healthy"

    def test_health_response_serialization(self):
        """Test that health response can be serialized to JSON."""
        import json

        response = get_health_status()

        # Should be able to serialize to JSON (for API responses)
        try:
            json_str = json.dumps(response, default=str)  # default=str for datetime objects
            assert len(json_str) > 0, "Serialized response should not be empty"
        except (TypeError, ValueError) as e:
            pytest.fail(f"Health response should be JSON serializable: {e}")

    def test_health_model_validation(self):
        """Test that health response passes Pydantic model validation."""
        response = get_health_status()

        # Validate with Pydantic model (will fail - model not implemented)
        health_status = HealthStatus(**response)

        # Verify model attributes
        assert hasattr(health_status, 'status')
        assert hasattr(health_status, 'timestamp')
        assert hasattr(health_status, 'last_refresh')
        assert hasattr(health_status, 'data_freshness')

    def test_health_endpoint_performance(self):
        """Test that health endpoint responds quickly."""
        import time

        start_time = time.time()
        response = get_health_status()
        end_time = time.time()

        response_time = end_time - start_time

        # Health check should be fast (under 1 second)
        assert response_time < 1.0, f"Health check too slow: {response_time:.2f}s"

        # Response should not be None
        assert response is not None, "Health endpoint should return a response"

    def test_health_error_handling(self):
        """Test health endpoint error handling when services are down."""
        # This test will be important when we have real dependencies
        # For now, just ensure the function exists and can be called

        try:
            response = get_health_status()
            # Should always return something, even if unhealthy
            assert response is not None
        except Exception as e:
            # If it fails, it should fail gracefully
            pytest.fail(f"Health endpoint should handle errors gracefully: {e}")


# Additional contract validation functions
def validate_timestamp_format(timestamp: Any) -> bool:
    """Validate that timestamp is in expected format."""
    if isinstance(timestamp, datetime):
        return True
    elif isinstance(timestamp, str):
        # Should be ISO format
        try:
            datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return True
        except ValueError:
            return False
    return False


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])