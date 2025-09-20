"""Circuit Breaker State model for API client error handling.

This module defines the Pydantic model for tracking circuit breaker state
across API clients, ensuring constitutional compliance with data quality validation.
"""

from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class CircuitState(str, Enum):
    """Circuit breaker state enumeration."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerState(BaseModel):
    """Circuit breaker state tracking for API clients.

    Tracks the current state of a circuit breaker including failure counts,
    timing information, and configuration parameters for automatic failover.

    Constitutional compliance:
    - Data quality validation with Pydantic
    - Multi-source strategy with failover support
    - Performance monitoring for SLA compliance
    """

    client_name: str = Field(..., description="Name of the API client")
    state: CircuitState = Field(default=CircuitState.CLOSED, description="Current circuit state")
    failure_count: int = Field(default=0, ge=0, description="Consecutive failure count")
    success_count: int = Field(default=0, ge=0, description="Success count in half-open state")
    last_failure_time: Optional[datetime] = Field(default=None, description="Timestamp of last failure")
    last_success_time: Optional[datetime] = Field(default=None, description="Timestamp of last success")
    failure_threshold: int = Field(default=5, ge=1, description="Failures before opening circuit")
    recovery_timeout: int = Field(default=60, ge=1, description="Seconds before trying half-open")
    success_threshold: int = Field(default=3, ge=1, description="Successes needed to close circuit")

    def should_attempt_request(self) -> bool:
        """Determine if request should be attempted based on circuit state.

        Returns:
            bool: True if request should be attempted, False otherwise
        """
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.HALF_OPEN:
            return True
        elif self.state == CircuitState.OPEN:
            if self.last_failure_time:
                elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
                return elapsed >= self.recovery_timeout
            return True
        return False

    def record_success(self) -> None:
        """Record a successful request and update state accordingly."""
        self.last_success_time = datetime.utcnow()

        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.success_count = 0
        elif self.state == CircuitState.CLOSED:
            # Reset failure count on success
            self.failure_count = 0

    def record_failure(self) -> None:
        """Record a failed request and update state accordingly."""
        self.last_failure_time = datetime.utcnow()
        self.failure_count += 1

        if self.state == CircuitState.CLOSED:
            if self.failure_count >= self.failure_threshold:
                self.state = CircuitState.OPEN
                self.success_count = 0
        elif self.state == CircuitState.HALF_OPEN:
            # Any failure in half-open returns to open
            self.state = CircuitState.OPEN
            self.success_count = 0

    def try_transition_to_half_open(self) -> bool:
        """Attempt to transition from OPEN to HALF_OPEN if timeout elapsed.

        Returns:
            bool: True if transition occurred, False otherwise
        """
        if self.state == CircuitState.OPEN and self.last_failure_time:
            elapsed = (datetime.utcnow() - self.last_failure_time).total_seconds()
            if elapsed >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
                return True
        return False

    def get_state_dict(self) -> Dict[str, Any]:
        """Get circuit breaker state as dictionary for API responses.

        Returns:
            Dict containing all state information
        """
        return {
            'client_name': self.client_name,
            'state': self.state.value,
            'failure_count': self.failure_count,
            'success_count': self.success_count,
            'last_failure_time': self.last_failure_time.isoformat() if self.last_failure_time else None,
            'last_success_time': self.last_success_time.isoformat() if self.last_success_time else None,
            'failure_threshold': self.failure_threshold,
            'recovery_timeout': self.recovery_timeout,
            'success_threshold': self.success_threshold,
            'should_attempt_request': self.should_attempt_request()
        }

    def to_dagster_metadata(self) -> Dict[str, Any]:
        """Convert to Dagster asset metadata format.

        Returns:
            Dict suitable for Dagster asset metadata
        """
        return {
            "circuit_breaker_state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_threshold": self.failure_threshold,
            "last_failure": self.last_failure_time.isoformat() if self.last_failure_time else None,
            "should_attempt_request": self.should_attempt_request()
        }

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }