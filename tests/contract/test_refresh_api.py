"""Contract tests for refresh API endpoint.

These tests validate that the refresh endpoint returns the expected response
structure for triggering data refresh jobs.
"""

import pytest
from typing import List, Dict, Any

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.refresh import trigger_refresh, get_refresh_status  # Will fail - not implemented yet
from src.models.refresh import RefreshRequest, RefreshResponse  # Will fail - not implemented yet


class TestRefreshEndpointContract:
    """Test suite for POST /refresh endpoint contract compliance."""

    def test_refresh_request_structure(self):
        """Test that refresh requests have the required structure."""
        # Test refresh request
        request_data = {
            'domains': ['teams', 'players', 'games'],
            'force': False,
            'season': 2024
        }

        response = trigger_refresh(request_data)  # Will fail - function not implemented

        # Required response fields
        required_fields = {
            'job_id',
            'status',
            'domains',
            'started_at'
        }

        assert isinstance(response, dict), "Refresh response must be a dictionary"

        response_fields = set(response.keys())
        missing_fields = required_fields - response_fields
        assert not missing_fields, f"Refresh response missing required fields: {missing_fields}"

    def test_refresh_domains_validation(self):
        """Test that domains field contains only valid data domains."""
        valid_domains = {
            'teams', 'players', 'games', 'stats',
            'vegas_lines', 'injuries', 'weather'
        }

        request_data = {
            'domains': ['teams', 'players'],
            'force': False
        }

        response = trigger_refresh(request_data)

        # Verify domains in response match request
        assert set(response['domains']) == set(request_data['domains'])

        # Test invalid domain
        invalid_request = {
            'domains': ['invalid_domain'],
            'force': False
        }

        with pytest.raises(ValueError):
            trigger_refresh(invalid_request)

    def test_refresh_status_validation(self):
        """Test that status field contains only valid values."""
        request_data = {
            'domains': ['teams'],
            'force': False
        }

        response = trigger_refresh(request_data)

        valid_statuses = {'queued', 'running', 'completed', 'failed'}
        assert response['status'] in valid_statuses, f"Invalid status: {response['status']}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])