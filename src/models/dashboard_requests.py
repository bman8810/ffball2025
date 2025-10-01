"""Pydantic request models for dashboard API endpoints."""

from pydantic import BaseModel, Field


class RosterRequest(BaseModel):
    """Request model for GET /api/dashboard/roster."""

    league_id: str = Field(..., min_length=1, description="League identifier")
    user_team_id: str = Field(..., min_length=1, description="User's team identifier")


class WaiverWireRequest(BaseModel):
    """Request model for GET /api/dashboard/waiver-wire."""

    league_id: str = Field(..., min_length=1, description="League identifier")
    position_filter: list[str] | None = Field(
        None, description="Filter by positions (e.g., ['QB', 'RB'])"
    )
    team_filter: list[str] | None = Field(
        None, description="Filter by NFL teams (e.g., ['BUF', 'KC'])"
    )
    search: str | None = Field(None, max_length=100, description="Player name search")
    sort_by: str = Field(
        default="fantasy_points",
        pattern="^[a-zA-Z_]+$",
        description="Column to sort by",
    )
    sort_dir: str = Field(
        default="desc", pattern="^(asc|desc)$", description="Sort direction"
    )
    limit: int = Field(default=50, ge=1, le=500, description="Page size (1-500)")
    offset: int = Field(default=0, ge=0, description="Pagination offset")


class LeagueStatsRequest(BaseModel):
    """Request model for GET /api/dashboard/league-stats."""

    league_id: str = Field(..., min_length=1, description="League identifier")


class LeaguesRequest(BaseModel):
    """Request model for GET /api/dashboard/leagues."""

    user_id: str | None = Field(None, description="User identifier (optional)")
