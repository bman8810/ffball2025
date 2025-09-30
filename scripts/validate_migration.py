#!/usr/bin/env python3
"""
Migration Validation Script

Validates migration results and data quality after historical data migration.
Provides comprehensive analysis and reporting of migration success.

Usage:
    python scripts/validate_migration.py --migration-id migration_12345
    python scripts/validate_migration.py --season 2024
    python scripts/validate_migration.py --all-recent
"""

import argparse
import sys
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.services.historical_migrator import HistoricalMigrator
from src.services.data_consistency_validator import DataConsistencyValidator
from src.models.migration_record import MigrationStatus
import pandas as pd
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MigrationValidator:
    """Validates migration results and data quality"""

    def __init__(self):
        self.migrator = HistoricalMigrator()
        self.data_validator = DataConsistencyValidator()

    def validate_migration_by_id(self, migration_id: str) -> Dict[str, Any]:
        """
        Validate a specific migration by ID.

        Args:
            migration_id: Migration identifier

        Returns:
            Validation results dictionary
        """
        logger.info(f"Validating migration: {migration_id}")

        try:
            # Get migration progress
            progress = self.migrator.get_migration_progress(migration_id)

            if progress['status'] == 'not_found':
                return {
                    'migration_id': migration_id,
                    'status': 'not_found',
                    'error': 'Migration not found'
                }

            # Load checkpoint data
            checkpoint = self.migrator.load_checkpoint(migration_id)

            if not checkpoint:
                return {
                    'migration_id': migration_id,
                    'status': 'error',
                    'error': 'Checkpoint not found'
                }

            # Validate checkpoint integrity
            checkpoint_valid = self.migrator.validate_checkpoint(checkpoint)

            # Build validation result
            result = {
                'migration_id': migration_id,
                'status': progress['status'],
                'progress': progress['progress'],
                'checkpoint_valid': checkpoint_valid,
                'validation_timestamp': datetime.now(timezone.utc).isoformat(),
                'details': {
                    'records_processed': progress.get('records_processed', 0),
                    'last_updated': progress.get('last_updated'),
                    'season': progress.get('season'),
                    'checkpoint_data': checkpoint
                }
            }

            # Additional validation if migration is complete
            if progress['status'] == 'completed' or progress['progress'] >= 100.0:
                result['data_quality'] = self._validate_data_quality(checkpoint)

            return result

        except Exception as e:
            logger.error(f"Validation failed for migration {migration_id}: {e}")
            return {
                'migration_id': migration_id,
                'status': 'validation_error',
                'error': str(e)
            }

    def validate_season_migration(self, season: int) -> Dict[str, Any]:
        """
        Validate migration results for a specific season.

        Args:
            season: NFL season year

        Returns:
            Season validation results
        """
        logger.info(f"Validating season {season} migration")

        try:
            # Find migrations for this season
            migrations = self._find_season_migrations(season)

            if not migrations:
                return {
                    'season': season,
                    'status': 'no_migrations_found',
                    'migrations': []
                }

            # Validate each migration
            migration_results = []
            for migration_id in migrations:
                validation_result = self.validate_migration_by_id(migration_id)
                migration_results.append(validation_result)

            # Analyze overall season status
            season_status = self._analyze_season_status(migration_results)

            # Validate season data if available
            season_data_quality = None
            if season_status['completed_migrations'] > 0:
                season_data_quality = self._validate_season_data_quality(season)

            return {
                'season': season,
                'status': season_status['overall_status'],
                'validation_timestamp': datetime.now(timezone.utc).isoformat(),
                'migration_summary': season_status,
                'migrations': migration_results,
                'data_quality': season_data_quality
            }

        except Exception as e:
            logger.error(f"Season validation failed for {season}: {e}")
            return {
                'season': season,
                'status': 'validation_error',
                'error': str(e)
            }

    def validate_all_recent_migrations(self, days: int = 7) -> Dict[str, Any]:
        """
        Validate all migrations from the last N days.

        Args:
            days: Number of days to look back

        Returns:
            Recent migrations validation results
        """
        logger.info(f"Validating all migrations from last {days} days")

        try:
            # Find recent migrations
            recent_migrations = self._find_recent_migrations(days)

            if not recent_migrations:
                return {
                    'status': 'no_recent_migrations',
                    'days_searched': days,
                    'migrations': []
                }

            # Validate each migration
            migration_results = []
            for migration_id in recent_migrations:
                validation_result = self.validate_migration_by_id(migration_id)
                migration_results.append(validation_result)

            # Generate summary
            summary = self._generate_recent_migrations_summary(migration_results)

            return {
                'status': 'completed',
                'validation_timestamp': datetime.now(timezone.utc).isoformat(),
                'days_searched': days,
                'summary': summary,
                'migrations': migration_results
            }

        except Exception as e:
            logger.error(f"Recent migrations validation failed: {e}")
            return {
                'status': 'validation_error',
                'error': str(e)
            }

    def _find_season_migrations(self, season: int) -> List[str]:
        """Find all migration IDs for a specific season"""
        migrations = []

        try:
            # Search checkpoint directory for season migrations
            checkpoint_dir = self.migrator.checkpoint_storage_path

            if not checkpoint_dir.exists():
                return migrations

            # Look for checkpoint files matching season pattern
            for checkpoint_file in checkpoint_dir.glob("*.json"):
                try:
                    with open(checkpoint_file, 'r') as f:
                        checkpoint_data = json.load(f)

                    if checkpoint_data.get('season') == season:
                        migration_id = checkpoint_data.get('migration_id')
                        if migration_id:
                            migrations.append(migration_id)

                except Exception as e:
                    logger.warning(f"Failed to read checkpoint {checkpoint_file}: {e}")

        except Exception as e:
            logger.error(f"Failed to find season migrations: {e}")

        return migrations

    def _find_recent_migrations(self, days: int) -> List[str]:
        """Find migration IDs from the last N days"""
        migrations = []
        cutoff_time = datetime.now(timezone.utc) - timedelta(days=days)

        try:
            checkpoint_dir = self.migrator.checkpoint_storage_path

            if not checkpoint_dir.exists():
                return migrations

            for checkpoint_file in checkpoint_dir.glob("*.json"):
                try:
                    # Check file modification time
                    file_time = datetime.fromtimestamp(checkpoint_file.stat().st_mtime, tz=timezone.utc)

                    if file_time >= cutoff_time:
                        with open(checkpoint_file, 'r') as f:
                            checkpoint_data = json.load(f)

                        migration_id = checkpoint_data.get('migration_id')
                        if migration_id:
                            migrations.append(migration_id)

                except Exception as e:
                    logger.warning(f"Failed to process checkpoint {checkpoint_file}: {e}")

        except Exception as e:
            logger.error(f"Failed to find recent migrations: {e}")

        return migrations

    def _analyze_season_status(self, migration_results: List[Dict]) -> Dict[str, Any]:
        """Analyze overall season migration status"""
        total_migrations = len(migration_results)
        completed_migrations = sum(1 for m in migration_results
                                 if m.get('status') in ['completed', 'success'])
        failed_migrations = sum(1 for m in migration_results
                              if m.get('status') in ['failed', 'error'])
        in_progress_migrations = sum(1 for m in migration_results
                                   if m.get('status') == 'in_progress')

        # Determine overall status
        if completed_migrations == total_migrations:
            overall_status = 'fully_completed'
        elif completed_migrations > 0:
            overall_status = 'partially_completed'
        elif in_progress_migrations > 0:
            overall_status = 'in_progress'
        else:
            overall_status = 'failed'

        return {
            'overall_status': overall_status,
            'total_migrations': total_migrations,
            'completed_migrations': completed_migrations,
            'failed_migrations': failed_migrations,
            'in_progress_migrations': in_progress_migrations,
            'completion_rate': completed_migrations / total_migrations if total_migrations > 0 else 0.0
        }

    def _generate_recent_migrations_summary(self, migration_results: List[Dict]) -> Dict[str, Any]:
        """Generate summary of recent migrations"""
        total = len(migration_results)
        completed = sum(1 for m in migration_results if m.get('status') in ['completed', 'success'])
        failed = sum(1 for m in migration_results if m.get('status') in ['failed', 'error'])
        in_progress = sum(1 for m in migration_results if m.get('status') == 'in_progress')

        # Calculate total records processed
        total_records = sum(m.get('details', {}).get('records_processed', 0)
                          for m in migration_results)

        return {
            'total_migrations': total,
            'completed_migrations': completed,
            'failed_migrations': failed,
            'in_progress_migrations': in_progress,
            'success_rate': completed / total if total > 0 else 0.0,
            'total_records_processed': total_records
        }

    def _validate_data_quality(self, checkpoint: Dict[str, Any]) -> Dict[str, Any]:
        """Validate data quality from checkpoint information"""
        try:
            season = checkpoint.get('season')
            total_processed = checkpoint.get('total_records_processed', 0)
            total_validated = checkpoint.get('total_validated', 0)

            validation_score = total_validated / total_processed if total_processed > 0 else 0.0

            quality_assessment = {
                'validation_score': validation_score,
                'total_records': total_processed,
                'validated_records': total_validated,
                'quality_grade': self._calculate_quality_grade(validation_score),
                'issues': []
            }

            # Check for quality issues
            if validation_score < 0.9:
                quality_assessment['issues'].append('Low validation score')

            if total_processed == 0:
                quality_assessment['issues'].append('No records processed')

            return quality_assessment

        except Exception as e:
            logger.warning(f"Data quality validation failed: {e}")
            return {'error': str(e)}

    def _validate_season_data_quality(self, season: int) -> Dict[str, Any]:
        """Validate data quality for an entire season"""
        try:
            # This would ideally load actual migrated data and validate it
            # For now, return basic season validation
            return {
                'season': season,
                'validation_method': 'checkpoint_analysis',
                'note': 'Full data quality validation requires loading migrated datasets'
            }

        except Exception as e:
            logger.warning(f"Season data quality validation failed: {e}")
            return {'error': str(e)}

    def _calculate_quality_grade(self, validation_score: float) -> str:
        """Calculate quality grade from validation score"""
        if validation_score >= 0.95:
            return 'A'
        elif validation_score >= 0.90:
            return 'B'
        elif validation_score >= 0.80:
            return 'C'
        elif validation_score >= 0.70:
            return 'D'
        else:
            return 'F'

    def print_validation_report(self, validation_result: Dict[str, Any], detailed: bool = False):
        """Print formatted validation report"""
        print("\n" + "="*80)
        print("MIGRATION VALIDATION REPORT")
        print("="*80)

        if 'migration_id' in validation_result:
            # Single migration report
            self._print_single_migration_report(validation_result, detailed)
        elif 'season' in validation_result:
            # Season migration report
            self._print_season_migration_report(validation_result, detailed)
        elif 'migrations' in validation_result:
            # Recent migrations report
            self._print_recent_migrations_report(validation_result, detailed)

        print("="*80 + "\n")

    def _print_single_migration_report(self, result: Dict[str, Any], detailed: bool):
        """Print single migration validation report"""
        print(f"Migration ID: {result.get('migration_id', 'N/A')}")
        print(f"Status: {result.get('status', 'N/A')}")
        print(f"Progress: {result.get('progress', 0):.1f}%")
        print(f"Checkpoint Valid: {result.get('checkpoint_valid', False)}")

        details = result.get('details', {})
        if details:
            print(f"Records Processed: {details.get('records_processed', 0):,}")
            print(f"Season: {details.get('season', 'N/A')}")
            print(f"Last Updated: {details.get('last_updated', 'N/A')}")

        data_quality = result.get('data_quality')
        if data_quality:
            print(f"Validation Score: {data_quality.get('validation_score', 0):.3f}")
            print(f"Quality Grade: {data_quality.get('quality_grade', 'N/A')}")

            issues = data_quality.get('issues', [])
            if issues:
                print(f"Issues: {', '.join(issues)}")

    def _print_season_migration_report(self, result: Dict[str, Any], detailed: bool):
        """Print season migration validation report"""
        print(f"Season: {result.get('season', 'N/A')}")
        print(f"Overall Status: {result.get('status', 'N/A')}")

        summary = result.get('migration_summary', {})
        if summary:
            print(f"Total Migrations: {summary.get('total_migrations', 0)}")
            print(f"Completed: {summary.get('completed_migrations', 0)}")
            print(f"Failed: {summary.get('failed_migrations', 0)}")
            print(f"In Progress: {summary.get('in_progress_migrations', 0)}")
            print(f"Completion Rate: {summary.get('completion_rate', 0):.1%}")

        if detailed:
            migrations = result.get('migrations', [])
            if migrations:
                print(f"\nDetailed Migration Results:")
                for i, migration in enumerate(migrations[:5]):  # Show first 5
                    print(f"  {i+1}. {migration.get('migration_id', 'N/A')}: {migration.get('status', 'N/A')}")

    def _print_recent_migrations_report(self, result: Dict[str, Any], detailed: bool):
        """Print recent migrations validation report"""
        print(f"Recent Migrations ({result.get('days_searched', 0)} days)")
        print(f"Overall Status: {result.get('status', 'N/A')}")

        summary = result.get('summary', {})
        if summary:
            print(f"Total Migrations: {summary.get('total_migrations', 0)}")
            print(f"Completed: {summary.get('completed_migrations', 0)}")
            print(f"Failed: {summary.get('failed_migrations', 0)}")
            print(f"Success Rate: {summary.get('success_rate', 0):.1%}")
            print(f"Total Records: {summary.get('total_records_processed', 0):,}")

        if detailed:
            migrations = result.get('migrations', [])
            if migrations:
                print(f"\nRecent Migration Details:")
                for migration in migrations:
                    print(f"  - {migration.get('migration_id', 'N/A')}: {migration.get('status', 'N/A')}")


def main():
    """Main entry point for validation script"""
    parser = argparse.ArgumentParser(
        description="Validate migration results and data quality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Validate specific migration
    python scripts/validate_migration.py --migration-id migration_12345

    # Validate season migration
    python scripts/validate_migration.py --season 2024

    # Validate recent migrations
    python scripts/validate_migration.py --all-recent

    # Detailed validation report
    python scripts/validate_migration.py --season 2024 --detailed
        """
    )

    # Validation targets
    parser.add_argument('--migration-id', type=str,
                       help='Specific migration ID to validate')
    parser.add_argument('--season', type=int,
                       help='Season to validate (2020-2030)')
    parser.add_argument('--all-recent', action='store_true',
                       help='Validate all recent migrations')

    # Options
    parser.add_argument('--days', type=int, default=7,
                       help='Days to look back for recent migrations (default: 7)')
    parser.add_argument('--detailed', action='store_true',
                       help='Show detailed validation results')
    parser.add_argument('--json', action='store_true',
                       help='Output results in JSON format')

    # Parse arguments
    args = parser.parse_args()

    # Validate arguments
    if not any([args.migration_id, args.season, args.all_recent]):
        parser.error("Must specify --migration-id, --season, or --all-recent")

    if args.season and not (2020 <= args.season <= 2030):
        parser.error("Season must be between 2020 and 2030")

    # Initialize validator
    validator = MigrationValidator()

    try:
        # Execute validation based on arguments
        if args.migration_id:
            result = validator.validate_migration_by_id(args.migration_id)
        elif args.season:
            result = validator.validate_season_migration(args.season)
        else:  # args.all_recent
            result = validator.validate_all_recent_migrations(args.days)

        # Output results
        if args.json:
            print(json.dumps(result, indent=2, default=str))
        else:
            validator.print_validation_report(result, args.detailed)

        # Exit with appropriate code based on validation result
        status = result.get('status', 'unknown')
        if status in ['completed', 'fully_completed', 'success']:
            sys.exit(0)
        elif status in ['partially_completed', 'in_progress']:
            sys.exit(2)  # Warning
        else:
            sys.exit(1)  # Error

    except KeyboardInterrupt:
        logger.info("Validation interrupted by user")
        sys.exit(130)

    except Exception as e:
        logger.error(f"Validation script failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()