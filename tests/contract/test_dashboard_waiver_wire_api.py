"""Contract test for GET /api/dashboard/waiver-wire endpoint."""

import pytest
from fastapi.testclient import TestClient


def test_waiver_wire_endpoint_contract_success():
    """Verify GET /api/dashboard/waiver-wire returns correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/waiver-wire", params={"league_id": "test_league"}
    )

    # Assert 200 response
    assert response.status_code == 200

    # Assert response structure
    data = response.json()
    assert "players" in data
    assert "total_count" in data
    assert "page" in data
    assert "page_size" in data
    assert "has_more" in data

    # Assert players is a list
    assert isinstance(data["players"], list)

    # Assert pagination fields
    assert isinstance(data["total_count"], int)
    assert isinstance(data["page"], int)
    assert isinstance(data["page_size"], int)
    assert isinstance(data["has_more"], bool)


def test_waiver_wire_endpoint_contract_with_filters():
    """Verify waiver-wire endpoint supports position and team filters."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/waiver-wire",
        params={
            "league_id": "test_league",
            "position_filter": "QB,RB",
            "team_filter": "BUF,KC",
            "search": "Allen",
            "sort_by": "fantasy_points",
            "sort_dir": "desc",
            "limit": 50,
            "offset": 0,
        },
    )

    # Assert 200 response
    assert response.status_code == 200

    data = response.json()
    assert "players" in data


def test_waiver_wire_endpoint_contract_invalid_filter():
    """Verify waiver-wire endpoint returns 400 for invalid filters."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/waiver-wire",
        params={"league_id": "test_league", "sort_dir": "invalid"},
    )

    # Assert 400 or 422 response (validation error)
    assert response.status_code in [400, 422]

    data = response.json()
    assert "detail" in data


def test_waiver_wire_endpoint_contract_player_schema():
    """Verify waiver player objects have correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/waiver-wire", params={"league_id": "test_league"}
    )

    assert response.status_code == 200
    data = response.json()

    # Check first player schema
    if len(data["players"]) > 0:
        player = data["players"][0]
        assert "player_id" in player
        assert "full_name" in player
        assert "position" in player
        assert "nfl_team" in player
        assert "fantasy_points" in player
        assert "projected_points" in player
        assert "injury_status" in player
        assert "availability_status" in player
        assert "waiver_priority" in player
        assert "percent_owned" in player
        assert "trending_direction" in player
        assert "recommendation_score" in player
        assert "stats" in player


def test_waiver_wire_endpoint_contract_pagination():
    """Verify waiver-wire endpoint supports limit and offset."""
    from src.main import app

    client = TestClient(app)

    # Request first page
    response1 = client.get(
        "/api/dashboard/waiver-wire",
        params={"league_id": "test_league", "limit": 10, "offset": 0},
    )
    assert response1.status_code == 200
    data1 = response1.json()
    assert len(data1["players"]) <= 10

    # Request second page
    response2 = client.get(
        "/api/dashboard/waiver-wire",
        params={"league_id": "test_league", "limit": 10, "offset": 10},
    )
    assert response2.status_code == 200
    data2 = response2.json()

    # Players should be different
    if len(data1["players"]) > 0 and len(data2["players"]) > 0:
        assert data1["players"][0]["player_id"] != data2["players"][0]["player_id"]
