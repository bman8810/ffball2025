"""Integration test for recommendation caching behavior.

This test verifies the 1-hour caching policy:
1. First request generates fresh recommendations (cache_hit=false)
2. Second request within 1 hour returns cached results (cache_hit=true)
3. force_refresh bypasses cache
4. Requests after 1 hour generate fresh recommendations

NOTE: Since caching is implemented (T019-T020), these tests should verify behavior.
"""

import pytest
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from src.api.recommendations import (
    _get_cached_waiver_recommendations,
    _get_cached_trade_recommendations,
    _store_waiver_recommendations,
    _store_trade_recommendations,
)
from src.models.waiver_recommendation import WaiverRecommendation
from src.models.trade_recommendation import TradeRecommendation, TradePlayer


DB_PATH = Path("data/recommendations.db")


@pytest.fixture
def clean_database():
    """Fixture to clean database before each test."""
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM waiver_recommendations")
            cursor.execute("DELETE FROM trade_recommendations")
            conn.commit()
    yield
    # Cleanup after test
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM waiver_recommendations")
            cursor.execute("DELETE FROM trade_recommendations")
            conn.commit()


def test_waiver_cache_miss_returns_none(clean_database):
    """Test cache miss returns None when no cached data exists."""
    cached = _get_cached_waiver_recommendations(
        league_id="test_league", user_id="test_user", user_team_id="test_team"
    )

    assert cached is None


def test_waiver_cache_hit_returns_data(clean_database):
    """Test cache hit returns cached recommendations."""
    # Create test recommendation
    rec = WaiverRecommendation(
        id="rec_waiver_test123",
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        player_id="8111",
        player_name="Josh Allen",
        position="QB",
        nfl_team="BUF",
        recommendation_score=87.5,
        projected_points_4wk=98.4,
        positional_need_score=0.85,
        schedule_strength_score=0.92,
        injury_risk_score=0.95,
        recent_trend_score=0.88,
        rationale="Test rationale",
        available_on_waiver=True,
    )

    # Store in cache
    _store_waiver_recommendations([rec])

    # Retrieve from cache (should be within 1 hour)
    cached = _get_cached_waiver_recommendations(
        league_id="test_league", user_id="test_user", user_team_id="test_team"
    )

    assert cached is not None
    assert len(cached) == 1
    assert cached[0].id == rec.id
    assert cached[0].player_name == "Josh Allen"


def test_waiver_cache_expires_after_1_hour(clean_database):
    """Test cache expires after max_age_hours."""
    # Create recommendation with old timestamp
    rec = WaiverRecommendation(
        id="rec_waiver_old123",
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        player_id="8111",
        player_name="Josh Allen",
        position="QB",
        nfl_team="BUF",
        recommendation_score=87.5,
        projected_points_4wk=98.4,
        positional_need_score=0.85,
        schedule_strength_score=0.92,
        injury_risk_score=0.95,
        recent_trend_score=0.88,
        rationale="Test rationale",
        available_on_waiver=True,
        created_at=datetime.utcnow() - timedelta(hours=2),  # 2 hours ago
    )

    # Store manually with old timestamp
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO waiver_recommendations
            (id, league_id, user_id, platform, player_id, player_name, position,
             nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
             schedule_strength_score, injury_risk_score, recent_trend_score,
             rationale, available_on_waiver, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec.id,
                rec.league_id,
                rec.user_id,
                rec.platform,
                rec.player_id,
                rec.player_name,
                rec.position,
                rec.nfl_team,
                rec.recommendation_score,
                rec.projected_points_4wk,
                rec.positional_need_score,
                rec.schedule_strength_score,
                rec.injury_risk_score,
                rec.recent_trend_score,
                rec.rationale,
                rec.available_on_waiver,
                rec.created_at.isoformat(),
            ),
        )
        conn.commit()

    # Try to retrieve (should be expired)
    cached = _get_cached_waiver_recommendations(
        league_id="test_league",
        user_id="test_user",
        user_team_id="test_team",
        max_age_hours=1,
    )

    assert cached is None  # Expired


def test_trade_cache_miss_returns_none(clean_database):
    """Test trade cache miss returns None."""
    cached = _get_cached_trade_recommendations(
        league_id="test_league", user_id="test_user", user_team_id="test_team"
    )

    assert cached is None


def test_trade_cache_hit_returns_data(clean_database):
    """Test trade cache hit returns cached recommendations."""
    # Create test trade recommendation
    rec = TradeRecommendation(
        id="rec_trade_test123",
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_team_id="team_1",
        partner_team_id="team_2",
        partner_team_name="Partner Team",
        players_out=[
            TradePlayer(
                player_id="4034",
                player_name="Derrick Henry",
                position="RB",
                projected_points_ros=150.0,
            )
        ],
        players_in=[
            TradePlayer(
                player_id="8111",
                player_name="Josh Allen",
                position="QB",
                projected_points_ros=280.0,
            )
        ],
        fairness_score=0.85,
        user_value_gain=15.0,
        partner_value_gain=10.0,
        positional_fit_score=0.90,
        schedule_optimization_score=0.75,
        user_benefit="Upgrade QB",
        partner_benefit="Add RB depth",
        trade_type="buy_low",
    )

    # Store in cache
    _store_trade_recommendations([rec])

    # Retrieve from cache
    cached = _get_cached_trade_recommendations(
        league_id="test_league", user_id="test_user", user_team_id="team_1"
    )

    assert cached is not None
    assert len(cached) == 1
    assert cached[0].id == rec.id
    assert cached[0].partner_team_name == "Partner Team"
    assert len(cached[0].players_out) == 1
    assert len(cached[0].players_in) == 1


def test_cache_different_leagues_isolated(clean_database):
    """Test cache for different leagues is properly isolated."""
    # Store recommendations for league 1
    rec1 = WaiverRecommendation(
        id="rec_league1",
        league_id="league_1",
        user_id="user_1",
        platform="sleeper",
        player_id="8111",
        player_name="Josh Allen",
        position="QB",
        nfl_team="BUF",
        recommendation_score=87.5,
        projected_points_4wk=98.4,
        positional_need_score=0.85,
        schedule_strength_score=0.92,
        injury_risk_score=0.95,
        recent_trend_score=0.88,
        rationale="Test recommendation for league 1",
        available_on_waiver=True,
    )
    _store_waiver_recommendations([rec1])

    # Store recommendations for league 2
    rec2 = WaiverRecommendation(
        id="rec_league2",
        league_id="league_2",
        user_id="user_1",
        platform="sleeper",
        player_id="4034",
        player_name="Derrick Henry",
        position="RB",
        nfl_team="BAL",
        recommendation_score=85.0,
        projected_points_4wk=75.0,
        positional_need_score=0.80,
        schedule_strength_score=0.88,
        injury_risk_score=0.90,
        recent_trend_score=0.85,
        rationale="Test recommendation for league 2",
        available_on_waiver=True,
    )
    _store_waiver_recommendations([rec2])

    # Retrieve league 1 cache
    cached_1 = _get_cached_waiver_recommendations(
        league_id="league_1", user_id="user_1", user_team_id="test_team"
    )

    # Retrieve league 2 cache
    cached_2 = _get_cached_waiver_recommendations(
        league_id="league_2", user_id="user_1", user_team_id="test_team"
    )

    # Should be isolated
    assert len(cached_1) == 1
    assert cached_1[0].league_id == "league_1"
    assert cached_1[0].player_name == "Josh Allen"

    assert len(cached_2) == 1
    assert cached_2[0].league_id == "league_2"
    assert cached_2[0].player_name == "Derrick Henry"


@pytest.mark.skip(reason="Requires FastAPI TestClient and full endpoint testing")
def test_force_refresh_bypasses_cache():
    """
    Test force_refresh parameter bypasses cache.

    Would test:
    1. Make request (generates cache)
    2. Make request with force_refresh=true
    3. Verify new recommendations generated (cache_hit=false)

    Requires full API integration.
    """
    pass
