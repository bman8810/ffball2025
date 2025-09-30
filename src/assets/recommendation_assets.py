"""Recommendation management assets for Feature 005.

This module provides Dagster assets for managing recommendation data lifecycle,
including cleanup of expired recommendations (7-day retention policy).
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any

from dagster import (
    asset,
    AssetExecutionContext,
    DailyPartitionsDefinition,
    MetadataValue,
)


# Database path
DB_PATH = Path("data/recommendations.db")

# Daily partitions for cleanup scheduling
daily_partitions = DailyPartitionsDefinition(start_date="2025-09-01")


@asset(
    partitions_def=daily_partitions,
    group_name="recommendation_lifecycle",
    description="Clean up recommendations older than 7 days from SQLite storage",
    metadata={
        "retention_days": 7,
        "target_tables": ["waiver_recommendations", "trade_recommendations"],
        "operation": "DELETE",
    },
)
def recommendation_cleanup_asset(context: AssetExecutionContext) -> None:
    """
    Delete recommendations older than 7 days to enforce retention policy.

    This asset runs daily and removes expired recommendations from both
    waiver_recommendations and trade_recommendations tables. Historical
    league configurations are preserved.

    Metadata logged:
    - waiver_deleted: Number of waiver recommendations removed
    - trade_deleted: Number of trade recommendations removed
    - cutoff_date: ISO timestamp of retention cutoff
    - retention_days: Configured retention period
    """
    # Calculate cutoff date (7 days ago)
    cutoff_date = datetime.utcnow() - timedelta(days=7)
    cutoff_iso = cutoff_date.isoformat()

    context.log.info(
        f"Starting recommendation cleanup for records older than {cutoff_iso}"
    )

    if not DB_PATH.exists():
        context.log.warning(
            f"Database not found at {DB_PATH}. Skipping cleanup (may be first run)."
        )
        # Log metadata even if no database exists
        context.add_output_metadata(
            {
                "waiver_deleted": MetadataValue.int(0),
                "trade_deleted": MetadataValue.int(0),
                "cutoff_date": MetadataValue.text(cutoff_iso),
                "retention_days": MetadataValue.int(7),
                "database_exists": MetadataValue.bool(False),
            }
        )
        return

    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()

            # Delete expired waiver recommendations
            cursor.execute(
                """
                DELETE FROM waiver_recommendations
                WHERE created_at < ?
                """,
                (cutoff_iso,),
            )
            waiver_deleted = cursor.rowcount
            context.log.info(f"Deleted {waiver_deleted} expired waiver recommendations")

            # Delete expired trade recommendations
            cursor.execute(
                """
                DELETE FROM trade_recommendations
                WHERE created_at < ?
                """,
                (cutoff_iso,),
            )
            trade_deleted = cursor.rowcount
            context.log.info(f"Deleted {trade_deleted} expired trade recommendations")

            conn.commit()

            # Calculate totals
            total_deleted = waiver_deleted + trade_deleted

            context.log.info(
                f"Cleanup complete: {total_deleted} total recommendations removed "
                f"({waiver_deleted} waiver, {trade_deleted} trade)"
            )

            # Log metadata
            context.add_output_metadata(
                {
                    "waiver_deleted": MetadataValue.int(waiver_deleted),
                    "trade_deleted": MetadataValue.int(trade_deleted),
                    "total_deleted": MetadataValue.int(total_deleted),
                    "cutoff_date": MetadataValue.text(cutoff_iso),
                    "retention_days": MetadataValue.int(7),
                    "database_exists": MetadataValue.bool(True),
                }
            )

    except sqlite3.Error as e:
        context.log.error(f"SQLite error during cleanup: {e}")
        raise
    except Exception as e:
        context.log.error(f"Unexpected error during cleanup: {e}")
        raise


@asset(
    group_name="recommendation_lifecycle",
    description="Get recommendation storage statistics",
    metadata={
        "operation": "SELECT COUNT",
        "read_only": True,
    },
)
def recommendation_stats_asset(context: AssetExecutionContext) -> Dict[str, Any]:
    """
    Calculate current recommendation storage statistics.

    Returns counts and age distribution for stored recommendations.
    Useful for monitoring storage usage and cache effectiveness.

    Returns:
        Dict with recommendation counts and age statistics
    """
    if not DB_PATH.exists():
        context.log.warning(f"Database not found at {DB_PATH}")
        return {
            "waiver_count": 0,
            "trade_count": 0,
            "total_count": 0,
            "database_exists": False,
        }

    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()

            # Count waiver recommendations
            cursor.execute("SELECT COUNT(*) FROM waiver_recommendations")
            waiver_count = cursor.fetchone()[0]

            # Count trade recommendations
            cursor.execute("SELECT COUNT(*) FROM trade_recommendations")
            trade_count = cursor.fetchone()[0]

            # Count active league configurations
            cursor.execute(
                "SELECT COUNT(*) FROM user_league_configs WHERE active = TRUE"
            )
            active_leagues = cursor.fetchone()[0]

            # Get oldest recommendation date
            cursor.execute(
                """
                SELECT MIN(created_at) FROM (
                    SELECT created_at FROM waiver_recommendations
                    UNION ALL
                    SELECT created_at FROM trade_recommendations
                )
                """
            )
            oldest_date = cursor.fetchone()[0]

            total_count = waiver_count + trade_count

            context.log.info(
                f"Current storage: {total_count} recommendations "
                f"({waiver_count} waiver, {trade_count} trade), "
                f"{active_leagues} active leagues"
            )

            stats = {
                "waiver_count": waiver_count,
                "trade_count": trade_count,
                "total_count": total_count,
                "active_leagues": active_leagues,
                "oldest_date": oldest_date,
                "database_exists": True,
            }

            # Log metadata
            context.add_output_metadata(
                {
                    "waiver_count": MetadataValue.int(waiver_count),
                    "trade_count": MetadataValue.int(trade_count),
                    "total_count": MetadataValue.int(total_count),
                    "active_leagues": MetadataValue.int(active_leagues),
                    "oldest_date": MetadataValue.text(str(oldest_date)),
                }
            )

            return stats

    except sqlite3.Error as e:
        context.log.error(f"SQLite error calculating stats: {e}")
        raise
    except Exception as e:
        context.log.error(f"Unexpected error calculating stats: {e}")
        raise
