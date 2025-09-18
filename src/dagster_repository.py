"""Dagster repository for NFL data ingestion system."""

from dagster import (
    AssetSelection,
    DefaultScheduleStatus,
    Definitions,
    ScheduleDefinition,
    define_asset_job,
    load_assets_from_package_module,
)

# Import asset modules (will be created in later tasks)
# from src.assets import teams_asset, rosters_asset, schedule_asset
# from src.assets import stats_asset, vegas_lines_asset, injuries_asset
# from src.assets import weather_asset, data_quality_asset

# For now, create placeholder definitions that will be populated as assets are implemented

# Define asset jobs for different refresh schedules
weekly_refresh_job = define_asset_job(
    "weekly_refresh_job",
    description="Weekly refresh of all NFL data domains",
    selection=AssetSelection.all(),  # Will be refined when assets are created
)

daily_refresh_job = define_asset_job(
    "daily_refresh_job",
    description="Daily refresh of time-sensitive data (injuries, vegas lines)",
    selection=AssetSelection.all(),  # Will be refined when assets are created
)

# Define schedules
weekly_schedule = ScheduleDefinition(
    job=weekly_refresh_job,
    cron_schedule="0 6 * * 2",  # Every Tuesday at 6 AM (after Monday Night Football)
    default_status=DefaultScheduleStatus.RUNNING,
)

daily_schedule = ScheduleDefinition(
    job=daily_refresh_job,
    cron_schedule="0 */6 * * *",  # Every 6 hours
    default_status=DefaultScheduleStatus.RUNNING,
)

# Main repository definition
nfl_data_repository = Definitions(
    assets=[],  # Will be populated with actual assets in later tasks
    jobs=[weekly_refresh_job, daily_refresh_job],
    schedules=[weekly_schedule, daily_schedule],
    resources={
        # Resources will be added here (DuckDB, API clients, etc.)
    },
)