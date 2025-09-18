"""
Main Dagster definitions for the fantasy football projection system.

Wires together all assets, jobs, schedules, sensors, and resources
for the complete orchestration pipeline.
"""

import os
from dagster import (
    Definitions,
    load_assets_from_modules,
    EnvVar,
    DefaultSensorStatus
)

# Import all components
from .assets import projections as projection_assets
from .assets import simple_projections
from .assets import real_data_assets
from .assets import historical_data_assets
from .jobs_simple import (
    weekly_projections_job,
    data_ingestion_job,
    projections_only_job,
    views_refresh_job,
    get_jobs_for_environment,
    get_schedules_for_environment
)
from .resources import (
    DatabaseResource,
    ExternalAPIResource,
    CacheResource,
    FileSystemResource,
    SettingsResource,
    ProjectionEngineResource,
    development_resources,
    testing_resources,
    production_resources
)
from .partitions import (
    nfl_weekly_partitions,
    position_partitions
)


def get_environment() -> str:
    """Get current environment from environment variables."""
    return os.getenv('DAGSTER_ENVIRONMENT', 'development').lower()


def get_database_url() -> str:
    """Get database URL based on environment."""
    env = get_environment()

    if env == 'production':
        return EnvVar('DATABASE_URL').get_value()
    elif env == 'testing':
        return "sqlite:///:memory:"
    else:
        return os.getenv('DATABASE_URL', 'sqlite:///./fantasy_football.db')


def get_redis_config() -> dict:
    """Get Redis configuration based on environment."""
    env = get_environment()

    if env == 'production':
        return {
            'redis_host': EnvVar('REDIS_HOST').get_value(),
            'redis_port': int(EnvVar('REDIS_PORT').get_value() or 6379),
            'redis_password': EnvVar('REDIS_PASSWORD').get_value(),
            'default_ttl': 3600
        }
    else:
        return {
            'redis_host': 'localhost',
            'redis_port': 6379,
            'redis_password': '',
            'default_ttl': 1800
        }


# ============================================================================
# Asset Loading
# ============================================================================

# Load all assets from modules
all_assets = load_assets_from_modules([projection_assets, simple_projections, real_data_assets, historical_data_assets])


# ============================================================================
# Environment-Specific Resource Configuration
# ============================================================================

def get_resources():
    """Get resources configured for current environment."""
    env = get_environment()
    db_url = get_database_url()
    redis_config = get_redis_config()

    if env == 'production':
        return {
            "database": DatabaseResource(
                database_url=db_url,
                pool_size=20,
                max_overflow=40,
                pool_timeout=60,
                pool_recycle=1800
            ),
            "cache": CacheResource(**redis_config),
            "filesystem": FileSystemResource(
                base_path="/var/data/ffball2025"
            ),
            "settings": SettingsResource(
                config_file="config.yaml"
            ),
            "projection_engine": ProjectionEngineResource(
                method="ensemble",
                lookback_weeks=6,
                uncertainty_enabled=True
            ),
            "external_api": ExternalAPIResource(
                api_base_url=EnvVar('EXTERNAL_API_URL').get_value() or "",
                api_key=EnvVar('EXTERNAL_API_KEY').get_value() or "",
                rate_limit_per_minute=120
            )
        }

    elif env == 'testing':
        return {
            "database": DatabaseResource(
                database_url=db_url,
                pool_size=1,
                max_overflow=0
            ),
            "cache": CacheResource(
                redis_host='localhost',
                redis_port=6379,
                default_ttl=300
            ),
            "filesystem": FileSystemResource(
                base_path="./test_data"
            ),
            "settings": SettingsResource(),
            "projection_engine": ProjectionEngineResource(
                method="weighted_average",
                lookback_weeks=3,
                uncertainty_enabled=False
            ),
            "external_api": ExternalAPIResource(
                rate_limit_per_minute=10
            )
        }

    else:  # development
        return {
            "database": DatabaseResource(
                database_url=db_url,
                pool_size=5,
                max_overflow=10
            ),
            "cache": CacheResource(**redis_config),
            "filesystem": FileSystemResource(
                base_path="./data"
            ),
            "settings": SettingsResource(),
            "projection_engine": ProjectionEngineResource(
                method="weighted_average",
                lookback_weeks=5,
                uncertainty_enabled=True
            ),
            "external_api": ExternalAPIResource(
                rate_limit_per_minute=30
            )
        }


# ============================================================================
# Job Configuration
# ============================================================================

def get_jobs():
    """Get jobs configured for current environment."""
    env = get_environment()
    resources = get_resources()

    # Configure jobs with environment-specific resources
    jobs = {
        "weekly_projections": weekly_projections_job.configured(
            resource_config=resources,
            name=f"weekly_projections_{env}"
        ),
        "data_ingestion": data_ingestion_job.configured(
            resource_config=resources,
            name=f"data_ingestion_{env}"
        ),
        "views_refresh": views_refresh_job.configured(
            resource_config=resources,
            name=f"views_refresh_{env}"
        ),
        "data_quality": data_quality_job.configured(
            resource_config=resources,
            name=f"data_quality_{env}"
        )
    }

    # Add environment-specific jobs
    if env == 'production':
        jobs["historical_backfill"] = historical_backfill_job.configured(
            resource_config=resources,
            name="historical_backfill_prod"
        )
    elif env == 'development':
        jobs["projections_only"] = projections_only_job.configured(
            resource_config=resources,
            name="projections_only_dev"
        )

    return jobs


# ============================================================================
# Sensor Configuration
# ============================================================================

def get_sensors():
    """Get sensors for current environment."""
    env = get_environment()

    base_sensors = [
        new_data_sensor,
        failed_run_sensor
    ]

    if env == 'production':
        # Enable all sensors in production
        return base_sensors + [weekly_schedule_sensor]
    elif env == 'development':
        # Limited sensors in development
        return [failed_run_sensor]
    else:
        # No automatic sensors in testing
        return []


# ============================================================================
# Schedule Configuration
# ============================================================================

def get_schedules():
    """Get schedules for current environment."""
    return get_schedules_for_environment(get_environment())


# ============================================================================
# Main Definitions
# ============================================================================

# Create the main Definitions object
defs = Definitions(
    assets=all_assets,
    jobs=[weekly_projections_job, data_ingestion_job, projections_only_job, views_refresh_job],
    schedules=get_schedules_for_environment(),
    sensors=[],
    resources=get_resources()
)


# ============================================================================
# Development Helpers
# ============================================================================

def create_dev_defs():
    """Create definitions specifically for development."""
    return Definitions(
        assets=all_assets,
        jobs=[],
        schedules=[],
        sensors=[],
        resources=development_resources
    )


def create_test_defs():
    """Create definitions specifically for testing."""
    return Definitions(
        assets=all_assets,
        jobs=[],
        schedules=[],
        sensors=[],
        resources=testing_resources
    )


def create_prod_defs():
    """Create definitions specifically for production."""
    return Definitions(
        assets=all_assets,
        jobs=[],
        schedules=[],
        sensors=[],
        resources=production_resources
    )


# ============================================================================
# Environment Detection and Export
# ============================================================================

def get_defs_for_environment(env: str = None):
    """Get definitions for specific environment."""
    env = env or get_environment()

    if env == 'production':
        return create_prod_defs()
    elif env == 'testing':
        return create_test_defs()
    elif env == 'development':
        return create_dev_defs()
    else:
        return defs


# Export the appropriate definitions based on environment
current_env = get_environment()
print(f"Loading Dagster definitions for environment: {current_env}")

# Note: Using `defs` as the primary definitions object
# Environment-specific definitions available via helper functions


# ============================================================================
# Configuration Summary
# ============================================================================

def print_configuration_summary():
    """Print summary of current configuration."""
    env = get_environment()
    resources = get_resources()

    print(f"\n=== FFball2025 Dagster Configuration ===")
    print(f"Environment: {env}")
    print(f"Database: {resources['database'].database_url}")
    print(f"File System: {resources['filesystem'].base_path}")
    print(f"Cache: {resources['cache'].redis_host}:{resources['cache'].redis_port}")
    print(f"Assets: {len(all_assets)}")
    print(f"Jobs: {len(get_jobs())}")
    print(f"Schedules: {len(get_schedules())}")
    print(f"Sensors: {len(get_sensors())}")
    print("=" * 45)


# Print configuration on import (for debugging)
if os.getenv('DAGSTER_VERBOSE_CONFIG', 'false').lower() == 'true':
    print_configuration_summary()


# Export everything
__all__ = [
    "defs",
    "all_assets",
    "get_defs_for_environment",
    "create_dev_defs",
    "create_test_defs",
    "create_prod_defs",
    "print_configuration_summary"
]