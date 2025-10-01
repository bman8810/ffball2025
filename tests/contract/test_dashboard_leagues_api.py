"""Contract test for GET /api/dashboard/leagues endpoint."""

import pytest
from fastapi.testclient import TestClient


def test_leagues_endpoint_contract_success():
    """Verify GET /api/dashboard/leagues returns correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get("/api/dashboard/leagues")

    # Assert 200 response
    assert response.status_code == 200

    # Assert response structure
    data = response.json()
    assert "leagues" in data

    # Assert leagues is a list
    assert isinstance(data["leagues"], list)


def test_leagues_endpoint_contract_league_schema():
    """Verify league objects have correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get("/api/dashboard/leagues")

    assert response.status_code == 200
    data = response.json()

    # Check first league entry
    if len(data["leagues"]) > 0:
        league = data["leagues"][0]
        assert "league_id" in league
        assert "league_name" in league
        assert "platform" in league
        assert "user_team_id" in league
        assert "is_active" in league

        # Assert field types
        assert isinstance(league["league_id"], str)
        assert isinstance(league["league_name"], str)
        assert isinstance(league["platform"], str)
        assert isinstance(league["user_team_id"], str)
        assert isinstance(league["is_active"], bool)

        # Assert platform is valid
        assert league["platform"] in ["sleeper", "espn"]


def test_leagues_endpoint_contract_with_user_id():
    """Verify leagues endpoint supports user_id query parameter."""
    from src.main import app

    client = TestClient(app)
    response = client.get("/api/dashboard/leagues", params={"user_id": "test_user"})

    # Assert 200 response
    assert response.status_code == 200

    data = response.json()
    assert "leagues" in data


def test_leagues_endpoint_contract_empty_leagues():
    """Verify leagues endpoint returns empty array for user with no leagues."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/leagues", params={"user_id": "nonexistent_user"}
    )

    # Assert 200 response (not 404 - empty list is valid)
    assert response.status_code == 200

    data = response.json()
    assert "leagues" in data
    assert isinstance(data["leagues"], list)
