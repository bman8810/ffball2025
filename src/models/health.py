"""
Health status data models.

This module provides data models for system health monitoring.
"""

from typing import Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    """Health status for a system component."""

    name: str = Field(description="Component name")
    status: str = Field(description="Status (healthy, degraded, unhealthy)")
    message: Optional[str] = Field(None, description="Optional status message")
    last_check: datetime = Field(description="Last health check timestamp")
    response_time_ms: Optional[float] = Field(None, description="Response time in milliseconds")


class HealthStatus(BaseModel):
    """Overall system health status."""

    status: str = Field(description="Overall status (healthy, degraded, unhealthy)")
    timestamp: datetime = Field(description="Health check timestamp")
    version: str = Field(description="Application version")
    uptime_seconds: Optional[float] = Field(None, description="System uptime in seconds")
    components: Dict[str, ComponentHealth] = Field(description="Component health details")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }