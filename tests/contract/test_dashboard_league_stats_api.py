"""Contract test for GET /api/dashboard/league-stats endpoint."""

import pytest
from fastapi.testclient import TestClient


def test_league_stats_endpoint_contract_success():
    """Verify GET /api/dashboard/league-stats returns correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "test_league"}
    )

    # Assert 200 response
    assert response.status_code == 200

    # Assert response structure
    data = response.json()
    assert "league_id" in data
    assert "league_name" in data
    assert "current_week" in data
    assert "standings" in data
    assert "weekly_leaders" in data
    assert "season_leaders" in data
    assert "playoff_picture" in data
    assert "head_to_head" in data

    # Assert standings is a list
    assert isinstance(data["standings"], list)

    # Assert weekly_leaders is an object
    assert isinstance(data["weekly_leaders"], dict)

    # Assert season_leaders is an object
    assert isinstance(data["season_leaders"], dict)

    # Assert playoff_picture is an object
    assert isinstance(data["playoff_picture"], dict)

    # Assert head_to_head is a list
    assert isinstance(data["head_to_head"], list)


def test_league_stats_endpoint_contract_not_found():
    """Verify GET /api/dashboard/league-stats returns 404 for invalid league_id."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "invalid_league"}
    )

    # Assert 404 response
    assert response.status_code == 404

    # Assert error detail present
    data = response.json()
    assert "detail" in data


def test_league_stats_endpoint_contract_standings_schema():
    """Verify standings objects have correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "test_league"}
    )

    assert response.status_code == 200
    data = response.json()

    # Check first standing entry
    if len(data["standings"]) > 0:
        standing = data["standings"][0]
        assert "team_id" in standing
        assert "team_name" in standing
        assert "wins" in standing
        assert "losses" in standing
        assert "ties" in standing
        assert "points_for" in standing
        assert "points_against" in standing
        assert "rank" in standing


def test_league_stats_endpoint_contract_weekly_leaders_schema():
    """Verify weekly_leaders object has correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "test_league"}
    )

    assert response.status_code == 200
    data = response.json()

    weekly = data["weekly_leaders"]
    assert "top_scoring_team" in weekly
    assert "top_scoring_player" in weekly
    assert "most_transactions" in weekly

    # Check top_scoring_team schema
    assert "team_id" in weekly["top_scoring_team"]
    assert "team_name" in weekly["top_scoring_team"]
    assert "points" in weekly["top_scoring_team"]

    # Check top_scoring_player schema
    assert "player_id" in weekly["top_scoring_player"]
    assert "player_name" in weekly["top_scoring_player"]
    assert "position" in weekly["top_scoring_player"]
    assert "points" in weekly["top_scoring_player"]


def test_league_stats_endpoint_contract_playoff_picture_schema():
    """Verify playoff_picture object has correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "test_league"}
    )

    assert response.status_code == 200
    data = response.json()

    playoff = data["playoff_picture"]
    assert "playoff_teams" in playoff
    assert "playoff_cutoff" in playoff
    assert "clinched" in playoff
    assert "eliminated" in playoff

    # Assert arrays
    assert isinstance(playoff["playoff_teams"], list)
    assert isinstance(playoff["clinched"], list)
    assert isinstance(playoff["eliminated"], list)


def test_league_stats_endpoint_contract_head_to_head_schema():
    """Verify head_to_head objects have correct schema."""
    from src.main import app

    client = TestClient(app)
    response = client.get(
        "/api/dashboard/league-stats", params={"league_id": "test_league"}
    )

    assert response.status_code == 200
    data = response.json()

    # Check first H2H record
    if len(data["head_to_head"]) > 0:
        h2h = data["head_to_head"][0]
        assert "team1_id" in h2h
        assert "team1_name" in h2h
        assert "team2_id" in h2h
        assert "team2_name" in h2h
        assert "team1_wins" in h2h
        assert "team2_wins" in h2h
        assert "ties" in h2h
