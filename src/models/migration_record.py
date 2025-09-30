"""
Migration Record Models for tracking migration progress and validation results.
Provides comprehensive audit trail and performance monitoring for data migrations.
"""
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, ClassVar
from enum import Enum
from pydantic import BaseModel, Field, field_validator, computed_field
import json


class MigrationStatus(str, Enum):
    """Migration status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MigrationType(str, Enum):
    """Migration type enumeration"""
    WEEKLY_STATS = "weekly_stats"
    SEASON_MIGRATION = "season_migration"
    HISTORICAL_BACKFILL = "historical_backfill"
    DATA_VALIDATION = "data_validation"


class ErrorType(str, Enum):
    """Error type enumeration"""
    VALIDATION_ERROR = "validation_error"
    API_ERROR = "api_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT_ERROR = "timeout_error"
    SCHEMA_ERROR = "schema_error"
    DATA_QUALITY_ERROR = "data_quality_error"


class MigrationRecord(BaseModel):
    """
    Migration record for tracking progress and validation results.
    Provides comprehensive audit trail and performance monitoring.
    """

    # Core identification
    migration_id: str = Field(..., min_length=1, max_length=100, description="Unique migration identifier")
    migration_type: MigrationType = Field(..., description="Type of migration being performed")
    status: MigrationStatus = Field(..., description="Current migration status")

    # Time tracking
    started_at: datetime = Field(..., description="Migration start timestamp")
    completed_at: Optional[datetime] = Field(None, description="Migration completion timestamp")

    # Scope
    season: int = Field(..., ge=2020, le=2030, description="NFL season year")
    week: Optional[int] = Field(None, ge=1, le=22, description="Week number (if applicable)")

    # Progress tracking
    total_records_expected: int = Field(..., ge=0, description="Total records expected to process")
    records_processed: int = Field(..., ge=0, description="Records successfully processed")
    records_validated: int = Field(..., ge=0, description="Records that passed validation")

    # Quality metrics
    validation_score: float = Field(..., ge=0.0, le=1.0, description="Validation success rate (0.0-1.0)")

    # Optional metadata
    source_system: Optional[str] = Field(None, description="Source system (e.g., 'sleeper_api')")
    target_system: Optional[str] = Field(None, description="Target system (e.g., 'parquet_files')")
    configuration: Optional[Dict[str, Any]] = Field(None, description="Migration configuration")
    notes: Optional[str] = Field(None, description="Additional notes or comments")

    @field_validator('records_processed', 'records_validated')
    @classmethod
    def validate_record_counts(cls, v, info):
        """Validate record counts don't exceed expected total"""
        if 'total_records_expected' in info.data and v > info.data['total_records_expected']:
            raise ValueError(f"Count {v} cannot exceed total_records_expected")
        return v

    @field_validator('records_validated')
    @classmethod
    def validate_records_validated(cls, v, info):
        """Validate records_validated doesn't exceed records_processed"""
        if 'records_processed' in info.data and v > info.data['records_processed']:
            raise ValueError("records_validated cannot exceed records_processed")
        return v

    @computed_field
    @property
    def progress_percentage(self) -> float:
        """Calculate progress percentage"""
        if self.total_records_expected == 0:
            return 0.0
        return (self.records_processed / self.total_records_expected) * 100.0

    @computed_field
    @property
    def validation_rate(self) -> float:
        """Calculate validation success rate"""
        if self.records_processed == 0:
            return 0.0
        return (self.records_validated / self.records_processed) * 100.0

    def get_progress_percentage(self) -> float:
        """Get migration progress as percentage"""
        return self.progress_percentage

    def get_validation_rate(self) -> float:
        """Get validation success rate as percentage"""
        return self.validation_rate

    def get_duration_seconds(self) -> Optional[float]:
        """Calculate migration duration in seconds"""
        if not self.completed_at:
            return None
        return (self.completed_at - self.started_at).total_seconds()

    @classmethod
    def create_summary(cls, records: List['MigrationRecord']) -> Dict[str, Any]:
        """Create summary statistics from multiple migration records"""
        if not records:
            return {
                'total_migrations': 0,
                'successful_migrations': 0,
                'failed_migrations': 0,
                'average_validation_score': 0.0,
                'total_records_processed': 0
            }

        successful = [r for r in records if r.status == MigrationStatus.COMPLETED]
        failed = [r for r in records if r.status == MigrationStatus.FAILED]

        return {
            'total_migrations': len(records),
            'successful_migrations': len(successful),
            'failed_migrations': len(failed),
            'average_validation_score': sum(r.validation_score for r in records) / len(records),
            'total_records_processed': sum(r.records_processed for r in records),
            'success_rate': len(successful) / len(records) * 100.0
        }

    @classmethod
    def filter_by_status(cls, records: List['MigrationRecord'], status: MigrationStatus) -> List['MigrationRecord']:
        """Filter records by status"""
        return [r for r in records if r.status == status]


class MigrationError(BaseModel):
    """
    Detailed error tracking for migration failures.
    Provides comprehensive error information for debugging and reporting.
    """

    # Core identification
    migration_id: str = Field(..., min_length=1, description="Associated migration ID")
    error_id: Optional[str] = Field(None, description="Unique error identifier")

    # Error classification
    error_type: ErrorType = Field(..., description="Type of error that occurred")
    error_message: str = Field(..., min_length=1, description="Human-readable error message")

    # Context
    player_id: Optional[str] = Field(None, description="Player ID if error is player-specific")
    occurred_at: datetime = Field(..., description="Error occurrence timestamp")

    # Detailed information
    error_details: Dict[str, Any] = Field(..., description="Detailed error information")
    stack_trace: Optional[str] = Field(None, description="Stack trace if applicable")
    recovery_attempted: bool = Field(False, description="Whether recovery was attempted")
    recovery_successful: Optional[bool] = Field(None, description="Whether recovery succeeded")

    @classmethod
    def group_by_error_type(cls, errors: List['MigrationError']) -> Dict[str, List['MigrationError']]:
        """Group errors by error type"""
        grouped = {}
        for error in errors:
            error_type = error.error_type.value
            if error_type not in grouped:
                grouped[error_type] = []
            grouped[error_type].append(error)
        return grouped

    @classmethod
    def get_error_frequency(cls, errors: List['MigrationError']) -> Dict[str, int]:
        """Get frequency count of each error type"""
        frequency = {}
        for error in errors:
            error_type = error.error_type.value
            frequency[error_type] = frequency.get(error_type, 0) + 1
        return frequency


class PerformanceMetrics(BaseModel):
    """
    Performance metrics for monitoring migration efficiency.
    Tracks resource usage, timing, and API performance.
    """

    # Core identification
    migration_id: str = Field(..., min_length=1, description="Associated migration ID")

    # Throughput metrics
    records_per_second: float = Field(..., ge=0.0, description="Processing rate")
    total_execution_time_seconds: float = Field(..., ge=0.0, description="Total execution time")

    # Resource usage
    memory_usage_mb: float = Field(..., ge=0.0, description="Peak memory usage in MB")
    cpu_usage_percent: Optional[float] = Field(None, ge=0.0, le=100.0, description="Peak CPU usage")

    # API performance
    api_requests_made: int = Field(..., ge=0, description="Total API requests made")
    api_failures: int = Field(..., ge=0, description="Number of API failures")
    average_response_time_ms: Optional[float] = Field(None, ge=0.0, description="Average API response time")

    # Caching metrics
    cache_hit_rate: float = Field(..., ge=0.0, le=1.0, description="Cache hit rate (0.0-1.0)")
    cache_size_mb: Optional[float] = Field(None, ge=0.0, description="Cache size in MB")

    # Quality metrics
    retry_count: Optional[int] = Field(None, ge=0, description="Number of retries performed")
    circuit_breaker_trips: Optional[int] = Field(None, ge=0, description="Circuit breaker activations")

    @field_validator('api_failures')
    @classmethod
    def validate_api_failures(cls, v, info):
        """Validate API failures don't exceed total requests"""
        if 'api_requests_made' in info.data and v > info.data['api_requests_made']:
            raise ValueError("api_failures cannot exceed api_requests_made")
        return v

    @computed_field
    @property
    def api_success_rate(self) -> float:
        """Calculate API success rate"""
        if self.api_requests_made == 0:
            return 0.0
        return ((self.api_requests_made - self.api_failures) / self.api_requests_made) * 100.0

    def get_efficiency_score(self) -> float:
        """Calculate overall efficiency score (0.0-1.0)"""
        factors = []

        # Processing speed factor (assuming 100 rps is optimal)
        speed_factor = min(self.records_per_second / 100.0, 1.0)
        factors.append(speed_factor)

        # API reliability factor
        if self.api_requests_made > 0:
            api_factor = (self.api_requests_made - self.api_failures) / self.api_requests_made
            factors.append(api_factor)

        # Cache efficiency factor
        factors.append(self.cache_hit_rate)

        # Memory efficiency factor (assuming <500MB is optimal)
        memory_factor = max(0.0, 1.0 - (self.memory_usage_mb - 500.0) / 1000.0)
        factors.append(max(0.0, memory_factor))

        return sum(factors) / len(factors) if factors else 0.0


# Export all models
__all__ = [
    'MigrationRecord', 'MigrationError', 'PerformanceMetrics',
    'MigrationStatus', 'MigrationType', 'ErrorType'
]