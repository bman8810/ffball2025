"""Scoring configuration data model for user-customizable recommendation weights."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class ScoringConfiguration(BaseModel):
    """
    User's scoring weight configuration.

    Controls how different factors are weighted in the overall
    waiver recommendation score.
    """

    user_id: str = Field(..., description="User identifier")
    league_id: Optional[str] = Field(None, description="Optional league-specific config")

    # Weight percentages (must sum to 100%)
    opportunity_weight_pct: float = Field(
        default=35.0, ge=0.0, le=100.0, description="Opportunity metrics weight"
    )
    efficiency_weight_pct: float = Field(
        default=25.0, ge=0.0, le=100.0, description="Production efficiency weight"
    )
    schedule_weight_pct: float = Field(
        default=20.0, ge=0.0, le=100.0, description="Schedule strength weight"
    )
    trend_weight_pct: float = Field(
        default=15.0, ge=0.0, le=100.0, description="Recent trend weight"
    )
    positional_need_weight_pct: float = Field(
        default=5.0, ge=0.0, le=100.0, description="Roster need weight"
    )

    # Metadata
    is_custom: bool = Field(
        default=False, description="True if weights differ from defaults"
    )
    updated_at: Optional[datetime] = Field(
        None, description="Last update timestamp"
    )

    @model_validator(mode="after")
    def validate_weights_sum(self):
        """Ensure weights sum to 100%."""
        total = (
            self.opportunity_weight_pct
            + self.efficiency_weight_pct
            + self.schedule_weight_pct
            + self.trend_weight_pct
            + self.positional_need_weight_pct
        )
        if abs(total - 100.0) > 0.01:  # Float comparison tolerance
            raise ValueError(f"Weights must sum to 100%, got {total:.2f}%")
        return self

    @model_validator(mode="after")
    def set_is_custom_flag(self):
        """Automatically set is_custom if weights differ from defaults."""
        defaults = {
            "opportunity": 35.0,
            "efficiency": 25.0,
            "schedule": 20.0,
            "trend": 15.0,
            "positional_need": 5.0,
        }
        self.is_custom = not (
            abs(self.opportunity_weight_pct - defaults["opportunity"]) < 0.01
            and abs(self.efficiency_weight_pct - defaults["efficiency"]) < 0.01
            and abs(self.schedule_weight_pct - defaults["schedule"]) < 0.01
            and abs(self.trend_weight_pct - defaults["trend"]) < 0.01
            and abs(self.positional_need_weight_pct - defaults["positional_need"])
            < 0.01
        )
        return self

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "user_id": "user_123",
                "league_id": "league_456",
                "opportunity_weight_pct": 40.0,
                "efficiency_weight_pct": 30.0,
                "schedule_weight_pct": 15.0,
                "trend_weight_pct": 10.0,
                "positional_need_weight_pct": 5.0,
                "is_custom": True,
                "updated_at": "2025-09-30T12:00:00Z",
            }
        }
