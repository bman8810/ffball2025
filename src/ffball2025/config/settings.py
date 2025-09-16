"""Configuration management with Pydantic validation."""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Literal
from pydantic import BaseModel, Field, field_validator, ConfigDict
import yaml

logger = logging.getLogger(__name__)


class ScoringRules(BaseModel):
    """Fantasy scoring rules configuration."""

    pass_yards: float = Field(default=0.04, description="Points per passing yard")
    pass_td: int = Field(default=4, description="Points per passing touchdown")
    rush_yards: float = Field(default=0.1, description="Points per rushing yard")
    rush_td: int = Field(default=6, description="Points per rushing touchdown")
    rec_yards: float = Field(default=0.1, description="Points per receiving yard")
    rec_td: int = Field(default=6, description="Points per receiving touchdown")
    receptions: float = Field(default=1.0, description="Points per reception (PPR)")
    interceptions: int = Field(default=-2, description="Points per interception")
    fumbles: int = Field(default=-2, description="Points per fumble")

    @field_validator('pass_yards', 'rush_yards', 'rec_yards')
    @classmethod
    def validate_yard_scoring(cls, v):
        if v < 0 or v > 1:
            raise ValueError('Yard scoring must be between 0 and 1')
        return v

    @field_validator('receptions')
    @classmethod
    def validate_ppr(cls, v):
        if v < 0 or v > 2:
            raise ValueError('PPR scoring must be between 0 and 2')
        return v


class RosterSlots(BaseModel):
    """League roster configuration."""

    QB: int = Field(default=1, ge=0, le=3)
    RB: int = Field(default=2, ge=0, le=5)
    WR: int = Field(default=3, ge=0, le=6)
    TE: int = Field(default=1, ge=0, le=3)
    FLEX: int = Field(default=1, ge=0, le=3)
    DST: int = Field(default=1, ge=0, le=2)
    K: int = Field(default=1, ge=0, le=2)
    BENCH: int = Field(default=6, ge=0, le=15)


class LeagueConfig(BaseModel):
    """League-specific configuration."""

    id: int = Field(description="Unique league identifier")
    name: str = Field(description="League name")
    type: Literal['ppr', 'half_ppr', 'standard', 'custom'] = Field(
        default='ppr', description="League scoring type"
    )
    scoring_rules: ScoringRules = Field(default_factory=ScoringRules)
    roster_slots: RosterSlots = Field(default_factory=RosterSlots)

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError('League name cannot be empty')
        return v.strip()


class ModelConfig(BaseModel):
    """Projection model configuration."""

    recency_weights: List[float] = Field(
        default=[0.4, 0.3, 0.2, 0.1],
        description="Weights for recent weeks (most recent first)"
    )
    variance_window: int = Field(
        default=8, ge=3, le=17,
        description="Number of weeks to use for variance calculation"
    )
    simulation_runs: int = Field(
        default=1000, ge=100, le=10000,
        description="Number of Monte Carlo simulations for uncertainty"
    )
    matchup_influence: float = Field(
        default=0.3, ge=0.0, le=1.0,
        description="Weight of matchup factors in projections"
    )

    @field_validator('recency_weights')
    @classmethod
    def validate_weights(cls, v):
        if len(v) < 2 or len(v) > 8:
            raise ValueError('Must provide 2-8 recency weights')
        if abs(sum(v) - 1.0) > 0.01:
            raise ValueError('Recency weights must sum to 1.0')
        if any(w < 0 for w in v):
            raise ValueError('All weights must be non-negative')
        return v


class SchedulingConfig(BaseModel):
    """Job scheduling configuration."""

    timezone: str = Field(default="America/New_York")
    weekly_run: str = Field(
        default="0 6 * * 2",
        description="Cron schedule for weekly projection runs"
    )
    sunday_refresh: str = Field(
        default="0 10 * * 0",
        description="Cron schedule for Sunday morning refreshes"
    )

    @field_validator('timezone')
    @classmethod
    def validate_timezone(cls, v):
        try:
            import pytz
            pytz.timezone(v)
        except Exception:
            raise ValueError(f'Invalid timezone: {v}')
        return v


class DataSourcesConfig(BaseModel):
    """Data source configuration."""

    primary: Literal['espn', 'yahoo', 'mock'] = Field(default='mock')
    fallback: List[Literal['espn', 'yahoo', 'mock']] = Field(
        default=['yahoo', 'mock']
    )

    @field_validator('fallback')
    @classmethod
    def validate_fallback(cls, v, info):
        if hasattr(info, 'data') and 'primary' in info.data:
            primary = info.data['primary']
            if primary and primary in v:
                raise ValueError('Primary source cannot be in fallback list')
        return v


class MonitoringConfig(BaseModel):
    """Monitoring and alerting configuration."""

    log_level: Literal['DEBUG', 'INFO', 'WARNING', 'ERROR'] = Field(default='INFO')
    alert_email: Optional[str] = Field(default=None)
    freshness_threshold_hours: int = Field(default=48, ge=1, le=168)
    null_rate_threshold: float = Field(default=0.1, ge=0.0, le=1.0)
    row_count_min_pct: int = Field(default=80, ge=1, le=100)


class DatabaseConfig(BaseModel):
    """Database configuration."""

    url: str = Field(description="Database connection URL")
    echo: bool = Field(default=False, description="Echo SQL queries")
    pool_size: int = Field(default=5, ge=1, le=20)

    @field_validator('url')
    @classmethod
    def validate_url(cls, v):
        if not v or '://' not in v:
            raise ValueError('Invalid database URL format')
        return v


class Settings(BaseModel):
    """Main application configuration."""

    league: LeagueConfig
    model: ModelConfig = Field(default_factory=ModelConfig)
    scheduling: SchedulingConfig = Field(default_factory=SchedulingConfig)
    data_sources: DataSourcesConfig = Field(default_factory=DataSourcesConfig)
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    database: DatabaseConfig

    model_config = ConfigDict(
        env_nested_delimiter='__',
        case_sensitive=False
    )


def load_config(config_path: Optional[str] = None) -> Settings:
    """Load and validate configuration from YAML file.

    Args:
        config_path: Path to config file. If None, searches for config.yaml
                    in current directory and parent directories.

    Returns:
        Validated Settings object

    Raises:
        FileNotFoundError: If config file cannot be found
        yaml.YAMLError: If config file is invalid YAML
        pydantic.ValidationError: If config values are invalid
    """
    if config_path is None:
        config_path = _find_config_file()

    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    logger.info(f"Loading configuration from: {config_path}")

    try:
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Invalid YAML in config file {config_path}: {e}")

    if not config_data:
        raise ValueError(f"Empty configuration file: {config_path}")

    # Override with environment variables
    config_data = _apply_env_overrides(config_data)

    try:
        settings = Settings(**config_data)
        logger.info("Configuration loaded and validated successfully")
        return settings
    except Exception as e:
        logger.error(f"Configuration validation failed: {e}")
        raise


def _find_config_file() -> str:
    """Find config.yaml file in current directory or parent directories."""
    current_dir = Path.cwd()

    # Search up the directory tree
    for directory in [current_dir] + list(current_dir.parents):
        config_file = directory / "config.yaml"
        if config_file.exists():
            return str(config_file)

    # Default fallback
    return "config.yaml"


def _apply_env_overrides(config_data: Dict) -> Dict:
    """Apply environment variable overrides to configuration.

    Environment variables should use the format: FFBALL_SECTION__KEY
    For example: FFBALL_DATABASE__URL
    """
    env_prefix = "FFBALL_"

    for env_key, env_value in os.environ.items():
        if not env_key.startswith(env_prefix):
            continue

        # Remove prefix and parse nested key
        config_key = env_key[len(env_prefix):].lower()

        if '__' in config_key:
            section, key = config_key.split('__', 1)
            if section in config_data:
                # Handle nested configuration
                if isinstance(config_data[section], dict):
                    config_data[section][key] = _parse_env_value(env_value)
                    logger.info(f"Applied environment override: {section}.{key}")
        else:
            # Top-level configuration
            config_data[config_key] = _parse_env_value(env_value)
            logger.info(f"Applied environment override: {config_key}")

    return config_data


def _parse_env_value(value: str):
    """Parse environment variable value to appropriate type."""
    # Handle boolean values
    if value.lower() in ('true', 'false'):
        return value.lower() == 'true'

    # Handle numeric values
    try:
        if '.' in value:
            return float(value)
        else:
            return int(value)
    except ValueError:
        pass

    # Handle list values (comma-separated)
    if ',' in value:
        return [item.strip() for item in value.split(',')]

    # Return as string
    return value


def get_scoring_rules_for_type(league_type: str) -> ScoringRules:
    """Get default scoring rules for common league types.

    Args:
        league_type: One of 'ppr', 'half_ppr', 'standard'

    Returns:
        ScoringRules object with appropriate defaults
    """
    base_rules = {
        'pass_yards': 0.04,
        'pass_td': 4,
        'rush_yards': 0.1,
        'rush_td': 6,
        'rec_yards': 0.1,
        'rec_td': 6,
        'interceptions': -2,
        'fumbles': -2
    }

    if league_type == 'ppr':
        base_rules['receptions'] = 1.0
    elif league_type == 'half_ppr':
        base_rules['receptions'] = 0.5
    elif league_type == 'standard':
        base_rules['receptions'] = 0.0
    else:
        base_rules['receptions'] = 1.0  # Default to PPR

    return ScoringRules(**base_rules)


# Global settings instance
_settings: Optional[Settings] = None


def get_settings(reload: bool = False) -> Settings:
    """Get the global settings instance (singleton pattern).

    Args:
        reload: If True, reload configuration from file

    Returns:
        Settings instance
    """
    global _settings

    if _settings is None or reload:
        _settings = load_config()

    return _settings


def reset_settings():
    """Reset the global settings instance (useful for testing)."""
    global _settings
    _settings = None