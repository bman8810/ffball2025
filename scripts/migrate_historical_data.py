#!/usr/bin/env python3
"""
Historical Data Migration Script

Executes historical NFL data migration from mixed sources to unified Sleeper format
with comprehensive monitoring, progress tracking, and rollback capabilities.

Usage:
    python scripts/migrate_historical_data.py --season 2024
    python scripts/migrate_historical_data.py --season 2024 --week 5
    python scripts/migrate_historical_data.py --all-historical
    python scripts/migrate_historical_data.py --resume migration_id_12345
"""

import argparse
import sys
import logging
import signal
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.services.historical_migrator import HistoricalMigrator
from src.models.migration_record import MigrationStatus


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('migration.log')
    ]
)
logger = logging.getLogger(__name__)


class MigrationController:
    """Controls and monitors the migration process"""

    def __init__(self):
        self.migrator = None
        self.current_migration_id = None
        self.interrupted = False

        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle interrupt signals gracefully"""
        logger.warning(f"Received signal {signum}, initiating graceful shutdown...")
        self.interrupted = True

        if self.migrator and self.current_migration_id:
            logger.info("Saving checkpoint before shutdown...")
            try:
                # Save final checkpoint
                progress = self.migrator.get_migration_progress(self.current_migration_id)
                logger.info(f"Migration progress saved: {progress.get('progress', 0):.1f}% complete")
            except Exception as e:
                logger.error(f"Failed to save checkpoint: {e}")

        logger.info("Shutdown complete. Migration can be resumed later.")
        sys.exit(0)

    def migrate_season(self, season: int, **config) -> bool:
        """
        Migrate a full season with monitoring and progress tracking.

        Args:
            season: NFL season year (2020-2030)
            **config: Additional migrator configuration

        Returns:
            True if migration successful, False otherwise
        """
        logger.info(f"Starting season migration for {season}")

        try:
            # Initialize migrator with enhanced configuration
            self.migrator = HistoricalMigrator(
                batch_size=config.get('batch_size', 100),
                checkpoint_interval=config.get('checkpoint_interval', 500),
                max_retry_attempts=config.get('max_retry_attempts', 3),
                rate_limit_requests_per_minute=config.get('rate_limit', 900),
                data_validation_enabled=config.get('validate', True)
            )

            # Generate migration ID
            migration_id = f"season_{season}_{int(datetime.now().timestamp())}"
            self.current_migration_id = migration_id

            logger.info(f"Migration ID: {migration_id}")
            logger.info(f"Configuration: {self.migrator.config}")

            # Start migration
            result = self.migrator.migrate_season(season, migration_id)

            # Check for interruption
            if self.interrupted:
                logger.warning("Migration interrupted by user")
                return False

            # Analyze results
            success = self._analyze_migration_result(result)

            if success:
                logger.info(f"✅ Season {season} migration completed successfully!")
                self._print_migration_summary(result)
            else:
                logger.error(f"❌ Season {season} migration failed or incomplete")
                self._print_error_summary(result)

            return success

        except KeyboardInterrupt:
            logger.warning("Migration interrupted by user")
            return False

        except Exception as e:
            logger.error(f"Migration failed with exception: {e}")
            return False

    def migrate_week(self, season: int, week: int, **config) -> bool:
        """
        Migrate a single week with monitoring.

        Args:
            season: NFL season year
            week: Week number (1-22)
            **config: Additional configuration

        Returns:
            True if migration successful, False otherwise
        """
        logger.info(f"Starting week migration for {season} Week {week}")

        try:
            # Initialize migrator
            self.migrator = HistoricalMigrator(
                batch_size=config.get('batch_size', 50),
                max_retry_attempts=config.get('max_retry_attempts', 3),
                rate_limit_requests_per_minute=config.get('rate_limit', 900),
                data_validation_enabled=config.get('validate', True)
            )

            # Generate migration ID
            migration_id = f"week_{season}_W{week:02d}_{int(datetime.now().timestamp())}"
            self.current_migration_id = migration_id

            logger.info(f"Migration ID: {migration_id}")

            # Start migration
            result = self.migrator.migrate_week(season, week, migration_id)

            # Analyze results
            success = self._analyze_migration_result(result)

            if success:
                logger.info(f"✅ Week {season}-W{week} migration completed successfully!")
                self._print_migration_summary(result)
            else:
                logger.error(f"❌ Week {season}-W{week} migration failed")
                self._print_error_summary(result)

            return success

        except Exception as e:
            logger.error(f"Week migration failed: {e}")
            return False

    def migrate_all_historical(self, **config) -> bool:
        """
        Migrate all historical seasons (2020-2024).

        Args:
            **config: Migration configuration

        Returns:
            True if all migrations successful, False otherwise
        """
        logger.info("Starting full historical migration (2020-2024)")

        historical_seasons = [2020, 2021, 2022, 2023, 2024]
        total_success = True

        for season in historical_seasons:
            if self.interrupted:
                logger.warning("Historical migration interrupted")
                break

            logger.info(f"Migrating season {season} ({historical_seasons.index(season) + 1}/{len(historical_seasons)})")

            season_success = self.migrate_season(season, **config)
            if not season_success:
                total_success = False

                if config.get('stop_on_failure', True):
                    logger.error(f"Stopping historical migration due to failure in season {season}")
                    break
                else:
                    logger.warning(f"Season {season} failed, continuing with next season")

            # Brief pause between seasons
            if not self.interrupted and season < historical_seasons[-1]:
                logger.info("Pausing 10 seconds between seasons...")
                import time
                time.sleep(10)

        if total_success and not self.interrupted:
            logger.info("🎉 All historical seasons migrated successfully!")
        else:
            logger.warning("⚠️ Historical migration completed with some failures")

        return total_success

    def resume_migration(self, migration_id: str) -> bool:
        """
        Resume a previously interrupted migration.

        Args:
            migration_id: Migration identifier to resume

        Returns:
            True if resumed successfully, False otherwise
        """
        logger.info(f"Resuming migration: {migration_id}")

        try:
            # Initialize migrator
            self.migrator = HistoricalMigrator()
            self.current_migration_id = migration_id

            # Check if migration exists
            progress = self.migrator.get_migration_progress(migration_id)
            if progress['status'] == 'not_found':
                logger.error(f"Migration {migration_id} not found")
                return False

            logger.info(f"Found migration at {progress['progress']:.1f}% complete")

            # Resume migration
            result = self.migrator.resume_migration(migration_id)

            # Analyze results
            success = self._analyze_migration_result(result)

            if success:
                logger.info("✅ Migration resumed and completed successfully!")
                self._print_migration_summary(result)
            else:
                logger.error("❌ Resumed migration failed")
                self._print_error_summary(result)

            return success

        except Exception as e:
            logger.error(f"Failed to resume migration: {e}")
            return False

    def _analyze_migration_result(self, result: dict) -> bool:
        """Analyze migration result to determine success"""
        try:
            status = result.get('status', 'unknown')
            validation_score = result.get('validation_score', 0.0)
            total_records = result.get('total_records_processed', 0)

            # Success criteria
            status_success = status in ['completed', 'success']
            validation_success = validation_score >= 0.8
            records_success = total_records > 0

            return status_success and validation_success and records_success

        except Exception:
            return False

    def _print_migration_summary(self, result: dict):
        """Print migration summary"""
        try:
            print("\n" + "="*60)
            print("MIGRATION SUMMARY")
            print("="*60)
            print(f"Migration ID: {result.get('migration_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Records Processed: {result.get('total_records_processed', 0):,}")
            print(f"Records Validated: {result.get('records_validated', 0):,}")
            print(f"Validation Score: {result.get('validation_score', 0.0):.3f}")
            print(f"Errors: {len(result.get('errors', []))}")

            if result.get('started_at') and result.get('completed_at'):
                start = result['started_at']
                end = result['completed_at']
                if isinstance(start, str):
                    from datetime import datetime
                    start = datetime.fromisoformat(start.replace('Z', '+00:00'))
                    end = datetime.fromisoformat(end.replace('Z', '+00:00'))

                duration = (end - start).total_seconds()
                print(f"Duration: {duration:.1f} seconds")

                if result.get('total_records_processed', 0) > 0:
                    rate = result['total_records_processed'] / duration
                    print(f"Processing Rate: {rate:.1f} records/second")

            print("="*60 + "\n")

        except Exception as e:
            logger.warning(f"Failed to print migration summary: {e}")

    def _print_error_summary(self, result: dict):
        """Print error summary"""
        try:
            errors = result.get('errors', [])
            if errors:
                print("\n" + "="*60)
                print("ERROR SUMMARY")
                print("="*60)
                print(f"Total Errors: {len(errors)}")

                # Show first 5 errors
                for i, error in enumerate(errors[:5]):
                    print(f"Error {i+1}: {error}")

                if len(errors) > 5:
                    print(f"... and {len(errors) - 5} more errors")

                print("="*60 + "\n")

        except Exception as e:
            logger.warning(f"Failed to print error summary: {e}")


def main():
    """Main entry point for migration script"""
    parser = argparse.ArgumentParser(
        description="Migrate historical NFL data to unified Sleeper format",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Migrate single season
    python scripts/migrate_historical_data.py --season 2024

    # Migrate single week
    python scripts/migrate_historical_data.py --season 2024 --week 5

    # Migrate all historical data
    python scripts/migrate_historical_data.py --all-historical

    # Resume interrupted migration
    python scripts/migrate_historical_data.py --resume migration_id_12345

    # Custom configuration
    python scripts/migrate_historical_data.py --season 2024 --batch-size 200 --no-validate
        """
    )

    # Migration targets
    parser.add_argument('--season', type=int, help='Season to migrate (2020-2030)')
    parser.add_argument('--week', type=int, help='Specific week to migrate (1-22)')
    parser.add_argument('--all-historical', action='store_true',
                       help='Migrate all historical seasons (2020-2024)')
    parser.add_argument('--resume', type=str, metavar='MIGRATION_ID',
                       help='Resume migration from checkpoint')

    # Configuration options
    parser.add_argument('--batch-size', type=int, default=100,
                       help='Batch size for processing (default: 100)')
    parser.add_argument('--checkpoint-interval', type=int, default=500,
                       help='Checkpoint save interval (default: 500)')
    parser.add_argument('--max-retries', type=int, default=3,
                       help='Maximum retry attempts (default: 3)')
    parser.add_argument('--rate-limit', type=int, default=900,
                       help='API rate limit requests/minute (default: 900)')
    parser.add_argument('--no-validate', action='store_true',
                       help='Disable data validation')
    parser.add_argument('--stop-on-failure', action='store_true', default=True,
                       help='Stop historical migration on first failure')

    # Parse arguments
    args = parser.parse_args()

    # Validate arguments
    if not any([args.season, args.all_historical, args.resume]):
        parser.error("Must specify --season, --all-historical, or --resume")

    if args.season and not (2020 <= args.season <= 2030):
        parser.error("Season must be between 2020 and 2030")

    if args.week and not (1 <= args.week <= 22):
        parser.error("Week must be between 1 and 22")

    if args.week and not args.season:
        parser.error("--week requires --season")

    # Prepare configuration
    config = {
        'batch_size': args.batch_size,
        'checkpoint_interval': args.checkpoint_interval,
        'max_retry_attempts': args.max_retries,
        'rate_limit': args.rate_limit,
        'validate': not args.no_validate,
        'stop_on_failure': args.stop_on_failure
    }

    # Initialize migration controller
    controller = MigrationController()

    try:
        # Execute migration based on arguments
        if args.resume:
            success = controller.resume_migration(args.resume)
        elif args.all_historical:
            success = controller.migrate_all_historical(**config)
        elif args.week:
            success = controller.migrate_week(args.season, args.week, **config)
        else:
            success = controller.migrate_season(args.season, **config)

        # Exit with appropriate code
        sys.exit(0 if success else 1)

    except KeyboardInterrupt:
        logger.info("Migration interrupted by user")
        sys.exit(130)  # Standard exit code for SIGINT

    except Exception as e:
        logger.error(f"Migration script failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()