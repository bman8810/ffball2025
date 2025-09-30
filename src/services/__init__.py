"""NFL Data Ingestion Services package."""

from .base_client import BaseAPIClient, APIError, RateLimitError, DataNotFoundError, NetworkError
# from .nfl_data_client import NFLDataClient  # Temporarily disabled - missing team.py model
from .odds_api_client import OddsAPIClient
# from .sleeper_api_client import SleeperAPIClient  # Temporarily disabled - missing team.py model
# from .failover_manager import FailoverManager, SourcePriority, CircuitState  # Temporarily disabled - depends on NFLDataClient
# from .data_source_factory import (  # Temporarily disabled - depends on NFLDataClient
#     DataSourceFactory,
#     get_primary_data_client,
#     get_nfl_data_client,
#     get_odds_client,
#     get_sleeper_client,
# )

__all__ = [
    # Base classes and exceptions
    "BaseAPIClient",
    "APIError",
    "RateLimitError",
    "DataNotFoundError",
    "NetworkError",

    # API clients
    # "NFLDataClient",  # Temporarily disabled
    "OddsAPIClient",
    # "SleeperAPIClient",  # Temporarily disabled

    # Failover management
    # "FailoverManager",  # Temporarily disabled
    # "SourcePriority",  # Temporarily disabled
    # "CircuitState",  # Temporarily disabled

    # Factory and convenience functions
    # "DataSourceFactory",  # Temporarily disabled
    # "get_primary_data_client",  # Temporarily disabled
    # "get_nfl_data_client",  # Temporarily disabled
    # "get_odds_client",  # Temporarily disabled
    # "get_sleeper_client",  # Temporarily disabled
]