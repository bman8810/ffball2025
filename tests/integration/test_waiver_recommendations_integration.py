"""Integration test for waiver recommendations generation.

This test verifies the complete waiver recommendation pipeline:
1. Load player stats from Feature 003 (Parquet files)
2. Fetch league data from Sleeper API
3. Generate recommendations using WaiverAnalyzer
4. Validate recommendations quality

NOTE: Since implementation exists (T016-T019), these tests should PASS.
In proper TDD, these would have been written first (RED phase).
"""

import pytest
from pathlib import Path

from src.services.waiver_analyzer import WaiverAnalyzer
from src.lib.recommendation_scorer import calculate_waiver_score


def test_waiver_analyzer_initialization():
    """Test WaiverAnalyzer can be initialized with max_recommendations."""
    analyzer = WaiverAnalyzer(max_recommendations=10)
    assert analyzer.max_recommendations == 10

    analyzer_default = WaiverAnalyzer()
    assert analyzer_default.max_recommendations == 10  # Default


def test_waiver_analyzer_empty_available_players():
    """Test WaiverAnalyzer returns empty list when no players available."""
    analyzer = WaiverAnalyzer(max_recommendations=5)

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_roster=[
            {"player_id": "4034", "position": "RB", "full_name": "Derrick Henry"}
        ],
        available_players=[],  # Empty available players
        player_stats=[],
        position_filter=None,
    )

    assert len(recommendations) == 0


def test_waiver_analyzer_with_mock_data():
    """Test WaiverAnalyzer generates recommendations with mock data."""
    analyzer = WaiverAnalyzer(max_recommendations=5)

    # Mock user roster (weak at QB)
    user_roster = [
        {"player_id": "4034", "position": "RB", "full_name": "Derrick Henry", "team": "BAL"},
        {"player_id": "4035", "position": "RB", "full_name": "Aaron Jones", "team": "MIN"},
        {"player_id": "6789", "position": "QB", "full_name": "Baker Mayfield", "team": "TB"},
    ]

    # Mock available players
    available_players = [
        {"player_id": "8111", "position": "QB", "full_name": "Josh Allen", "team": "BUF"},
        {"player_id": "4046", "position": "RB", "full_name": "James Cook", "team": "BUF"},
        {"player_id": "7523", "position": "WR", "full_name": "Amon-Ra St. Brown", "team": "DET"},
    ]

    # Mock player stats
    player_stats = [
        {
            "player_id": "8111",
            "full_name": "Josh Allen",
            "position": "QB",
            "team": "BUF",
            "fantasy_points_ppr": 28.5,
            "recent_points": [30.0, 25.0, 31.0],
            "opponent_ranks": [20, 18, 22, 15],  # Easy schedule
            "injury_history": [],
            "injury_status": "Healthy",
        },
        {
            "player_id": "4046",
            "full_name": "James Cook",
            "position": "RB",
            "team": "BUF",
            "fantasy_points_ppr": 18.2,
            "recent_points": [20.0, 16.0, 19.0],
            "opponent_ranks": [12, 10, 14, 16],
            "injury_history": [],
            "injury_status": "Healthy",
        },
        {
            "player_id": "7523",
            "full_name": "Amon-Ra St. Brown",
            "position": "WR",
            "team": "DET",
            "fantasy_points_ppr": 22.1,
            "recent_points": [25.0, 19.0, 23.0],
            "opponent_ranks": [8, 12, 10, 14],
            "injury_history": [],
            "injury_status": "Healthy",
        },
    ]

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_roster=user_roster,
        available_players=available_players,
        player_stats=player_stats,
        position_filter=None,
    )

    # Assertions
    assert len(recommendations) > 0
    assert len(recommendations) <= 5  # Max recommendations

    for rec in recommendations:
        # Validate all fields exist
        assert hasattr(rec, "id")
        assert hasattr(rec, "player_id")
        assert hasattr(rec, "player_name")
        assert hasattr(rec, "position")
        assert hasattr(rec, "recommendation_score")
        assert hasattr(rec, "projected_points_4wk")
        assert hasattr(rec, "positional_need_score")
        assert hasattr(rec, "rationale")

        # Validate score ranges
        assert 0.0 <= rec.recommendation_score <= 100.0
        assert 0.0 <= rec.positional_need_score <= 1.0
        assert 0.0 <= rec.schedule_strength_score <= 1.0
        assert 0.0 <= rec.injury_risk_score <= 1.0
        assert 0.0 <= rec.recent_trend_score <= 1.0

    # Josh Allen should be top recommendation (QB need + high projections)
    top_rec = recommendations[0]
    assert top_rec.position == "QB"  # Filling positional need


def test_waiver_analyzer_position_filter():
    """Test WaiverAnalyzer respects position filter."""
    analyzer = WaiverAnalyzer(max_recommendations=10)

    user_roster = [
        {"player_id": "4034", "position": "RB", "full_name": "Derrick Henry", "team": "BAL"}
    ]

    available_players = [
        {"player_id": "8111", "position": "QB", "full_name": "Josh Allen", "team": "BUF"},
        {"player_id": "4046", "position": "RB", "full_name": "James Cook", "team": "BUF"},
        {"player_id": "7523", "position": "WR", "full_name": "Amon-Ra St. Brown", "team": "DET"},
    ]

    player_stats = [
        {
            "player_id": "8111",
            "position": "QB",
            "fantasy_points_ppr": 28.5,
            "recent_points": [30.0],
            "opponent_ranks": [20],
            "injury_history": [],
            "injury_status": "Healthy",
        },
        {
            "player_id": "4046",
            "position": "RB",
            "fantasy_points_ppr": 18.2,
            "recent_points": [20.0],
            "opponent_ranks": [12],
            "injury_history": [],
            "injury_status": "Healthy",
        },
        {
            "player_id": "7523",
            "position": "WR",
            "fantasy_points_ppr": 22.1,
            "recent_points": [25.0],
            "opponent_ranks": [8],
            "injury_history": [],
            "injury_status": "Healthy",
        },
    ]

    # Filter to only RB
    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_roster=user_roster,
        available_players=available_players,
        player_stats=player_stats,
        position_filter=["RB"],
    )

    # Should only return RB recommendations
    for rec in recommendations:
        assert rec.position == "RB"


def test_waiver_scoring_calculation():
    """Test waiver scoring function directly."""
    # High-value player with good projections and schedule
    score = calculate_waiver_score(
        projected_points_4wk=100.0,  # High projections
        positional_need=0.9,  # High need
        schedule_strength=0.8,  # Good schedule
        injury_risk=0.95,  # Healthy
        recent_trend=0.85,  # Trending up
    )

    assert 0.0 <= score <= 100.0
    assert score > 70.0  # Should be high score

    # Low-value player
    low_score = calculate_waiver_score(
        projected_points_4wk=20.0,  # Low projections
        positional_need=0.2,  # Low need
        schedule_strength=0.3,  # Tough schedule
        injury_risk=0.5,  # Injury concerns
        recent_trend=0.4,  # Trending down
    )

    assert 0.0 <= low_score <= 100.0
    assert low_score < 40.0  # Should be low score


@pytest.mark.skip(reason="Requires Feature 003 data and live Sleeper API")
def test_waiver_recommendations_with_real_data():
    """
    Integration test with real Feature 003 data and Sleeper API.

    This test would:
    1. Load player stats from data/historical/season=2025/week=*/stats.parquet
    2. Fetch league data from real Sleeper test league
    3. Generate recommendations
    4. Validate recommendations quality

    Skipped until Feature 003 data is available and test league configured.
    """
    pass
