"""Client Health Status model for API client monitoring.

This module defines the Pydantic model for tracking overall health status
of API clients including success rates, response times, and circuit breaker state.
"""

from pydantic import BaseModel, Field, validator
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from .circuit_breaker_state import CircuitState


class HealthStatus(str, Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class ClientHealthStatus(BaseModel):
    """Overall health status of an API client.

    Tracks comprehensive health metrics including success rates, response times,
    circuit breaker state, and rate limiting information for monitoring and alerting.

    Constitutional compliance:
    - Performance standards: tracks response times against 30s limits
    - Multi-source strategy: integrates with failover decision making
    - Dagster integration: provides metadata for asset monitoring
    """

    client_name: str = Field(..., description="Name of the API client")
    status: HealthStatus = Field(..., description="Current health status")
    success_rate: float = Field(..., ge=0.0, le=1.0, description="Success rate (0.0-1.0)")
    avg_response_time: float = Field(..., ge=0, description="Average response time in seconds")
    total_requests: int = Field(default=0, ge=0, description="Total requests made")
    successful_requests: int = Field(default=0, ge=0, description="Successful requests")
    failed_requests: int = Field(default=0, ge=0, description="Failed requests")
    circuit_breaker_state: CircuitState = Field(default=CircuitState.CLOSED, description="Circuit breaker state")
    last_success: Optional[datetime] = Field(default=None, description="Last successful request")
    last_failure: Optional[datetime] = Field(default=None, description="Last failed request")
    rate_limit_remaining: Optional[int] = Field(default=None, ge=0, description="Remaining rate limit tokens")

    @validator('total_requests')
    def validate_total_requests(cls, v, values):
        """Validate that total requests equals successful + failed requests."""
        if 'successful_requests' in values and 'failed_requests' in values:
            expected_total = values['successful_requests'] + values['failed_requests']
            if v != expected_total:
                raise ValueError(f'total_requests ({v}) must equal successful_requests + failed_requests ({expected_total})')
        return v

    @validator('success_rate')
    def validate_success_rate(cls, v, values):
        """Validate that success rate matches the calculated rate."""
        if 'total_requests' in values and 'successful_requests' in values:
            total = values['total_requests']
            successful = values['successful_requests']
            if total > 0:
                calculated_rate = successful / total
                if abs(v - calculated_rate) > 0.001:  # Allow small floating point differences
                    raise ValueError(f'success_rate ({v}) does not match calculated rate ({calculated_rate})')
            elif v != 0.0:
                raise ValueError('success_rate must be 0.0 when no requests have been made')
        return v

    def update_with_request(self, success: bool, response_time: float) -> None:
        """Update health status with new request result.

        Args:
            success: Whether the request was successful
            response_time: Response time in seconds
        """
        self.total_requests += 1

        if success:
            self.successful_requests += 1
            self.last_success = datetime.utcnow()
        else:
            self.failed_requests += 1
            self.last_failure = datetime.utcnow()

        # Recalculate success rate
        self.success_rate = self.successful_requests / self.total_requests if self.total_requests > 0 else 0.0

        # Update average response time (exponential moving average)
        if self.total_requests == 1:
            self.avg_response_time = response_time
        else:
            # Use EMA with alpha=0.1 for smoother averaging
            alpha = 0.1
            self.avg_response_time = (alpha * response_time) + ((1 - alpha) * self.avg_response_time)

        # Update health status based on new metrics
        self._update_health_status()

    def _update_health_status(self) -> None:
        """Update the overall health status based on current metrics."""
        # Constitutional performance requirements: 30s timeout, high success rate
        if self.success_rate >= 0.95 and self.avg_response_time < 5.0 and self.circuit_breaker_state == CircuitState.CLOSED:
            self.status = HealthStatus.HEALTHY
        elif self.success_rate >= 0.80 and self.avg_response_time < 15.0 and self.circuit_breaker_state != CircuitState.OPEN:
            self.status = HealthStatus.DEGRADED
        else:
            self.status = HealthStatus.UNHEALTHY

    def update_circuit_breaker_state(self, state: CircuitState) -> None:
        """Update circuit breaker state and recalculate health status.

        Args:
            state: New circuit breaker state
        """
        self.circuit_breaker_state = state
        self._update_health_status()

    def is_performing_well(self) -> bool:
        """Check if client is performing within constitutional standards.

        Returns:
            True if client meets constitutional performance requirements
        """
        return (
            self.success_rate >= 0.95 and
            self.avg_response_time < 30.0 and  # Constitutional 30s limit
            self.circuit_breaker_state == CircuitState.CLOSED
        )

    def get_failure_rate(self) -> float:
        """Get the failure rate (1 - success_rate).

        Returns:
            Failure rate as float between 0.0 and 1.0
        """
        return 1.0 - self.success_rate

    def get_uptime_percentage(self) -> float:
        """Get uptime percentage based on circuit breaker availability.

        Returns:
            Uptime percentage considering circuit breaker state
        """
        if self.circuit_breaker_state == CircuitState.CLOSED:
            return self.success_rate * 100.0
        elif self.circuit_breaker_state == CircuitState.HALF_OPEN:
            return self.success_rate * 50.0  # Partial availability
        else:  # OPEN
            return 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses.

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        return {
            'client_name': self.client_name,
            'status': self.status.value if hasattr(self.status, 'value') else self.status,
            'success_rate': round(self.success_rate, 4),
            'avg_response_time': round(self.avg_response_time, 3),
            'total_requests': self.total_requests,
            'successful_requests': self.successful_requests,
            'failed_requests': self.failed_requests,
            'circuit_breaker_state': self.circuit_breaker_state.value if hasattr(self.circuit_breaker_state, 'value') else self.circuit_breaker_state,
            'last_success': self.last_success.isoformat() if self.last_success else None,
            'last_failure': self.last_failure.isoformat() if self.last_failure else None,
            'rate_limit_remaining': self.rate_limit_remaining,
            'failure_rate': round(self.get_failure_rate(), 4),
            'uptime_percentage': round(self.get_uptime_percentage(), 2),
            'is_performing_well': self.is_performing_well()
        }

    def to_dagster_metadata(self) -> Dict[str, Any]:
        """Convert to Dagster asset metadata format.

        Returns:
            Dictionary suitable for Dagster asset metadata
        """
        return {
            "health_status": self.status.value if hasattr(self.status, 'value') else self.status,
            "success_rate": round(self.success_rate, 4),
            "avg_response_time_seconds": round(self.avg_response_time, 3),
            "total_requests": self.total_requests,
            "circuit_breaker_state": self.circuit_breaker_state.value if hasattr(self.circuit_breaker_state, 'value') else self.circuit_breaker_state,
            "constitutional_compliance": self.is_performing_well(),
            "uptime_percentage": round(self.get_uptime_percentage(), 2),
            "last_updated": datetime.utcnow().isoformat()
        }

    @classmethod
    def create_initial(cls, client_name: str) -> 'ClientHealthStatus':
        """Create initial health status for a new client.

        Args:
            client_name: Name of the API client

        Returns:
            New ClientHealthStatus with default values
        """
        return cls(
            client_name=client_name,
            status=HealthStatus.HEALTHY,
            success_rate=0.0,
            avg_response_time=0.0,
            total_requests=0,
            successful_requests=0,
            failed_requests=0,
            circuit_breaker_state=CircuitState.CLOSED
        )

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
            float: lambda v: round(v, 4)
        }