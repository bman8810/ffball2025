"""
Simplified Dagster jobs for fantasy football projection pipeline.
"""

from dagster import job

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


@job(
    name="weekly_projections",
    description="Generate weekly player projections with uncertainty and waiver analysis",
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

    # Stage 4: Analysis and recommendations
    waivers = waiver_recommendations(uncertainty_proj)

    # Stage 5: Views materialization
    materialized_views(uncertainty_proj, waivers)


@job(
    name="data_ingestion_only",
    description="Data ingestion and validation job",
    tags={"pipeline": "ingestion"}
)
def data_ingestion_job():
    """Data ingestion pipeline job."""
    raw_player_data()
    raw_stats_data()


@job(
    name="projections_only",
    description="Projection generation without data ingestion",
    tags={"pipeline": "projections"}
)
def projections_only_job():
    """Projections-only pipeline job."""
    run_meta = run_metadata()
    features = player_features()
    base_proj = base_projections(features, run_meta)
    uncertainty_projections(base_proj, features)


@job(
    name="views_refresh",
    description="Refresh all materialized views",
    tags={"pipeline": "views"}
)
def views_refresh_job():
    """Views refresh pipeline job."""
    materialized_views()


# Basic job definitions for testing and development
weekly_projections_schedule = None
daily_data_ingestion_schedule = None
views_refresh_schedule = None
data_quality_schedule = None
post_game_projections_schedule = None
annual_backfill_schedule = None
playoff_projections_schedule = None
post_projection_validation_schedule = None

# Sensors
new_data_sensor = None
weekly_schedule_sensor = None
failed_run_sensor = None

# Environment-specific job configurations
def get_jobs_for_environment(environment: str = "development"):
    """Get jobs configured for specific environment."""
    return {
        "weekly_projections": weekly_projections_job,
        "data_ingestion": data_ingestion_job,
        "projections_only": projections_only_job,
        "views_refresh": views_refresh_job
    }


def get_schedules_for_environment(environment: str = "development"):
    """Get schedules for specific environment."""
    return []


def get_resources_for_environment(environment: str = "development"):
    """Get resources for specific environment."""
    from .resources import development_resources, testing_resources, production_resources

    if environment == "production":
        return production_resources
    elif environment == "testing":
        return testing_resources
    else:
        return development_resources