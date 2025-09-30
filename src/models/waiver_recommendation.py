"""Waiver recommendation data model."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class WaiverRecommendation(BaseModel):
    """Waiver wire player recommendation."""

    id: str = Field(..., description="UUID for recommendation")
    league_id: str = Field(..., description="League identifier")
    user_id: str = Field(..., description="User identifier (session-based)")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Player information
    player_id: str = Field(..., description="Sleeper canonical player ID")
    player_name: str = Field(..., min_length=1, description="Player full name")
    position: str = Field(
        ..., pattern="^(QB|RB|WR|TE|K|DEF)$", description="Position"
    )
    nfl_team: str = Field(..., description="NFL team abbreviation")

    # Recommendation scoring
    recommendation_score: float = Field(
        ..., ge=0.0, le=100.0, description="Overall recommendation score (0-100)"
    )
    projected_points_4wk: float = Field(
        ..., ge=0.0, description="Projected points next 4 weeks"
    )
    positional_need_score: float = Field(
        ..., ge=0.0, le=1.0, description="How badly position is needed (0-1)"
    )
    schedule_strength_score: float = Field(
        ..., ge=0.0, le=1.0, description="Schedule favorability (0-1)"
    )
    injury_risk_score: float = Field(
        ..., ge=0.0, le=1.0, description="Injury risk (0=high risk, 1=low risk)"
    )
    recent_trend_score: float = Field(
        ..., ge=0.0, le=1.0, description="Recent performance trend (0-1)"
    )

    # Contextual information
    rationale: str = Field(..., min_length=10, description="Human-readable explanation")
    available_on_waiver: bool = Field(
        default=True, description="Is player currently available"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Recommendation timestamp"
    )

    # Validation
    @field_validator("player_id")
    @classmethod
    def validate_player_id(cls, v: str) -> str:
        """Validate player ID is not empty."""
        if not v or len(v) < 3:
            raise ValueError("player_id must be valid Sleeper ID")
        return v

    @field_validator("rationale")
    @classmethod
    def validate_rationale(cls, v: str) -> str:
        """Validate rationale has minimum length."""
        if len(v) < 10:
            raise ValueError("Rationale must be at least 10 characters")
        return v

    # Computed property
    @property
    def priority_tier(self) -> Literal["high", "medium", "low"]:
        """Classify recommendation urgency."""
        if self.recommendation_score >= 75:
            return "high"
        elif self.recommendation_score >= 50:
            return "medium"
        else:
            return "low"

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "id": "rec_waiver_abc123",
                "league_id": "sleeper_123456789",
                "user_id": "session_xyz",
                "platform": "sleeper",
                "player_id": "8111",
                "player_name": "Josh Allen",
                "position": "QB",
                "nfl_team": "BUF",
                "recommendation_score": 87.5,
                "projected_points_4wk": 98.4,
                "positional_need_score": 0.85,
                "schedule_strength_score": 0.92,
                "injury_risk_score": 0.95,
                "recent_trend_score": 0.88,
                "rationale": "QB1 upside with favorable schedule. Your current QB depth weak.",
                "available_on_waiver": True,
                "created_at": "2025-09-30T12:00:00Z",
            }
        }
