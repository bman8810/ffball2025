"""
Integration test for dashboard waiver wire endpoint.

Tests the complete flow:
1. Load Feature 003 player stats (real Parquet data)
2. Load Feature 004 league snapshot to filter out rostered players
3. Test position filtering (QB only, RB only, etc.)
4. Test team filtering (BUF only, KC only, etc.)
5. Test name search
6. Test sorting (fantasy_points, projected_points)
7. Test pagination with many players
"""

import pytest
from fastapi.testclient import TestClient

from src.main import app


# Test league ID from Feature 004 integration tests
TEST_LEAGUE_ID = "1257448634111250432"


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)


def test_waiver_wire_endpoint_returns_200(client):
    """Test that waiver wire endpoint returns 200."""
    response = client.get(f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"


def test_waiver_wire_response_structure(client):
    """Test that waiver wire response has correct structure."""
    response = client.get(f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}")
    data = response.json()

    # Verify top-level fields
    assert "players" in data
    assert "total_count" in data
    assert "page" in data
    assert "page_size" in data
    assert "has_more" in data

    assert isinstance(data["players"], list)
    assert isinstance(data["total_count"], int)
    assert isinstance(data["page"], int)
    assert isinstance(data["page_size"], int)
    assert isinstance(data["has_more"], bool)


def test_waiver_wire_excludes_rostered_players(client):
    """Test that waiver wire excludes rostered players."""
    # Get roster to see rostered players
    roster_response = client.get(
        f"/api/dashboard/roster?league_id={TEST_LEAGUE_ID}&user_team_id=1"
    )
    roster_data = roster_response.json()

    # Collect all rostered player IDs
    rostered_player_ids = set()
    for slot in roster_data["starters"]:
        rostered_player_ids.add(slot["player"]["player_id"])
    for slot in roster_data["bench"]:
        rostered_player_ids.add(slot["player"]["player_id"])

    # Get waiver wire
    waiver_response = client.get(f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}")
    waiver_data = waiver_response.json()

    # Verify no rostered players in waiver wire
    waiver_player_ids = {p["player_id"] for p in waiver_data["players"]}
    overlap = rostered_player_ids & waiver_player_ids

    assert len(overlap) == 0, f"Found rostered players in waiver wire: {overlap}"


def test_waiver_wire_position_filter_qb(client):
    """Test position filter for QB only."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&position_filter=QB"
    )
    data = response.json()

    # All players should be QB
    for player in data["players"]:
        assert player["position"] == "QB", f"Expected QB, got {player['position']} for {player['full_name']}"


def test_waiver_wire_position_filter_rb(client):
    """Test position filter for RB only."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&position_filter=RB"
    )
    data = response.json()

    # All players should be RB
    for player in data["players"]:
        assert player["position"] == "RB", f"Expected RB, got {player['position']} for {player['full_name']}"


def test_waiver_wire_position_filter_multiple(client):
    """Test position filter for multiple positions (QB,RB)."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&position_filter=QB,RB"
    )
    data = response.json()

    # All players should be QB or RB
    for player in data["players"]:
        assert player["position"] in ["QB", "RB"], f"Expected QB or RB, got {player['position']}"


def test_waiver_wire_team_filter_buf(client):
    """Test team filter for BUF only."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&team_filter=BUF"
    )
    data = response.json()

    # All players should be from BUF
    for player in data["players"]:
        if player["nfl_team"]:  # Some players might not have team
            assert player["nfl_team"] == "BUF", f"Expected BUF, got {player['nfl_team']} for {player['full_name']}"


def test_waiver_wire_team_filter_multiple(client):
    """Test team filter for multiple teams (BUF,KC)."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&team_filter=BUF,KC"
    )
    data = response.json()

    # All players should be from BUF or KC
    for player in data["players"]:
        if player["nfl_team"]:
            assert player["nfl_team"] in ["BUF", "KC"], f"Expected BUF or KC, got {player['nfl_team']}"


def test_waiver_wire_name_search(client):
    """Test player name search."""
    # Search for common name like "Williams"
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&search=Williams"
    )
    data = response.json()

    # All players should have "Williams" in their name
    for player in data["players"]:
        assert "Williams" in player["full_name"], f"Expected 'Williams' in name, got {player['full_name']}"


def test_waiver_wire_sort_by_fantasy_points(client):
    """Test sorting by fantasy_points descending."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&sort_by=fantasyPoints&sort_dir=desc&limit=10"
    )
    data = response.json()

    players = data["players"]
    if len(players) > 1:
        # Verify descending order
        for i in range(len(players) - 1):
            assert players[i]["fantasy_points"] >= players[i + 1]["fantasy_points"], \
                f"Fantasy points not in descending order: {players[i]['fantasy_points']} < {players[i + 1]['fantasy_points']}"


def test_waiver_wire_sort_ascending(client):
    """Test sorting ascending."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&sort_by=fantasyPoints&sort_dir=asc&limit=10"
    )
    data = response.json()

    players = data["players"]
    if len(players) > 1:
        # Verify ascending order
        for i in range(len(players) - 1):
            assert players[i]["fantasy_points"] <= players[i + 1]["fantasy_points"], \
                f"Fantasy points not in ascending order"


def test_waiver_wire_pagination_limit(client):
    """Test pagination with limit."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&limit=10"
    )
    data = response.json()

    assert len(data["players"]) <= 10
    assert data["page_size"] == 10


def test_waiver_wire_pagination_offset(client):
    """Test pagination with offset."""
    # Get first page
    response1 = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&limit=10&offset=0"
    )
    data1 = response1.json()

    # Get second page
    response2 = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&limit=10&offset=10"
    )
    data2 = response2.json()

    # Verify different players
    if len(data1["players"]) > 0 and len(data2["players"]) > 0:
        player_ids_1 = {p["player_id"] for p in data1["players"]}
        player_ids_2 = {p["player_id"] for p in data2["players"]}

        # No overlap between pages
        assert len(player_ids_1 & player_ids_2) == 0, "Pages should have different players"


def test_waiver_wire_pagination_has_more(client):
    """Test has_more pagination flag."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&limit=10&offset=0"
    )
    data = response.json()

    # If total_count > 10, has_more should be True
    if data["total_count"] > 10:
        assert data["has_more"] is True
    else:
        assert data["has_more"] is False


def test_waiver_wire_combined_filters(client):
    """Test combining position and team filters."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&position_filter=QB&team_filter=BUF"
    )
    data = response.json()

    # All players should be QB from BUF
    for player in data["players"]:
        assert player["position"] == "QB"
        if player["nfl_team"]:
            assert player["nfl_team"] == "BUF"


def test_waiver_wire_player_structure(client):
    """Test that waiver wire players have correct structure."""
    response = client.get(
        f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}&limit=1"
    )
    data = response.json()

    if len(data["players"]) > 0:
        player = data["players"][0]

        # Verify required fields
        assert "player_id" in player
        assert "full_name" in player
        assert "position" in player
        assert "nfl_team" in player
        assert "fantasy_points" in player
        assert "projected_points" in player
        assert "injury_status" in player
        assert "availability_status" in player
        assert "percent_owned" in player
        assert "trending_direction" in player
        assert "stats" in player

        # Verify stats structure
        stats = player["stats"]
        assert "passing_yards" in stats
        assert "passing_tds" in stats
        assert "rushing_yards" in stats
        assert "rushing_tds" in stats
        assert "receptions" in stats
        assert "receiving_yards" in stats
        assert "receiving_tds" in stats


def test_waiver_wire_rate_limit_header(client):
    """Test that rate limit header is present."""
    response = client.get(f"/api/dashboard/waiver-wire?league_id={TEST_LEAGUE_ID}")

    assert "X-RateLimit-Remaining" in response.headers
    assert int(response.headers["X-RateLimit-Remaining"]) > 0
