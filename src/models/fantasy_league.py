"""
League data model for fantasy football leagues (Sleeper and ESPN).

This model represents league metadata including settings, scoring rules,
and roster configuration. Supports both regular redraft leagues.
"""

from datetime import datetime
from typing import Literal, Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator


class League(BaseModel):
    """
    Fantasy football league model.

    Represents league metadata from Sleeper or ESPN platforms.
    Only regular (redraft) leagues are supported per Feature 004 specification.
    """

    # Identity fields
    league_id: str = Field(..., description="Unique league identifier (platform-specific)")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    season: int = Field(..., ge=2020, le=2030, description="League season year")
    name: str = Field(..., min_length=1, description="League name")

    # League type (only redraft/standard supported)
    league_type: Literal["redraft", "standard"] = Field(
        default="redraft",
        description="League type (dynasty/keeper not supported)"
    )

    # League status
    status: Literal["pre_draft", "drafting", "in_season", "complete", "active", "archived"] = Field(
        ...,
        description="Current league status"
    )

    # Team configuration
    team_count: int = Field(..., ge=4, le=20, description="Number of teams in league")
    roster_positions: List[str] = Field(..., description="List of roster positions (QB, RB, WR, etc.)")

    # Scoring configuration
    scoring_type: Literal["standard", "ppr", "half_ppr"] = Field(
        ...,
        description="Scoring system type"
    )

    # Platform-specific settings (stored as JSON)
    settings: Dict[str, Any] = Field(
        default_factory=dict,
        description="Platform-specific league settings"
    )

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("league_type")
    @classmethod
    def validate_league_type(cls, v: str) -> str:
        """Validate only regular leagues are supported."""
        if v not in ["redraft", "standard"]:
            raise ValueError(
                f"League type '{v}' not supported. Only 'redraft' and 'standard' leagues allowed."
            )
        return v

    @field_validator("team_count")
    @classmethod
    def validate_team_count(cls, v: int) -> int:
        """Validate team count is within reasonable range."""
        if not 4 <= v <= 20:
            raise ValueError(f"Team count {v} outside normal range (4-20)")
        return v

    @field_validator("roster_positions")
    @classmethod
    def validate_roster_positions(cls, v: List[str]) -> List[str]:
        """Validate roster positions is non-empty."""
        if not v or len(v) == 0:
            raise ValueError("roster_positions cannot be empty")
        return v

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "league_id": "987654321",
                "platform": "sleeper",
                "season": 2025,
                "name": "Sunday Funday League",
                "league_type": "redraft",
                "status": "in_season",
                "team_count": 12,
                "roster_positions": ["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "FLEX", "K", "DEF", "BN", "BN", "BN", "BN", "BN", "BN"],
                "scoring_type": "ppr",
                "settings": {
                    "playoff_teams": 6,
                    "playoff_week_start": 15,
                    "waiver_type": "faab",
                    "trade_deadline": 13
                },
                "created_at": "2024-08-01T00:00:00Z",
                "updated_at": "2025-01-15T12:30:00Z"
            }
        }