"""Trade recommendation data models."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TradePlayer(BaseModel):
    """Player involved in trade."""

    player_id: str = Field(..., description="Sleeper canonical player ID")
    player_name: str = Field(..., description="Player full name")
    position: str = Field(..., description="Position")
    projected_points_ros: float = Field(..., description="Rest-of-season projection")


class TradeRecommendation(BaseModel):
    """Trade recommendation between user and another team."""

    id: str = Field(..., description="UUID for recommendation")
    league_id: str = Field(..., description="League identifier")
    user_id: str = Field(..., description="User identifier")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Trade parties
    user_team_id: str = Field(..., description="User's team ID")
    partner_team_id: str = Field(..., description="Trade partner team ID")
    partner_team_name: str = Field(..., description="Partner team name")

    # Players involved
    players_out: list[TradePlayer] = Field(
        ..., min_length=1, description="Players user sends away"
    )
    players_in: list[TradePlayer] = Field(
        ..., min_length=1, description="Players user receives"
    )

    # Trade scoring
    fairness_score: float = Field(
        ..., ge=0.0, le=1.0, description="Trade fairness (0=unfair, 1=perfectly fair)"
    )
    user_value_gain: float = Field(
        ..., description="Projected points gained by user (can be negative)"
    )
    partner_value_gain: float = Field(
        ..., description="Projected points gained by partner"
    )
    positional_fit_score: float = Field(
        ..., ge=0.0, le=1.0, description="How well trade fills needs (0-1)"
    )
    schedule_optimization_score: float = Field(
        ..., ge=0.0, le=1.0, description="Bye week/schedule alignment (0-1)"
    )

    # Contextual information
    user_benefit: str = Field(..., min_length=10, description="Why trade helps user")
    partner_benefit: str = Field(
        ..., min_length=10, description="Why trade helps partner"
    )
    trade_type: Literal["win_now", "sell_high", "buy_low", "balanced"] = Field(
        ..., description="Trade strategy type"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow, description="Recommendation timestamp"
    )

    # Validation
    @field_validator("players_out", "players_in")
    @classmethod
    def validate_player_lists(cls, v: list[TradePlayer]) -> list[TradePlayer]:
        """Validate trade includes at least one player."""
        if not v:
            raise ValueError("Trade must include at least one player")
        return v

    @field_validator("fairness_score")
    @classmethod
    def validate_fairness(cls, v: float) -> float:
        """Validate trade fairness threshold."""
        if v < 0.6:
            raise ValueError("Trade must have fairness score >= 0.6 (too lopsided)")
        return v

    @field_validator("user_benefit", "partner_benefit")
    @classmethod
    def validate_benefits(cls, v: str) -> str:
        """Validate benefit explanations have minimum length."""
        if len(v) < 10:
            raise ValueError("Benefit explanation must be at least 10 characters")
        return v

    # Computed property
    @property
    def is_mutually_beneficial(self) -> bool:
        """Check if both teams gain value."""
        return self.user_value_gain > 0 and self.partner_value_gain > 0

    class Config:
        """Pydantic configuration."""

        json_schema_extra = {
            "example": {
                "id": "rec_trade_xyz789",
                "league_id": "sleeper_123456789",
                "user_id": "session_xyz",
                "platform": "sleeper",
                "user_team_id": "team_user",
                "partner_team_id": "team_partner_5",
                "partner_team_name": "Team Awesome",
                "players_out": [
                    {
                        "player_id": "4034",
                        "player_name": "Derrick Henry",
                        "position": "RB",
                        "projected_points_ros": 156.8,
                    }
                ],
                "players_in": [
                    {
                        "player_id": "8111",
                        "player_name": "Josh Allen",
                        "position": "QB",
                        "projected_points_ros": 285.2,
                    }
                ],
                "fairness_score": 0.88,
                "user_value_gain": 15.4,
                "partner_value_gain": 12.1,
                "positional_fit_score": 0.92,
                "schedule_optimization_score": 0.75,
                "user_benefit": "Upgrades QB significantly. You have RB depth to spare.",
                "partner_benefit": "Partner weak at RB. Has QB depth.",
                "trade_type": "buy_low",
                "created_at": "2025-09-30T12:00:00Z",
            }
        }
