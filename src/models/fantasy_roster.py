"""
Roster data model for fantasy football team rosters.

Represents a team's player roster with position designations
(starters, bench, IR, taxi squad).
"""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class RosterSlot(BaseModel):
    """
    Individual roster slot with player assignment.

    Represents one player in a roster with their designation
    (starter, bench, IR, taxi squad).
    """

    player_id: str = Field(..., description="Sleeper canonical player ID")
    designation: Literal["starter", "bench", "ir", "taxi"] = Field(
        ...,
        description="Roster slot designation"
    )
    position: Optional[str] = Field(
        default=None,
        description="Player position (QB, RB, WR, TE, K, DEF, etc.)"
    )

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "player_id": "4881",
                "designation": "starter",
                "position": "QB"
            }
        }


class Roster(BaseModel):
    """
    Fantasy football team roster model.

    Contains all players on a team with their position designations.
    Players are organized into starters, bench, IR, and taxi squad.
    """

    # Identity fields
    team_id: str = Field(..., description="Team this roster belongs to")
    league_id: str = Field(..., description="League this roster belongs to")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Roster slots
    slots: List[RosterSlot] = Field(..., description="All roster slots with player assignments")

    @property
    def starters(self) -> List[str]:
        """
        Get list of starter player IDs.

        Returns:
            List[str]: Player IDs designated as starters
        """
        return [slot.player_id for slot in self.slots if slot.designation == "starter"]

    @property
    def bench(self) -> List[str]:
        """
        Get list of bench player IDs.

        Returns:
            List[str]: Player IDs designated as bench
        """
        return [slot.player_id for slot in self.slots if slot.designation == "bench"]

    @property
    def ir(self) -> List[str]:
        """
        Get list of IR (injured reserve) player IDs.

        Returns:
            List[str]: Player IDs designated as IR
        """
        return [slot.player_id for slot in self.slots if slot.designation == "ir"]

    @property
    def taxi(self) -> List[str]:
        """
        Get list of taxi squad player IDs.

        Returns:
            List[str]: Player IDs designated as taxi squad
        """
        return [slot.player_id for slot in self.slots if slot.designation == "taxi"]

    @property
    def all_players(self) -> List[str]:
        """
        Get list of all player IDs on roster.

        Returns:
            List[str]: All player IDs regardless of designation
        """
        return [slot.player_id for slot in self.slots]

    @field_validator("slots")
    @classmethod
    def validate_roster_size(cls, v: List[RosterSlot]) -> List[RosterSlot]:
        """Validate roster size is within Sleeper limits (max 30 players)."""
        if len(v) > 30:
            raise ValueError(f"Roster has {len(v)} players, max is 30")
        return v

    @field_validator("slots")
    @classmethod
    def validate_player_ids(cls, v: List[RosterSlot]) -> List[RosterSlot]:
        """Validate all player IDs are non-empty strings."""
        for slot in v:
            if not slot.player_id or len(slot.player_id.strip()) == 0:
                raise ValueError("player_id cannot be empty")
        return v

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "team_id": "1",
                "league_id": "987654321",
                "platform": "sleeper",
                "slots": [
                    {"player_id": "4881", "designation": "starter", "position": "QB"},
                    {"player_id": "7547", "designation": "starter", "position": "RB"},
                    {"player_id": "6794", "designation": "starter", "position": "RB"},
                    {"player_id": "8155", "designation": "starter", "position": "WR"},
                    {"player_id": "7553", "designation": "bench", "position": "WR"},
                    {"player_id": "9226", "designation": "bench", "position": "RB"},
                    {"player_id": "4034", "designation": "ir", "position": "WR"}
                ]
            }
        }
