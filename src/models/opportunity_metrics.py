"""Opportunity metrics data model for player volume and usage analysis."""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class OpportunityMetrics(BaseModel):
    """
    Opportunity metrics for a player in a given week.

    Focuses on volume-based playing time and usage data that predicts
    future production better than current fantasy points.
    """

    player_id: str = Field(..., description="Sleeper player ID")
    season: int = Field(..., ge=2020, le=2030, description="NFL season year")
    week: int = Field(..., ge=1, le=18, description="NFL week number")

    # Volume metrics
    targets_per_game: Optional[float] = Field(
        None, ge=0.0, description="Targets per game (WR/TE)"
    )
    carries_per_game: Optional[float] = Field(
        None, ge=0.0, description="Carries per game (RB)"
    )
    snap_count: Optional[int] = Field(None, ge=0, description="Total snaps played")
    snap_percentage: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="% of offensive snaps"
    )

    # Share metrics
    target_share: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="% of team targets (WR/TE)"
    )
    touch_share: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="% of team touches (RB)"
    )

    # Red zone usage
    red_zone_touches: Optional[int] = Field(
        None, ge=0, description="Touches inside opponent 20"
    )
    red_zone_targets: Optional[int] = Field(
        None, ge=0, description="Targets inside opponent 20"
    )

    # Calculated opportunity score
    opportunity_score: float = Field(
        ..., ge=0.0, le=100.0, description="Calculated opportunity score (0-100)"
    )

    # Data quality
    data_quality_score: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Completeness metric"
    )

    @field_validator("snap_percentage")
    @classmethod
    def validate_snap_percentage(cls, v: Optional[float]) -> Optional[float]:
        """Validate snap percentage is within valid range."""
        if v is not None and v > 1.0:
            raise ValueError("snap_percentage cannot exceed 1.0 (100%)")
        return v

    @field_validator("target_share", "touch_share")
    @classmethod
    def validate_share_metrics(cls, v: Optional[float]) -> Optional[float]:
        """Validate share metrics are within valid range."""
        if v is not None and v > 1.0:
            raise ValueError("Share metrics cannot exceed 1.0 (100%)")
        return v

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "player_id": "6797",
                "season": 2025,
                "week": 4,
                "targets_per_game": 9.2,
                "carries_per_game": None,
                "snap_count": 58,
                "snap_percentage": 0.85,
                "target_share": 0.28,
                "touch_share": None,
                "red_zone_touches": 0,
                "red_zone_targets": 3,
                "opportunity_score": 82.5,
                "data_quality_score": 1.0,
            }
        }
