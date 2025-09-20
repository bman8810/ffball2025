# Data Model: API Client Error Handling

## Overview

This document defines the data models and entities required for implementing comprehensive API client error handling in the NFL fantasy football data pipeline. All models extend the existing error handling infrastructure while maintaining backward compatibility.

## Enhanced Error Hierarchy

### Core Error Classes

```python
class APIError(Exception):
    """Base exception for API errors with enhanced context."""

    def __init__(self, message: str, error_code: str = None, retry_after: int = None, context: dict = None):
        self.message = message
        self.error_code = error_code
        self.retry_after = retry_after
        self.context = context or {}
        self.timestamp = datetime.utcnow()
        super().__init__(message)

class RateLimitError(APIError):
    """Raised when rate limit is exceeded with retry timing."""

class DataNotFoundError(APIError):
    """Raised when requested data is not found."""

class NetworkError(APIError):
    """Raised when network connectivity issues occur."""

class AuthenticationError(APIError):
    """Raised when authentication fails."""

class ValidationError(APIError):
    """Raised when response validation fails."""

class CircuitBreakerError(APIError):
    """Raised when circuit breaker is open."""
```

## Circuit Breaker State Model

### CircuitBreakerState

**Purpose**: Track circuit breaker state across API clients
**Validation Rules**:
- failure_count >= 0
- success_count >= 0
- state in ['closed', 'open', 'half_open']
- last_failure_time is UTC datetime

```python
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum

class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreakerState(BaseModel):
    """Circuit breaker state tracking."""

    client_name: str = Field(..., description="Name of the API client")
    state: CircuitState = Field(default=CircuitState.CLOSED, description="Current circuit state")
    failure_count: int = Field(default=0, ge=0, description="Consecutive failure count")
    success_count: int = Field(default=0, ge=0, description="Success count in half-open state")
    last_failure_time: datetime | None = Field(default=None, description="Timestamp of last failure")
    last_success_time: datetime | None = Field(default=None, description="Timestamp of last success")
    failure_threshold: int = Field(default=5, ge=1, description="Failures before opening circuit")
    recovery_timeout: int = Field(default=60, ge=1, description="Seconds before trying half-open")
    success_threshold: int = Field(default=3, ge=1, description="Successes needed to close circuit")

    def should_attempt_request(self) -> bool:
        """Determine if request should be attempted based on circuit state."""
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.HALF_OPEN:
            return True
        elif self.state == CircuitState.OPEN:
            if self.last_failure_time:
                return (datetime.utcnow() - self.last_failure_time).seconds >= self.recovery_timeout
            return True
        return False
```

## Rate Limiting Model

### TokenBucketState

**Purpose**: Track rate limiting state for API clients
**Validation Rules**:
- tokens >= 0 and tokens <= capacity
- rate > 0
- capacity > 0

```python
class TokenBucketState(BaseModel):
    """Token bucket rate limiting state."""

    client_name: str = Field(..., description="Name of the API client")
    tokens: float = Field(..., ge=0, description="Current token count")
    capacity: float = Field(..., gt=0, description="Maximum token capacity")
    rate: float = Field(..., gt=0, description="Token refill rate per second")
    last_refill: datetime = Field(default_factory=datetime.utcnow, description="Last refill timestamp")

    def consume_tokens(self, requested: float = 1.0) -> bool:
        """Attempt to consume tokens, return success status."""
        # Refill tokens based on elapsed time
        now = datetime.utcnow()
        elapsed = (now - self.last_refill).total_seconds()
        self.tokens = min(self.capacity, self.tokens + (elapsed * self.rate))
        self.last_refill = now

        # Check if enough tokens available
        if self.tokens >= requested:
            self.tokens -= requested
            return True
        return False
```

## Retry Configuration Model

### RetryConfig

**Purpose**: Configure retry behavior for different error types
**Validation Rules**:
- max_attempts > 0
- base_delay > 0
- max_delay >= base_delay

```python
class RetryConfig(BaseModel):
    """Retry configuration for API clients."""

    max_attempts: int = Field(default=5, ge=1, description="Maximum retry attempts")
    base_delay: float = Field(default=1.0, gt=0, description="Base delay in seconds")
    max_delay: float = Field(default=60.0, gt=0, description="Maximum delay in seconds")
    exponential_base: float = Field(default=2.0, gt=1, description="Exponential backoff base")
    jitter: bool = Field(default=True, description="Add random jitter to delays")
    retry_on_status: list[int] = Field(default=[429, 500, 502, 503, 504], description="HTTP status codes to retry")
    retry_on_exceptions: list[str] = Field(
        default=["ConnectionError", "Timeout", "HTTPError"],
        description="Exception types to retry"
    )
```

## Error Tracking Model

### ErrorEvent

**Purpose**: Track individual error events for monitoring and analysis
**Validation Rules**:
- error_type is not empty
- timestamp is UTC
- severity in ['low', 'medium', 'high', 'critical']

```python
from enum import Enum

class ErrorSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorEvent(BaseModel):
    """Individual error event tracking."""

    event_id: str = Field(default_factory=lambda: uuid.uuid4().hex, description="Unique event ID")
    client_name: str = Field(..., description="Name of the API client")
    error_type: str = Field(..., min_length=1, description="Type of error")
    error_message: str = Field(..., description="Error message")
    error_code: str | None = Field(default=None, description="Specific error code")
    severity: ErrorSeverity = Field(default=ErrorSeverity.MEDIUM, description="Error severity level")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Error timestamp")
    request_url: str | None = Field(default=None, description="Request URL (sanitized)")
    request_method: str | None = Field(default=None, description="HTTP method")
    response_status: int | None = Field(default=None, description="HTTP response status")
    retry_attempt: int = Field(default=0, ge=0, description="Retry attempt number")
    context: dict = Field(default_factory=dict, description="Additional error context")

    def to_dagster_metadata(self) -> dict:
        """Convert to Dagster asset metadata format."""
        return {
            "error_event_id": self.event_id,
            "error_type": self.error_type,
            "severity": self.severity.value,
            "timestamp": self.timestamp.isoformat(),
            "retry_attempt": self.retry_attempt
        }
```

## Health Monitoring Model

### ClientHealthStatus

**Purpose**: Track overall health status of API clients
**Validation Rules**:
- success_rate >= 0.0 and success_rate <= 1.0
- avg_response_time >= 0
- status in ['healthy', 'degraded', 'unhealthy']

```python
class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"

class ClientHealthStatus(BaseModel):
    """Overall health status of an API client."""

    client_name: str = Field(..., description="Name of the API client")
    status: HealthStatus = Field(..., description="Current health status")
    success_rate: float = Field(..., ge=0.0, le=1.0, description="Success rate (0.0-1.0)")
    avg_response_time: float = Field(..., ge=0, description="Average response time in seconds")
    total_requests: int = Field(default=0, ge=0, description="Total requests made")
    successful_requests: int = Field(default=0, ge=0, description="Successful requests")
    failed_requests: int = Field(default=0, ge=0, description="Failed requests")
    circuit_breaker_state: CircuitState = Field(default=CircuitState.CLOSED, description="Circuit breaker state")
    last_success: datetime | None = Field(default=None, description="Last successful request")
    last_failure: datetime | None = Field(default=None, description="Last failed request")
    rate_limit_remaining: int | None = Field(default=None, ge=0, description="Remaining rate limit tokens")

    def update_with_request(self, success: bool, response_time: float):
        """Update health status with new request result."""
        self.total_requests += 1
        if success:
            self.successful_requests += 1
            self.last_success = datetime.utcnow()
        else:
            self.failed_requests += 1
            self.last_failure = datetime.utcnow()

        # Recalculate success rate
        self.success_rate = self.successful_requests / self.total_requests if self.total_requests > 0 else 0.0

        # Update average response time (simple moving average)
        self.avg_response_time = (self.avg_response_time + response_time) / 2

        # Determine health status
        if self.success_rate >= 0.95 and self.avg_response_time < 5.0:
            self.status = HealthStatus.HEALTHY
        elif self.success_rate >= 0.80 and self.avg_response_time < 15.0:
            self.status = HealthStatus.DEGRADED
        else:
            self.status = HealthStatus.UNHEALTHY
```

## API Response Validation Models

### ValidatedResponse

**Purpose**: Wrapper for validated API responses with metadata
**Validation Rules**:
- validation_passed is boolean
- response_time >= 0

```python
class ValidatedResponse(BaseModel):
    """Wrapper for validated API responses."""

    data: dict | list | None = Field(..., description="Response data")
    validation_passed: bool = Field(..., description="Whether validation passed")
    validation_errors: list[str] = Field(default_factory=list, description="Validation error messages")
    response_time: float = Field(..., ge=0, description="Response time in seconds")
    status_code: int = Field(..., description="HTTP status code")
    headers: dict = Field(default_factory=dict, description="Response headers (sanitized)")
    cached: bool = Field(default=False, description="Whether response was cached")
    source: str = Field(..., description="Data source identifier")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Response timestamp")

    def is_successful(self) -> bool:
        """Check if response was successful."""
        return 200 <= self.status_code < 300 and self.validation_passed
```

## State Transitions

### Circuit Breaker State Machine

```
CLOSED → (failure_count >= threshold) → OPEN
OPEN → (recovery_timeout elapsed) → HALF_OPEN
HALF_OPEN → (success_count >= threshold) → CLOSED
HALF_OPEN → (any failure) → OPEN
```

### Health Status Transitions

```
HEALTHY → (success_rate < 0.95 OR avg_time >= 5s) → DEGRADED
DEGRADED → (success_rate < 0.80 OR avg_time >= 15s) → UNHEALTHY
UNHEALTHY → (success_rate >= 0.80 AND avg_time < 15s) → DEGRADED
DEGRADED → (success_rate >= 0.95 AND avg_time < 5s) → HEALTHY
```

## Relationships

### Entity Relationships

- **ClientHealthStatus** aggregates multiple **ErrorEvent** records
- **CircuitBreakerState** influences **ClientHealthStatus.circuit_breaker_state**
- **TokenBucketState** manages rate limiting independently per client
- **RetryConfig** defines behavior for **ErrorEvent** generation
- **ValidatedResponse** can trigger **ErrorEvent** creation on validation failure

### Data Flow

1. API request → **TokenBucketState** (rate limiting check)
2. Request execution → **ErrorEvent** (on failure) OR **ValidatedResponse** (on success)
3. **ErrorEvent** → **CircuitBreakerState** update
4. Multiple events → **ClientHealthStatus** update
5. Health status → Dagster asset metadata

## Dagster Integration

### Asset Metadata Fields

All error handling models provide `to_dagster_metadata()` methods for integration:

- **CircuitBreakerState**: circuit state, failure counts, timing
- **ClientHealthStatus**: success rates, response times, overall status
- **ErrorEvent**: individual error details, retry attempts
- **TokenBucketState**: rate limiting status, remaining tokens

### Data Quality Integration

- **ValidatedResponse** integrates with existing Pydantic validation
- **ErrorEvent** triggers data quality alerts for repeated validation failures
- **ClientHealthStatus** provides SLA monitoring for constitutional performance requirements

---

**Design Complete**: All entities defined with constitutional compliance and existing system integration.