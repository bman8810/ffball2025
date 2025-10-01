"""Schedule data model for upcoming opponent analysis."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class ScheduleMatchup(BaseModel):
    """Single upcoming game matchup."""

    week: int = Field(..., ge=1, le=18, description="NFL week number")
    opponent_team: Optional[str] = Field(
        None, description="Opponent team abbreviation (null for bye weeks)"
    )
    is_bye_week: bool = Field(default=False, description="Is this a bye week")
    defensive_ranking: Optional[int] = Field(
        None, ge=1, le=32, description="Opponent defense rank vs position"
    )
    matchup_label: Optional[Literal["Favorable", "Average", "Tough"]] = Field(
        None, description="Matchup difficulty classification"
    )
    is_estimated: bool = Field(
        default=False, description="True if ranking unavailable"
    )

    @field_validator("opponent_team", mode="after")
    @classmethod
    def validate_opponent_team_length(cls, v: Optional[str]) -> Optional[str]:
        """Validate opponent team length when provided."""
        if v is not None and (len(v) < 2 or len(v) > 3):
            raise ValueError("opponent_team must be 2-3 characters")
        return v

    @field_validator("defensive_ranking", mode="after")
    @classmethod
    def validate_defensive_ranking_after(cls, v: Optional[int]) -> Optional[int]:
        """No-op validator (bye week check handled in model_validator)."""
        return v

    @model_validator(mode="after")
    def validate_bye_week_consistency(self):
        """Validate bye week fields are consistent."""
        if self.is_bye_week:
            if self.opponent_team is not None:
                raise ValueError("opponent_team must be null for bye weeks")
            if self.defensive_ranking is not None:
                raise ValueError("defensive_ranking must be null for bye weeks")
        else:
            if self.opponent_team is None:
                raise ValueError("opponent_team is required for non-bye weeks")
        return self

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "week": 5,
                "opponent_team": "ARI",
                "is_bye_week": False,
                "defensive_ranking": 32,
                "matchup_label": "Favorable",
                "is_estimated": False,
            }
        }


class Schedule(BaseModel):
    """
    Upcoming opponent schedule for a player.

    Typically covers next 4 weeks for waiver wire decision-making.
    """

    player_id: str = Field(..., description="Sleeper player ID")
    player_team: str = Field(
        ..., min_length=2, max_length=3, description="Player's NFL team"
    )
    position: Literal["QB", "RB", "WR", "TE", "K", "DEF"] = Field(
        ..., description="Player position"
    )

    # Schedule entries (next 4 weeks)
    matchups: List[ScheduleMatchup] = Field(
        ..., min_length=1, max_length=4, description="Upcoming matchups"
    )

    # Aggregate schedule strength
    schedule_strength_score: float = Field(
        ..., ge=0.0, le=100.0, description="0=tough, 100=easy"
    )

    @field_validator("matchups")
    @classmethod
    def validate_matchups(cls, v: List[ScheduleMatchup]) -> List[ScheduleMatchup]:
        """Validate matchups are in chronological order."""
        if len(v) > 1:
            weeks = [m.week for m in v]
            if weeks != sorted(weeks):
                raise ValueError("Matchups must be in chronological order by week")
        return v

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "player_id": "6797",
                "player_team": "TEN",
                "position": "WR",
                "matchups": [
                    {
                        "week": 5,
                        "opponent_team": "ARI",
                        "is_bye_week": False,
                        "defensive_ranking": 32,
                        "matchup_label": "Favorable",
                        "is_estimated": False,
                    },
                    {
                        "week": 6,
                        "opponent_team": "JAX",
                        "is_bye_week": False,
                        "defensive_ranking": 29,
                        "matchup_label": "Favorable",
                        "is_estimated": False,
                    },
                    {
                        "week": 7,
                        "opponent_team": "KC",
                        "is_bye_week": False,
                        "defensive_ranking": 3,
                        "matchup_label": "Tough",
                        "is_estimated": False,
                    },
                    {
                        "week": 8,
                        "opponent_team": None,
                        "is_bye_week": True,
                        "defensive_ranking": None,
                        "matchup_label": None,
                        "is_estimated": False,
                    },
                ],
                "schedule_strength_score": 78.0,
            }
        }
