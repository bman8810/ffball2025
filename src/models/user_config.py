"""User league configuration data models."""

from datetime import datetime
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator


class SleeperCredentials(BaseModel):
    """Sleeper authentication credentials."""

    user_id: str = Field(..., description="Sleeper user ID")


class ESPNCredentials(BaseModel):
    """ESPN authentication credentials."""

    swid: str = Field(..., description="SWID cookie value")
    espn_s2: str = Field(..., description="ESPN_S2 cookie value")


class UserLeagueConfig(BaseModel):
    """User's fantasy league configuration."""

    id: str = Field(..., description="UUID for config")
    user_id: str = Field(..., description="User identifier (session-based)")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    league_id: str = Field(..., description="League identifier")
    league_name: Optional[str] = Field(None, description="Human-readable league name")

    # Platform-specific credentials (encrypted in storage)
    credentials: Union[SleeperCredentials, ESPNCredentials] = Field(
        ..., description="Auth credentials"
    )

    # User preferences
    active: bool = Field(default=True, description="Is league currently active")
    notification_enabled: bool = Field(
        default=False, description="Enable recommendation notifications"
    )

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Validation
    @field_validator("league_id")
    @classmethod
    def validate_league_id(cls, v: str) -> str:
        """Validate league ID is not empty."""
        if not v or len(v) < 3:
            raise ValueError("league_id must be valid")
        return v

    class Config:
        """Pydantic configuration."""

        use_enum_values = True
        json_schema_extra = {
            "examples": [
                {
                    "id": "config_abc123",
                    "user_id": "session_xyz",
                    "platform": "sleeper",
                    "league_id": "123456789",
                    "league_name": "My Awesome League",
                    "credentials": {"user_id": "987654321"},
                    "active": True,
                    "notification_enabled": False,
                    "created_at": "2025-09-30T10:00:00Z",
                    "updated_at": "2025-09-30T10:00:00Z",
                },
                {
                    "id": "config_xyz789",
                    "user_id": "session_xyz",
                    "platform": "espn",
                    "league_id": "12345",
                    "league_name": "ESPN Dynasty League",
                    "credentials": {
                        "swid": "{ABC-123-DEF-456}",
                        "espn_s2": "LONG_ESPN_S2_TOKEN",
                    },
                    "active": True,
                    "notification_enabled": True,
                    "created_at": "2025-09-30T11:00:00Z",
                    "updated_at": "2025-09-30T11:00:00Z",
                },
            ]
        }


class UserLeagueConfigCreate(BaseModel):
    """Request model for creating league configuration."""

    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    league_id: str = Field(..., description="League identifier")
    credentials: Union[SleeperCredentials, ESPNCredentials] = Field(
        ..., description="Auth credentials"
    )
    notification_enabled: bool = Field(default=False)
