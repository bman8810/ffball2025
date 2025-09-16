"""
Dagster schedules for fantasy football projection pipeline automation.

Defines schedules for:
- Weekly projection runs (Tuesday mornings)
- Daily data ingestion
- Hourly view refreshes
- Weekly data quality checks
- End-of-season backfill operations
"""

from dagster import (
    schedule,
    ScheduleDefinition,
    DefaultScheduleStatus,
    ScheduleEvaluationContext,
    RunRequest,
    SkipReason
)
from datetime import datetime

from .jobs import (
    weekly_projections_job,
    data_ingestion_job,
    views_refresh_job,
    data_quality_job,
    historical_backfill_job
)

from .partitions import (
    NFLWeeklyPartitions,
    current_season_partitions
)


# ============================================================================
# Weekly Production Schedules
# ============================================================================

@schedule(
    job=weekly_projections_job,
    cron_schedule="0 6 * * 2",  # Tuesday 6:00 AM
    default_status=DefaultScheduleStatus.RUNNING,
    name="weekly_projections_schedule",
    description="Generate weekly player projections every Tuesday at 6 AM"
)
def weekly_projections_schedule(context: ScheduleEvaluationContext):
    """Schedule for weekly projection generation."""

    # Get current NFL week and season
    current_week = NFLWeeklyPartitions.get_current_week()
    current_season = datetime.now().year

    # Adjust season for early year dates
    if datetime.now().month < 6:
        current_season -= 1

    # Only run during NFL season (weeks 1-18)
    if not NFLWeeklyPartitions.is_regular_season(current_week):
        return SkipReason(f"Week {current_week} is not in regular season (1-18)")

    partition_key = f"{current_season}_W{current_week:02d}"

    return RunRequest(
        partition_key=partition_key,
        tags={
            "schedule": "weekly_projections",
            "season": str(current_season),
            "week": str(current_week),
            "triggered_at": context.scheduled_execution_time.isoformat()
        }
    )


@schedule(
    job=data_ingestion_job,
    cron_schedule="0 4 * * *",  # Daily at 4:00 AM
    default_status=DefaultScheduleStatus.RUNNING,
    name="daily_data_ingestion_schedule",
    description="Daily data ingestion and validation"
)
def daily_data_ingestion_schedule(context: ScheduleEvaluationContext):
    """Schedule for daily data ingestion."""

    current_week = NFLWeeklyPartitions.get_current_week()
    current_season = datetime.now().year

    if datetime.now().month < 6:
        current_season -= 1

    # Run daily during NFL season
    if current_week < 1 or current_week > 22:
        return SkipReason(f"Week {current_week} is outside NFL season")

    partition_key = f"{current_season}_W{current_week:02d}"

    return RunRequest(
        partition_key=partition_key,
        tags={
            "schedule": "daily_ingestion",
            "season": str(current_season),
            "week": str(current_week)
        }
    )


@schedule(
    job=views_refresh_job,
    cron_schedule="15 */2 * * *",  # Every 2 hours at 15 minutes past
    default_status=DefaultScheduleStatus.RUNNING,
    name="views_refresh_schedule",
    description="Refresh materialized views every 2 hours"
)
def views_refresh_schedule(context: ScheduleEvaluationContext):
    """Schedule for regular view refreshes."""

    current_week = NFLWeeklyPartitions.get_current_week()

    # Only refresh during active NFL season
    if current_week < 1 or current_week > 22:
        return SkipReason("Outside NFL season - skipping view refresh")

    return RunRequest(
        tags={
            "schedule": "views_refresh",
            "refresh_time": context.scheduled_execution_time.isoformat()
        }
    )


@schedule(
    job=data_quality_job,
    cron_schedule="0 8 * * 1,3,5",  # Monday, Wednesday, Friday at 8 AM
    default_status=DefaultScheduleStatus.RUNNING,
    name="data_quality_schedule",
    description="Data quality validation 3 times per week"
)
def data_quality_schedule(context: ScheduleEvaluationContext):
    """Schedule for data quality checks."""

    return RunRequest(
        tags={
            "schedule": "data_quality",
            "check_time": context.scheduled_execution_time.isoformat(),
            "day_of_week": context.scheduled_execution_time.strftime("%A")
        }
    )


# ============================================================================
# Seasonal and Special Event Schedules
# ============================================================================

@schedule(
    job=weekly_projections_job,
    cron_schedule="0 20 * * 0",  # Sunday 8:00 PM (after games)
    default_status=DefaultScheduleStatus.STOPPED,  # Manually enabled when needed
    name="post_game_projections_schedule",
    description="Generate updated projections after Sunday games"
)
def post_game_projections_schedule(context: ScheduleEvaluationContext):
    """Schedule for post-game projection updates."""

    current_week = NFLWeeklyPartitions.get_current_week()
    current_season = datetime.now().year

    if datetime.now().month < 6:
        current_season -= 1

    # Only during regular season
    if not NFLWeeklyPartitions.is_regular_season(current_week):
        return SkipReason(f"Week {current_week} not in regular season")

    # Generate projections for next week
    next_week = current_week + 1
    if next_week > 18:
        return SkipReason("Season ended")

    partition_key = f"{current_season}_W{next_week:02d}"

    return RunRequest(
        partition_key=partition_key,
        tags={
            "schedule": "post_game_update",
            "season": str(current_season),
            "week": str(next_week),
            "triggered_after": f"Week {current_week} games"
        }
    )


@schedule(
    job=historical_backfill_job,
    cron_schedule="0 2 1 3 *",  # March 1st at 2:00 AM (post-season)
    default_status=DefaultScheduleStatus.STOPPED,
    name="annual_backfill_schedule",
    description="Annual historical data backfill after season ends"
)
def annual_backfill_schedule(context: ScheduleEvaluationContext):
    """Schedule for annual historical backfill."""

    current_year = datetime.now().year
    completed_season = current_year - 1 if datetime.now().month < 6 else current_year

    return RunRequest(
        tags={
            "schedule": "annual_backfill",
            "target_season": str(completed_season),
            "backfill_type": "complete_season"
        }
    )


# ============================================================================
# Development and Testing Schedules
# ============================================================================

@schedule(
    job=weekly_projections_job,
    cron_schedule="*/30 * * * *",  # Every 30 minutes
    default_status=DefaultScheduleStatus.STOPPED,
    name="dev_frequent_projections",
    description="Development schedule for frequent testing"
)
def dev_frequent_projections_schedule(context: ScheduleEvaluationContext):
    """Development schedule for frequent projection runs."""

    # Only run in development environment
    import os
    if os.getenv('DAGSTER_ENVIRONMENT', 'development') != 'development':
        return SkipReason("Not in development environment")

    current_week = NFLWeeklyPartitions.get_current_week()
    current_season = 2024

    partition_key = f"{current_season}_W{current_week:02d}"

    return RunRequest(
        partition_key=partition_key,
        tags={
            "schedule": "dev_frequent",
            "environment": "development",
            "test_run": "true"
        }
    )


# ============================================================================
# Playoff and Special Event Schedules
# ============================================================================

@schedule(
    job=weekly_projections_job,
    cron_schedule="0 9 * * 4",  # Thursday 9:00 AM (playoff weeks)
    default_status=DefaultScheduleStatus.STOPPED,
    name="playoff_projections_schedule",
    description="Generate projections for playoff weeks"
)
def playoff_projections_schedule(context: ScheduleEvaluationContext):
    """Schedule for playoff projection generation."""

    current_week = NFLWeeklyPartitions.get_current_week()
    current_season = datetime.now().year

    if datetime.now().month < 6:
        current_season -= 1

    # Only during playoff weeks (19-22)
    if not NFLWeeklyPartitions.is_playoffs(current_week):
        return SkipReason(f"Week {current_week} is not in playoffs (19-22)")

    partition_key = f"{current_season}_W{current_week:02d}"

    return RunRequest(
        partition_key=partition_key,
        tags={
            "schedule": "playoff_projections",
            "season": str(current_season),
            "week": str(current_week),
            "playoff_round": _get_playoff_round(current_week)
        }
    )


def _get_playoff_round(week: int) -> str:
    """Get playoff round name from week number."""
    if week == 19:
        return "Wild Card"
    elif week == 20:
        return "Divisional"
    elif week == 21:
        return "Conference Championship"
    elif week == 22:
        return "Super Bowl"
    else:
        return "Regular Season"


# ============================================================================
# Conditional and Smart Schedules
# ============================================================================

@schedule(
    job=data_quality_job,
    cron_schedule="0 12 * * 2",  # Tuesday noon (after weekly projections)
    default_status=DefaultScheduleStatus.RUNNING,
    name="post_projection_validation_schedule",
    description="Validate data quality after weekly projection runs"
)
def post_projection_validation_schedule(context: ScheduleEvaluationContext):
    """Schedule data quality validation after projections."""

    current_week = NFLWeeklyPartitions.get_current_week()

    # Only during NFL season
    if current_week < 1 or current_week > 18:
        return SkipReason("Outside regular season")

    # Additional condition: only if it's been at least 4 hours since projections
    projection_time = context.scheduled_execution_time.replace(hour=6, minute=0)
    validation_time = context.scheduled_execution_time

    if (validation_time - projection_time).total_seconds() < 4 * 3600:
        return SkipReason("Too soon after projection run")

    return RunRequest(
        tags={
            "schedule": "post_projection_validation",
            "validation_type": "weekly_follow_up",
            "week": str(current_week)
        }
    )


# ============================================================================
# Schedule Collections for Different Environments
# ============================================================================

def get_production_schedules():
    """Get schedules for production environment."""
    return [
        weekly_projections_schedule,
        daily_data_ingestion_schedule,
        views_refresh_schedule,
        data_quality_schedule,
        post_projection_validation_schedule,
        annual_backfill_schedule
    ]


def get_development_schedules():
    """Get schedules for development environment."""
    return [
        # Less frequent for development
        ScheduleDefinition(
            job=weekly_projections_job,
            cron_schedule="0 9 * * 2",  # Tuesday 9 AM
            default_status=DefaultScheduleStatus.STOPPED,
            name="dev_weekly_projections"
        ),
        ScheduleDefinition(
            job=views_refresh_job,
            cron_schedule="0 */6 * * *",  # Every 6 hours
            default_status=DefaultScheduleStatus.STOPPED,
            name="dev_views_refresh"
        ),
        dev_frequent_projections_schedule
    ]


def get_testing_schedules():
    """Get schedules for testing environment."""
    # No automatic schedules in testing
    return []


def get_schedules_for_environment(environment: str = "development"):
    """Get appropriate schedules for environment."""
    if environment == "production":
        return get_production_schedules()
    elif environment == "testing":
        return get_testing_schedules()
    else:
        return get_development_schedules()


# Schedule metadata for monitoring
SCHEDULE_METADATA = {
    "weekly_projections_schedule": {
        "priority": "critical",
        "max_runtime_hours": 2,
        "retry_count": 2,
        "alert_on_failure": True
    },
    "daily_data_ingestion_schedule": {
        "priority": "high",
        "max_runtime_hours": 1,
        "retry_count": 3,
        "alert_on_failure": True
    },
    "views_refresh_schedule": {
        "priority": "medium",
        "max_runtime_hours": 0.5,
        "retry_count": 1,
        "alert_on_failure": False
    },
    "data_quality_schedule": {
        "priority": "high",
        "max_runtime_hours": 0.5,
        "retry_count": 1,
        "alert_on_failure": True
    }
}


# Export all schedules
__all__ = [
    "weekly_projections_schedule",
    "daily_data_ingestion_schedule",
    "views_refresh_schedule",
    "data_quality_schedule",
    "post_game_projections_schedule",
    "annual_backfill_schedule",
    "dev_frequent_projections_schedule",
    "playoff_projections_schedule",
    "post_projection_validation_schedule",
    "get_production_schedules",
    "get_development_schedules",
    "get_testing_schedules",
    "get_schedules_for_environment",
    "SCHEDULE_METADATA"
]