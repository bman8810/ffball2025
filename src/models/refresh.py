"""Refresh request and response models for data update operations."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class RefreshScope(str, Enum):
    """Scope of data refresh operation."""
    TEAMS = "teams"
    PLAYERS = "players"
    ROSTERS = "rosters"
    SCHEDULE = "schedule"
    STATS = "stats"
    INJURIES = "injuries"
    VEGAS_LINES = "vegas_lines"
    WEATHER = "weather"
    ALL = "all"


class RefreshStatus(str, Enum):
    """Status of refresh operation."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RefreshRequest(BaseModel):
    """Request model for data refresh operations."""

    scope: RefreshScope = Field(
        description="Scope of data to refresh"
    )
    season: int = Field(
        default=2024,
        description="NFL season year"
    )
    week: Optional[int] = Field(
        default=None,
        description="Specific week to refresh (if applicable)"
    )
    force: bool = Field(
        default=False,
        description="Force refresh even if data is recent"
    )
    priority: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Priority level (1=highest, 10=lowest)"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional metadata for the refresh operation"
    )


class RefreshResponse(BaseModel):
    """Response model for data refresh operations."""

    request_id: str = Field(
        description="Unique identifier for the refresh request"
    )
    status: RefreshStatus = Field(
        description="Current status of the refresh operation"
    )
    scope: RefreshScope = Field(
        description="Scope of data being refreshed"
    )
    season: int = Field(
        description="NFL season year"
    )
    week: Optional[int] = Field(
        default=None,
        description="Specific week being refreshed"
    )
    started_at: datetime = Field(
        description="When the refresh operation started"
    )
    completed_at: Optional[datetime] = Field(
        default=None,
        description="When the refresh operation completed"
    )
    duration_seconds: Optional[float] = Field(
        default=None,
        description="Duration of the refresh operation in seconds"
    )
    records_processed: Optional[int] = Field(
        default=None,
        description="Number of records processed"
    )
    records_updated: Optional[int] = Field(
        default=None,
        description="Number of records updated"
    )
    records_created: Optional[int] = Field(
        default=None,
        description="Number of records created"
    )
    errors: Optional[List[str]] = Field(
        default=None,
        description="List of errors encountered during refresh"
    )
    warnings: Optional[List[str]] = Field(
        default=None,
        description="List of warnings generated during refresh"
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional metadata about the refresh operation"
    )

    def is_complete(self) -> bool:
        """Check if the refresh operation is complete."""
        return self.status in (RefreshStatus.COMPLETED, RefreshStatus.FAILED, RefreshStatus.CANCELLED)

    def is_successful(self) -> bool:
        """Check if the refresh operation was successful."""
        return self.status == RefreshStatus.COMPLETED

    def has_errors(self) -> bool:
        """Check if the refresh operation had errors."""
        return self.errors is not None and len(self.errors) > 0

    def has_warnings(self) -> bool:
        """Check if the refresh operation had warnings."""
        return self.warnings is not None and len(self.warnings) > 0