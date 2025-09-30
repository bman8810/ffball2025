"""Integration test for Dagster recommendation cleanup asset.

This test verifies the 7-day retention policy:
1. Insert old recommendations (> 7 days)
2. Insert recent recommendations (< 7 days)
3. Run cleanup asset
4. Verify old recommendations deleted, recent ones preserved

NOTE: Since cleanup asset exists (T024), these tests should PASS.
"""

import pytest
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from dagster import build_asset_context

from src.assets.recommendation_assets import (
    recommendation_cleanup_asset,
    recommendation_stats_asset,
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


def test_cleanup_removes_old_waiver_recommendations(clean_database):
    """Test cleanup asset removes waiver recommendations older than 7 days."""
    # Insert old recommendation (8 days ago)
    old_date = (datetime.utcnow() - timedelta(days=8)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO waiver_recommendations
            (id, league_id, user_id, platform, player_id, player_name, position,
             nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
             schedule_strength_score, injury_risk_score, recent_trend_score,
             rationale, available_on_waiver, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "rec_old",
                "test_league",
                "test_user",
                "sleeper",
                "8111",
                "Josh Allen",
                "QB",
                "BUF",
                87.5,
                98.4,
                0.85,
                0.92,
                0.95,
                0.88,
                "Old recommendation",
                True,
                old_date,
            ),
        )
        conn.commit()

    # Verify recommendation exists
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM waiver_recommendations WHERE id = ?", ("rec_old",))
        count_before = cursor.fetchone()[0]

    assert count_before == 1

    # Run cleanup
    context = build_asset_context()
    recommendation_cleanup_asset(context)

    # Verify old recommendation deleted
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM waiver_recommendations WHERE id = ?", ("rec_old",))
        count_after = cursor.fetchone()[0]

    assert count_after == 0


def test_cleanup_preserves_recent_waiver_recommendations(clean_database):
    """Test cleanup asset preserves recent waiver recommendations."""
    # Insert recent recommendation (2 days ago)
    recent_date = (datetime.utcnow() - timedelta(days=2)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO waiver_recommendations
            (id, league_id, user_id, platform, player_id, player_name, position,
             nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
             schedule_strength_score, injury_risk_score, recent_trend_score,
             rationale, available_on_waiver, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "rec_recent",
                "test_league",
                "test_user",
                "sleeper",
                "8111",
                "Josh Allen",
                "QB",
                "BUF",
                87.5,
                98.4,
                0.85,
                0.92,
                0.95,
                0.88,
                "Recent recommendation",
                True,
                recent_date,
            ),
        )
        conn.commit()

    # Run cleanup
    context = build_asset_context()
    recommendation_cleanup_asset(context)

    # Verify recent recommendation still exists
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM waiver_recommendations WHERE id = ?", ("rec_recent",))
        count_after = cursor.fetchone()[0]

    assert count_after == 1


def test_cleanup_removes_old_trade_recommendations(clean_database):
    """Test cleanup asset removes trade recommendations older than 7 days."""
    # Insert old trade recommendation (10 days ago)
    old_date = (datetime.utcnow() - timedelta(days=10)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO trade_recommendations
            (id, league_id, user_id, platform, user_team_id, partner_team_id,
             partner_team_name, players_out, players_in, fairness_score,
             user_value_gain, partner_value_gain, positional_fit_score,
             schedule_optimization_score, user_benefit, partner_benefit,
             trade_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "rec_trade_old",
                "test_league",
                "test_user",
                "sleeper",
                "team_1",
                "team_2",
                "Partner Team",
                '[{"player_id": "4034", "player_name": "Derrick Henry", "position": "RB", "projected_points_ros": 150.0}]',
                '[{"player_id": "8111", "player_name": "Josh Allen", "position": "QB", "projected_points_ros": 280.0}]',
                0.85,
                15.0,
                10.0,
                0.90,
                0.75,
                "Upgrade QB",
                "Add RB depth",
                "buy_low",
                old_date,
            ),
        )
        conn.commit()

    # Run cleanup
    context = build_asset_context()
    recommendation_cleanup_asset(context)

    # Verify old trade recommendation deleted
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM trade_recommendations WHERE id = ?", ("rec_trade_old",))
        count_after = cursor.fetchone()[0]

    assert count_after == 0


def test_cleanup_mixed_old_and_recent(clean_database):
    """Test cleanup handles mixed old and recent recommendations correctly."""
    # Insert 2 old + 3 recent waiver recommendations
    old_date = (datetime.utcnow() - timedelta(days=8)).isoformat()
    recent_date = (datetime.utcnow() - timedelta(days=3)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # Old recommendations
        for i in range(2):
            cursor.execute(
                """
                INSERT INTO waiver_recommendations
                (id, league_id, user_id, platform, player_id, player_name, position,
                 nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
                 schedule_strength_score, injury_risk_score, recent_trend_score,
                 rationale, available_on_waiver, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rec_old_{i}",
                    "test_league",
                    "test_user",
                    "sleeper",
                    f"player_{i}",
                    f"Player {i}",
                    "QB",
                    "BUF",
                    80.0,
                    90.0,
                    0.8,
                    0.9,
                    0.95,
                    0.85,
                    "Old",
                    True,
                    old_date,
                ),
            )

        # Recent recommendations
        for i in range(3):
            cursor.execute(
                """
                INSERT INTO waiver_recommendations
                (id, league_id, user_id, platform, player_id, player_name, position,
                 nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
                 schedule_strength_score, injury_risk_score, recent_trend_score,
                 rationale, available_on_waiver, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rec_recent_{i}",
                    "test_league",
                    "test_user",
                    "sleeper",
                    f"player_recent_{i}",
                    f"Player Recent {i}",
                    "RB",
                    "KC",
                    85.0,
                    95.0,
                    0.85,
                    0.92,
                    0.95,
                    0.88,
                    "Recent",
                    True,
                    recent_date,
                ),
            )

        conn.commit()

    # Run cleanup
    context = build_asset_context()
    recommendation_cleanup_asset(context)

    # Verify counts
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM waiver_recommendations")
        total_count = cursor.fetchone()[0]

    assert total_count == 3  # Only recent ones remain


def test_stats_asset_returns_correct_counts(clean_database):
    """Test recommendation_stats_asset returns accurate counts."""
    # Insert test data
    recent_date = (datetime.utcnow() - timedelta(days=1)).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # Insert 5 waiver recommendations
        for i in range(5):
            cursor.execute(
                """
                INSERT INTO waiver_recommendations
                (id, league_id, user_id, platform, player_id, player_name, position,
                 nfl_team, recommendation_score, projected_points_4wk, positional_need_score,
                 schedule_strength_score, injury_risk_score, recent_trend_score,
                 rationale, available_on_waiver, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rec_w_{i}",
                    "test_league",
                    "test_user",
                    "sleeper",
                    f"player_{i}",
                    f"Player {i}",
                    "QB",
                    "BUF",
                    80.0,
                    90.0,
                    0.8,
                    0.9,
                    0.95,
                    0.85,
                    "Test",
                    True,
                    recent_date,
                ),
            )

        # Insert 3 trade recommendations
        for i in range(3):
            cursor.execute(
                """
                INSERT INTO trade_recommendations
                (id, league_id, user_id, platform, user_team_id, partner_team_id,
                 partner_team_name, players_out, players_in, fairness_score,
                 user_value_gain, partner_value_gain, positional_fit_score,
                 schedule_optimization_score, user_benefit, partner_benefit,
                 trade_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rec_t_{i}",
                    "test_league",
                    "test_user",
                    "sleeper",
                    "team_1",
                    "team_2",
                    "Partner",
                    '[]',
                    '[]',
                    0.8,
                    10.0,
                    8.0,
                    0.85,
                    0.75,
                    "Benefit",
                    "Benefit",
                    "balanced",
                    recent_date,
                ),
            )

        conn.commit()

    # Run stats asset
    context = build_asset_context()
    stats = recommendation_stats_asset(context)

    assert stats["waiver_count"] == 5
    assert stats["trade_count"] == 3
    assert stats["total_count"] == 8
    assert stats["database_exists"] is True


@pytest.mark.skip(reason="Requires Dagster dev environment and partitioning")
def test_cleanup_asset_with_dagster_partitioning():
    """
    Test cleanup asset with daily partitions in Dagster.

    Would test:
    1. Materialize cleanup asset with specific partition
    2. Verify metadata logged correctly
    3. Verify partition tracking

    Requires full Dagster environment.
    """
    pass
