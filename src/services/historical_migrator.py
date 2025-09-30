"""
Historical Migration Service for migrating NFL data from mixed sources to unified Sleeper format.
Provides comprehensive migration capabilities with checkpointing, rate limiting, and progress tracking.
"""
import asyncio
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
import threading

from src.services.sleeper_enhanced_client import SleeperEnhancedClient
from src.services.data_consistency_validator import DataConsistencyValidator
from src.lib.field_mapper import FieldMapper
from src.models.migration_record import (
    MigrationRecord, MigrationError, PerformanceMetrics,
    MigrationStatus, MigrationType, ErrorType
)


logger = logging.getLogger(__name__)


class MigrationLock:
    """Simple file-based migration lock to prevent concurrent migrations"""

    def __init__(self, lock_file: str = "/tmp/historical_migration.lock"):
        self.lock_file = lock_file
        self.acquired = False

    def acquire(self) -> bool:
        """Acquire migration lock"""
        try:
            if os.path.exists(self.lock_file):
                # Check if lock is stale (>24 hours old)
                lock_age = time.time() - os.path.getmtime(self.lock_file)
                if lock_age > 86400:  # 24 hours
                    os.remove(self.lock_file)
                else:
                    return False

            # Create lock file
            with open(self.lock_file, 'w') as f:
                f.write(f"{os.getpid()}:{datetime.now().isoformat()}")

            self.acquired = True
            return True

        except Exception as e:
            logger.error(f"Failed to acquire migration lock: {e}")
            return False

    def release(self):
        """Release migration lock"""
        try:
            if self.acquired and os.path.exists(self.lock_file):
                os.remove(self.lock_file)
                self.acquired = False
        except Exception as e:
            logger.warning(f"Failed to release migration lock: {e}")

    def __enter__(self):
        if not self.acquire():
            raise RuntimeError("Another migration is already running")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()


class HistoricalMigrator:
    """
    Service for migrating historical NFL data from mixed sources to unified Sleeper format.

    Features:
    - Single week or full season migration
    - Checkpointing for resumable migrations
    - Batch processing with configurable sizes
    - Rate limiting compliance (900 req/min)
    - Data validation and quality reporting
    - Performance monitoring and optimization
    - Error handling and recovery
    """

    # Result schema definition
    MIGRATION_RESULT_SCHEMA = {
        'migration_id': str,
        'status': str,
        'total_records_processed': int,
        'records_validated': int,
        'validation_score': float,
        'errors': list,
        'performance_metrics': dict,
        'started_at': datetime,
        'completed_at': datetime
    }

    def __init__(self,
                 batch_size: int = 100,
                 checkpoint_interval: int = 500,
                 max_retry_attempts: int = 3,
                 rate_limit_requests_per_minute: int = 900,
                 enable_parallel_processing: bool = False,
                 max_concurrent_requests: int = 5,
                 data_validation_enabled: bool = True,
                 checkpoint_storage_path: str = "/tmp/migration_checkpoints"):
        """
        Initialize the historical migrator.

        Args:
            batch_size: Number of records to process in each batch
            checkpoint_interval: Save checkpoint every N records
            max_retry_attempts: Maximum retry attempts for failed operations
            rate_limit_requests_per_minute: API rate limiting
            enable_parallel_processing: Enable parallel batch processing
            max_concurrent_requests: Maximum concurrent API requests
            data_validation_enabled: Enable data quality validation
            checkpoint_storage_path: Directory for storing checkpoints
        """
        # Configuration
        self.batch_size = batch_size
        self.checkpoint_interval = checkpoint_interval
        self.max_retry_attempts = max_retry_attempts
        self.rate_limit_requests_per_minute = rate_limit_requests_per_minute
        self.enable_parallel_processing = enable_parallel_processing
        self.max_concurrent_requests = max_concurrent_requests
        self.data_validation_enabled = data_validation_enabled
        self.checkpoint_storage_path = Path(checkpoint_storage_path)

        # Store full configuration
        self.config = {
            'batch_size': batch_size,
            'checkpoint_interval': checkpoint_interval,
            'max_retry_attempts': max_retry_attempts,
            'rate_limit_requests_per_minute': rate_limit_requests_per_minute,
            'enable_parallel_processing': enable_parallel_processing,
            'max_concurrent_requests': max_concurrent_requests,
            'data_validation_enabled': data_validation_enabled,
            'checkpoint_storage_path': str(checkpoint_storage_path)
        }

        # Validate configuration
        self.validate_config()

        # Initialize services
        self.sleeper_client = SleeperEnhancedClient(
            max_requests_per_minute=rate_limit_requests_per_minute
        )
        self.data_validator = DataConsistencyValidator() if data_validation_enabled else None
        self.field_mapper = FieldMapper()

        # Initialize tracking
        self.migration_metrics = {}
        self.error_tracker = []
        self.api_usage_tracker = {
            'requests_made': 0,
            'requests_failed': 0,
            'rate_limit_hits': 0
        }

        # Performance tracking
        self.performance_tracker = {
            'start_time': None,
            'records_processed': 0,
            'batches_completed': 0,
            'checkpoints_saved': 0
        }

        # Monitoring hooks
        self.monitoring_hooks = []

        # Cache manager
        self.cache_manager = {}

        # Ensure checkpoint directory exists
        self.checkpoint_storage_path.mkdir(parents=True, exist_ok=True)

        # Logger
        self.logger = logger

    def validate_config(self):
        """Validate migration configuration"""
        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")

        if self.checkpoint_interval <= 0:
            raise ValueError("checkpoint_interval must be positive")

        if self.max_retry_attempts < 0:
            raise ValueError("max_retry_attempts must be non-negative")

        if not (1 <= self.rate_limit_requests_per_minute <= 1000):
            raise ValueError("rate_limit_requests_per_minute must be between 1 and 1000")

        if self.enable_parallel_processing and self.max_concurrent_requests <= 0:
            raise ValueError("max_concurrent_requests must be positive when parallel processing enabled")

    def migrate_week(self, season: int, week: int, migration_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Migrate data for a single week.

        Args:
            season: NFL season year (2020-2030)
            week: Week number (1-22)
            migration_id: Optional migration identifier

        Returns:
            Migration result dictionary
        """
        if migration_id is None:
            migration_id = f"week_migration_{season}_W{week:02d}_{int(time.time())}"

        self.logger.info(f"Starting single week migration: {season} Week {week}")

        # Create migration record
        migration_record = self.create_migration_record(
            migration_id=migration_id,
            migration_type=MigrationType.WEEKLY_STATS,
            season=season,
            week=week
        )

        try:
            with MigrationLock():
                # Update status to running
                self.update_migration_status(migration_record, MigrationStatus.RUNNING)

                # Track start time
                self.performance_tracker['start_time'] = time.time()

                # Fetch enhanced weekly data
                self.logger.info(f"Fetching enhanced data for {season} Week {week}")
                enhanced_data = self.sleeper_client.get_enhanced_weekly_stats(season, week)

                if enhanced_data.empty:
                    self.logger.warning(f"No data found for {season} Week {week}")
                    return self._create_migration_result(migration_record, 0, 0, 0.0)

                # Process data in batches
                total_records = len(enhanced_data)
                migration_record.total_records_expected = total_records

                processed_records = 0
                validated_records = 0
                errors = []

                for batch_start in range(0, total_records, self.batch_size):
                    batch_end = min(batch_start + self.batch_size, total_records)
                    batch_data = enhanced_data.iloc[batch_start:batch_end]

                    # Process batch
                    batch_result = self.process_batch(batch_data, season, week)
                    processed_records += batch_result['processed']
                    validated_records += batch_result['validated']
                    errors.extend(batch_result['errors'])

                    # Update progress
                    self.track_progress(migration_record, processed_records, validated_records)

                    # Save checkpoint if needed
                    if processed_records % self.checkpoint_interval == 0:
                        self.save_checkpoint({
                            'migration_id': migration_id,
                            'season': season,
                            'week': week,
                            'records_processed': processed_records,
                            'last_batch_completed': batch_end
                        })

                # Calculate validation score
                validation_score = validated_records / processed_records if processed_records > 0 else 0.0

                # Update final status
                final_status = MigrationStatus.COMPLETED if validation_score > 0.8 else MigrationStatus.FAILED
                self.update_migration_status(migration_record, final_status)

                # Generate migration report
                migration_report = self.generate_migration_report(migration_record, errors)

                self.logger.info(f"Week migration completed: {processed_records} records, score: {validation_score:.3f}")

                return self._create_migration_result(
                    migration_record, processed_records, validated_records, validation_score, errors
                )

        except Exception as e:
            self.logger.error(f"Week migration failed: {e}")
            self.update_migration_status(migration_record, MigrationStatus.FAILED)
            self.handle_api_error(e, f"migrate_week_{season}_{week}")
            raise

    def migrate_season(self, season: int, migration_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Migrate data for a full season with checkpointing.

        Args:
            season: NFL season year (2020-2030)
            migration_id: Optional migration identifier

        Returns:
            Migration result dictionary
        """
        if migration_id is None:
            migration_id = f"season_migration_{season}_{int(time.time())}"

        self.logger.info(f"Starting full season migration: {season}")

        # Create migration record
        migration_record = self.create_migration_record(
            migration_id=migration_id,
            migration_type=MigrationType.SEASON_MIGRATION,
            season=season
        )

        try:
            with MigrationLock():
                # Update status to running
                self.update_migration_status(migration_record, MigrationStatus.RUNNING)

                # Track start time
                self.performance_tracker['start_time'] = time.time()

                # Check for existing checkpoint
                checkpoint = self.load_checkpoint(migration_id)
                start_week = checkpoint.get('last_completed_week', 0) + 1 if checkpoint else 1

                total_processed = 0
                total_validated = 0
                all_errors = []

                # Migrate each week
                for week in range(start_week, 23):  # Weeks 1-22
                    self.logger.info(f"Migrating {season} Week {week}")

                    try:
                        # Migrate single week
                        week_result = self.migrate_week(season, week, f"{migration_id}_W{week:02d}")

                        total_processed += week_result['total_records_processed']
                        total_validated += week_result['records_validated']
                        all_errors.extend(week_result.get('errors', []))

                        # Save checkpoint after each week
                        self.save_checkpoint({
                            'migration_id': migration_id,
                            'season': season,
                            'last_completed_week': week,
                            'total_records_processed': total_processed,
                            'total_validated': total_validated,
                            'completed_at': datetime.now(timezone.utc)
                        })

                        # Enforce rate limiting between weeks
                        self.enforce_rate_limit()

                    except Exception as e:
                        error_msg = f"Failed to migrate {season} Week {week}: {e}"
                        self.logger.error(error_msg)
                        all_errors.append({
                            'week': week,
                            'error': str(e),
                            'timestamp': datetime.now(timezone.utc)
                        })

                        # Continue with next week unless too many failures
                        if len(all_errors) > 5:
                            raise Exception(f"Too many week failures: {len(all_errors)}")

                # Calculate final metrics
                validation_score = total_validated / total_processed if total_processed > 0 else 0.0

                # Update final status
                final_status = MigrationStatus.COMPLETED if validation_score > 0.8 else MigrationStatus.FAILED
                self.update_migration_status(migration_record, final_status)

                # Generate comprehensive report
                migration_report = self.generate_migration_report(migration_record, all_errors)

                self.logger.info(f"Season migration completed: {total_processed} records, score: {validation_score:.3f}")

                return self._create_migration_result(
                    migration_record, total_processed, total_validated, validation_score, all_errors
                )

        except Exception as e:
            self.logger.error(f"Season migration failed: {e}")
            self.update_migration_status(migration_record, MigrationStatus.FAILED)
            self.handle_api_error(e, f"migrate_season_{season}")
            raise

    def process_batch(self, batch_data: pd.DataFrame, season: int, week: int) -> Dict[str, Any]:
        """
        Process a single batch of data.

        Args:
            batch_data: DataFrame with batch records
            season: Season year
            week: Week number

        Returns:
            Batch processing results
        """
        result = {
            'processed': 0,
            'validated': 0,
            'errors': []
        }

        try:
            # Track batch processing
            self.performance_tracker['batches_completed'] += 1

            # Validate each record in batch
            for _, row in batch_data.iterrows():
                try:
                    # Convert to enhanced model for validation
                    player_data = row.to_dict()
                    player_data['season'] = season
                    player_data['week'] = week

                    # Remove NaN values
                    clean_data = {k: v for k, v in player_data.items() if pd.notna(v)}

                    # Validate with enhanced model
                    if self.data_validation_enabled and self.data_validator:
                        validated_record = self.data_validator.validate_enhanced_data(clean_data)
                        result['validated'] += 1

                    result['processed'] += 1

                except Exception as e:
                    error_record = {
                        'player_id': row.get('player_id', 'unknown'),
                        'error': str(e),
                        'timestamp': datetime.now(timezone.utc)
                    }
                    result['errors'].append(error_record)
                    self.logger.warning(f"Record validation failed: {e}")

            # Update performance tracking
            self.performance_tracker['records_processed'] += result['processed']

        except Exception as e:
            self.logger.error(f"Batch processing failed: {e}")
            result['errors'].append({
                'batch_error': str(e),
                'timestamp': datetime.now(timezone.utc)
            })

        return result

    def enforce_rate_limit(self):
        """Enforce API rate limiting"""
        try:
            # Simple rate limiting - pause between major operations
            time.sleep(1.0)  # 1 second pause

            # Track rate limit enforcement
            self.api_usage_tracker['rate_limit_hits'] += 1

        except Exception as e:
            self.logger.warning(f"Rate limit enforcement failed: {e}")

    def save_checkpoint(self, checkpoint_data: Dict[str, Any]):
        """Save migration checkpoint to disk"""
        try:
            migration_id = checkpoint_data['migration_id']
            checkpoint_file = self.checkpoint_storage_path / f"{migration_id}.json"

            # Add timestamp
            checkpoint_data['saved_at'] = datetime.now(timezone.utc).isoformat()

            # Save to file
            with open(checkpoint_file, 'w') as f:
                json.dump(checkpoint_data, f, indent=2, default=str)

            self.performance_tracker['checkpoints_saved'] += 1
            self.logger.info(f"Checkpoint saved: {checkpoint_file}")

        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")

    def load_checkpoint(self, migration_id: str) -> Optional[Dict[str, Any]]:
        """Load migration checkpoint from disk"""
        try:
            checkpoint_file = self.checkpoint_storage_path / f"{migration_id}.json"

            if not checkpoint_file.exists():
                return None

            with open(checkpoint_file, 'r') as f:
                checkpoint_data = json.load(f)

            self.logger.info(f"Checkpoint loaded: {checkpoint_file}")
            return checkpoint_data

        except Exception as e:
            self.logger.error(f"Failed to load checkpoint: {e}")
            return None

    def validate_checkpoint(self, checkpoint_data: Optional[Dict[str, Any]]) -> bool:
        """Validate checkpoint data integrity"""
        if not checkpoint_data:
            return False

        try:
            required_fields = ['migration_id', 'season', 'saved_at']
            for field in required_fields:
                if field not in checkpoint_data:
                    return False

            # Check timestamp is reasonable
            saved_at = datetime.fromisoformat(checkpoint_data['saved_at'].replace('Z', '+00:00'))
            age_hours = (datetime.now(timezone.utc) - saved_at).total_seconds() / 3600

            # Reject checkpoints older than 7 days
            if age_hours > 168:
                return False

            return True

        except Exception as e:
            self.logger.warning(f"Checkpoint validation failed: {e}")
            return False

    def resume_migration(self, migration_id: str) -> Dict[str, Any]:
        """Resume migration from checkpoint"""
        try:
            # Load checkpoint
            checkpoint = self.load_checkpoint(migration_id)

            if not checkpoint or not self.validate_checkpoint(checkpoint):
                raise ValueError(f"Invalid or missing checkpoint for migration: {migration_id}")

            season = checkpoint['season']

            # Determine migration type
            if 'week' in checkpoint:
                # Resume single week migration
                week = checkpoint['week']
                return self.migrate_week(season, week, migration_id)
            else:
                # Resume season migration
                return self.migrate_season(season, migration_id)

        except Exception as e:
            self.logger.error(f"Failed to resume migration: {e}")
            raise

    def get_migration_progress(self, migration_id: str) -> Dict[str, Any]:
        """Get current migration progress"""
        try:
            checkpoint = self.load_checkpoint(migration_id)

            if not checkpoint:
                return {'status': 'not_found', 'progress': 0.0}

            # Calculate progress based on checkpoint data
            season = checkpoint['season']
            total_weeks = 22

            if 'last_completed_week' in checkpoint:
                # Season migration progress
                completed_weeks = checkpoint['last_completed_week']
                progress = (completed_weeks / total_weeks) * 100.0
            else:
                # Single week migration progress
                records_processed = checkpoint.get('records_processed', 0)
                total_expected = checkpoint.get('total_records_expected', 1)
                progress = (records_processed / total_expected) * 100.0

            return {
                'status': 'in_progress',
                'progress': min(progress, 100.0),
                'records_processed': checkpoint.get('total_records_processed', 0),
                'last_updated': checkpoint.get('saved_at'),
                'season': season
            }

        except Exception as e:
            self.logger.error(f"Failed to get migration progress: {e}")
            return {'status': 'error', 'progress': 0.0}

    def get_current_status(self) -> Dict[str, Any]:
        """Get current migration system status"""
        return {
            'is_migration_running': self.is_migration_running(),
            'performance_metrics': self.performance_tracker.copy(),
            'api_usage': self.api_usage_tracker.copy(),
            'system_health': self._get_system_health()
        }

    def estimate_completion_time(self, migration_id: str) -> Optional[datetime]:
        """Estimate migration completion time based on current progress"""
        try:
            progress_info = self.get_migration_progress(migration_id)

            if progress_info['status'] != 'in_progress':
                return None

            progress_percent = progress_info['progress']
            if progress_percent <= 0:
                return None

            # Calculate estimated time based on current rate
            start_time = self.performance_tracker.get('start_time')
            if not start_time:
                return None

            elapsed_time = time.time() - start_time
            estimated_total_time = elapsed_time / (progress_percent / 100.0)
            remaining_time = estimated_total_time - elapsed_time

            return datetime.now(timezone.utc) + pd.Timedelta(seconds=remaining_time)

        except Exception as e:
            self.logger.error(f"Failed to estimate completion time: {e}")
            return None

    def track_progress(self, migration_record: MigrationRecord, processed: int, validated: int):
        """Track migration progress and update record"""
        try:
            migration_record.records_processed = processed
            migration_record.records_validated = validated

            if migration_record.total_records_expected > 0:
                migration_record.validation_score = validated / migration_record.total_records_expected

            # Log progress
            progress_pct = (processed / migration_record.total_records_expected) * 100 if migration_record.total_records_expected > 0 else 0
            self.logger.info(f"Migration progress: {processed}/{migration_record.total_records_expected} ({progress_pct:.1f}%)")

        except Exception as e:
            self.logger.warning(f"Progress tracking failed: {e}")

    def create_migration_record(self, migration_id: str, migration_type: MigrationType,
                              season: int, week: Optional[int] = None) -> MigrationRecord:
        """Create new migration record"""
        try:
            record = MigrationRecord(
                migration_id=migration_id,
                migration_type=migration_type,
                status=MigrationStatus.PENDING,
                season=season,
                week=week,
                started_at=datetime.now(timezone.utc),
                total_records_expected=0,
                records_processed=0,
                records_validated=0,
                validation_score=0.0,
                source_system="mixed_sources",
                target_system="sleeper_unified"
            )

            self.logger.info(f"Created migration record: {migration_id}")
            return record

        except Exception as e:
            self.logger.error(f"Failed to create migration record: {e}")
            raise

    def update_migration_status(self, migration_record: MigrationRecord, status: MigrationStatus):
        """Update migration record status"""
        try:
            migration_record.status = status

            if status == MigrationStatus.COMPLETED:
                migration_record.completed_at = datetime.now(timezone.utc)

            self.log_migration_event(f"Status updated to {status.value}", migration_record.migration_id)

        except Exception as e:
            self.logger.warning(f"Failed to update migration status: {e}")

    def log_migration_event(self, event: str, migration_id: str):
        """Log migration event"""
        try:
            log_entry = {
                'timestamp': datetime.now(timezone.utc),
                'migration_id': migration_id,
                'event': event
            }

            self.logger.info(f"Migration event [{migration_id}]: {event}")

        except Exception as e:
            self.logger.warning(f"Event logging failed: {e}")

    def validate_migration_quality(self, migration_data: pd.DataFrame) -> Dict[str, Any]:
        """Validate migration data quality"""
        if not self.data_validation_enabled or not self.data_validator:
            return {'quality_score': 1.0, 'validation_passed': True}

        try:
            # Use data consistency validator
            validation_result = self.data_validator.validate_missing_data_rates(migration_data)

            quality_score = 1.0 - validation_result.get('overall_missing_rate', 0.0)

            return {
                'quality_score': quality_score,
                'validation_passed': validation_result.get('passes_validation', True),
                'missing_data_report': validation_result
            }

        except Exception as e:
            self.logger.error(f"Migration quality validation failed: {e}")
            return {'quality_score': 0.0, 'validation_passed': False}

    def generate_migration_report(self, migration_record: MigrationRecord, errors: List[Dict]) -> Dict[str, Any]:
        """Generate comprehensive migration report"""
        try:
            report = {
                'migration_summary': {
                    'migration_id': migration_record.migration_id,
                    'migration_type': migration_record.migration_type.value,
                    'season': migration_record.season,
                    'week': migration_record.week,
                    'status': migration_record.status.value,
                    'started_at': migration_record.started_at,
                    'completed_at': migration_record.completed_at
                },
                'performance_metrics': {
                    'total_records_processed': migration_record.records_processed,
                    'records_validated': migration_record.records_validated,
                    'validation_score': migration_record.validation_score,
                    'duration_seconds': self._calculate_duration(migration_record),
                    'records_per_second': self._calculate_processing_rate(migration_record)
                },
                'error_summary': {
                    'total_errors': len(errors),
                    'error_rate': len(errors) / migration_record.records_processed if migration_record.records_processed > 0 else 0,
                    'errors': errors[:10]  # First 10 errors
                },
                'recommendations': self._generate_migration_recommendations(migration_record, errors)
            }

            return report

        except Exception as e:
            self.logger.error(f"Migration report generation failed: {e}")
            return {'error': str(e)}

    def _calculate_duration(self, migration_record: MigrationRecord) -> Optional[float]:
        """Calculate migration duration in seconds"""
        try:
            if migration_record.completed_at and migration_record.started_at:
                return (migration_record.completed_at - migration_record.started_at).total_seconds()
            return None
        except Exception:
            return None

    def _calculate_processing_rate(self, migration_record: MigrationRecord) -> Optional[float]:
        """Calculate records processing rate"""
        try:
            duration = self._calculate_duration(migration_record)
            if duration and duration > 0:
                return migration_record.records_processed / duration
            return None
        except Exception:
            return None

    def _generate_migration_recommendations(self, migration_record: MigrationRecord, errors: List[Dict]) -> List[str]:
        """Generate recommendations based on migration results"""
        recommendations = []

        try:
            # Performance recommendations
            if migration_record.validation_score < 0.95:
                recommendations.append("Consider investigating data quality issues affecting validation score")

            # Error rate recommendations
            error_rate = len(errors) / migration_record.records_processed if migration_record.records_processed > 0 else 0
            if error_rate > 0.05:
                recommendations.append("High error rate detected - review error logs for patterns")

            # Success recommendations
            if migration_record.validation_score >= 0.95 and error_rate < 0.01:
                recommendations.append("Migration completed successfully with high quality")

        except Exception as e:
            self.logger.warning(f"Recommendation generation failed: {e}")

        return recommendations

    def _create_migration_result(self, migration_record: MigrationRecord, processed: int,
                                validated: int, validation_score: float, errors: List = None) -> Dict[str, Any]:
        """Create standardized migration result"""
        return {
            'migration_id': migration_record.migration_id,
            'status': migration_record.status.value,
            'total_records_processed': processed,
            'records_validated': validated,
            'validation_score': validation_score,
            'errors': errors or [],
            'performance_metrics': self.performance_tracker.copy(),
            'started_at': migration_record.started_at,
            'completed_at': migration_record.completed_at
        }

    def handle_api_error(self, error: Exception, context: str):
        """Handle API errors with logging and tracking"""
        error_msg = f"API error in {context}: {str(error)}"
        self.logger.error(error_msg)

        # Track error
        self.api_usage_tracker['requests_failed'] += 1
        self.error_tracker.append({
            'context': context,
            'error': str(error),
            'timestamp': datetime.now(timezone.utc)
        })

    def retry_with_backoff(self, operation, *args, **kwargs):
        """Retry operation with exponential backoff"""
        for attempt in range(self.max_retry_attempts):
            try:
                return operation(*args, **kwargs)
            except Exception as e:
                if attempt == self.max_retry_attempts - 1:
                    raise e

                wait_time = (2 ** attempt) * 1.0  # Exponential backoff
                self.logger.warning(f"Operation failed (attempt {attempt + 1}), retrying in {wait_time}s: {e}")
                time.sleep(wait_time)

    def is_season_supported(self, season: int) -> bool:
        """Check if season is supported for migration"""
        return 2020 <= season <= 2030

    def rollback_migration(self, migration_id: str) -> bool:
        """Rollback migration and clean up"""
        try:
            # Remove checkpoint
            checkpoint_file = self.checkpoint_storage_path / f"{migration_id}.json"
            if checkpoint_file.exists():
                checkpoint_file.unlink()

            self.logger.info(f"Migration {migration_id} rolled back")
            return True

        except Exception as e:
            self.logger.error(f"Migration rollback failed: {e}")
            return False

    def cleanup_failed_migration(self, migration_id: str):
        """Clean up failed migration artifacts"""
        try:
            # Remove checkpoint and temporary files
            self.rollback_migration(migration_id)

            # Clear cache entries
            if migration_id in self.cache_manager:
                del self.cache_manager[migration_id]

            self.logger.info(f"Cleaned up failed migration: {migration_id}")

        except Exception as e:
            self.logger.warning(f"Failed migration cleanup error: {e}")

    def backup_original_data(self, data: pd.DataFrame, backup_name: str) -> bool:
        """Backup original data before migration"""
        try:
            backup_dir = self.checkpoint_storage_path / "backups"
            backup_dir.mkdir(exist_ok=True)

            backup_file = backup_dir / f"{backup_name}.parquet"
            data.to_parquet(backup_file, index=False)

            self.logger.info(f"Data backed up to: {backup_file}")
            return True

        except Exception as e:
            self.logger.error(f"Data backup failed: {e}")
            return False

    def acquire_migration_lock(self) -> bool:
        """Acquire migration lock (implemented via context manager)"""
        # This is handled by MigrationLock context manager
        return True

    def release_migration_lock(self):
        """Release migration lock (implemented via context manager)"""
        # This is handled by MigrationLock context manager
        pass

    def is_migration_running(self) -> bool:
        """Check if any migration is currently running"""
        lock_file = "/tmp/historical_migration.lock"
        return os.path.exists(lock_file)

    def parallel_migration(self, seasons: List[int], max_workers: int = 3) -> Dict[str, Any]:
        """Perform parallel migration of multiple seasons"""
        if not self.enable_parallel_processing:
            raise ValueError("Parallel processing not enabled")

        results = {}

        try:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit migration tasks
                future_to_season = {
                    executor.submit(self.migrate_season, season): season
                    for season in seasons
                }

                # Collect results
                for future in as_completed(future_to_season):
                    season = future_to_season[future]
                    try:
                        result = future.result()
                        results[season] = result
                    except Exception as e:
                        self.logger.error(f"Parallel migration failed for season {season}: {e}")
                        results[season] = {'error': str(e)}

        except Exception as e:
            self.logger.error(f"Parallel migration setup failed: {e}")

        return results

    def optimize_memory(self):
        """Optimize memory usage during migration"""
        try:
            # Clear cache
            self.cache_manager.clear()

            # Force garbage collection
            import gc
            gc.collect()

            self.logger.info("Memory optimization completed")

        except Exception as e:
            self.logger.warning(f"Memory optimization failed: {e}")

    def _get_system_health(self) -> Dict[str, Any]:
        """Get system health metrics"""
        return {
            'api_client_healthy': self.sleeper_client.health_check() if self.sleeper_client else False,
            'checkpoint_storage_available': self.checkpoint_storage_path.exists(),
            'error_rate': len(self.error_tracker) / max(self.api_usage_tracker['requests_made'], 1),
            'cache_size': len(self.cache_manager)
        }

    def get_result_schema(self) -> Dict[str, type]:
        """Get migration result schema"""
        return self.MIGRATION_RESULT_SCHEMA


# Export the main class
__all__ = ['HistoricalMigrator', 'MigrationLock']