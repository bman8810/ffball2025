"""Recommendations API endpoints."""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Literal, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from src.models.waiver_recommendation import WaiverRecommendation
from src.models.trade_recommendation import TradeRecommendation
from src.services.waiver_analyzer import WaiverAnalyzer
from src.services.trade_analyzer import TradeAnalyzer

router = APIRouter(prefix="/api/v1", tags=["recommendations"])

# Database path
DB_PATH = Path("data/recommendations.db")


@router.get("/recommendations/waiver")
async def get_waiver_recommendations(
    league_id: str = Query(..., description="League identifier"),
    platform: Literal["sleeper", "espn"] = Query(..., description="League platform"),
    user_team_id: str = Query(..., description="User's team ID"),
    max_results: int = Query(10, ge=1, le=50, description="Max recommendations"),
    position_filter: Optional[str] = Query(None, description="Comma-separated positions"),
    force_refresh: bool = Query(False, description="Bypass 1-hour cache"),
) -> dict:
    """
    Get waiver wire player recommendations for a league.

    Returns cached recommendations if available and less than 1 hour old,
    unless force_refresh is True.
    """
    user_id = "session_default"  # TODO: Get from session/auth

    # Check cache first (unless force_refresh)
    if not force_refresh:
        cached = _get_cached_waiver_recommendations(league_id, user_id, user_team_id)
        if cached:
            return {
                "recommendations": [rec.model_dump() for rec in cached],
                "metadata": {
                    "total_count": len(cached),
                    "returned_count": min(len(cached), max_results),
                    "cache_hit": True,
                    "generated_at": cached[0].created_at.isoformat()
                    if cached
                    else None,
                },
            }

    # Generate fresh recommendations
    try:
        # Parse position filter
        pos_filter = None
        if position_filter:
            pos_filter = [p.strip().upper() for p in position_filter.split(",")]

        # Load player stats from Feature 003
        player_stats = _load_player_stats_from_feature_003()

        # Fetch league data (mock for now - should use Feature 004 clients)
        user_roster, available_players = _fetch_league_data(
            league_id, platform, user_team_id
        )

        # Generate recommendations
        analyzer = WaiverAnalyzer(max_recommendations=max_results)
        recommendations = analyzer.analyze(
            league_id=league_id,
            user_id=user_id,
            platform=platform,
            user_roster=user_roster,
            available_players=available_players,
            player_stats=player_stats,
            position_filter=pos_filter,
        )

        # Store in cache
        _store_waiver_recommendations(recommendations)

        return {
            "recommendations": [rec.model_dump() for rec in recommendations],
            "metadata": {
                "total_count": len(recommendations),
                "returned_count": len(recommendations),
                "cache_hit": False,
                "generated_at": datetime.utcnow().isoformat(),
            },
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "external_api_error",
                "message": f"Failed to generate recommendations: {str(e)}",
                "details": {"platform": platform, "league_id": league_id},
            },
        )


@router.get("/recommendations/trades")
async def get_trade_recommendations(
    league_id: str = Query(..., description="League identifier"),
    platform: Literal["sleeper", "espn"] = Query(..., description="League platform"),
    user_team_id: str = Query(..., description="User's team ID"),
    max_results: int = Query(5, ge=1, le=20, description="Max recommendations"),
    force_refresh: bool = Query(False, description="Bypass 1-hour cache"),
) -> dict:
    """
    Get trade recommendations for a league.

    Returns cached recommendations if available and less than 1 hour old,
    unless force_refresh is True.
    """
    user_id = "session_default"  # TODO: Get from session/auth

    # Check cache first (unless force_refresh)
    if not force_refresh:
        cached = _get_cached_trade_recommendations(league_id, user_id, user_team_id)
        if cached:
            return {
                "recommendations": [rec.model_dump() for rec in cached],
                "metadata": {
                    "total_count": len(cached),
                    "returned_count": min(len(cached), max_results),
                    "cache_hit": True,
                    "generated_at": cached[0].created_at.isoformat()
                    if cached
                    else None,
                },
            }

    # Generate fresh recommendations
    try:
        # Load player stats from Feature 003
        player_stats = _load_player_stats_from_feature_003()

        # Fetch league data (mock for now - should use Feature 004 clients)
        user_roster, league_teams = _fetch_league_teams_data(
            league_id, platform, user_team_id
        )

        # Generate recommendations
        analyzer = TradeAnalyzer(max_recommendations=max_results)
        recommendations = analyzer.analyze(
            league_id=league_id,
            user_id=user_id,
            platform=platform,
            user_team_id=user_team_id,
            user_roster=user_roster,
            league_teams=league_teams,
            player_stats=player_stats,
        )

        # Store in cache
        _store_trade_recommendations(recommendations)

        return {
            "recommendations": [rec.model_dump() for rec in recommendations],
            "metadata": {
                "total_count": len(recommendations),
                "returned_count": len(recommendations),
                "cache_hit": False,
                "generated_at": datetime.utcnow().isoformat(),
            },
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "external_api_error",
                "message": f"Failed to generate trade recommendations: {str(e)}",
                "details": {"platform": platform, "league_id": league_id},
            },
        )


# Cache helper functions


def _get_cached_waiver_recommendations(
    league_id: str, user_id: str, user_team_id: str, max_age_hours: int = 1
) -> Optional[List[WaiverRecommendation]]:
    """Get cached waiver recommendations if less than max_age_hours old."""
    if not DB_PATH.exists():
        return None

    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM waiver_recommendations
            WHERE league_id = ? AND user_id = ? AND created_at > ?
            ORDER BY recommendation_score DESC
            """,
            (league_id, user_id, cutoff.isoformat()),
        )

        rows = cursor.fetchall()
        if not rows:
            return None

        # Convert rows to WaiverRecommendation objects
        columns = [desc[0] for desc in cursor.description]
        recommendations = []
        for row in rows:
            rec_dict = dict(zip(columns, row))
            recommendations.append(WaiverRecommendation(**rec_dict))

        return recommendations


def _get_cached_trade_recommendations(
    league_id: str, user_id: str, user_team_id: str, max_age_hours: int = 1
) -> Optional[List[TradeRecommendation]]:
    """Get cached trade recommendations if less than max_age_hours old."""
    if not DB_PATH.exists():
        return None

    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT * FROM trade_recommendations
            WHERE league_id = ? AND user_id = ? AND user_team_id = ? AND created_at > ?
            ORDER BY user_value_gain DESC
            """,
            (league_id, user_id, user_team_id, cutoff.isoformat()),
        )

        rows = cursor.fetchall()
        if not rows:
            return None

        # Convert rows to TradeRecommendation objects
        columns = [desc[0] for desc in cursor.description]
        recommendations = []
        for row in rows:
            rec_dict = dict(zip(columns, row))
            # Parse JSON fields
            import json

            rec_dict["players_out"] = json.loads(rec_dict["players_out"])
            rec_dict["players_in"] = json.loads(rec_dict["players_in"])
            recommendations.append(TradeRecommendation(**rec_dict))

        return recommendations


def _store_waiver_recommendations(recommendations: List[WaiverRecommendation]) -> None:
    """Store waiver recommendations in SQLite cache."""
    if not recommendations:
        return

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        for rec in recommendations:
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


def _store_trade_recommendations(recommendations: List[TradeRecommendation]) -> None:
    """Store trade recommendations in SQLite cache."""
    if not recommendations:
        return

    import json

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        for rec in recommendations:
            cursor.execute(
                """
                INSERT OR REPLACE INTO trade_recommendations
                (id, league_id, user_id, platform, user_team_id, partner_team_id,
                 partner_team_name, players_out, players_in, fairness_score,
                 user_value_gain, partner_value_gain, positional_fit_score,
                 schedule_optimization_score, user_benefit, partner_benefit,
                 trade_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec.id,
                    rec.league_id,
                    rec.user_id,
                    rec.platform,
                    rec.user_team_id,
                    rec.partner_team_id,
                    rec.partner_team_name,
                    json.dumps([p.model_dump() for p in rec.players_out]),
                    json.dumps([p.model_dump() for p in rec.players_in]),
                    rec.fairness_score,
                    rec.user_value_gain,
                    rec.partner_value_gain,
                    rec.positional_fit_score,
                    rec.schedule_optimization_score,
                    rec.user_benefit,
                    rec.partner_benefit,
                    rec.trade_type,
                    rec.created_at.isoformat(),
                ),
            )
        conn.commit()


# Data loading helper functions


def _load_player_stats_from_feature_003() -> List[dict]:
    """
    Load player stats from Feature 003 Parquet files.

    Returns mock data for now - should be replaced with actual Feature 003 loading.
    """
    # TODO: Load from data/historical/season=2025/week=*/stats.parquet
    # For now, return mock data
    return [
        {
            "player_id": "8111",
            "full_name": "Josh Allen",
            "position": "QB",
            "team": "BUF",
            "fantasy_points_ppr": 25.0,
            "recent_points": [28.0, 22.0, 27.0],
            "opponent_ranks": [15, 20, 12, 18],
            "injury_history": [],
            "injury_status": "Healthy",
        },
        {
            "player_id": "4034",
            "full_name": "Derrick Henry",
            "position": "RB",
            "team": "BAL",
            "fantasy_points_ppr": 18.5,
            "recent_points": [20.0, 15.0, 22.0],
            "opponent_ranks": [10, 8, 16, 14],
            "injury_history": [],
            "injury_status": "Healthy",
        },
    ]


def _fetch_league_data(
    league_id: str, platform: str, user_team_id: str
) -> tuple[List[dict], List[dict]]:
    """
    Fetch league data using Feature 004 clients.

    Returns (user_roster, available_players).
    Mock implementation for now.
    """
    # TODO: Use Feature 004 SleeperLeagueClient or ESPNLeagueClient
    user_roster = [
        {
            "player_id": "4034",
            "full_name": "Derrick Henry",
            "position": "RB",
            "team": "BAL",
        },
    ]

    available_players = [
        {"player_id": "8111", "full_name": "Josh Allen", "position": "QB", "team": "BUF"},
    ]

    return user_roster, available_players


def _fetch_league_teams_data(
    league_id: str, platform: str, user_team_id: str
) -> tuple[List[dict], List[dict]]:
    """
    Fetch league teams data using Feature 004 clients.

    Returns (user_roster, league_teams).
    Mock implementation for now.
    """
    # TODO: Use Feature 004 clients
    user_roster = [
        {
            "player_id": "4034",
            "full_name": "Derrick Henry",
            "position": "RB",
            "team": "BAL",
        },
    ]

    league_teams = [
        {
            "team_id": "team_2",
            "team_name": "Team Awesome",
            "roster": [
                {
                    "player_id": "8111",
                    "full_name": "Josh Allen",
                    "position": "QB",
                    "team": "BUF",
                },
            ],
        },
    ]

    return user_roster, league_teams
