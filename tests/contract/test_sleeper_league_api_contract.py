"""
Contract tests for Sleeper League API.

These tests verify the Sleeper API response schemas match our expectations.
They test against the REAL Sleeper API to catch any breaking changes.

Following TDD: These tests MUST FAIL initially until SleeperLeagueClient is implemented.
"""

import os
import pytest
import requests
from typing import Dict, List, Any


# Test configuration
SLEEPER_API_BASE = "https://api.sleeper.app/v1"
TEST_LEAGUE_ID = os.getenv("SLEEPER_TEST_LEAGUE_ID", "1257448634111250432")
TEST_USER_ID = os.getenv("SLEEPER_TEST_USER_ID", "733162310134280192")  # Numeric user ID
TEST_SEASON = "2025"


class TestSleeperLeagueMetadataContract:
    """Contract tests for GET /league/{league_id} endpoint."""

    def test_sleeper_league_metadata_contract(self):
        """Verify league metadata response schema."""
        # Arrange
        url = f"{SLEEPER_API_BASE}/league/{TEST_LEAGUE_ID}"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Response structure
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        # Assert - Required fields exist
        assert "league_id" in data, "Missing league_id field"
        assert "name" in data, "Missing name field"
        assert "season" in data, "Missing season field"
        assert "settings" in data, "Missing settings field"
        assert "roster_positions" in data, "Missing roster_positions field"
        assert "status" in data, "Missing status field"
        assert "total_rosters" in data, "Missing total_rosters field"
        assert "scoring_settings" in data, "Missing scoring_settings field"

        # Assert - Field types
        assert isinstance(data["league_id"], str), "league_id must be string"
        assert isinstance(data["name"], str), "name must be string"
        assert isinstance(data["season"], str), "season must be string"
        assert isinstance(data["settings"], dict), "settings must be dict"
        assert isinstance(data["roster_positions"], list), "roster_positions must be list"
        assert isinstance(data["status"], str), "status must be string"
        assert isinstance(data["total_rosters"], int), "total_rosters must be int"
        assert isinstance(data["scoring_settings"], dict), "scoring_settings must be dict"

        # Assert - Roster positions are non-empty
        assert len(data["roster_positions"]) > 0, "roster_positions should not be empty"

        # Assert - Total rosters is reasonable (4-20 teams typical)
        assert 4 <= data["total_rosters"] <= 20, f"total_rosters {data['total_rosters']} outside normal range"

        # Assert - Status is valid value
        assert data["status"] in ["pre_draft", "drafting", "in_season", "complete"], \
            f"Invalid status: {data['status']}"


class TestSleeperLeagueRostersContract:
    """Contract tests for GET /league/{league_id}/rosters endpoint."""

    def test_sleeper_league_rosters_contract(self):
        """Verify league rosters response schema."""
        # Arrange
        url = f"{SLEEPER_API_BASE}/league/{TEST_LEAGUE_ID}/rosters"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Response structure
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        # Assert - Response is list
        assert isinstance(data, list), "Response must be a list"
        assert len(data) > 0, "Rosters list should not be empty"

        # Assert - First roster has required fields
        roster = data[0]
        assert "roster_id" in roster, "Missing roster_id field"
        assert "owner_id" in roster, "Missing owner_id field"
        assert "players" in roster, "Missing players field"
        assert "starters" in roster, "Missing starters field"
        assert "settings" in roster, "Missing settings field"

        # Assert - Field types
        assert isinstance(roster["roster_id"], int), "roster_id must be int"
        assert isinstance(roster["owner_id"], str), "owner_id must be string"
        assert isinstance(roster["players"], list), "players must be list"
        assert isinstance(roster["starters"], list), "starters must be list"
        assert isinstance(roster["settings"], dict), "settings must be dict"

        # Assert - Roster size limits (max 30 players per Sleeper rules)
        assert len(roster["players"]) <= 30, f"Roster has {len(roster['players'])} players, max is 30"

        # Assert - Starters are subset of players
        assert len(roster["starters"]) <= len(roster["players"]), \
            "Starters count should not exceed total players"

        # Assert - Settings has win/loss data
        assert "wins" in roster["settings"], "Missing wins in settings"
        assert "losses" in roster["settings"], "Missing losses in settings"
        assert isinstance(roster["settings"]["wins"], int), "wins must be int"
        assert isinstance(roster["settings"]["losses"], int), "losses must be int"
        assert roster["settings"]["wins"] >= 0, "wins must be non-negative"
        assert roster["settings"]["losses"] >= 0, "losses must be non-negative"


class TestSleeperLeagueMatchupsContract:
    """Contract tests for GET /league/{league_id}/matchups/{week} endpoint."""

    def test_sleeper_league_matchups_contract(self):
        """Verify league matchups response schema."""
        # Arrange
        week = 1  # Test with week 1
        url = f"{SLEEPER_API_BASE}/league/{TEST_LEAGUE_ID}/matchups/{week}"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Response structure
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        # Assert - Response is list
        assert isinstance(data, list), "Response must be a list"

        # If no matchups yet (pre-season), skip detailed validation
        if len(data) == 0:
            pytest.skip("No matchups available yet (league may be pre-season)")

        # Assert - First matchup has required fields
        matchup = data[0]
        assert "roster_id" in matchup, "Missing roster_id field"
        assert "matchup_id" in matchup, "Missing matchup_id field"
        assert "points" in matchup, "Missing points field"
        assert "starters" in matchup, "Missing starters field"

        # Assert - Field types
        assert isinstance(matchup["roster_id"], int), "roster_id must be int"
        assert isinstance(matchup["matchup_id"], (int, type(None))), "matchup_id must be int or null"
        assert isinstance(matchup["points"], (int, float)), "points must be numeric"
        assert isinstance(matchup["starters"], list), "starters must be list"

        # Assert - Points are non-negative
        assert matchup["points"] >= 0, "points must be non-negative"


class TestSleeperUserLeaguesContract:
    """Contract tests for GET /user/{user_id}/leagues/nfl/{season} endpoint."""

    def test_sleeper_user_leagues_contract(self):
        """Verify user leagues discovery response schema."""
        # Arrange
        url = f"{SLEEPER_API_BASE}/user/{TEST_USER_ID}/leagues/nfl/{TEST_SEASON}"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Response structure
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        # Assert - Response is list (may be empty if user has no leagues)
        assert isinstance(data, list), "Response must be a list"

        # If user has leagues, verify structure
        if len(data) > 0:
            league = data[0]
            assert "league_id" in league, "Missing league_id field"
            assert "name" in league, "Missing name field"
            assert "season" in league, "Missing season field"
            assert isinstance(league["league_id"], str), "league_id must be string"
            assert isinstance(league["name"], str), "name must be string"
            assert isinstance(league["season"], str), "season must be string"


class TestSleeperErrorHandlingContract:
    """Contract tests for error scenarios."""

    def test_sleeper_league_not_found(self):
        """Verify 404 handling for non-existent league."""
        # Arrange
        fake_league_id = "99999999999999"
        url = f"{SLEEPER_API_BASE}/league/{fake_league_id}"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Should return 404 or null
        assert response.status_code in [404, 200], "Expected 404 or 200"
        if response.status_code == 200:
            data = response.json()
            assert data is None, "Non-existent league should return null"

    def test_sleeper_rate_limit_headers(self):
        """Verify rate limit information is provided in headers."""
        # Arrange
        url = f"{SLEEPER_API_BASE}/league/{TEST_LEAGUE_ID}"

        # Act
        response = requests.get(url, timeout=10)

        # Assert - Response successful
        assert response.status_code == 200

        # Note: Sleeper doesn't consistently provide rate limit headers
        # but we document the 1000 req/min limit from their docs
        # This test just confirms we can make requests successfully


# Mark all tests with contract marker
pytestmark = pytest.mark.contract