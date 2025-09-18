"""Contract tests for injuries API endpoint.

These tests validate that the injuries endpoint returns the expected InjuryReport
data model as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any
from datetime import datetime, date

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.injuries import get_injuries, get_injuries_by_player  # Will fail - not implemented yet
from src.models.injury_report import InjuryReport, InjuryReportSchema  # Will fail - not implemented yet


class TestInjuriesEndpointContract:
    """Test suite for GET /injuries endpoint contract compliance."""

    def test_injury_report_structure(self):
        """Test that injury reports have the required fields from our data model."""
        injuries = get_injuries(limit=10)

        # Required fields based on InjuryReport model in data-model.md
        required_fields = {
            'report_id',
            'player_id',
            'report_date',
            'practice_status',
            'game_status'
        }

        for injury in injuries:
            assert isinstance(injury, dict), "Each injury report must be a dictionary"

            # Check all required fields are present
            injury_fields = set(injury.keys())
            missing_fields = required_fields - injury_fields
            assert not missing_fields, f"Injury report missing required fields: {missing_fields}"

    def test_practice_status_validation(self):
        """Test that practice_status contains only valid values."""
        injuries = get_injuries(limit=20)

        valid_practice_statuses = {'Full', 'Limited', 'Did Not Participate', 'N/A'}

        for injury in injuries:
            practice_status = injury['practice_status']
            assert practice_status in valid_practice_statuses, f"Invalid practice_status: {practice_status}"

    def test_game_status_validation(self):
        """Test that game_status contains only valid values."""
        injuries = get_injuries(limit=20)

        valid_game_statuses = {'Probable', 'Questionable', 'Doubtful', 'Out', 'IR'}

        for injury in injuries:
            game_status = injury['game_status']
            assert game_status in valid_game_statuses, f"Invalid game_status: {game_status}"

    def test_injury_severity_validation(self):
        """Test severity field when present."""
        injuries = get_injuries(limit=10)

        valid_severities = {'Minor', 'Moderate', 'Major'}

        for injury in injuries:
            if 'severity' in injury and injury['severity'] is not None:
                severity = injury['severity']
                assert severity in valid_severities, f"Invalid severity: {severity}"

    def test_injury_source_validation(self):
        """Test source field when present."""
        injuries = get_injuries(limit=10)

        valid_sources = {'NFL', 'Team', 'Sleeper', 'Beat Reporter'}

        for injury in injuries:
            if 'source' in injury and injury['source'] is not None:
                source = injury['source']
                assert source in valid_sources, f"Invalid source: {source}"

    def test_injury_schema_validation(self):
        """Test that injuries response validates against Pandera schema."""
        injuries = get_injuries(limit=10)

        # Convert to appropriate format for schema validation
        injuries_df = InjuryReportSchema.validate(injuries)  # Will fail - schema not implemented

        assert len(injuries_df) == len(injuries), "Schema validation should preserve all injuries"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])