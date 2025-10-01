"""Dashboard API endpoints for Feature 007: Team Roster & League Stats Dashboard."""

from pathlib import Path
from typing import Optional
import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Response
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

# Rate limiting configuration: 100 req/min per user
RATE_LIMIT_REQUESTS = 100
RATE_LIMIT_WINDOW = 60  # seconds


def _add_rate_limit_headers(response: Response, remaining: int = RATE_LIMIT_REQUESTS) -> None:
    """Add rate limiting headers to response."""
    response.headers["X-RateLimit-Remaining"] = str(remaining)


def _load_player_stats() -> pd.DataFrame:
    """
    Load latest player stats from Feature 003 Parquet files.

    Raises:
        HTTPException: 500 if data loading fails
    """
    try:
        data_dir = Path("data/historical")
        season = 2025
        week_dirs = sorted(
            [d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()]
        )
        if not week_dirs:
            raise HTTPException(
                status_code=500,
                detail="Failed to load player data: No player stats data found"
            )

        latest_week_dir = week_dirs[-1]
        stats_file = latest_week_dir / "stats.parquet"

        if not stats_file.exists():
            raise HTTPException(
                status_code=500,
                detail="Failed to load player data: Player stats file not found"
            )

        return pd.read_parquet(stats_file)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load player data: {str(e)}"
        )


def _load_league_snapshot(league_id: str, week: Optional[int] = None):
    """
    Load league snapshot from Feature 004.

    Args:
        league_id: League identifier
        week: NFL week number (defaults to current week)

    Returns:
        LeagueSnapshot: Complete league snapshot

    Raises:
        HTTPException: 404 if league not found, 500 if data loading fails
    """
    try:
        from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter
        from src.models.league_snapshot import LeagueSnapshot

        # Default to week 4 if not specified (current week in season)
        if week is None:
            week = 4

        adapter = SleeperLeagueAdapter()
        snapshot = adapter.fetch_snapshot(league_id, week)
        return snapshot
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=f"League not found: {league_id}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load league data: {str(e)}"
        )


@router.get("/roster", response_model=RosterResponse)
async def get_roster(
    response: Response,
    league_id: str = Query(..., min_length=1),
    user_team_id: str = Query(..., min_length=1)
) -> RosterResponse:
    """
    Get user's team roster with starters, bench, and IR slots.

    Args:
        response: FastAPI Response object for adding headers
        league_id: League identifier
        user_team_id: User's team identifier

    Returns:
        RosterResponse with team roster data

    Raises:
        HTTPException: 404 if league not found or team not found, 500 if data loading fails
    """
    # Add rate limiting headers
    _add_rate_limit_headers(response)

    # Load league snapshot
    snapshot = _load_league_snapshot(league_id)

    # Find the team
    team = next((t for t in snapshot.teams if t.team_id == user_team_id), None)
    if not team:
        raise HTTPException(status_code=404, detail=f"Team not found: {user_team_id}")

    # Find the roster
    roster = next((r for r in snapshot.rosters if r.team_id == user_team_id), None)
    if not roster:
        raise HTTPException(status_code=404, detail=f"Roster not found for team: {user_team_id}")

    # Load player stats
    try:
        player_stats_df = _load_player_stats()
    except HTTPException:
        player_stats_df = pd.DataFrame()

    # Helper function to safely convert values handling NaN
    def safe_float(value, default=0.0):
        """Convert to float, handling NaN and None."""
        if pd.isna(value) or value is None:
            return default
        return float(value)

    def safe_int(value, default=0):
        """Convert to int, handling NaN and None."""
        if pd.isna(value) or value is None:
            return default
        return int(float(value))

    # Helper function to build player response
    def build_player_response(player_id: str, position: str) -> PlayerResponse:
        # Find player stats
        if not player_stats_df.empty and "player_id" in player_stats_df.columns:
            player_row = player_stats_df[player_stats_df["player_id"] == player_id]
            if not player_row.empty:
                row = player_row.iloc[0]
                return PlayerResponse(
                    player_id=player_id,
                    full_name=str(row.get("player_name", "Unknown")),
                    position=str(row.get("position", position)),
                    nfl_team=str(row.get("team_id", "")),
                    fantasy_points=safe_float(row.get("fantasy_points_ppr")),
                    projected_points=safe_float(row.get("fantasy_points_ppr")),  # Use same for now
                    injury_status="Healthy",
                    stats=PlayerStatsResponse(
                        passing_yards=safe_float(row.get("passing_yards")),
                        passing_tds=safe_int(row.get("passing_tds")),
                        rushing_yards=safe_float(row.get("rushing_yards")),
                        rushing_tds=safe_int(row.get("rushing_tds")),
                        receptions=safe_int(row.get("receptions")),
                        receiving_yards=safe_float(row.get("receiving_yards")),
                        receiving_tds=safe_int(row.get("receiving_tds")),
                    )
                )

        # Return placeholder if no stats found
        return PlayerResponse(
            player_id=player_id,
            full_name=f"Player {player_id}",
            position=position or "FLEX",
            nfl_team="",
            fantasy_points=0.0,
            projected_points=0.0,
            injury_status="Healthy",
            stats=PlayerStatsResponse()
        )

    # Build roster slots for starters
    starters_slots = []
    for slot in roster.slots:
        if slot.designation == "starter":
            starters_slots.append(RosterSlotResponse(
                position=slot.position or "FLEX",
                player=build_player_response(slot.player_id, slot.position),
                is_locked=False
            ))

    # Build roster slots for bench
    bench_slots = []
    for slot in roster.slots:
        if slot.designation == "bench":
            bench_slots.append(RosterSlotResponse(
                position="BN",
                player=build_player_response(slot.player_id, slot.position),
                is_locked=False
            ))

    # Build roster slots for IR (if any)
    ir_slots = []
    for slot in roster.slots:
        if slot.designation == "ir":
            ir_slots.append(RosterSlotResponse(
                position="IR",
                player=build_player_response(slot.player_id, slot.position),
                is_locked=False
            ))

    # Calculate total points from weekly scores
    team_score = next((ws.points for ws in snapshot.weekly_scores if ws.team_id == user_team_id), 0.0)

    return RosterResponse(
        team_id=team.team_id,
        team_name=team.name,
        starters=starters_slots,
        bench=bench_slots,
        ir=ir_slots if ir_slots else None,
        total_points=team_score,
        weekly_rank=0  # TODO: Calculate rank from standings
    )


@router.get("/waiver-wire", response_model=WaiverWireResponse)
async def get_waiver_wire(
    response: Response,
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
        response: FastAPI Response object for adding headers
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

    Raises:
        HTTPException: 400 for invalid filters, 404 if league not found, 500 if data loading fails
    """
    # Add rate limiting headers
    _add_rate_limit_headers(response)

    # Validate sort_dir
    if sort_dir not in ["asc", "desc"]:
        raise HTTPException(status_code=400, detail="Invalid sort_dir: must be 'asc' or 'desc'")

    # Load player stats
    try:
        player_stats_df = _load_player_stats()
    except HTTPException as e:
        raise e

    # Load league data to filter out rostered players
    snapshot = _load_league_snapshot(league_id)

    # Get all rostered player IDs across all teams
    rostered_player_ids = set()
    for roster in snapshot.rosters:
        rostered_player_ids.update(roster.all_players)

    # Filter available players (not rostered)
    available_df = player_stats_df[~player_stats_df["player_id"].isin(rostered_player_ids)].copy()

    # Apply position filter
    if position_filter:
        positions = [p.strip() for p in position_filter.split(",")]
        available_df = available_df[available_df["position"].isin(positions)]

    # Apply team filter
    if team_filter:
        teams = [t.strip() for t in team_filter.split(",")]
        available_df = available_df[available_df["team_id"].isin(teams)]

    # Apply search filter (player name)
    if search:
        available_df = available_df[
            available_df["player_name"].str.contains(search, case=False, na=False)
        ]

    # Sort by column
    sort_col_map = {
        "fantasyPoints": "fantasy_points_ppr",
        "projectedPoints": "fantasy_points_ppr",  # Use same for now
        "percentOwned": "fantasy_points_ppr",  # TODO: Add ownership data
    }
    sort_col = sort_col_map.get(sort_by, "fantasy_points_ppr")

    if sort_col in available_df.columns:
        ascending = (sort_dir == "asc")
        available_df = available_df.sort_values(by=sort_col, ascending=ascending)

    # Calculate pagination
    total_count = len(available_df)
    page = (offset // limit) + 1
    has_more = (offset + limit) < total_count

    # Paginate
    paginated_df = available_df.iloc[offset:offset + limit]

    # Helper functions for safe value conversion
    def safe_float(value, default=0.0):
        """Convert to float, handling NaN and None."""
        if pd.isna(value) or value is None:
            return default
        return float(value)

    def safe_int(value, default=0):
        """Convert to int, handling NaN and None."""
        if pd.isna(value) or value is None:
            return default
        return int(float(value))

    # Build player responses
    players = []
    for _, row in paginated_df.iterrows():
        players.append(WaiverPlayerResponse(
            player_id=str(row.get("player_id", "")),
            full_name=str(row.get("player_name", "Unknown")),
            position=str(row.get("position", "")),
            nfl_team=str(row.get("team_id", "")),
            fantasy_points=safe_float(row.get("fantasy_points_ppr")),
            projected_points=safe_float(row.get("fantasy_points_ppr")),
            injury_status="Healthy",
            availability_status="FreeAgent",  # TODO: Determine waiver status
            waiver_priority=None,
            percent_owned=50.0,  # TODO: Get real ownership data
            trending_direction="stable",
            recommendation_score=None,
            stats=PlayerStatsResponse(
                passing_yards=safe_float(row.get("passing_yards")),
                passing_tds=safe_int(row.get("passing_tds")),
                rushing_yards=safe_float(row.get("rushing_yards")),
                rushing_tds=safe_int(row.get("rushing_tds")),
                receptions=safe_int(row.get("receptions")),
                receiving_yards=safe_float(row.get("receiving_yards")),
                receiving_tds=safe_int(row.get("receiving_tds")),
            )
        ))

    return WaiverWireResponse(
        players=players,
        total_count=total_count,
        page=page,
        page_size=limit,
        has_more=has_more
    )


@router.get("/league-stats", response_model=LeagueStatsResponse)
async def get_league_stats(
    response: Response,
    league_id: str = Query(..., min_length=1)
) -> LeagueStatsResponse:
    """
    Get comprehensive league statistics.

    Args:
        response: FastAPI Response object for adding headers
        league_id: League identifier

    Returns:
        LeagueStatsResponse with standings, leaders, playoff picture, H2H records

    Raises:
        HTTPException: 404 if league not found, 500 if data loading fails
    """
    # Add rate limiting headers
    _add_rate_limit_headers(response)

    # Load league data for current week
    snapshot = _load_league_snapshot(league_id)

    # Calculate standings from team records
    standings = []
    for team in snapshot.teams:
        # Get team's total points from weekly scores
        team_points = sum(
            ws.points for ws in snapshot.weekly_scores if ws.team_id == team.team_id
        )

        standings.append(TeamStandingResponse(
            team_id=team.team_id,
            team_name=team.name,
            wins=team.record.wins,
            losses=team.record.losses,
            ties=team.record.ties,
            points_for=team_points,
            points_against=0.0,  # TODO: Calculate from matchups
            rank=0  # Will be calculated after sorting
        ))

    # Sort standings by wins (desc), then points_for (desc)
    standings.sort(key=lambda x: (x.wins, x.points_for), reverse=True)

    # Assign ranks
    for idx, standing in enumerate(standings, start=1):
        standing.rank = idx

    # Calculate weekly leaders (current week)
    top_team = max(standings, key=lambda x: x.points_for) if standings else None
    weekly_leaders = WeeklyLeadersResponse(
        top_scoring_team={
            "team_id": top_team.team_id if top_team else "",
            "team_name": top_team.team_name if top_team else "",  # Note: team_name is the response field
            "points": top_team.points_for if top_team else 0.0
        },
        top_scoring_player={
            "player_id": "",
            "player_name": "N/A",
            "points": 0.0
        },  # TODO: Calculate from player stats
        most_transactions={
            "team_id": "",
            "team_name": "N/A",
            "count": 0
        }  # TODO: Calculate from transaction history
    )

    # Calculate season leaders
    highest_points_team = max(standings, key=lambda x: x.points_for) if standings else standings[0]
    most_wins_team = max(standings, key=lambda x: x.wins) if standings else standings[0]

    season_leaders = SeasonLeadersResponse(
        highest_total_points=highest_points_team,
        most_wins=most_wins_team,
        most_transactions={
            "team_id": "",
            "team_name": "N/A",
            "count": 0
        }  # TODO: Calculate from transaction history
    )

    # Calculate playoff picture (top 6 teams)
    playoff_cutoff = 6
    playoff_teams = [s.team_id for s in standings[:playoff_cutoff]]

    playoff_picture = PlayoffPictureResponse(
        playoff_teams=playoff_teams,
        playoff_cutoff=playoff_cutoff,
        clinched=[],  # TODO: Calculate based on remaining weeks
        eliminated=[]  # TODO: Calculate based on remaining weeks
    )

    # Calculate head-to-head records
    # For now, return empty list - would need matchup history
    head_to_head = []

    return LeagueStatsResponse(
        league_id=snapshot.league_id,
        league_name=snapshot.league_id,  # TODO: Get league name from metadata
        current_week=snapshot.week,
        standings=standings,
        weekly_leaders=weekly_leaders,
        season_leaders=season_leaders,
        playoff_picture=playoff_picture,
        head_to_head=head_to_head
    )


@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(
    response: Response,
    user_id: Optional[str] = Query(None)
) -> LeaguesResponse:
    """
    Get list of user's configured leagues.

    Args:
        response: FastAPI Response object for adding headers
        user_id: User identifier (optional)

    Returns:
        LeaguesResponse with user's leagues

    Raises:
        HTTPException: 500 if data loading fails
    """
    # Add rate limiting headers
    _add_rate_limit_headers(response)

    # TODO: Read from Feature 004 user_league_configs table
    # For demonstration, return example league configuration
    # In production, this would query a database table with user's league configs

    example_leagues = [
        LeagueOptionResponse(
            league_id="1064592949949526016",  # Example Sleeper league ID
            league_name="Example League",
            platform="sleeper",
            user_team_id="1",
            is_active=True
        )
    ]

    return LeaguesResponse(leagues=example_leagues)
