"""Contract tests for vegas lines API endpoint.

These tests validate that the vegas lines endpoint returns the expected VegasLine
data model as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any
from datetime import datetime

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.vegas_lines import get_vegas_lines, get_lines_by_game  # Will fail - not implemented yet
from src.models.vegas_line import VegasLine, VegasLineSchema  # Will fail - not implemented yet


class TestVegasLinesEndpointContract:
    """Test suite for GET /vegas-lines endpoint contract compliance."""

    def test_vegas_lines_structure(self):
        """Test that vegas lines have the required fields from our data model."""
        lines = get_vegas_lines(limit=10)

        # Required fields based on VegasLine model in data-model.md
        required_fields = {
            'line_id',
            'game_id',
            'sportsbook',
            'line_type',
            'timestamp'
        }

        for line in lines:
            assert isinstance(line, dict), "Each line must be a dictionary"

            # Check all required fields are present
            line_fields = set(line.keys())
            missing_fields = required_fields - line_fields
            assert not missing_fields, f"Vegas line missing required fields: {missing_fields}"

    def test_sportsbook_validation(self):
        """Test that sportsbook field contains only valid sportsbooks."""
        lines = get_vegas_lines(limit=20)

        valid_sportsbooks = {
            'DraftKings', 'FanDuel', 'BetMGM', 'Caesars', 'PointsBet',
            'WynnBET', 'SuperDraft', 'Barstool', 'BetRivers'
        }

        for line in lines:
            sportsbook = line['sportsbook']
            assert sportsbook in valid_sportsbooks, f"Invalid sportsbook: {sportsbook}"

    def test_line_type_validation(self):
        """Test that line_type field contains only valid types."""
        lines = get_vegas_lines(limit=20)

        valid_line_types = {'spread', 'total', 'moneyline'}

        for line in lines:
            line_type = line['line_type']
            assert line_type in valid_line_types, f"Invalid line_type: {line_type}"

    def test_spread_lines_validation(self):
        """Test spread lines have correct structure."""
        spread_lines = get_vegas_lines(line_type='spread', limit=10)

        for line in spread_lines:
            assert line['line_type'] == 'spread'

            # Spread lines should have home_line and away_line
            assert 'home_line' in line, "Spread line missing home_line"
            assert 'away_line' in line, "Spread line missing away_line"

            home_line = line['home_line']
            away_line = line['away_line']

            # Lines should be numbers
            assert isinstance(home_line, (int, float)), "home_line must be numeric"
            assert isinstance(away_line, (int, float)), "away_line must be numeric"

            # Spread lines should sum to 0
            assert abs(home_line + away_line) < 0.01, f"Spread lines should sum to 0: {home_line} + {away_line}"

    def test_total_lines_validation(self):
        """Test total (over/under) lines have correct structure."""
        total_lines = get_vegas_lines(line_type='total', limit=10)

        for line in total_lines:
            assert line['line_type'] == 'total'

            # Total lines should have total_points
            assert 'total_points' in line, "Total line missing total_points"

            total_points = line['total_points']
            assert isinstance(total_points, (int, float)), "total_points must be numeric"
            assert 30 <= total_points <= 70, f"total_points out of reasonable range: {total_points}"

    def test_odds_validation(self):
        """Test that odds are in valid American format."""
        lines = get_vegas_lines(limit=10)

        for line in lines:
            # Check various odds fields if present
            odds_fields = ['home_odds', 'away_odds', 'over_odds', 'under_odds']

            for field in odds_fields:
                if field in line and line[field] is not None:
                    odds = line[field]
                    assert isinstance(odds, int), f"{field} must be integer"
                    # American odds: positive odds +100 to +9999, negative odds -9999 to -100
                    assert (100 <= odds <= 9999) or (-9999 <= odds <= -100), f"Invalid {field}: {odds}"

    def test_timestamp_validation(self):
        """Test that timestamp field contains valid timestamps."""
        lines = get_vegas_lines(limit=5)

        for line in lines:
            timestamp = line['timestamp']
            assert timestamp is not None, "timestamp cannot be None"

            # Should be string (ISO format) or datetime object
            if isinstance(timestamp, str):
                try:
                    datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                except ValueError:
                    pytest.fail(f"timestamp not in valid ISO format: {timestamp}")

    def test_vegas_lines_schema_validation(self):
        """Test that vegas lines response validates against Pandera schema."""
        lines = get_vegas_lines(limit=10)

        # Convert to appropriate format for schema validation
        lines_df = VegasLineSchema.validate(lines)  # Will fail - schema not implemented

        assert len(lines_df) == len(lines), "Schema validation should preserve all lines"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])