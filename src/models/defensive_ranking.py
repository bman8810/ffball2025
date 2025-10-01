"""Defensive ranking data model for position-specific matchup analysis."""

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class DefensiveRanking(BaseModel):
    """
    Position-specific defensive ranking.

    Represents how well a defense performs against specific positions,
    used for schedule strength analysis.
    """

    defense_team: str = Field(
        ..., min_length=2, max_length=3, description="NFL team abbreviation (e.g., 'SF')"
    )
    position: Literal["QB", "RB", "WR", "TE"] = Field(
        ..., description="Position being ranked against"
    )
    season: int = Field(..., ge=2020, le=2030, description="NFL season")
    week_end: int = Field(
        ..., ge=1, le=18, description="Last week included in ranking"
    )

    # Ranking metrics
    rank: int = Field(..., ge=1, le=32, description="1=toughest, 32=easiest")
    points_allowed_avg: float = Field(
        ..., ge=0.0, description="Avg fantasy points allowed (PPR)"
    )
    games_analyzed: int = Field(
        ..., ge=1, le=17, description="Number of games in rolling window"
    )

    # Matchup classification
    matchup_label: Literal["Favorable", "Average", "Tough"] = Field(
        ..., description="Matchup difficulty label"
    )

    @field_validator("matchup_label")
    @classmethod
    def validate_matchup_label(cls, v: str, info) -> str:
        """Validate matchup label matches rank."""
        if "rank" in info.data:
            rank = info.data["rank"]
            # Tough: 1-9, Average: 10-19, Favorable: 20-32
            expected = (
                "Tough"
                if rank <= 9
                else "Average"
                if rank <= 19
                else "Favorable"
            )
            if v != expected:
                raise ValueError(
                    f"matchup_label '{v}' doesn't match rank {rank} (expected '{expected}')"
                )
        return v

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "defense_team": "SF",
                "position": "WR",
                "season": 2025,
                "week_end": 4,
                "rank": 3,
                "points_allowed_avg": 12.4,
                "games_analyzed": 4,
                "matchup_label": "Tough",
            }
        }
