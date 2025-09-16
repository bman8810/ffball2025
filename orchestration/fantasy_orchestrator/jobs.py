"""
Dagster jobs for fantasy football projection pipeline orchestration.

Defines job compositions for:
- Weekly projection generation
- Historical backfill operations
- Data quality validation
- View refresh and maintenance
"""

from dagster import (
    job,
    op,
    Config,
    OpExecutionContext,
    DefaultSensorContext,
    sensor,
    RunRequest,
    SkipReason,
    DagsterRunStatus,
    In,
    Out,
    Nothing
)

from .assets.projections import (
    raw_player_data,
    raw_stats_data,
    run_metadata,
    player_features,
    base_projections,
    uncertainty_projections,
    waiver_recommendations,
    materialized_views
)

from .partitions import (
    current_season_partitions,
    NFLWeeklyPartitions,
    get_partition_config_for_asset
)

from .resources import (
    development_resources,
    production_resources,
    get_resources_for_environment
)


class WeeklyProjectionConfig(Config):
    """Configuration for weekly projection jobs."""
    season: int
    week: int
    league_ids: list[int] = [1]  # Default to first league
    force_refresh: bool = False
    skip_validation: bool = False


class BackfillConfig(Config):
    """Configuration for backfill operations."""
    start_season: int
    end_season: int
    start_week: int = 1
    end_week: int = 18
    batch_size: int = 5  # Process N weeks at a time
    league_ids: list[int] = [1]


# ============================================================================
# Core Weekly Jobs
# ============================================================================

@job(
    name="weekly_projections",
    description="Generate weekly player projections with uncertainty and waiver analysis",
    resource_defs=development_resources,
    partitions_def=current_season_partitions.get_partition_keys(),
    tags={"pipeline": "projections", "frequency": "weekly"}
)
def weekly_projections_job():
    """Main weekly projection pipeline job."""

    # Stage 1: Data ingestion
    players = raw_player_data()
    stats = raw_stats_data()
    run_meta = run_metadata()

    # Stage 2: Feature engineering
    features = player_features(players, stats)

    # Stage 3: Projection generation
    base_proj = base_projections(features, run_meta)
    uncertainty_proj = uncertainty_projections(base_proj, features)

    # Stage 4: Analysis
    waivers = waiver_recommendations(uncertainty_proj)

    # Stage 5: View materialization
    views = materialized_views(uncertainty_proj, waivers)

    return views


@job(
    name="data_ingestion_only",
    description="Data ingestion and validation job",
    resource_defs=development_resources,
    partitions_def=current_season_partitions.get_partition_keys(),
    tags={"pipeline": "ingestion", "frequency": "daily"}
)
def data_ingestion_job():
    """Lightweight job for data ingestion and validation."""

    players = raw_player_data()
    stats = raw_stats_data()

    return [players, stats]


@job(
    name="projections_only",
    description="Projection generation without data ingestion",
    resource_defs=development_resources,
    partitions_def=current_season_partitions.get_partition_keys(),
    tags={"pipeline": "projections", "frequency": "on-demand"}
)
def projections_only_job():
    """Generate projections using existing ingested data."""

    # Assume data already exists
    run_meta = run_metadata()

    # Load features (would need to be created separately or loaded from cache)
    # This is a simplified version - in practice would need more sophisticated dependency handling
    base_proj = base_projections(None, run_meta)  # Would need to modify to handle None features
    uncertainty_proj = uncertainty_projections(base_proj, None)

    return uncertainty_proj


@job(
    name="views_refresh",
    description="Refresh all materialized views",
    resource_defs=development_resources,
    tags={"pipeline": "views", "frequency": "hourly"}
)
def views_refresh_job():
    """Refresh materialized views with latest data."""

    @op(
        name="refresh_views_op",
        description="Refresh all materialized views"
    )
    def refresh_views_op(context: OpExecutionContext):
        """Refresh all views operation."""
        from ...views.build_views import ViewsBuilder
        from ...utils.database import get_session

        with get_session() as session:
            builder = ViewsBuilder(db_session=session)
            results = builder.refresh_all_views()

            views_refreshed = sum(1 for r in results.values() if r.get('status') == 'refreshed')
            context.log.info(f"Refreshed {views_refreshed} views")

            return results

    return refresh_views_op()


# ============================================================================
# Backfill and Maintenance Jobs
# ============================================================================

@job(
    name="historical_backfill",
    description="Backfill historical projections for multiple seasons",
    resource_defs=production_resources,
    tags={"pipeline": "backfill", "frequency": "manual"}
)
def historical_backfill_job():
    """Backfill projections for historical data."""

    @op(
        name="backfill_coordinator",
        description="Coordinate backfill across multiple partitions",
        config_schema=BackfillConfig
    )
    def backfill_coordinator(context: OpExecutionContext):
        """Coordinate backfill process."""
        config: BackfillConfig = context.op_config

        partitions_to_process = []

        for season in range(config.start_season, config.end_season + 1):
            for week in range(config.start_week, config.end_week + 1):
                if NFLWeeklyPartitions.validate_week(week):
                    partition_key = f"{season}_W{week:02d}"
                    partitions_to_process.append(partition_key)

        context.log.info(f"Backfill will process {len(partitions_to_process)} partitions")

        # In practice, this would trigger individual partition runs
        # For now, just return the plan
        return {
            "partitions_planned": len(partitions_to_process),
            "partitions": partitions_to_process[:config.batch_size]  # First batch
        }

    return backfill_coordinator()


@job(
    name="data_quality_validation",
    description="Validate data quality and projection accuracy",
    resource_defs=development_resources,
    tags={"pipeline": "validation", "frequency": "daily"}
)
def data_quality_job():
    """Validate data quality and projection accuracy."""

    @op(
        name="validate_projections",
        description="Validate projection data quality"
    )
    def validate_projections(context: OpExecutionContext):
        """Validate projection data quality."""
        from ...utils.database import get_session
        from ...data.models import Projection, Player
        from sqlalchemy import func

        validation_results = {}

        with get_session() as session:
            # Check for missing projections
            total_active_players = session.query(Player).filter(Player.active == True).count()

            # Get current week
            current_week = NFLWeeklyPartitions.get_current_week()
            current_season = 2024  # Would be dynamic

            projections_count = session.query(Projection).filter(
                Projection.season == current_season,
                Projection.week == current_week
            ).count()

            validation_results['total_active_players'] = total_active_players
            validation_results['current_projections'] = projections_count
            validation_results['coverage_pct'] = (projections_count / total_active_players * 100) if total_active_players > 0 else 0

            # Check for outlier projections
            outlier_threshold = 50  # Fantasy points
            outliers = session.query(Projection).filter(
                Projection.season == current_season,
                Projection.week == current_week,
                Projection.fantasy_points > outlier_threshold
            ).count()

            validation_results['outliers_count'] = outliers

            # Check uncertainty metrics
            invalid_uncertainty = session.query(Projection).filter(
                Projection.season == current_season,
                Projection.week == current_week,
                Projection.p10 > Projection.p90  # Invalid: p10 should be <= p90
            ).count()

            validation_results['invalid_uncertainty'] = invalid_uncertainty

            # Log results
            context.log.info(f"Validation results: {validation_results}")

            # Alert on issues
            if validation_results['coverage_pct'] < 80:
                context.log.warning(f"Low projection coverage: {validation_results['coverage_pct']:.1f}%")

            if validation_results['invalid_uncertainty'] > 0:
                context.log.error(f"Found {invalid_uncertainty} projections with invalid uncertainty")

        return validation_results

    @op(
        name="validate_data_freshness",
        description="Check data freshness and completeness"
    )
    def validate_data_freshness(context: OpExecutionContext):
        """Validate data freshness."""
        from ...utils.database import get_session
        from ...data.models import WeeklyStats, RunMeta
        from datetime import datetime, timedelta

        freshness_results = {}

        with get_session() as session:
            # Check latest run
            latest_run = session.query(RunMeta).order_by(RunMeta.started_at.desc()).first()

            if latest_run:
                hours_since_run = (datetime.now() - latest_run.started_at).total_seconds() / 3600
                freshness_results['hours_since_last_run'] = hours_since_run
                freshness_results['last_run_status'] = latest_run.status

                if hours_since_run > 24:
                    context.log.warning(f"Last run was {hours_since_run:.1f} hours ago")
            else:
                freshness_results['hours_since_last_run'] = float('inf')
                freshness_results['last_run_status'] = 'none'
                context.log.error("No projection runs found")

            # Check latest stats
            current_week = NFLWeeklyPartitions.get_current_week()
            latest_stats = session.query(WeeklyStats).filter(
                WeeklyStats.week == current_week - 1  # Previous week should have stats
            ).count()

            freshness_results['previous_week_stats'] = latest_stats

            context.log.info(f"Data freshness: {freshness_results}")

        return freshness_results

    # Chain validation ops
    projection_validation = validate_projections()
    freshness_validation = validate_data_freshness()

    return [projection_validation, freshness_validation]


# ============================================================================
# Sensor-triggered Jobs
# ============================================================================

@sensor(
    name="new_data_sensor",
    description="Trigger projection job when new data becomes available",
    job=weekly_projections_job
)
def new_data_sensor(context: DefaultSensorContext):
    """Sensor to detect new data and trigger projections."""
    from ...utils.database import get_session
    from ...data.models import WeeklyStats
    from datetime import datetime, timedelta

    # Check if new stats data has arrived in the last hour
    one_hour_ago = datetime.now() - timedelta(hours=1)

    with get_session() as session:
        recent_stats = session.query(WeeklyStats).filter(
            WeeklyStats.created_at > one_hour_ago if hasattr(WeeklyStats, 'created_at') else True
        ).count()

        if recent_stats > 0:
            current_week = NFLWeeklyPartitions.get_current_week()
            current_season = datetime.now().year

            partition_key = f"{current_season}_W{current_week:02d}"

            return RunRequest(
                partition_key=partition_key,
                tags={
                    "triggered_by": "new_data_sensor",
                    "new_stats_count": str(recent_stats)
                }
            )

    return SkipReason("No new data detected")


@sensor(
    name="weekly_schedule_sensor",
    description="Trigger weekly projections on Tuesday mornings",
    job=weekly_projections_job
)
def weekly_schedule_sensor(context: DefaultSensorContext):
    """Sensor to trigger weekly projections on schedule."""
    from datetime import datetime

    now = datetime.now()

    # Trigger on Tuesday mornings (weekday 1) at 6 AM
    if now.weekday() == 1 and now.hour == 6:
        current_week = NFLWeeklyPartitions.get_current_week()
        current_season = now.year if now.month >= 9 else now.year - 1

        partition_key = f"{current_season}_W{current_week:02d}"

        return RunRequest(
            partition_key=partition_key,
            tags={
                "triggered_by": "weekly_schedule",
                "scheduled_time": now.isoformat()
            }
        )

    return SkipReason(f"Not Tuesday 6 AM (current: {now.strftime('%A %H:%M')})")


@sensor(
    name="failed_run_sensor",
    description="Monitor for failed runs and trigger alerts",
    job=data_quality_job
)
def failed_run_sensor(context: DefaultSensorContext):
    """Sensor to detect failed runs and trigger validation."""

    # Check for recent failed runs
    failed_runs = context.instance.get_runs(
        filters={
            "status": DagsterRunStatus.FAILURE,
            "created_after": context.cursor or "2024-01-01T00:00:00"
        },
        limit=10
    )

    if failed_runs:
        context.log.warning(f"Detected {len(failed_runs)} failed runs")

        # Update cursor to avoid re-processing
        if failed_runs:
            latest_run_time = max(run.created_timestamp for run in failed_runs)
            context.update_cursor(str(latest_run_time))

        return RunRequest(
            tags={
                "triggered_by": "failed_run_sensor",
                "failed_runs_count": str(len(failed_runs))
            }
        )

    return SkipReason("No recent failed runs")


# ============================================================================
# Job Configurations for Different Environments
# ============================================================================

def get_jobs_for_environment(environment: str = "development"):
    """Get job configurations for specific environment."""

    resource_config = get_resources_for_environment(environment)

    if environment == "production":
        # Production jobs with production resources
        return {
            "weekly_projections": weekly_projections_job.configured(
                resource_config,
                name="weekly_projections_prod"
            ),
            "data_quality": data_quality_job.configured(
                resource_config,
                name="data_quality_prod"
            ),
            "views_refresh": views_refresh_job.configured(
                resource_config,
                name="views_refresh_prod"
            ),
            "backfill": historical_backfill_job.configured(
                resource_config,
                name="backfill_prod"
            )
        }

    elif environment == "testing":
        # Testing jobs with minimal resources
        return {
            "weekly_projections": weekly_projections_job.configured(
                get_resources_for_environment("testing"),
                name="weekly_projections_test"
            ),
            "data_quality": data_quality_job.configured(
                get_resources_for_environment("testing"),
                name="data_quality_test"
            )
        }

    else:
        # Development jobs
        return {
            "weekly_projections": weekly_projections_job,
            "data_ingestion": data_ingestion_job,
            "projections_only": projections_only_job,
            "views_refresh": views_refresh_job,
            "data_quality": data_quality_job,
            "backfill": historical_backfill_job
        }


# Export jobs and sensors
__all__ = [
    "weekly_projections_job",
    "data_ingestion_job",
    "projections_only_job",
    "views_refresh_job",
    "historical_backfill_job",
    "data_quality_job",
    "new_data_sensor",
    "weekly_schedule_sensor",
    "failed_run_sensor",
    "get_jobs_for_environment"
]