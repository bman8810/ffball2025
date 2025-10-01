"""Player trend data model for week-over-week opportunity metric changes."""

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class PlayerTrend(BaseModel):
    """
    Week-over-week trend for a specific opportunity metric.

    Tracks changes in snap percentage, target share, volume, etc.
    to identify breakout candidates or declining players.
    """

    player_id: str = Field(..., description="Sleeper player ID")
    metric_name: Literal[
        "snap_percentage", "target_share", "targets_per_game", "carries_per_game"
    ] = Field(..., description="Name of the metric being tracked")
    season: int = Field(..., ge=2020, le=2030, description="NFL season")
    week_current: int = Field(..., ge=1, le=18, description="Current week")
    week_previous: int = Field(..., ge=1, le=18, description="Previous comparison week")

    # Trend values
    previous_value: Optional[float] = Field(
        None, description="Metric value in previous period"
    )
    current_value: float = Field(..., description="Metric value in current period")
    absolute_change: float = Field(..., description="Current - Previous")
    percent_change: Optional[float] = Field(
        None, description="(Current - Previous) / Previous"
    )

    # Trend classification
    trend_direction: Literal["up", "stable", "down"] = Field(
        ..., description="Trend direction classification"
    )
    is_breakout: bool = Field(
        default=False, description="Meets breakout threshold criteria"
    )

    @field_validator("week_current")
    @classmethod
    def validate_week_order(cls, v: int, info) -> int:
        """Validate that current week is after previous week."""
        if "week_previous" in info.data and v <= info.data["week_previous"]:
            raise ValueError("week_current must be greater than week_previous")
        return v

    @field_validator("trend_direction")
    @classmethod
    def validate_trend_direction(cls, v: str, info) -> str:
        """Validate trend direction matches percent change."""
        if "percent_change" in info.data and info.data["percent_change"] is not None:
            pct = info.data["percent_change"]
            # Thresholds: >5% = up, <-5% = down, else stable
            if pct > 0.05 and v != "up":
                raise ValueError(f"percent_change {pct} suggests 'up', got '{v}'")
            elif pct < -0.05 and v != "down":
                raise ValueError(f"percent_change {pct} suggests 'down', got '{v}'")
            elif -0.05 <= pct <= 0.05 and v != "stable":
                raise ValueError(f"percent_change {pct} suggests 'stable', got '{v}'")
        return v

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "player_id": "6797",
                "metric_name": "snap_percentage",
                "season": 2025,
                "week_current": 4,
                "week_previous": 2,
                "previous_value": 0.62,
                "current_value": 0.85,
                "absolute_change": 0.23,
                "percent_change": 0.37,  # 37% increase
                "trend_direction": "up",
                "is_breakout": True,  # >25% increase
            }
        }
