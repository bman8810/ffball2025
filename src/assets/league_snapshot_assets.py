"""
League snapshot lifecycle management assets.

Handles cleanup and retention of league snapshot data with 7-day retention policy.
"""

import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any

from dagster import asset, AssetExecutionContext, DagsterLogManager


logger = logging.getLogger(__name__)


@asset(
    name="league_snapshot_cleanup",
    description="Cleanup league snapshots older than 7 days (retention policy)",
    group_name="league_data",
)
def league_snapshot_cleanup_asset(context: AssetExecutionContext) -> Dict[str, Any]:
    """
    Delete league snapshots older than 7 days across all platforms.

    Directory structure:
    data/leagues/
        {platform}/         # sleeper, espn
            {league_id}/
                {YYYY-MM-DD}/
                    snapshot.parquet
                metadata.json    # Preserved

    Retention policy:
    - Delete snapshot directories older than 7 days
    - Preserve metadata.json files (historical record)
    - Log all deletions for audit trail

    Returns:
        Dict with cleanup stats: deleted_count, deleted_paths, preserved_count
    """
    log: DagsterLogManager = context.log

    # Base directory for league snapshots
    base_dir = Path("data/leagues")

    if not base_dir.exists():
        log.info(f"League data directory does not exist: {base_dir}")
        return {
            "deleted_count": 0,
            "deleted_paths": [],
            "preserved_count": 0,
            "status": "no_data_directory"
        }

    # Calculate cutoff date (7 days ago)
    cutoff_date = datetime.now() - timedelta(days=7)
    log.info(f"Cleaning up snapshots older than {cutoff_date.strftime('%Y-%m-%d')}")

    deleted_paths: List[str] = []
    preserved_count = 0

    # Iterate through all platforms
    for platform_dir in base_dir.iterdir():
        if not platform_dir.is_dir():
            continue

        platform = platform_dir.name
        log.debug(f"Checking platform: {platform}")

        # Iterate through all leagues in this platform
        for league_dir in platform_dir.iterdir():
            if not league_dir.is_dir():
                continue

            league_id = league_dir.name
            log.debug(f"Checking league: {platform}/{league_id}")

            # Iterate through date directories
            for date_dir in league_dir.iterdir():
                if not date_dir.is_dir():
                    # Skip metadata.json and other files at league level
                    continue

                # Parse date from directory name (YYYY-MM-DD format)
                try:
                    snapshot_date = datetime.strptime(date_dir.name, "%Y-%m-%d")
                except ValueError:
                    log.warning(f"Invalid date directory format: {date_dir}")
                    continue

                # Check if snapshot is older than cutoff
                if snapshot_date < cutoff_date:
                    # Delete the entire date directory
                    try:
                        # Delete all files in the directory
                        for file_path in date_dir.iterdir():
                            if file_path.is_file():
                                file_path.unlink()
                                log.debug(f"Deleted file: {file_path}")

                        # Remove the directory itself
                        date_dir.rmdir()

                        deleted_path = str(date_dir.relative_to(base_dir))
                        deleted_paths.append(deleted_path)
                        log.info(f"Deleted snapshot: {deleted_path} (age: {(datetime.now() - snapshot_date).days} days)")

                    except Exception as e:
                        log.error(f"Failed to delete {date_dir}: {e}")
                else:
                    preserved_count += 1
                    log.debug(f"Preserved snapshot: {date_dir.name} (age: {(datetime.now() - snapshot_date).days} days)")

    # Summary
    deleted_count = len(deleted_paths)
    log.info(
        f"Cleanup complete: {deleted_count} snapshots deleted, "
        f"{preserved_count} snapshots preserved"
    )

    return {
        "deleted_count": deleted_count,
        "deleted_paths": deleted_paths,
        "preserved_count": preserved_count,
        "cutoff_date": cutoff_date.strftime("%Y-%m-%d"),
        "status": "success"
    }