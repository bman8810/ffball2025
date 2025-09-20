"""Validated Response model for API response validation.

This module defines the Pydantic model for wrapping and validating
API responses to ensure data quality and constitutional compliance.
"""

from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Any, Dict, Optional, Type, TypeVar, Generic, List, Union
from enum import Enum
import hashlib
import json


class ValidationStatus(str, Enum):
    """Response validation status."""
    VALID = "valid"
    INVALID = "invalid"
    PARTIAL = "partial"
    UNKNOWN = "unknown"


class DataFreshness(str, Enum):
    """Data freshness indicators."""
    FRESH = "fresh"        # < 5 minutes old
    RECENT = "recent"      # 5-60 minutes old
    STALE = "stale"        # 1-24 hours old
    OUTDATED = "outdated"  # > 24 hours old
    UNKNOWN = "unknown"    # Unable to determine freshness


T = TypeVar('T')


class ValidatedResponse(BaseModel, Generic[T]):
    """Wrapper for validated API responses.

    Provides comprehensive validation, metadata tracking, and data quality
    assessment for all API responses in the system.

    Constitutional compliance:
    - Data quality validation with Pydantic
    - Response validation framework for all API clients
    - Performance tracking and SLA monitoring
    - Multi-source data strategy support
    """

    # Core response data
    data: T = Field(..., description="The validated response data")
    raw_response: Optional[Dict[str, Any]] = Field(default=None, description="Raw response data for debugging")

    # Validation metadata
    validation_status: ValidationStatus = Field(default=ValidationStatus.UNKNOWN, description="Validation status")
    validation_errors: List[str] = Field(default_factory=list, description="List of validation errors")
    validation_warnings: List[str] = Field(default_factory=list, description="List of validation warnings")

    # Request metadata
    client_name: str = Field(..., description="Name of the API client that made the request")
    endpoint: str = Field(..., description="API endpoint that was called")
    request_timestamp: datetime = Field(default_factory=datetime.utcnow, description="When the request was made")
    response_timestamp: datetime = Field(default_factory=datetime.utcnow, description="When the response was received")
    response_time_ms: float = Field(..., ge=0, description="Response time in milliseconds")

    # HTTP metadata
    status_code: int = Field(..., ge=100, le=599, description="HTTP status code")
    headers: Optional[Dict[str, str]] = Field(default=None, description="Response headers")
    content_type: Optional[str] = Field(default=None, description="Response content type")
    content_length: Optional[int] = Field(default=None, ge=0, description="Response content length")

    # Data quality metadata
    data_freshness: DataFreshness = Field(default=DataFreshness.UNKNOWN, description="How fresh the data is")
    data_hash: Optional[str] = Field(default=None, description="Hash of response data for change detection")
    schema_version: Optional[str] = Field(default=None, description="API schema version used")

    # Constitutional compliance tracking
    meets_performance_standards: bool = Field(default=True, description="Whether response meets performance standards")
    within_timeout_limits: bool = Field(default=True, description="Whether response was within timeout limits")

    @validator('response_time_ms')
    def validate_response_time(cls, v):
        """Validate response time is reasonable."""
        if v > 30000:  # 30 seconds - constitutional limit
            raise ValueError(f'Response time {v}ms exceeds constitutional 30-second limit')
        return v

    @validator('within_timeout_limits', pre=True, always=True)
    def check_timeout_compliance(cls, v, values):
        """Check if response meets constitutional timeout requirements."""
        response_time_ms = values.get('response_time_ms', 0)
        return response_time_ms <= 30000  # 30 second constitutional limit

    @validator('meets_performance_standards', pre=True, always=True)
    def check_performance_standards(cls, v, values):
        """Check if response meets constitutional performance standards."""
        response_time_ms = values.get('response_time_ms', 0)
        status_code = values.get('status_code', 200)
        validation_status = values.get('validation_status', ValidationStatus.UNKNOWN)

        return (
            response_time_ms <= 5000 and  # Under 5 seconds is good performance
            200 <= status_code < 300 and  # Successful HTTP status
            validation_status == ValidationStatus.VALID
        )

    @validator('data_freshness', pre=True, always=True)
    def determine_data_freshness(cls, v, values):
        """Automatically determine data freshness based on response timestamp."""
        if v != DataFreshness.UNKNOWN:
            return v

        response_timestamp = values.get('response_timestamp')
        if not response_timestamp:
            return DataFreshness.UNKNOWN

        age_minutes = (datetime.utcnow() - response_timestamp).total_seconds() / 60

        if age_minutes < 5:
            return DataFreshness.FRESH
        elif age_minutes < 60:
            return DataFreshness.RECENT
        elif age_minutes < 1440:  # 24 hours
            return DataFreshness.STALE
        else:
            return DataFreshness.OUTDATED

    def add_validation_error(self, error: str) -> None:
        """Add a validation error.

        Args:
            error: Error message to add
        """
        self.validation_errors.append(error)
        if self.validation_status == ValidationStatus.VALID:
            self.validation_status = ValidationStatus.PARTIAL

    def add_validation_warning(self, warning: str) -> None:
        """Add a validation warning.

        Args:
            warning: Warning message to add
        """
        self.validation_warnings.append(warning)

    def set_validation_status(self, status: ValidationStatus) -> None:
        """Set the validation status.

        Args:
            status: New validation status
        """
        self.validation_status = status

    def calculate_data_hash(self) -> str:
        """Calculate hash of the response data for change detection.

        Returns:
            SHA-256 hash of the data
        """
        if self.data is None:
            return ""

        # Convert data to JSON string for hashing
        try:
            if hasattr(self.data, 'dict'):
                data_str = json.dumps(self.data.dict(), sort_keys=True, default=str)
            elif isinstance(self.data, dict):
                data_str = json.dumps(self.data, sort_keys=True, default=str)
            else:
                data_str = json.dumps(self.data, default=str)

            return hashlib.sha256(data_str.encode()).hexdigest()
        except (TypeError, ValueError):
            # If data can't be JSON serialized, use string representation
            return hashlib.sha256(str(self.data).encode()).hexdigest()

    def update_data_hash(self) -> None:
        """Update the data hash with current data."""
        self.data_hash = self.calculate_data_hash()

    def is_data_changed(self, previous_hash: Optional[str]) -> bool:
        """Check if data has changed since previous response.

        Args:
            previous_hash: Previous data hash to compare against

        Returns:
            True if data has changed, False otherwise
        """
        if not previous_hash:
            return True

        current_hash = self.calculate_data_hash()
        return current_hash != previous_hash

    def get_response_age_seconds(self) -> float:
        """Get age of response in seconds.

        Returns:
            Age in seconds since response was received
        """
        return (datetime.utcnow() - self.response_timestamp).total_seconds()

    def is_fresh(self, max_age_seconds: float = 300) -> bool:
        """Check if response data is fresh enough.

        Args:
            max_age_seconds: Maximum age in seconds to consider fresh (default 5 minutes)

        Returns:
            True if response is fresh enough
        """
        return self.get_response_age_seconds() <= max_age_seconds

    def has_validation_issues(self) -> bool:
        """Check if response has any validation issues.

        Returns:
            True if there are validation errors or warnings
        """
        return len(self.validation_errors) > 0 or len(self.validation_warnings) > 0

    def get_quality_score(self) -> float:
        """Calculate data quality score (0.0 to 1.0).

        Returns:
            Quality score based on validation, performance, and freshness
        """
        score = 1.0

        # Validation score
        if self.validation_status == ValidationStatus.INVALID:
            score *= 0.3
        elif self.validation_status == ValidationStatus.PARTIAL:
            score *= 0.7
        elif self.validation_status == ValidationStatus.UNKNOWN:
            score *= 0.8

        # Performance score
        if not self.meets_performance_standards:
            score *= 0.8
        if not self.within_timeout_limits:
            score *= 0.5

        # Freshness score
        if self.data_freshness == DataFreshness.STALE:
            score *= 0.9
        elif self.data_freshness == DataFreshness.OUTDATED:
            score *= 0.7

        # HTTP status score
        if not (200 <= self.status_code < 300):
            score *= 0.5

        return max(0.0, min(1.0, score))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses.

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        return {
            'validation_status': self.validation_status.value,
            'validation_errors': self.validation_errors,
            'validation_warnings': self.validation_warnings,
            'client_name': self.client_name,
            'endpoint': self.endpoint,
            'request_timestamp': self.request_timestamp.isoformat(),
            'response_timestamp': self.response_timestamp.isoformat(),
            'response_time_ms': round(self.response_time_ms, 2),
            'status_code': self.status_code,
            'content_type': self.content_type,
            'content_length': self.content_length,
            'data_freshness': self.data_freshness.value,
            'data_hash': self.data_hash,
            'schema_version': self.schema_version,
            'meets_performance_standards': self.meets_performance_standards,
            'within_timeout_limits': self.within_timeout_limits,
            'quality_score': round(self.get_quality_score(), 3),
            'response_age_seconds': round(self.get_response_age_seconds(), 2),
            'has_validation_issues': self.has_validation_issues()
        }

    def to_dagster_metadata(self) -> Dict[str, Any]:
        """Convert to Dagster asset metadata format.

        Returns:
            Dictionary suitable for Dagster asset metadata
        """
        return {
            "response_client": self.client_name,
            "response_endpoint": self.endpoint,
            "response_status_code": self.status_code,
            "response_time_ms": round(self.response_time_ms, 2),
            "validation_status": self.validation_status.value,
            "data_freshness": self.data_freshness.value,
            "quality_score": round(self.get_quality_score(), 3),
            "constitutional_compliance": self.within_timeout_limits and self.meets_performance_standards,
            "validation_errors_count": len(self.validation_errors),
            "validation_warnings_count": len(self.validation_warnings),
            "response_age_seconds": round(self.get_response_age_seconds(), 2)
        }

    @classmethod
    def create_successful(
        cls,
        data: T,
        client_name: str,
        endpoint: str,
        response_time_ms: float,
        status_code: int = 200,
        **kwargs
    ) -> 'ValidatedResponse[T]':
        """Create a successful validated response.

        Args:
            data: The response data
            client_name: Name of the API client
            endpoint: API endpoint
            response_time_ms: Response time in milliseconds
            status_code: HTTP status code
            **kwargs: Additional fields

        Returns:
            ValidatedResponse instance
        """
        response = cls(
            data=data,
            client_name=client_name,
            endpoint=endpoint,
            response_time_ms=response_time_ms,
            status_code=status_code,
            validation_status=ValidationStatus.VALID,
            **kwargs
        )
        response.update_data_hash()
        return response

    @classmethod
    def create_failed(
        cls,
        error_message: str,
        client_name: str,
        endpoint: str,
        response_time_ms: float,
        status_code: int,
        **kwargs
    ) -> 'ValidatedResponse[Optional[Any]]':
        """Create a failed validated response.

        Args:
            error_message: Error message
            client_name: Name of the API client
            endpoint: API endpoint
            response_time_ms: Response time in milliseconds
            status_code: HTTP status code
            **kwargs: Additional fields

        Returns:
            ValidatedResponse instance with None data and error
        """
        response = cls(
            data=None,
            client_name=client_name,
            endpoint=endpoint,
            response_time_ms=response_time_ms,
            status_code=status_code,
            validation_status=ValidationStatus.INVALID,
            validation_errors=[error_message],
            **kwargs
        )
        return response

    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
            float: lambda v: round(v, 4)
        }