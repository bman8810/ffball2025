"""Dagster repository for NFL data ingestion system."""

from dagster import (
    AssetSelection,
    DefaultScheduleStatus,
    Definitions,
    ScheduleDefinition,
    define_asset_job,
    load_assets_from_package_module,
)

# Import asset modules
from src.assets import recommendation_assets
# from src.assets import teams_asset, rosters_asset, schedule_asset
# from src.assets import stats_asset, vegas_lines_asset, injuries_asset
# from src.assets import weather_asset, data_quality_asset

# Load assets from modules
recommendation_lifecycle_assets = load_assets_from_package_module(
    recommendation_assets, group_name="recommendation_lifecycle"
)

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

# Define cleanup job for recommendation lifecycle
recommendation_cleanup_job = define_asset_job(
    "recommendation_cleanup_job",
    description="Daily cleanup of expired recommendations (7-day retention)",
    selection=AssetSelection.groups("recommendation_lifecycle"),
)

# Define cleanup schedule (daily at 2 AM)
recommendation_cleanup_schedule = ScheduleDefinition(
    job=recommendation_cleanup_job,
    cron_schedule="0 2 * * *",  # Daily at 2 AM
    default_status=DefaultScheduleStatus.RUNNING,
)

# Main repository definition
nfl_data_repository = Definitions(
    assets=[
        *recommendation_lifecycle_assets,
    ],
    jobs=[weekly_refresh_job, daily_refresh_job, recommendation_cleanup_job],
    schedules=[weekly_schedule, daily_schedule, recommendation_cleanup_schedule],
    resources={
        # Resources will be added here (DuckDB, API clients, etc.)
    },
)