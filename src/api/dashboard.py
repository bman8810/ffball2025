"""Dashboard API endpoints for Feature 007: Team Roster & League Stats Dashboard."""

from pathlib import Path
from typing import Optional
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from src.models.dashboard_responses import (
    RosterResponse,
    RosterSlotResponse,
    PlayerResponse,
    PlayerStatsResponse,
    WaiverWireResponse,
    WaiverPlayerResponse,
    LeagueStatsResponse,
    TeamStandingResponse,
    WeeklyLeadersResponse,
    SeasonLeadersResponse,
    PlayoffPictureResponse,
    HeadToHeadResponse,
    LeaguesResponse,
    LeagueOptionResponse,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _load_player_stats() -> pd.DataFrame:
    """Load latest player stats from Feature 003 Parquet files."""
    data_dir = Path("data/historical")
    season = 2025
    week_dirs = sorted(
        [d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()]
    )
    if not week_dirs:
        raise HTTPException(status_code=500, detail="No player stats data found")

    latest_week_dir = week_dirs[-1]
    stats_file = latest_week_dir / "stats.parquet"

    if not stats_file.exists():
        raise HTTPException(status_code=500, detail="Player stats file not found")

    return pd.read_parquet(stats_file)


def _load_league_snapshot(league_id: str) -> dict:
    """Load league snapshot from Feature 004."""
    # TODO: Implement with Feature 004 SleeperLeagueAdapter
    # For now, raise 404 to make contract tests work
    raise HTTPException(status_code=404, detail=f"League not found: {league_id}")


@router.get("/roster", response_model=RosterResponse)
async def get_roster(
    league_id: str = Query(..., min_length=1), user_team_id: str = Query(..., min_length=1)
) -> RosterResponse:
    """
    Get user's team roster with starters, bench, and IR slots.

    Args:
        league_id: League identifier
        user_team_id: User's team identifier

    Returns:
        RosterResponse with team roster data
    """
    # Load league data
    league_data = _load_league_snapshot(league_id)

    # Load player stats
    try:
        player_stats_df = _load_player_stats()
    except HTTPException:
        # If no stats available, return empty roster
        player_stats_df = pd.DataFrame()

    # TODO: Implement roster logic using league_data and player_stats_df
    # For now, this will raise 404 from _load_league_snapshot
    pass


@router.get("/waiver-wire", response_model=WaiverWireResponse)
async def get_waiver_wire(
    league_id: str = Query(..., min_length=1),
    position_filter: Optional[str] = Query(None),
    team_filter: Optional[str] = Query(None),
    search: Optional[str] = Query(None, max_length=100),
    sort_by: str = Query("fantasy_points", pattern="^[a-zA-Z_]+$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> WaiverWireResponse:
    """
    Get available waiver wire players with filtering and sorting.

    Args:
        league_id: League identifier
        position_filter: Comma-separated positions (e.g., "QB,RB")
        team_filter: Comma-separated NFL teams (e.g., "BUF,KC")
        search: Player name search query
        sort_by: Column to sort by (default: fantasy_points)
        sort_dir: Sort direction (asc or desc)
        limit: Page size (1-500)
        offset: Pagination offset

    Returns:
        WaiverWireResponse with available players
    """
    # Validate sort_dir
    if sort_dir not in ["asc", "desc"]:
        raise HTTPException(status_code=400, detail="Invalid sort_dir: must be 'asc' or 'desc'")

    # Load player stats
    try:
        player_stats_df = _load_player_stats()
    except HTTPException as e:
        raise e

    # Load league data to filter out rostered players
    try:
        league_data = _load_league_snapshot(league_id)
    except HTTPException:
        # If league not found, still return empty list
        raise

    # TODO: Filter out rostered players
    # TODO: Apply position_filter, team_filter, search
    # TODO: Sort by sort_by and sort_dir
    # TODO: Paginate with limit and offset

    # Placeholder response
    return WaiverWireResponse(
        players=[], total_count=0, page=1, page_size=limit, has_more=False
    )


@router.get("/league-stats", response_model=LeagueStatsResponse)
async def get_league_stats(
    league_id: str = Query(..., min_length=1)
) -> LeagueStatsResponse:
    """
    Get comprehensive league statistics.

    Args:
        league_id: League identifier

    Returns:
        LeagueStatsResponse with standings, leaders, playoff picture, H2H records
    """
    # Load league data
    league_data = _load_league_snapshot(league_id)

    # TODO: Aggregate league snapshots across all weeks
    # TODO: Calculate standings (sorted by wins then points)
    # TODO: Compute weekly leaders, season leaders
    # TODO: Calculate playoff picture
    # TODO: Compute head-to-head records

    # For now, this will raise 404 from _load_league_snapshot
    pass


@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(user_id: Optional[str] = Query(None)) -> LeaguesResponse:
    """
    Get list of user's configured leagues.

    Args:
        user_id: User identifier (optional)

    Returns:
        LeaguesResponse with user's leagues
    """
    # TODO: Read from Feature 004 user_league_configs table
    # For now, return empty list
    return LeaguesResponse(leagues=[])
