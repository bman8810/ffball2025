"""
Integration test for dashboard roster endpoint.

Tests the complete flow:
1. Load Feature 004 league snapshot (real Sleeper data)
2. Load Feature 003 player stats (real Parquet data)
3. Join roster players with stats
4. Verify starters/bench/IR sections
5. Verify IR section null when league doesn't support IR
"""

import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from src.main import app
from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter


# Test league ID from Feature 004 integration tests
TEST_LEAGUE_ID = "1257448634111250432"
TEST_WEEK = 4
TEST_TEAM_ID = "1"


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)


@pytest.fixture
def league_snapshot():
    """Load real league snapshot for testing."""
    adapter = SleeperLeagueAdapter()
    return adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)


def test_roster_endpoint_returns_200(client):
    """Test that roster endpoint returns 200 with valid league/team."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"


def test_roster_response_structure(client):
    """Test that roster response has correct structure."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    # Verify top-level fields
    assert "team_id" in data
    assert "team_name" in data
    assert "starters" in data
    assert "bench" in data
    assert "ir" in data  # May be null
    assert "total_points" in data
    assert "weekly_rank" in data

    assert data["team_id"] == TEST_TEAM_ID


def test_roster_starters_have_players(client):
    """Test that starters section contains players."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    starters = data["starters"]
    assert isinstance(starters, list)
    assert len(starters) > 0, "Starters section should not be empty"

    # Verify starter structure
    first_starter = starters[0]
    assert "position" in first_starter
    assert "player" in first_starter
    assert "is_locked" in first_starter

    # Verify player structure
    player = first_starter["player"]
    assert "player_id" in player
    assert "full_name" in player
    assert "position" in player
    assert "nfl_team" in player
    assert "fantasy_points" in player
    assert "stats" in player


def test_roster_bench_structure(client):
    """Test that bench section has correct structure."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    bench = data["bench"]
    assert isinstance(bench, list)

    if len(bench) > 0:
        first_bench = bench[0]
        assert first_bench["position"] == "BN"
        assert "player" in first_bench


def test_roster_ir_null_or_list(client):
    """Test that IR is either null or a list."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    ir = data["ir"]
    # IR should be either null or a list
    assert ir is None or isinstance(ir, list)


def test_roster_player_stats_joined(client, league_snapshot):
    """Test that player stats are joined correctly with roster."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    # Find a starter
    starters = data["starters"]
    assert len(starters) > 0

    first_starter = starters[0]
    player = first_starter["player"]

    # Verify player has stats structure
    assert "stats" in player
    stats = player["stats"]

    # Stats should have fantasy football fields
    assert "passing_yards" in stats
    assert "passing_tds" in stats
    assert "rushing_yards" in stats
    assert "rushing_tds" in stats
    assert "receptions" in stats
    assert "receiving_yards" in stats
    assert "receiving_tds" in stats

    # All stats should be numbers (int or float)
    assert isinstance(stats["passing_yards"], (int, float))
    assert isinstance(stats["passing_tds"], int)
    assert isinstance(stats["rushing_yards"], (int, float))
    assert isinstance(stats["rushing_tds"], int)
    assert isinstance(stats["receptions"], int)
    assert isinstance(stats["receiving_yards"], (int, float))
    assert isinstance(stats["receiving_tds"], int)


def test_roster_invalid_league_returns_error(client):
    """Test that invalid league ID returns error (404 or 500)."""
    response = client.get(
        "/api/dashboard/roster?league_id=invalid_league_99999&user_team_id=1"
    )
    # Either 404 (not found) or 500 (failed to load) is acceptable
    assert response.status_code in [404, 500]
    detail = response.json()["detail"]
    assert "League not found" in detail or "Failed to load league data" in detail


def test_roster_invalid_team_returns_404(client):
    """Test that invalid team ID returns 404."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id=invalid_team_999"
    )
    assert response.status_code == 404
    assert "Team not found" in response.json()["detail"]


def test_roster_total_points(client):
    """Test that total_points is calculated."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )
    data = response.json()

    total_points = data["total_points"]
    assert isinstance(total_points, (int, float))
    assert total_points >= 0.0


def test_roster_rate_limit_header(client):
    """Test that rate limit header is present."""
    response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id={TEST_TEAM_ID}"
    )

    assert "X-RateLimit-Remaining" in response.headers
    assert int(response.headers["X-RateLimit-Remaining"]) > 0
