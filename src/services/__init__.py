"""NFL Data Ingestion Services package."""

from .base_client import BaseAPIClient, APIError, RateLimitError, DataNotFoundError, NetworkError
from .nfl_data_client import NFLDataClient
from .odds_api_client import OddsAPIClient
from .sleeper_api_client import SleeperAPIClient
from .failover_manager import FailoverManager, SourcePriority, CircuitState
from .data_source_factory import (
    DataSourceFactory,
    get_primary_data_client,
    get_nfl_data_client,
    get_odds_client,
    get_sleeper_client,
)

__all__ = [
    # Base classes and exceptions
    "BaseAPIClient",
    "APIError",
    "RateLimitError",
    "DataNotFoundError",
    "NetworkError",

    # API clients
    "NFLDataClient",
    "OddsAPIClient",
    "SleeperAPIClient",

    # Failover management
    "FailoverManager",
    "SourcePriority",
    "CircuitState",

    # Factory and convenience functions
    "DataSourceFactory",
    "get_primary_data_client",
    "get_nfl_data_client",
    "get_odds_client",
    "get_sleeper_client",
]