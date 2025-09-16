"""
Dagster resources for the fantasy football projection system.

Provides managed resources for:
- Database connections and sessions
- External API clients
- Configuration management
- Logging and monitoring
- File system operations
"""

import os
from typing import Optional, Dict, Any
from contextlib import contextmanager

from dagster import (
    resource,
    ConfigurableResource,
    InitResourceContext,
    Field,
    StringSource,
    IntSource,
    BoolSource
)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
import logging
import redis
from pathlib import Path

from ...utils.database import get_engine, get_session
from ...config import get_settings, Settings
from ...data.models import Base


class DatabaseResource(ConfigurableResource):
    """Database connection resource with session management."""

    # Configuration fields
    database_url: str = Field(
        description="Database connection URL",
        default_value=""
    )
    pool_size: int = Field(
        description="Database connection pool size",
        default_value=10
    )
    max_overflow: int = Field(
        description="Maximum overflow connections",
        default_value=20
    )
    pool_timeout: int = Field(
        description="Pool timeout in seconds",
        default_value=30
    )
    pool_recycle: int = Field(
        description="Pool recycle time in seconds",
        default_value=3600
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Setup database engine and session factory."""
        # Use provided URL or fall back to environment/settings
        db_url = self.database_url or os.getenv('DATABASE_URL')

        if not db_url:
            settings = get_settings()
            if hasattr(settings, 'database_url'):
                db_url = settings.database_url
            else:
                db_url = "sqlite:///./fantasy_football.db"

        context.log.info(f"Connecting to database: {db_url.split('@')[-1] if '@' in db_url else db_url}")

        # Create engine with connection pooling
        self._engine = create_engine(
            db_url,
            poolclass=QueuePool,
            pool_size=self.pool_size,
            max_overflow=self.max_overflow,
            pool_timeout=self.pool_timeout,
            pool_recycle=self.pool_recycle,
            echo=False  # Set to True for SQL debugging
        )

        # Create session factory
        self._session_factory = sessionmaker(bind=self._engine)

        # Ensure all tables exist
        Base.metadata.create_all(self._engine)

    def teardown_after_execution(self, context: InitResourceContext) -> None:
        """Clean up database connections."""
        if hasattr(self, '_engine'):
            self._engine.dispose()

    @contextmanager
    def get_session(self):
        """Get database session with automatic cleanup."""
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_engine(self):
        """Get database engine."""
        return self._engine

    def execute_raw_sql(self, sql: str, **params):
        """Execute raw SQL with parameters."""
        with self.get_session() as session:
            return session.execute(sql, params).fetchall()


class ExternalAPIResource(ConfigurableResource):
    """External API clients for data fetching."""

    # API configuration
    api_base_url: str = Field(
        description="Base URL for external API",
        default_value=""
    )
    api_key: str = Field(
        description="API key for authentication",
        default_value=""
    )
    rate_limit_per_minute: int = Field(
        description="API rate limit per minute",
        default_value=60
    )
    timeout_seconds: int = Field(
        description="Request timeout in seconds",
        default_value=30
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Setup API clients."""
        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        self.session = requests.Session()

        # Configure retries
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        # Set default headers
        if self.api_key:
            self.session.headers.update({
                'Authorization': f'Bearer {self.api_key}',
                'User-Agent': 'FFball2025/1.0'
            })

        context.log.info(f"External API client configured for: {self.api_base_url}")

    def get(self, endpoint: str, **kwargs):
        """Make GET request to API."""
        url = f"{self.api_base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        return self.session.get(url, timeout=self.timeout_seconds, **kwargs)

    def post(self, endpoint: str, **kwargs):
        """Make POST request to API."""
        url = f"{self.api_base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        return self.session.post(url, timeout=self.timeout_seconds, **kwargs)


class CacheResource(ConfigurableResource):
    """Redis-based caching resource."""

    redis_host: str = Field(
        description="Redis host",
        default_value="localhost"
    )
    redis_port: int = Field(
        description="Redis port",
        default_value=6379
    )
    redis_db: int = Field(
        description="Redis database number",
        default_value=0
    )
    redis_password: str = Field(
        description="Redis password",
        default_value=""
    )
    default_ttl: int = Field(
        description="Default TTL in seconds",
        default_value=3600
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Setup Redis connection."""
        try:
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                password=self.redis_password if self.redis_password else None,
                decode_responses=True
            )

            # Test connection
            self.redis_client.ping()
            context.log.info(f"Connected to Redis at {self.redis_host}:{self.redis_port}")
            self.available = True

        except Exception as e:
            context.log.warning(f"Redis connection failed: {e}. Caching disabled.")
            self.redis_client = None
            self.available = False

    def get(self, key: str):
        """Get value from cache."""
        if not self.available:
            return None

        try:
            return self.redis_client.get(key)
        except Exception:
            return None

    def set(self, key: str, value: str, ttl: Optional[int] = None):
        """Set value in cache."""
        if not self.available:
            return False

        try:
            return self.redis_client.setex(
                key,
                ttl or self.default_ttl,
                value
            )
        except Exception:
            return False

    def delete(self, key: str):
        """Delete key from cache."""
        if not self.available:
            return False

        try:
            return self.redis_client.delete(key)
        except Exception:
            return False

    def clear_pattern(self, pattern: str):
        """Clear keys matching pattern."""
        if not self.available:
            return 0

        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception:
            return 0


class FileSystemResource(ConfigurableResource):
    """File system operations resource."""

    base_path: str = Field(
        description="Base path for file operations",
        default_value="/tmp/ffball2025"
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Setup file system directories."""
        self.base_dir = Path(self.base_path)
        self.base_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        self.data_dir = self.base_dir / "data"
        self.cache_dir = self.base_dir / "cache"
        self.logs_dir = self.base_dir / "logs"
        self.exports_dir = self.base_dir / "exports"

        for dir_path in [self.data_dir, self.cache_dir, self.logs_dir, self.exports_dir]:
            dir_path.mkdir(exist_ok=True)

        context.log.info(f"File system resource initialized at: {self.base_dir}")

    def get_data_path(self, filename: str) -> Path:
        """Get path for data file."""
        return self.data_dir / filename

    def get_cache_path(self, filename: str) -> Path:
        """Get path for cache file."""
        return self.cache_dir / filename

    def get_log_path(self, filename: str) -> Path:
        """Get path for log file."""
        return self.logs_dir / filename

    def get_export_path(self, filename: str) -> Path:
        """Get path for export file."""
        return self.exports_dir / filename

    def write_json(self, data: dict, filepath: Path):
        """Write JSON data to file."""
        import json
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def read_json(self, filepath: Path) -> dict:
        """Read JSON data from file."""
        import json
        with open(filepath, 'r') as f:
            return json.load(f)

    def write_csv(self, data: list, filepath: Path):
        """Write CSV data to file."""
        import csv
        if not data:
            return

        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)


class SettingsResource(ConfigurableResource):
    """Settings and configuration resource."""

    config_file: str = Field(
        description="Path to configuration file",
        default_value="config.yaml"
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Load configuration settings."""
        self.settings = get_settings()
        context.log.info("Settings loaded successfully")

    def get_setting(self, key: str, default=None):
        """Get configuration setting."""
        return getattr(self.settings, key, default)

    def get_league_settings(self, league_id: int) -> Dict[str, Any]:
        """Get league-specific settings."""
        # This would be expanded to support per-league configuration
        return {
            'league_id': league_id,
            'scoring_rules': self.settings.league.scoring_rules,
            'roster_slots': self.settings.league.roster_slots
        }


class ProjectionEngineResource(ConfigurableResource):
    """Projection engine resource with configuration."""

    method: str = Field(
        description="Projection method",
        default_value="weighted_average"
    )
    lookback_weeks: int = Field(
        description="Number of weeks to look back",
        default_value=5
    )
    min_games_threshold: int = Field(
        description="Minimum games for projections",
        default_value=3
    )
    uncertainty_enabled: bool = Field(
        description="Enable uncertainty calculations",
        default_value=True
    )

    def setup_for_execution(self, context: InitResourceContext) -> None:
        """Setup projection engine."""
        from ...projections.engine import ProjectionEngine

        self.engine_class = ProjectionEngine
        context.log.info(f"Projection engine configured: method={self.method}, lookback={self.lookback_weeks}")

    def create_engine(self, db_session: Session, run_id: str):
        """Create projection engine instance."""
        return self.engine_class(
            db_session=db_session,
            run_id=run_id
        )


# Resource configurations for different environments

development_resources = {
    "database": DatabaseResource(
        database_url="sqlite:///./dev_fantasy.db",
        pool_size=5,
        max_overflow=10
    ),
    "cache": CacheResource(
        redis_host="localhost",
        redis_port=6379,
        default_ttl=1800  # 30 minutes
    ),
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
        rate_limit_per_minute=30  # Conservative for development
    )
}

production_resources = {
    "database": DatabaseResource(
        database_url=StringSource,  # From environment
        pool_size=20,
        max_overflow=40,
        pool_timeout=60,
        pool_recycle=1800
    ),
    "cache": CacheResource(
        redis_host=StringSource,
        redis_port=IntSource,
        redis_password=StringSource,
        default_ttl=3600  # 1 hour
    ),
    "filesystem": FileSystemResource(
        base_path="/var/data/ffball2025"
    ),
    "settings": SettingsResource(),
    "projection_engine": ProjectionEngineResource(
        method="ensemble",
        lookback_weeks=6,
        uncertainty_enabled=True
    ),
    "external_api": ExternalAPIResource(
        api_base_url=StringSource,
        api_key=StringSource,
        rate_limit_per_minute=120
    )
}

testing_resources = {
    "database": DatabaseResource(
        database_url="sqlite:///:memory:",
        pool_size=1,
        max_overflow=0
    ),
    "cache": CacheResource(
        redis_host="localhost",
        redis_port=6379,
        default_ttl=300  # 5 minutes
    ),
    "filesystem": FileSystemResource(
        base_path="./test_data"
    ),
    "settings": SettingsResource(),
    "projection_engine": ProjectionEngineResource(
        method="weighted_average",
        lookback_weeks=3,
        uncertainty_enabled=False  # Faster for tests
    ),
    "external_api": ExternalAPIResource(
        rate_limit_per_minute=10  # Very conservative for tests
    )
}


def get_resources_for_environment(environment: str = "development") -> Dict[str, ConfigurableResource]:
    """Get resource configuration for environment."""
    if environment == "production":
        return production_resources
    elif environment == "testing":
        return testing_resources
    else:
        return development_resources


# Legacy resource definitions for backward compatibility
@resource(
    config_schema={
        "database_url": Field(str, is_required=False),
        "pool_size": Field(int, default_value=10)
    }
)
def database_resource(context):
    """Legacy database resource."""
    db_url = context.resource_config.get("database_url") or "sqlite:///./fantasy.db"
    engine = create_engine(db_url)
    return engine


@resource(
    config_schema={
        "base_path": Field(str, default_value="./data")
    }
)
def filesystem_resource(context):
    """Legacy filesystem resource."""
    base_path = Path(context.resource_config["base_path"])
    base_path.mkdir(parents=True, exist_ok=True)
    return base_path


# Export resources
__all__ = [
    "DatabaseResource",
    "ExternalAPIResource",
    "CacheResource",
    "FileSystemResource",
    "SettingsResource",
    "ProjectionEngineResource",
    "development_resources",
    "production_resources",
    "testing_resources",
    "get_resources_for_environment",
    "database_resource",
    "filesystem_resource"
]