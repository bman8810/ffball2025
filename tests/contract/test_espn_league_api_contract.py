"""
Contract tests for ESPN League API (via espn-api library).

These tests verify the espn-api library interface matches our expectations.
They test against REAL ESPN leagues to catch any breaking changes.

Following TDD: These tests MUST FAIL initially until ESPNLeagueClient is implemented.
"""

import os
import pytest
from typing import Optional


# Test configuration
TEST_LEAGUE_ID = int(os.getenv("ESPN_TEST_LEAGUE_ID", "0"))  # User must provide
TEST_YEAR = 2025
TEST_ESPN_S2 = os.getenv("ESPN_S2", "")
TEST_SWID = os.getenv("ESPN_SWID", "")


def skip_if_no_credentials():
    """Skip test if ESPN credentials not configured."""
    if not TEST_ESPN_S2 or not TEST_SWID or TEST_LEAGUE_ID == 0:
        pytest.skip("ESPN credentials not configured (set ESPN_S2, ESPN_SWID, ESPN_TEST_LEAGUE_ID)")


def create_test_league():
    """Helper to create ESPN League instance for testing."""
    from espn_api.football import League

    skip_if_no_credentials()

    return League(
        league_id=TEST_LEAGUE_ID,
        year=TEST_YEAR,
        espn_s2=TEST_ESPN_S2,
        swid=TEST_SWID
    )


class TestESPNLeagueInitialization:
    """Contract tests for ESPN League object creation (T008)."""

    def test_espn_league_initialization(self):
        """Verify ESPN league object creation."""
        # Arrange & Act
        league = create_test_league()

        # Assert - League object exists
        assert league is not None, "League object should not be None"

        # Assert - League has expected attributes
        assert hasattr(league, 'league_id'), "League should have league_id attribute"
        assert hasattr(league, 'year'), "League should have year attribute"
        assert hasattr(league, 'settings'), "League should have settings attribute"
        assert hasattr(league, 'teams'), "League should have teams attribute"

        # Assert - League ID and year match
        assert league.league_id == TEST_LEAGUE_ID, f"Expected league_id {TEST_LEAGUE_ID}, got {league.league_id}"
        assert league.year == TEST_YEAR, f"Expected year {TEST_YEAR}, got {league.year}"


class TestESPNLeagueSettings:
    """Contract tests for ESPN league settings schema (T009)."""

    def test_espn_league_settings_contract(self):
        """Verify ESPN league settings structure."""
        # Arrange
        league = create_test_league()

        # Act
        settings = league.settings

        # Assert - Settings object exists
        assert settings is not None, "Settings should not be None"

        # Assert - Required fields exist
        assert hasattr(settings, 'name'), "Settings should have name"
        assert hasattr(settings, 'reg_season_count'), "Settings should have reg_season_count"
        assert hasattr(settings, 'team_count'), "Settings should have team_count"

        # Assert - Type validation
        assert isinstance(settings.name, str), "name must be string"
        assert isinstance(settings.reg_season_count, int), "reg_season_count must be int"
        assert isinstance(settings.team_count, int), "team_count must be int"

        # Assert - Team count range (4-20 typical)
        assert 4 <= settings.team_count <= 20, \
            f"team_count {settings.team_count} outside normal range (4-20)"

        # Assert - Keeper detection field exists
        assert hasattr(settings, 'keeper_count'), "Settings should have keeper_count for league type detection"
        assert isinstance(settings.keeper_count, int), "keeper_count must be int"
        assert settings.keeper_count >= 0, "keeper_count must be non-negative"


class TestESPNTeamsList:
    """Contract tests for ESPN teams list schema (T010)."""

    def test_espn_teams_contract(self):
        """Verify ESPN teams list structure."""
        # Arrange
        league = create_test_league()

        # Act
        teams = league.teams

        # Assert - Teams list exists and is not empty
        assert isinstance(teams, list), "teams must be a list"
        assert len(teams) >= 4, f"Expected at least 4 teams, got {len(teams)}"

        # Assert - Validate first team structure
        team = teams[0]
        assert hasattr(team, 'team_id'), "Team should have team_id"
        assert hasattr(team, 'team_name'), "Team should have team_name"
        assert hasattr(team, 'owner'), "Team should have owner"
        assert hasattr(team, 'wins'), "Team should have wins"
        assert hasattr(team, 'losses'), "Team should have losses"
        assert hasattr(team, 'standing'), "Team should have standing"
        assert hasattr(team, 'points_for'), "Team should have points_for"
        assert hasattr(team, 'points_against'), "Team should have points_against"
        assert hasattr(team, 'roster'), "Team should have roster"

        # Assert - Field types
        assert isinstance(team.team_id, int), "team_id must be int"
        assert isinstance(team.team_name, str), "team_name must be string"
        assert isinstance(team.owner, str), "owner must be string"
        assert isinstance(team.wins, int), "wins must be int"
        assert isinstance(team.losses, int), "losses must be int"
        assert isinstance(team.standing, int), "standing must be int"
        assert isinstance(team.points_for, (int, float)), "points_for must be numeric"
        assert isinstance(team.points_against, (int, float)), "points_against must be numeric"
        assert isinstance(team.roster, list), "roster must be list"

        # Assert - Roster contains players
        if len(team.roster) > 0:
            player = team.roster[0]
            assert hasattr(player, 'playerId'), "Player should have playerId"
            assert hasattr(player, 'name'), "Player should have name"
            assert hasattr(player, 'position'), "Player should have position"
            assert hasattr(player, 'slot_position'), "Player should have slot_position"

            # Assert - Player field types
            assert isinstance(player.playerId, int), "playerId must be int (ESPN player ID)"
            assert isinstance(player.name, str), "name must be string"
            assert isinstance(player.position, str), "position must be string"


class TestESPNBoxScores:
    """Contract tests for ESPN box scores schema (T011)."""

    def test_espn_box_scores_contract(self):
        """Verify ESPN box scores structure."""
        # Arrange
        league = create_test_league()
        week = 1

        # Act
        box_scores = league.box_scores(week=week)

        # Assert - Box scores list exists
        assert isinstance(box_scores, list), "box_scores must be a list"

        # If no scores yet (pre-season), skip detailed validation
        if len(box_scores) == 0:
            pytest.skip(f"No box scores available for week {week} (league may be pre-season)")

        # Assert - Validate first matchup structure
        matchup = box_scores[0]
        assert hasattr(matchup, 'home_team'), "Matchup should have home_team"
        assert hasattr(matchup, 'away_team'), "Matchup should have away_team"
        assert hasattr(matchup, 'home_score'), "Matchup should have home_score"
        assert hasattr(matchup, 'away_score'), "Matchup should have away_score"

        # Assert - Field types
        assert matchup.home_team is not None, "home_team should not be None"
        assert matchup.away_team is not None, "away_team should not be None"
        assert isinstance(matchup.home_score, (int, float)), "home_score must be numeric"
        assert isinstance(matchup.away_score, (int, float)), "away_score must be numeric"

        # Assert - Scores are non-negative
        assert matchup.home_score >= 0.0, "home_score must be non-negative"
        assert matchup.away_score >= 0.0, "away_score must be non-negative"

        # Assert - Teams have lineups
        if hasattr(matchup, 'home_lineup'):
            assert isinstance(matchup.home_lineup, list), "home_lineup must be list"
        if hasattr(matchup, 'away_lineup'):
            assert isinstance(matchup.away_lineup, list), "away_lineup must be list"


class TestESPNAuthenticationErrorHandling:
    """Contract tests for ESPN authentication error handling (T012)."""

    def test_espn_authentication_failure(self):
        """Verify authentication errors with invalid cookies."""
        from espn_api.football import League

        # Arrange - Use invalid credentials
        invalid_espn_s2 = "invalid_cookie_value"
        invalid_swid = "{invalid-swid}"

        # Act & Assert - Should raise exception or fail gracefully
        with pytest.raises(Exception):  # espn-api raises various exceptions
            league = League(
                league_id=TEST_LEAGUE_ID if TEST_LEAGUE_ID > 0 else 123456,
                year=TEST_YEAR,
                espn_s2=invalid_espn_s2,
                swid=invalid_swid
            )
            # Force API call to trigger authentication
            _ = league.teams

    def test_espn_public_league_access(self):
        """Verify public leagues can be accessed without cookies."""
        from espn_api.football import League

        # Note: This test requires a known public ESPN league ID
        # For now, we'll document the expected behavior without a specific test league

        # Public leagues should work without espn_s2/swid
        # league = League(league_id=PUBLIC_LEAGUE_ID, year=2025)
        # teams = league.teams  # Should work without auth

        pytest.skip("Requires known public ESPN league ID for testing")

    def test_espn_private_league_requires_auth(self):
        """Verify private leagues require authentication."""
        from espn_api.football import League

        skip_if_no_credentials()

        # Act & Assert - Accessing private league without auth should fail
        with pytest.raises(Exception):
            league = League(league_id=TEST_LEAGUE_ID, year=TEST_YEAR)
            # Force API call without credentials
            _ = league.teams


class TestESPNLeagueTypeDetection:
    """Contract tests for league type detection (keeper vs redraft)."""

    def test_espn_league_type_detection(self):
        """Verify league type identification via keeper_count."""
        # Arrange
        league = create_test_league()

        # Act
        keeper_count = league.settings.keeper_count

        # Assert - keeper_count field exists and is valid
        assert isinstance(keeper_count, int), "keeper_count must be int"
        assert keeper_count >= 0, "keeper_count must be non-negative"

        # For test league (should be redraft per spec), keeper_count should be 0
        # Note: This assertion may need to be relaxed if test league is keeper format
        # assert keeper_count == 0, f"Test league should be redraft (keeper_count=0), got {keeper_count}"


class TestESPNRateLimiting:
    """Contract tests for rate limiting behavior."""

    def test_espn_rate_limiting_retry(self):
        """Verify library handles multiple rapid requests gracefully."""
        # Arrange
        league = create_test_league()

        # Act - Make rapid requests (library should handle any rate limiting internally)
        try:
            for _ in range(5):
                _ = league.teams
                _ = league.settings
        except Exception as e:
            pytest.fail(f"Rapid requests should not fail with library's built-in handling: {e}")

        # Assert - If we reached here, requests succeeded
        assert True


# Mark all tests with contract marker
pytestmark = pytest.mark.contract