"""Pydantic response models for dashboard API endpoints."""

from pydantic import BaseModel, Field
from typing import Literal


class PlayerStatsResponse(BaseModel):
    """Player statistics in response."""

    passing_yards: float | None = None
    passing_tds: int | None = None
    rushing_yards: float | None = None
    rushing_tds: int | None = None
    receptions: int | None = None
    receiving_yards: float | None = None
    receiving_tds: int | None = None


class PlayerResponse(BaseModel):
    """Player data in response."""

    player_id: str
    full_name: str
    position: str
    nfl_team: str
    fantasy_points: float
    projected_points: float
    injury_status: Literal["Healthy", "Questionable", "Doubtful", "Out", "IR"]
    stats: PlayerStatsResponse


class RosterSlotResponse(BaseModel):
    """Roster slot response model."""

    position: str
    player: PlayerResponse | None
    is_locked: bool


class RosterResponse(BaseModel):
    """Response model for GET /api/dashboard/roster."""

    team_id: str
    team_name: str
    starters: list[RosterSlotResponse]
    bench: list[RosterSlotResponse]
    ir: list[RosterSlotResponse] | None
    total_points: float
    weekly_rank: int


class WaiverPlayerResponse(BaseModel):
    """Waiver wire player response model."""

    player_id: str
    full_name: str
    position: str
    nfl_team: str
    fantasy_points: float
    projected_points: float
    injury_status: Literal["Healthy", "Questionable", "Doubtful", "Out", "IR"]
    availability_status: Literal["Waiver", "FreeAgent"]
    waiver_priority: int | None
    percent_owned: float
    trending_direction: Literal["up", "down", "stable"]
    recommendation_score: float | None
    stats: PlayerStatsResponse


class WaiverWireResponse(BaseModel):
    """Response model for GET /api/dashboard/waiver-wire."""

    players: list[WaiverPlayerResponse]
    total_count: int
    page: int
    page_size: int
    has_more: bool


class TeamStandingResponse(BaseModel):
    """Team standing response model."""

    team_id: str
    team_name: str
    wins: int
    losses: int
    ties: int
    points_for: float
    points_against: float
    rank: int


class WeeklyLeadersResponse(BaseModel):
    """Weekly leaders response model."""

    top_scoring_team: dict
    top_scoring_player: dict
    most_transactions: dict


class SeasonLeadersResponse(BaseModel):
    """Season leaders response model."""

    highest_total_points: TeamStandingResponse
    most_wins: TeamStandingResponse
    most_transactions: dict


class PlayoffPictureResponse(BaseModel):
    """Playoff picture response model."""

    playoff_teams: list[str]
    playoff_cutoff: int
    clinched: list[str]
    eliminated: list[str]


class HeadToHeadResponse(BaseModel):
    """Head-to-head record response model."""

    team1_id: str
    team1_name: str
    team2_id: str
    team2_name: str
    team1_wins: int
    team2_wins: int
    ties: int


class LeagueStatsResponse(BaseModel):
    """Response model for GET /api/dashboard/league-stats."""

    league_id: str
    league_name: str
    current_week: int
    standings: list[TeamStandingResponse]
    weekly_leaders: WeeklyLeadersResponse
    season_leaders: SeasonLeadersResponse
    playoff_picture: PlayoffPictureResponse
    head_to_head: list[HeadToHeadResponse]


class LeagueOptionResponse(BaseModel):
    """League option response model."""

    league_id: str
    league_name: str
    platform: Literal["sleeper", "espn"]
    user_team_id: str
    is_active: bool


class LeaguesResponse(BaseModel):
    """Response model for GET /api/dashboard/leagues."""

    leagues: list[LeagueOptionResponse]
