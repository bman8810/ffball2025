"""Unit tests for ErrorEvent model validation and functionality.

Tests the ErrorEvent Pydantic model including:
- Field validation and constraints
- Enum value validation
- Serialization and deserialization
- Error categorization logic
- Time-based calculations
"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, Any
from pydantic import ValidationError

from src.models.error_event import (
    ErrorEvent, ErrorSeverity, ErrorCategory
)


class TestErrorSeverity:
    """Test cases for ErrorSeverity enum."""

    def test_error_severity_values(self):
        """Test ErrorSeverity enum values."""
        assert ErrorSeverity.LOW.value == "low"
        assert ErrorSeverity.MEDIUM.value == "medium"
        assert ErrorSeverity.HIGH.value == "high"
        assert ErrorSeverity.CRITICAL.value == "critical"

    def test_error_severity_from_string(self):
        """Test creating ErrorSeverity from string values."""
        assert ErrorSeverity("low") == ErrorSeverity.LOW
        assert ErrorSeverity("medium") == ErrorSeverity.MEDIUM
        assert ErrorSeverity("high") == ErrorSeverity.HIGH
        assert ErrorSeverity("critical") == ErrorSeverity.CRITICAL

    def test_error_severity_invalid_value(self):
        """Test ErrorSeverity with invalid values."""
        with pytest.raises(ValueError):
            ErrorSeverity("invalid")


class TestErrorCategory:
    """Test cases for ErrorCategory enum."""

    def test_error_category_values(self):
        """Test ErrorCategory enum values."""
        assert ErrorCategory.NETWORK.value == "network"
        assert ErrorCategory.TIMEOUT.value == "timeout"
        assert ErrorCategory.AUTHENTICATION.value == "authentication"
        assert ErrorCategory.RATE_LIMIT.value == "rate_limit"
        assert ErrorCategory.VALIDATION.value == "validation"
        assert ErrorCategory.SERVER_ERROR.value == "server_error"
        assert ErrorCategory.CLIENT_ERROR.value == "client_error"
        assert ErrorCategory.CIRCUIT_BREAKER.value == "circuit_breaker"
        assert ErrorCategory.UNKNOWN.value == "unknown"

    def test_error_category_from_string(self):
        """Test creating ErrorCategory from string values."""
        assert ErrorCategory("network") == ErrorCategory.NETWORK
        assert ErrorCategory("timeout") == ErrorCategory.TIMEOUT
        assert ErrorCategory("authentication") == ErrorCategory.AUTHENTICATION
        assert ErrorCategory("rate_limit") == ErrorCategory.RATE_LIMIT

    def test_error_category_invalid_value(self):
        """Test ErrorCategory with invalid values."""
        with pytest.raises(ValueError):
            ErrorCategory("invalid_category")


class TestErrorEvent:
    """Test cases for ErrorEvent model."""

    def test_minimal_error_event(self):
        """Test creating ErrorEvent with minimal required fields."""
        event = ErrorEvent(
            event_id="test_001",
            client_name="test_client",
            error_type="TestError",
            error_message="Test error message"
        )

        assert event.event_id == "test_001"
        assert event.client_name == "test_client"
        assert event.error_type == "TestError"
        assert event.error_message == "Test error message"

        # Check defaults
        assert event.error_category == ErrorCategory.UNKNOWN
        assert event.severity == ErrorSeverity.MEDIUM
        assert event.resolved is False
        assert event.retry_count == 0
        assert isinstance(event.timestamp, datetime)

    def test_complete_error_event(self):
        """Test creating ErrorEvent with all fields."""
        timestamp = datetime.utcnow()
        resolution_time = timestamp + timedelta(hours=1)

        event = ErrorEvent(
            event_id="test_002",
            timestamp=timestamp,
            client_name="api_client",
            error_category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.HIGH,
            error_type="ConnectionError",
            error_message="Failed to connect to API endpoint",
            endpoint="/api/v1/data",
            response_code=503,
            resolved=True,
            resolution_time=resolution_time,
            resolution_notes="Fixed by restarting service",
            retry_count=3,
            circuit_breaker_state="OPEN",
            rate_limit_exceeded=False,
            context={"attempt": 3, "region": "us-east-1"}
        )

        assert event.event_id == "test_002"
        assert event.timestamp == timestamp
        assert event.client_name == "api_client"
        assert event.error_category == ErrorCategory.NETWORK
        assert event.severity == ErrorSeverity.HIGH
        assert event.error_type == "ConnectionError"
        assert event.error_message == "Failed to connect to API endpoint"
        assert event.endpoint == "/api/v1/data"
        assert event.response_code == 503
        assert event.resolved is True
        assert event.resolution_time == resolution_time
        assert event.resolution_notes == "Fixed by restarting service"
        assert event.retry_count == 3
        assert event.circuit_breaker_state == "OPEN"
        assert event.rate_limit_exceeded is False
        assert event.context == {"attempt": 3, "region": "us-east-1"}

    def test_field_validation_event_id(self):
        """Test event_id field validation."""
        # Valid event_id
        event = ErrorEvent(
            event_id="valid_id_123",
            client_name="test",
            error_type="Test",
            error_message="Test"
        )
        assert event.event_id == "valid_id_123"

        # Empty event_id should fail
        with pytest.raises(ValidationError, match="ensure this value has at least 1 characters"):
            ErrorEvent(
                event_id="",
                client_name="test",
                error_type="Test",
                error_message="Test"
            )

    def test_field_validation_client_name(self):
        """Test client_name field validation."""
        # Valid client_name
        event = ErrorEvent(
            event_id="test",
            client_name="valid_client",
            error_type="Test",
            error_message="Test"
        )
        assert event.client_name == "valid_client"

        # Empty client_name should fail
        with pytest.raises(ValidationError, match="ensure this value has at least 1 characters"):
            ErrorEvent(
                event_id="test",
                client_name="",
                error_type="Test",
                error_message="Test"
            )

    def test_field_validation_response_code(self):
        """Test response_code field validation."""
        # Valid HTTP response codes
        for code in [200, 404, 500, 503]:
            event = ErrorEvent(
                event_id="test",
                client_name="test",
                error_type="Test",
                error_message="Test",
                response_code=code
            )
            assert event.response_code == code

        # Invalid response codes
        for invalid_code in [99, 600, 1000]:
            with pytest.raises(ValidationError, match="ensure this value is greater than or equal to 100"):
                ErrorEvent(
                    event_id="test",
                    client_name="test",
                    error_type="Test",
                    error_message="Test",
                    response_code=invalid_code
                )

    def test_field_validation_retry_count(self):
        """Test retry_count field validation."""
        # Valid retry counts
        for count in [0, 1, 5, 10]:
            event = ErrorEvent(
                event_id="test",
                client_name="test",
                error_type="Test",
                error_message="Test",
                retry_count=count
            )
            assert event.retry_count == count

        # Negative retry count should fail
        with pytest.raises(ValidationError, match="ensure this value is greater than or equal to 0"):
            ErrorEvent(
                event_id="test",
                client_name="test",
                error_type="Test",
                error_message="Test",
                retry_count=-1
            )

    def test_resolution_time_validation(self):
        """Test resolution_time field validation."""
        timestamp = datetime.utcnow()

        # Valid resolution time (after timestamp)
        event = ErrorEvent(
            event_id="test",
            client_name="test",
            error_type="Test",
            error_message="Test",
            timestamp=timestamp,
            resolution_time=timestamp + timedelta(minutes=30)
        )
        assert event.resolution_time == timestamp + timedelta(minutes=30)

        # Resolution time before timestamp should fail
        with pytest.raises(ValidationError, match="Resolution time must be after error timestamp"):
            ErrorEvent(
                event_id="test",
                client_name="test",
                error_type="Test",
                error_message="Test",
                timestamp=timestamp,
                resolution_time=timestamp - timedelta(minutes=30)
            )

    def test_get_age_seconds(self):
        """Test get_age_seconds method."""
        past_time = datetime.utcnow() - timedelta(minutes=5, seconds=30)
        event = ErrorEvent(
            event_id="test",
            client_name="test",
            error_type="Test",
            error_message="Test",
            timestamp=past_time
        )

        age = event.get_age_seconds()
        expected_age = 5 * 60 + 30  # 5 minutes 30 seconds

        # Allow some tolerance for test execution time
        assert abs(age - expected_age) < 2

    def test_get_resolution_time_seconds(self):
        """Test get_resolution_time_seconds method."""
        timestamp = datetime.utcnow() - timedelta(hours=2)
        resolution_time = timestamp + timedelta(minutes=30)

        event = ErrorEvent(
            event_id="test",
            client_name="test",
            error_type="Test",
            error_message="Test",
            timestamp=timestamp,
            resolution_time=resolution_time,
            resolved=True
        )

        resolution_duration = event.get_resolution_time_seconds()
        expected_duration = 30 * 60  # 30 minutes
        assert resolution_duration == expected_duration

        # Test unresolved event
        unresolved_event = ErrorEvent(
            event_id="test2",
            client_name="test",
            error_type="Test",
            error_message="Test"
        )
        assert unresolved_event.get_resolution_time_seconds() is None

    def test_is_stale(self):
        """Test is_stale method."""
        # Recent event (not stale)
        recent_event = ErrorEvent(
            event_id="recent",
            client_name="test",
            error_type="Test",
            error_message="Test",
            timestamp=datetime.utcnow() - timedelta(minutes=30)
        )
        assert recent_event.is_stale(max_age_hours=1) is False

        # Old event (stale)
        old_event = ErrorEvent(
            event_id="old",
            client_name="test",
            error_type="Test",
            error_message="Test",
            timestamp=datetime.utcnow() - timedelta(hours=2)
        )
        assert old_event.is_stale(max_age_hours=1) is True

    def test_is_critical(self):
        """Test is_critical method."""
        # Critical severity
        critical_event = ErrorEvent(
            event_id="critical",
            client_name="test",
            error_type="Test",
            error_message="Test",
            severity=ErrorSeverity.CRITICAL
        )
        assert critical_event.is_critical() is True

        # Non-critical severity
        low_event = ErrorEvent(
            event_id="low",
            client_name="test",
            error_type="Test",
            error_message="Test",
            severity=ErrorSeverity.LOW
        )
        assert low_event.is_critical() is False

    def test_should_retry(self):
        """Test should_retry method."""
        # Low retry count - should retry
        event = ErrorEvent(
            event_id="test",
            client_name="test",
            error_type="Test",
            error_message="Test",
            retry_count=2
        )
        assert event.should_retry(max_retries=5) is True

        # High retry count - should not retry
        high_retry_event = ErrorEvent(
            event_id="test2",
            client_name="test",
            error_type="Test",
            error_message="Test",
            retry_count=6
        )
        assert high_retry_event.should_retry(max_retries=5) is False

        # Resolved event - should not retry
        resolved_event = ErrorEvent(
            event_id="test3",
            client_name="test",
            error_type="Test",
            error_message="Test",
            retry_count=1,
            resolved=True
        )
        assert resolved_event.should_retry(max_retries=5) is False

    def test_mark_resolved(self):
        """Test mark_resolved method."""
        event = ErrorEvent(
            event_id="test",
            client_name="test",
            error_type="Test",
            error_message="Test"
        )

        assert event.resolved is False
        assert event.resolution_time is None
        assert event.resolution_notes is None

        # Mark as resolved
        notes = "Fixed by restarting service"
        event.mark_resolved(notes)

        assert event.resolved is True
        assert event.resolution_time is not None
        assert event.resolution_notes == notes

    def test_to_dict(self):
        """Test to_dict method."""
        timestamp = datetime.utcnow()
        event = ErrorEvent(
            event_id="test_dict",
            timestamp=timestamp,
            client_name="test_client",
            error_category=ErrorCategory.NETWORK,
            severity=ErrorSeverity.HIGH,
            error_type="ConnectionError",
            error_message="Test error",
            context={"key": "value"}
        )

        event_dict = event.to_dict()

        assert event_dict['event_id'] == "test_dict"
        assert event_dict['timestamp'] == timestamp.isoformat()
        assert event_dict['client_name'] == "test_client"
        assert event_dict['error_category'] == "network"
        assert event_dict['severity'] == "high"
        assert event_dict['error_type'] == "ConnectionError"
        assert event_dict['error_message'] == "Test error"
        assert event_dict['context'] == {"key": "value"}

    def test_from_dict(self):
        """Test from_dict class method."""
        event_dict = {
            'event_id': 'test_from_dict',
            'client_name': 'test_client',
            'error_category': 'timeout',
            'severity': 'critical',
            'error_type': 'TimeoutError',
            'error_message': 'Request timed out',
            'response_code': 504,
            'retry_count': 2
        }

        event = ErrorEvent.from_dict(event_dict)

        assert event.event_id == 'test_from_dict'
        assert event.client_name == 'test_client'
        assert event.error_category == ErrorCategory.TIMEOUT
        assert event.severity == ErrorSeverity.CRITICAL
        assert event.error_type == 'TimeoutError'
        assert event.error_message == 'Request timed out'
        assert event.response_code == 504
        assert event.retry_count == 2

    def test_serialization_deserialization(self):
        """Test JSON serialization and deserialization."""
        original_event = ErrorEvent(
            event_id="serialize_test",
            client_name="test_client",
            error_category=ErrorCategory.RATE_LIMIT,
            severity=ErrorSeverity.MEDIUM,
            error_type="RateLimitError",
            error_message="Rate limit exceeded",
            endpoint="/api/data",
            response_code=429,
            context={"requests_per_minute": 100}
        )

        # Serialize to JSON
        json_str = original_event.json()
        assert isinstance(json_str, str)
        assert "serialize_test" in json_str

        # Deserialize from JSON
        deserialized_event = ErrorEvent.parse_raw(json_str)

        assert deserialized_event.event_id == original_event.event_id
        assert deserialized_event.client_name == original_event.client_name
        assert deserialized_event.error_category == original_event.error_category
        assert deserialized_event.severity == original_event.severity
        assert deserialized_event.error_type == original_event.error_type
        assert deserialized_event.error_message == original_event.error_message
        assert deserialized_event.context == original_event.context

    def test_constitutional_compliance_properties(self):
        """Test properties related to constitutional compliance."""
        # Test timeout-related error
        timeout_event = ErrorEvent(
            event_id="timeout_test",
            client_name="test_client",
            error_category=ErrorCategory.TIMEOUT,
            error_type="TimeoutError",
            error_message="Request exceeded 30 second constitutional limit"
        )

        # Test rate limit error
        rate_limit_event = ErrorEvent(
            event_id="rate_limit_test",
            client_name="odds_api_client",
            error_category=ErrorCategory.RATE_LIMIT,
            error_type="RateLimitError",
            error_message="Monthly quota of 500 requests exceeded",
            rate_limit_exceeded=True
        )

        # Test circuit breaker error
        circuit_breaker_event = ErrorEvent(
            event_id="cb_test",
            client_name="test_client",
            error_category=ErrorCategory.CIRCUIT_BREAKER,
            error_type="CircuitBreakerError",
            error_message="Circuit breaker is OPEN",
            circuit_breaker_state="OPEN"
        )

        # Verify categorization
        assert timeout_event.error_category == ErrorCategory.TIMEOUT
        assert rate_limit_event.error_category == ErrorCategory.RATE_LIMIT
        assert rate_limit_event.rate_limit_exceeded is True
        assert circuit_breaker_event.error_category == ErrorCategory.CIRCUIT_BREAKER
        assert circuit_breaker_event.circuit_breaker_state == "OPEN"


class TestErrorEventDataFrame:
    """Test cases for DataFrame conversion functionality."""

    def test_error_events_to_dataframe_empty(self):
        """Test converting empty list to DataFrame."""
        df = error_events_to_dataframe([])

        assert df.empty
        assert len(df.columns) > 0  # Should have expected columns

    def test_error_events_to_dataframe_single(self):
        """Test converting single error event to DataFrame."""
        event = ErrorEvent(
            event_id="single_test",
            client_name="test_client",
            error_type="TestError",
            error_message="Test message"
        )

        df = error_events_to_dataframe([event])

        assert len(df) == 1
        assert df.iloc[0]['event_id'] == "single_test"
        assert df.iloc[0]['client_name'] == "test_client"
        assert df.iloc[0]['error_type'] == "TestError"

    def test_error_events_to_dataframe_multiple(self):
        """Test converting multiple error events to DataFrame."""
        events = [
            ErrorEvent(
                event_id=f"test_{i}",
                client_name="test_client",
                error_category=ErrorCategory.NETWORK if i % 2 == 0 else ErrorCategory.TIMEOUT,
                severity=ErrorSeverity.HIGH if i < 2 else ErrorSeverity.LOW,
                error_type="TestError",
                error_message=f"Test message {i}"
            )
            for i in range(5)
        ]

        df = error_events_to_dataframe(events)

        assert len(df) == 5
        assert df['event_id'].tolist() == [f"test_{i}" for i in range(5)]
        assert df['client_name'].unique().tolist() == ["test_client"]

        # Check that enum values are converted to strings
        assert all(isinstance(cat, str) for cat in df['error_category'])
        assert all(isinstance(sev, str) for sev in df['severity'])

    def test_dataframe_column_types(self):
        """Test DataFrame column types and data integrity."""
        timestamp = datetime.utcnow()
        resolution_time = timestamp + timedelta(hours=1)

        event = ErrorEvent(
            event_id="type_test",
            timestamp=timestamp,
            client_name="test_client",
            error_category=ErrorCategory.VALIDATION,
            severity=ErrorSeverity.CRITICAL,
            error_type="ValidationError",
            error_message="Data validation failed",
            response_code=400,
            resolved=True,
            resolution_time=resolution_time,
            retry_count=3,
            rate_limit_exceeded=False
        )

        df = error_events_to_dataframe([event])

        # Check column types
        assert df['timestamp'].dtype.name.startswith('datetime')
        assert df['response_code'].dtype in ['int64', 'Int64']
        assert df['retry_count'].dtype in ['int64', 'Int64']
        assert df['resolved'].dtype == 'bool'
        assert df['rate_limit_exceeded'].dtype == 'bool'

        # Check values
        row = df.iloc[0]
        assert row['event_id'] == "type_test"
        assert row['error_category'] == "validation"
        assert row['severity'] == "critical"
        assert row['response_code'] == 400
        assert row['resolved'] is True
        assert row['retry_count'] == 3


class TestErrorEventEdgeCases:
    """Test edge cases and error conditions."""

    def test_unicode_characters(self):
        """Test handling of unicode characters in error messages."""
        event = ErrorEvent(
            event_id="unicode_test",
            client_name="test_client",
            error_type="UnicodeError",
            error_message="Error with unicode: ñoño 🚨 测试"
        )

        assert event.error_message == "Error with unicode: ñoño 🚨 测试"

        # Should serialize/deserialize correctly
        json_str = event.json()
        deserialized = ErrorEvent.parse_raw(json_str)
        assert deserialized.error_message == event.error_message

    def test_very_long_fields(self):
        """Test handling of very long field values."""
        long_message = "x" * 10000  # Very long error message

        event = ErrorEvent(
            event_id="long_test",
            client_name="test_client",
            error_type="LongError",
            error_message=long_message
        )

        assert len(event.error_message) == 10000
        assert event.error_message == long_message

    def test_context_with_complex_data(self):
        """Test context field with complex nested data."""
        complex_context = {
            "request": {
                "url": "https://api.example.com/data",
                "headers": {"Authorization": "Bearer token"},
                "params": {"limit": 100, "offset": 0}
            },
            "response": {
                "status": 500,
                "body": {"error": "Internal server error"},
                "headers": {"Content-Type": "application/json"}
            },
            "metrics": {
                "response_time_ms": 5000,
                "retry_attempts": [1000, 2000, 4000],
                "success_rate": 0.75
            }
        }

        event = ErrorEvent(
            event_id="complex_context_test",
            client_name="test_client",
            error_type="APIError",
            error_message="Complex error with detailed context",
            context=complex_context
        )

        assert event.context == complex_context

        # Should serialize/deserialize correctly
        json_str = event.json()
        deserialized = ErrorEvent.parse_raw(json_str)
        assert deserialized.context == complex_context

    def test_boundary_values(self):
        """Test boundary values for numeric fields."""
        # Minimum valid response code
        event_min = ErrorEvent(
            event_id="boundary_min",
            client_name="test",
            error_type="Test",
            error_message="Test",
            response_code=100
        )
        assert event_min.response_code == 100

        # Maximum reasonable response code
        event_max = ErrorEvent(
            event_id="boundary_max",
            client_name="test",
            error_type="Test",
            error_message="Test",
            response_code=599
        )
        assert event_max.response_code == 599

        # Zero retry count
        event_zero_retry = ErrorEvent(
            event_id="zero_retry",
            client_name="test",
            error_type="Test",
            error_message="Test",
            retry_count=0
        )
        assert event_zero_retry.retry_count == 0