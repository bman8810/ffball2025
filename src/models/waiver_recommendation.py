"""Waiver recommendation data model."""

from datetime import datetime, timedelta
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, computed_field, model_validator

from src.models.opportunity_metrics import OpportunityMetrics
from src.models.player_trend import PlayerTrend
from src.models.schedule import Schedule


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

    # NEW: Opportunity-based scoring (Feature 006)
    opportunity_score: float = Field(
        ..., ge=0.0, le=100.0, description="Volume-based opportunity score"
    )
    efficiency_score: float = Field(
        ..., ge=0.0, le=100.0, description="Production efficiency score"
    )
    schedule_strength_score: float = Field(
        ..., ge=0.0, le=100.0, description="Upcoming matchup favorability"
    )
    trend_score: float = Field(
        ..., ge=0.0, le=100.0, description="Week-over-week improvement"
    )

    # Existing fields (modified calculation)
    recommendation_score: float = Field(
        ..., ge=0.0, le=100.0, description="Overall weighted score"
    )
    positional_need_score: float = Field(
        ..., ge=0.0, le=100.0, description="How badly position is needed (0-100)"
    )

    # Legacy fields (from Feature 005 - kept for compatibility)
    projected_points_4wk: float = Field(
        default=0.0, ge=0.0, description="Projected points next 4 weeks"
    )
    injury_risk_score: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Injury risk (0=high risk, 1=low risk)"
    )
    recent_trend_score: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Recent performance trend (0-1)"
    )

    # NEW: Classification and indicators
    priority_level: Literal["High", "Medium", "Low"] = Field(
        ..., description="Priority classification"
    )
    is_breakout_candidate: bool = Field(
        default=False, description="Has breakout indicators"
    )
    is_monitor_candidate: bool = Field(
        default=False, description="Low opportunity but high efficiency"
    )

    # NEW: Rationale and trend data
    rationale: str = Field(..., min_length=10, description="Human-readable explanation")
    trend_indicators: List[PlayerTrend] = Field(
        default_factory=list, description="Week-over-week trends"
    )
    opportunity_metrics: Optional[OpportunityMetrics] = Field(
        None, description="Detailed opportunity data"
    )
    schedule: Optional[Schedule] = Field(None, description="Upcoming matchups")

    # NEW: Data freshness
    generated_at: datetime = Field(
        default_factory=datetime.utcnow, description="Generation timestamp"
    )
    is_stale: bool = Field(default=False, description="True if >48 hours old")

    # Existing fields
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

    # Computed property (kept for compatibility)
    @property
    def priority_tier(self) -> Literal["high", "medium", "low"]:
        """Classify recommendation urgency (lowercase for compatibility)."""
        return self.priority_level.lower()

    # NEW: Computed field for priority level
    @computed_field
    @property
    def priority_level_computed(self) -> Literal["High", "Medium", "Low"]:
        """Compute priority level from opportunity score."""
        if self.opportunity_score >= 75.0:
            return "High"
        elif self.opportunity_score >= 50.0:
            return "Medium"
        else:
            return "Low"

    # NEW: Staleness check
    @model_validator(mode="after")
    def check_staleness(self):
        """Mark recommendation as stale if >48 hours old."""
        age = datetime.utcnow() - self.generated_at
        self.is_stale = age > timedelta(hours=48)
        return self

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
                "opportunity_score": 82.5,
                "efficiency_score": 91.2,
                "schedule_strength_score": 68.0,
                "trend_score": 75.0,
                "recommendation_score": 81.4,
                "positional_need_score": 40.0,
                "priority_level": "High",
                "is_breakout_candidate": False,
                "is_monitor_candidate": False,
                "rationale": "High snap percentage (85%), strong target volume (9.2/game), favorable 4-week schedule",
                "trend_indicators": [],
                "opportunity_metrics": None,
                "schedule": None,
                "generated_at": "2025-09-30T12:00:00Z",
                "is_stale": False,
                "projected_points_4wk": 98.4,
                "injury_risk_score": 0.95,
                "recent_trend_score": 0.88,
                "available_on_waiver": True,
                "created_at": "2025-09-30T12:00:00Z",
            }
        }
