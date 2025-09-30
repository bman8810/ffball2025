"""
League data jobs and schedules for Dagster orchestration.

Defines jobs and schedules for automated league data fetching from both
Sleeper and ESPN platforms.
"""

from dagster import (
    AssetSelection,
    DefaultScheduleStatus,
    ScheduleDefinition,
    define_asset_job,
)


# Define job for materializing all league data assets
league_data_materialization_job = define_asset_job(
    name="league_data_materialization_job",
    description="Materialize all league data assets (Sleeper + ESPN)",
    selection=AssetSelection.assets(
        "sleeper_league_data",
        "espn_league_data"
    ),
)


# Define job for league snapshot cleanup
league_snapshot_cleanup_job = define_asset_job(
    name="league_snapshot_cleanup_job",
    description="Clean up league snapshots older than 7 days",
    selection=AssetSelection.assets("league_snapshot_cleanup"),
)


# Schedule for daily league updates at 2am
daily_league_update_schedule = ScheduleDefinition(
    job=league_data_materialization_job,
    cron_schedule="0 2 * * *",  # Daily at 2am
    default_status=DefaultScheduleStatus.RUNNING,
    description="Fetch latest league data from Sleeper and ESPN daily at 2am"
)


# Schedule for daily cleanup at 3am (after league update completes)
daily_cleanup_schedule = ScheduleDefinition(
    job=league_snapshot_cleanup_job,
    cron_schedule="0 3 * * *",  # Daily at 3am
    default_status=DefaultScheduleStatus.RUNNING,
    description="Clean up league snapshots older than 7 days at 3am daily"
)