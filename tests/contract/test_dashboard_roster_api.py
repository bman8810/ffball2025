"""Contract test for GET /api/dashboard/roster endpoint."""

import pytest
from fastapi.testclient import TestClient


def test_roster_endpoint_contract_success():
    """Verify GET /api/dashboard/roster returns correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/roster",
        params={"league_id": "test_league", "user_team_id": "test_team"},
    )

    # Assert 200 response
    assert response.status_code == 200

    # Assert response structure
    data = response.json()
    assert "team_id" in data
    assert "team_name" in data
    assert "starters" in data
    assert "bench" in data
    assert "ir" in data
    assert "total_points" in data
    assert "weekly_rank" in data

    # Assert starters is a list
    assert isinstance(data["starters"], list)

    # Assert bench is a list
    assert isinstance(data["bench"], list)

    # Assert IR is either list or null
    assert data["ir"] is None or isinstance(data["ir"], list)

    # Assert total_points is numeric
    assert isinstance(data["total_points"], (int, float))

    # Assert weekly_rank is numeric
    assert isinstance(data["weekly_rank"], int)


def test_roster_endpoint_contract_not_found():
    """Verify GET /api/dashboard/roster returns 404 for invalid league_id."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/roster",
        params={"league_id": "invalid_league", "user_team_id": "test_team"},
    )

    # Assert 404 response
    assert response.status_code == 404

    # Assert error detail present
    data = response.json()
    assert "detail" in data


def test_roster_endpoint_contract_roster_slot_schema():
    """Verify roster slot objects have correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/roster",
        params={"league_id": "test_league", "user_team_id": "test_team"},
    )

    assert response.status_code == 200
    data = response.json()

    # Check first starter slot schema
    if len(data["starters"]) > 0:
        starter = data["starters"][0]
        assert "position" in starter
        assert "player" in starter
        assert "is_locked" in starter

        # If player is not null, check player schema
        if starter["player"] is not None:
            player = starter["player"]
            assert "player_id" in player
            assert "full_name" in player
            assert "position" in player
            assert "nfl_team" in player
            assert "fantasy_points" in player
            assert "projected_points" in player
            assert "injury_status" in player
            assert "stats" in player
