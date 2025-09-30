"""
Team data model for fantasy football teams.

Represents a team/roster in a fantasy league with owner information,
record, and standings data.
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


class TeamRecord(BaseModel):
    """
    Team win/loss record.

    Tracks team performance throughout the season.
    """

    wins: int = Field(..., ge=0, description="Number of wins")
    losses: int = Field(..., ge=0, description="Number of losses")
    ties: int = Field(default=0, ge=0, description="Number of ties")

    @property
    def total_games(self) -> int:
        """Calculate total games played."""
        return self.wins + self.losses + self.ties

    @property
    def win_percentage(self) -> float:
        """
        Calculate win percentage (ties count as 0.5 wins).

        Returns:
            float: Win percentage (0.0-1.0), or 0.0 if no games played
        """
        if self.total_games == 0:
            return 0.0
        return (self.wins + (self.ties * 0.5)) / self.total_games

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "wins": 8,
                "losses": 5,
                "ties": 0
            }
        }


class Team(BaseModel):
    """
    Fantasy football team model.

    Represents a team in a fantasy league with owner, record, and standings.
    """

    # Identity fields
    team_id: str = Field(..., description="Unique team identifier (platform-specific)")
    league_id: str = Field(..., description="League this team belongs to")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Team information
    name: str = Field(..., min_length=1, description="Team name")
    owner_name: str = Field(..., min_length=1, description="Owner display name")
    owner_id: str = Field(..., description="Owner platform identifier")

    # Performance data
    record: TeamRecord = Field(..., description="Team win/loss record")
    standing: Optional[int] = Field(
        default=None,
        ge=1,
        description="Current league standing/rank (1 = first place)"
    )

    # Scoring data
    points_for: float = Field(..., ge=0.0, description="Total points scored")
    points_against: float = Field(..., ge=0.0, description="Total points allowed")

    @property
    def win_percentage(self) -> float:
        """
        Get team win percentage.

        Returns:
            float: Win percentage from record (0.0-1.0)
        """
        return self.record.win_percentage

    @property
    def points_differential(self) -> float:
        """
        Calculate points differential (points for - points against).

        Returns:
            float: Points differential
        """
        return self.points_for - self.points_against

    @field_validator("standing")
    @classmethod
    def validate_standing(cls, v: Optional[int], info) -> Optional[int]:
        """Validate standing is positive if provided."""
        if v is not None and v < 1:
            raise ValueError("standing must be >= 1 (1 = first place)")
        return v

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "team_id": "1",
                "league_id": "987654321",
                "platform": "sleeper",
                "name": "The Replacements",
                "owner_name": "John Doe",
                "owner_id": "user_123456",
                "record": {
                    "wins": 8,
                    "losses": 5,
                    "ties": 0
                },
                "standing": 4,
                "points_for": 1456.78,
                "points_against": 1398.23
            }
        }
