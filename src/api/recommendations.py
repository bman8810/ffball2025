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

    Loads the latest week of data from the historical Parquet storage.
    """
    data_dir = Path("data/historical")
    season = 2025

    # Find the latest week with data
    week_dirs = sorted([d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()])
    if not week_dirs:
        return []

    latest_week_dir = week_dirs[-1]

    # Load current week player stats
    stats_file = latest_week_dir / "stats.parquet"
    if not stats_file.exists():
        return []

    df = pd.read_parquet(stats_file)

    # Convert DataFrame to list of dicts with required fields
    player_stats = []
    for _, row in df.iterrows():
        # Skip players with missing critical data
        if pd.isna(row.get("player_id")) or pd.isna(row.get("player_name")):
            continue

        player_dict = {
            "player_id": str(row.get("player_id", "")),
            "full_name": row.get("player_name", "Unknown"),
            "position": row.get("position", ""),
            "team": row.get("team_id", ""),
            "fantasy_points_ppr": float(row.get("fantasy_points_ppr", 0.0)) if pd.notna(row.get("fantasy_points_ppr")) else 0.0,
            "recent_points": [],  # Would need multi-week aggregation
            "opponent_ranks": [],  # Would need schedule data
            "injury_history": [],  # Would need injury tracking
            "injury_status": "Unknown",  # Would need injury API
        }
        player_stats.append(player_dict)

    return player_stats


def _fetch_league_data(
    league_id: str, platform: str, user_team_id: str
) -> tuple[List[dict], List[dict]]:
    """
    Fetch league data using Feature 004 clients.

    Returns (user_roster, available_players).
    """
    try:
        if platform == "sleeper":
            from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter

            adapter = SleeperLeagueAdapter()
            # Get current week
            data_dir = Path("data/historical")
            season = 2025
            week_dirs = sorted([d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()])
            current_week = int(week_dirs[-1].name.split("=")[1]) if week_dirs else 1

            # Fetch league snapshot
            snapshot = adapter.fetch_snapshot(league_id, current_week)

            # Find user's roster
            user_roster_obj = next((r for r in snapshot.rosters if r.team_id == user_team_id), None)

            if user_roster_obj:
                user_roster = [{"player_id": player_id, "position": "", "team": ""}
                              for player_id in user_roster_obj.all_players]
            else:
                user_roster = []

            # All rostered players across all teams
            all_rostered = set()
            for roster in snapshot.rosters:
                all_rostered.update(roster.all_players)

            # Load all players from Feature 003 to determine available players
            player_stats = _load_player_stats_from_feature_003()
            available_players = [
                {"player_id": p["player_id"], "full_name": p["full_name"],
                 "position": p["position"], "team": p["team"]}
                for p in player_stats
                if p["player_id"] not in all_rostered
            ]

            return user_roster, available_players

        elif platform == "espn":
            from src.adapters.espn_league_adapter import ESPNLeagueAdapter
            from src.models.user_config import UserLeagueConfig

            # Load ESPN credentials from database
            # For now, return empty lists - would need credentials from user_league_configs
            return [], []

    except Exception as e:
        # Fallback to empty lists if Feature 004 clients fail
        return [], []


def _fetch_league_teams_data(
    league_id: str, platform: str, user_team_id: str
) -> tuple[List[dict], List[dict]]:
    """
    Fetch league teams data using Feature 004 clients.

    Returns (user_roster, league_teams).
    """
    try:
        if platform == "sleeper":
            from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter

            adapter = SleeperLeagueAdapter()
            # Get current week
            data_dir = Path("data/historical")
            season = 2025
            week_dirs = sorted([d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()])
            current_week = int(week_dirs[-1].name.split("=")[1]) if week_dirs else 1

            # Fetch league snapshot
            snapshot = adapter.fetch_snapshot(league_id, current_week)

            # Build user roster
            user_roster_obj = next((r for r in snapshot.rosters if r.team_id == user_team_id), None)
            if user_roster_obj:
                # Load player details from Feature 003
                player_stats = _load_player_stats_from_feature_003()
                player_lookup = {p["player_id"]: p for p in player_stats}

                user_roster = []
                for player_id in user_roster_obj.all_players:
                    player_info = player_lookup.get(player_id, {})
                    user_roster.append({
                        "player_id": player_id,
                        "full_name": player_info.get("full_name", "Unknown"),
                        "position": player_info.get("position", ""),
                        "team": player_info.get("team", ""),
                    })
            else:
                user_roster = []

            # Build league teams list
            league_teams = []
            player_stats = _load_player_stats_from_feature_003()
            player_lookup = {p["player_id"]: p for p in player_stats}

            for team in snapshot.teams:
                # Find corresponding roster
                roster = next((r for r in snapshot.rosters if r.team_id == team.team_id), None)
                if not roster:
                    continue

                team_roster = []
                for player_id in roster.all_players:
                    player_info = player_lookup.get(player_id, {})
                    team_roster.append({
                        "player_id": player_id,
                        "full_name": player_info.get("full_name", "Unknown"),
                        "position": player_info.get("position", ""),
                        "team": player_info.get("team", ""),
                    })

                league_teams.append({
                    "team_id": team.team_id,
                    "team_name": team.name,
                    "roster": team_roster,
                })

            return user_roster, league_teams

        elif platform == "espn":
            from src.adapters.espn_league_adapter import ESPNLeagueAdapter

            # Load ESPN credentials from database
            # For now, return empty lists - would need credentials from user_league_configs
            return [], []

    except Exception as e:
        # Fallback to empty lists if Feature 004 clients fail
        return [], []
