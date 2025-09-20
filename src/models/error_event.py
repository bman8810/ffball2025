"""Error Event model for tracking API client errors.

This module defines the Pydantic model for capturing and tracking
error events across API clients for monitoring and debugging.
"""

from pydantic import BaseModel, Field, validator
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
import traceback


class ErrorSeverity(str, Enum):
    """Error severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(str, Enum):
    """Error category classification."""
    NETWORK = "network"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    VALIDATION = "validation"
    TIMEOUT = "timeout"
    SERVER_ERROR = "server_error"
    CLIENT_ERROR = "client_error"
    CIRCUIT_BREAKER = "circuit_breaker"
    UNKNOWN = "unknown"


class ErrorEvent(BaseModel):
    """Error event tracking for API clients.

    Captures comprehensive error information for monitoring, debugging,
    and trend analysis across all API clients in the system.

    Constitutional compliance:
    - Data quality validation with Pydantic
    - Error tracking for SLA monitoring
    - Integration with Dagster for orchestration insights
    """

    event_id: str = Field(..., description="Unique identifier for this error event")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="When the error occurred")
    client_name: str = Field(..., description="Name of the API client that generated the error")
    error_type: str = Field(..., description="Type/class of the exception")
    error_message: str = Field(..., description="Error message from the exception")
    error_category: ErrorCategory = Field(default=ErrorCategory.UNKNOWN, description="Categorized error type")
    severity: ErrorSeverity = Field(default=ErrorSeverity.MEDIUM, description="Error severity level")

    # Request context
    endpoint: Optional[str] = Field(default=None, description="API endpoint that failed")
    http_method: Optional[str] = Field(default=None, description="HTTP method (GET, POST, etc.)")
    status_code: Optional[int] = Field(default=None, description="HTTP status code if applicable")

    # Error context
    retry_attempt: Optional[int] = Field(default=None, ge=0, description="Which retry attempt this error occurred on")
    total_attempts: Optional[int] = Field(default=None, ge=1, description="Total number of attempts made")
    response_time: Optional[float] = Field(default=None, ge=0, description="Response time in seconds")

    # Stack trace and debugging
    stack_trace: Optional[str] = Field(default=None, description="Full stack trace if available")
    request_params: Optional[Dict[str, Any]] = Field(default=None, description="Request parameters (sanitized)")
    response_data: Optional[Dict[str, Any]] = Field(default=None, description="Response data if available")

    # Circuit breaker context
    circuit_breaker_state: Optional[str] = Field(default=None, description="Circuit breaker state at time of error")

    # Rate limiting context
    rate_limit_remaining: Optional[int] = Field(default=None, ge=0, description="Rate limit tokens remaining")
    rate_limit_reset_time: Optional[datetime] = Field(default=None, description="When rate limit resets")

    # Resolution tracking
    resolved: bool = Field(default=False, description="Whether this error has been resolved")
    resolution_notes: Optional[str] = Field(default=None, description="Notes about error resolution")

    @validator('error_category', pre=True)
    def categorize_error(cls, v, values):
        """Auto-categorize error based on error type and message if not provided."""
        if v != ErrorCategory.UNKNOWN:
            return v

        error_type = values.get('error_type', '').lower()
        error_message = values.get('error_message', '').lower()
        status_code = values.get('status_code')

        # Categorize based on error type
        if 'connection' in error_type or 'network' in error_type:
            return ErrorCategory.NETWORK
        elif 'timeout' in error_type or 'timeout' in error_message:
            return ErrorCategory.TIMEOUT
        elif 'auth' in error_type or 'auth' in error_message:
            return ErrorCategory.AUTHENTICATION
        elif 'rate' in error_message or 'limit' in error_message:
            return ErrorCategory.RATE_LIMIT
        elif 'validation' in error_type or 'validation' in error_message:
            return ErrorCategory.VALIDATION
        elif 'circuit' in error_type or 'circuit' in error_message:
            return ErrorCategory.CIRCUIT_BREAKER
        elif status_code:
            if 400 <= status_code < 500:
                return ErrorCategory.CLIENT_ERROR
            elif 500 <= status_code < 600:
                return ErrorCategory.SERVER_ERROR

        return ErrorCategory.UNKNOWN

    @validator('severity', pre=True)
    def determine_severity(cls, v, values):
        """Auto-determine severity based on error characteristics if not provided."""
        if v != ErrorSeverity.MEDIUM:
            return v

        error_category = values.get('error_category', ErrorCategory.UNKNOWN)
        status_code = values.get('status_code')
        retry_attempt = values.get('retry_attempt', 0)

        # Circuit breaker errors are critical
        if error_category == ErrorCategory.CIRCUIT_BREAKER:
            return ErrorSeverity.CRITICAL

        # Authentication errors are high priority
        if error_category == ErrorCategory.AUTHENTICATION:
            return ErrorSeverity.HIGH

        # Rate limiting is medium to high depending on frequency
        if error_category == ErrorCategory.RATE_LIMIT:
            return ErrorSeverity.HIGH if retry_attempt and retry_attempt > 2 else ErrorSeverity.MEDIUM

        # Server errors are high priority
        if status_code and 500 <= status_code < 600:
            return ErrorSeverity.HIGH

        # Client errors are typically medium unless repeated
        if status_code and 400 <= status_code < 500:
            return ErrorSeverity.MEDIUM

        # Network and timeout errors severity depends on retry attempts
        if error_category in [ErrorCategory.NETWORK, ErrorCategory.TIMEOUT]:
            if retry_attempt and retry_attempt > 3:
                return ErrorSeverity.HIGH
            return ErrorSeverity.MEDIUM

        return ErrorSeverity.MEDIUM

    def mark_resolved(self, resolution_notes: str) -> None:
        """Mark this error as resolved with notes.

        Args:
            resolution_notes: Description of how the error was resolved
        """
        self.resolved = True
        self.resolution_notes = resolution_notes

    def get_error_signature(self) -> str:
        """Get a signature string for grouping similar errors.

        Returns:
            String that can be used to group similar errors together
        """
        components = [
            self.client_name,
            self.error_category.value,
            self.error_type,
            self.endpoint or "unknown_endpoint",
            str(self.status_code) if self.status_code else "no_status"
        ]
        return "|".join(components)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses.

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        return {
            'event_id': self.event_id,
            'timestamp': self.timestamp.isoformat(),
            'client_name': self.client_name,
            'error_type': self.error_type,
            'error_message': self.error_message,
            'error_category': self.error_category.value,
            'severity': self.severity.value,
            'endpoint': self.endpoint,
            'http_method': self.http_method,
            'status_code': self.status_code,
            'retry_attempt': self.retry_attempt,
            'total_attempts': self.total_attempts,
            'response_time': round(self.response_time, 3) if self.response_time else None,
            'circuit_breaker_state': self.circuit_breaker_state,
            'rate_limit_remaining': self.rate_limit_remaining,
            'rate_limit_reset_time': self.rate_limit_reset_time.isoformat() if self.rate_limit_reset_time else None,
            'resolved': self.resolved,
            'resolution_notes': self.resolution_notes,
            'error_signature': self.get_error_signature()
        }

    def to_dagster_metadata(self) -> Dict[str, Any]:
        """Convert to Dagster asset metadata format.

        Returns:
            Dictionary suitable for Dagster asset metadata
        """
        return {
            "error_event_id": self.event_id,
            "error_client": self.client_name,
            "error_category": self.error_category.value,
            "error_severity": self.severity.value,
            "error_type": self.error_type,
            "endpoint": self.endpoint,
            "status_code": self.status_code,
            "retry_attempt": self.retry_attempt,
            "response_time_seconds": round(self.response_time, 3) if self.response_time else None,
            "resolved": self.resolved,
            "error_signature": self.get_error_signature()
        }

    @classmethod
    def from_exception(
        cls,
        exception: Exception,
        client_name: str,
        event_id: str,
        endpoint: Optional[str] = None,
        http_method: Optional[str] = None,
        retry_attempt: Optional[int] = None,
        total_attempts: Optional[int] = None,
        response_time: Optional[float] = None,
        **kwargs
    ) -> 'ErrorEvent':
        """Create ErrorEvent from an exception.

        Args:
            exception: The exception that occurred
            client_name: Name of the API client
            event_id: Unique identifier for this event
            endpoint: API endpoint that failed
            http_method: HTTP method used
            retry_attempt: Which retry attempt this was
            total_attempts: Total attempts made
            response_time: Response time in seconds
            **kwargs: Additional fields to set

        Returns:
            ErrorEvent instance
        """
        # Extract status code and response data if available
        status_code = None
        response_data = None

        if hasattr(exception, 'response') and exception.response:
            status_code = getattr(exception.response, 'status_code', None)
            try:
                response_data = exception.response.json()
            except:
                response_data = {'text': getattr(exception.response, 'text', str(exception.response))}
        elif hasattr(exception, 'status_code'):
            status_code = exception.status_code

        # Get stack trace
        stack_trace = ''.join(traceback.format_exception(type(exception), exception, exception.__traceback__))

        return cls(
            event_id=event_id,
            client_name=client_name,
            error_type=type(exception).__name__,
            error_message=str(exception),
            endpoint=endpoint,
            http_method=http_method,
            status_code=status_code,
            retry_attempt=retry_attempt,
            total_attempts=total_attempts,
            response_time=response_time,
            stack_trace=stack_trace,
            response_data=response_data,
            **kwargs
        )

    @classmethod
    def create_circuit_breaker_error(
        cls,
        client_name: str,
        event_id: str,
        circuit_breaker_state: str,
        endpoint: Optional[str] = None
    ) -> 'ErrorEvent':
        """Create ErrorEvent for circuit breaker errors.

        Args:
            client_name: Name of the API client
            event_id: Unique identifier for this event
            circuit_breaker_state: Current circuit breaker state
            endpoint: API endpoint that was blocked

        Returns:
            ErrorEvent instance for circuit breaker error
        """
        return cls(
            event_id=event_id,
            client_name=client_name,
            error_type="CircuitBreakerError",
            error_message=f"Circuit breaker is {circuit_breaker_state} for {client_name}",
            error_category=ErrorCategory.CIRCUIT_BREAKER,
            severity=ErrorSeverity.CRITICAL,
            endpoint=endpoint,
            circuit_breaker_state=circuit_breaker_state
        )

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
            float: lambda v: round(v, 4)
        }