"""Data source factory for client instantiation with singleton pattern and configuration."""

import os
import logging
from typing import Dict, Optional, Type, Any, Union
from functools import lru_cache

from .base_client import BaseAPIClient, APIError
from .nfl_data_client import NFLDataClient
from .odds_api_client import OddsAPIClient
from .sleeper_api_client import SleeperAPIClient
from .failover_manager import FailoverManager


class DataSourceFactory:
    """Factory for creating and managing API client instances."""

    _instances: Dict[str, Any] = {}
    _logger = logging.getLogger("DataSourceFactory")

    @classmethod
    def get_nfl_data_client(cls) -> NFLDataClient:
        """Get NFL Data Python client instance (singleton)."""
        if "nfl_data" not in cls._instances:
            try:
                cls._instances["nfl_data"] = NFLDataClient()
                cls._logger.info("Created NFL Data Python client")
            except Exception as e:
                cls._logger.error(f"Failed to create NFL Data client: {e}")
                raise APIError(f"Failed to create NFL Data client: {str(e)}")

        return cls._instances["nfl_data"]

    @classmethod
    def get_odds_api_client(cls, api_key: Optional[str] = None) -> OddsAPIClient:
        """Get The Odds API client instance (singleton).

        Args:
            api_key: The Odds API key (gets from environment if not provided)
        """
        # Use environment variable if no key provided
        if api_key is None:
            api_key = os.getenv("THE_ODDS_API_KEY")

        # Create cache key based on API key
        cache_key = f"odds_api_{api_key or 'none'}"

        if cache_key not in cls._instances:
            try:
                cls._instances[cache_key] = OddsAPIClient(api_key=api_key)
                cls._logger.info("Created The Odds API client")
            except Exception as e:
                cls._logger.error(f"Failed to create Odds API client: {e}")
                raise APIError(f"Failed to create Odds API client: {str(e)}")

        return cls._instances[cache_key]

    @classmethod
    def get_sleeper_api_client(cls) -> SleeperAPIClient:
        """Get Sleeper API client instance (singleton)."""
        if "sleeper_api" not in cls._instances:
            try:
                cls._instances["sleeper_api"] = SleeperAPIClient()
                cls._logger.info("Created Sleeper API client")
            except Exception as e:
                cls._logger.error(f"Failed to create Sleeper API client: {e}")
                raise APIError(f"Failed to create Sleeper API client: {str(e)}")

        return cls._instances["sleeper_api"]

    @classmethod
    def get_failover_manager(cls) -> FailoverManager:
        """Get failover manager instance (singleton)."""
        if "failover_manager" not in cls._instances:
            try:
                cls._instances["failover_manager"] = FailoverManager()
                cls._logger.info("Created Failover Manager")
            except Exception as e:
                cls._logger.error(f"Failed to create Failover Manager: {e}")
                raise APIError(f"Failed to create Failover Manager: {str(e)}")

        return cls._instances["failover_manager"]

    @classmethod
    def get_client_by_name(cls, client_name: str, **kwargs) -> BaseAPIClient:
        """Get client by name with optional configuration.

        Args:
            client_name: Name of the client ('nfl_data', 'odds_api', 'sleeper_api')
            **kwargs: Additional configuration for the client

        Returns:
            Configured client instance

        Raises:
            ValueError: If client_name is not recognized
            APIError: If client creation fails
        """
        client_name = client_name.lower()

        if client_name == "nfl_data":
            return cls.get_nfl_data_client()
        elif client_name == "odds_api":
            api_key = kwargs.get("api_key")
            return cls.get_odds_api_client(api_key=api_key)
        elif client_name == "sleeper_api":
            return cls.get_sleeper_api_client()
        else:
            raise ValueError(
                f"Unknown client name: {client_name}. "
                f"Valid options: nfl_data, odds_api, sleeper_api"
            )

    @classmethod
    def get_all_clients(cls) -> Dict[str, BaseAPIClient]:
        """Get all available API clients.

        Returns:
            Dictionary mapping client names to instances
        """
        clients = {}

        try:
            clients["nfl_data"] = cls.get_nfl_data_client()
        except Exception as e:
            cls._logger.warning(f"Could not create NFL Data client: {e}")

        try:
            clients["odds_api"] = cls.get_odds_api_client()
        except Exception as e:
            cls._logger.warning(f"Could not create Odds API client: {e}")

        try:
            clients["sleeper_api"] = cls.get_sleeper_api_client()
        except Exception as e:
            cls._logger.warning(f"Could not create Sleeper API client: {e}")

        return clients

    @classmethod
    def health_check_all(cls) -> Dict[str, Dict[str, Any]]:
        """Perform health check on all available clients.

        Returns:
            Dictionary with health status for each client
        """
        health_status = {}
        clients = cls.get_all_clients()

        for name, client in clients.items():
            try:
                is_healthy = client.health_check()
                rate_limit_status = client.get_rate_limit_status()

                health_status[name] = {
                    "healthy": is_healthy,
                    "rate_limit": rate_limit_status,
                    "error": None,
                }
            except Exception as e:
                health_status[name] = {
                    "healthy": False,
                    "rate_limit": None,
                    "error": str(e),
                }

        return health_status

    @classmethod
    def configure_from_env(cls) -> Dict[str, Any]:
        """Configure factory from environment variables.

        Returns:
            Configuration summary
        """
        config = {
            "nfl_data_available": True,  # No API key required
            "odds_api_available": bool(os.getenv("THE_ODDS_API_KEY")),
            "sleeper_api_available": True,  # No API key required
        }

        # Log configuration
        cls._logger.info("Data Source Factory Configuration:")
        cls._logger.info(f"  NFL Data Python: {'✓' if config['nfl_data_available'] else '✗'}")
        cls._logger.info(f"  The Odds API: {'✓' if config['odds_api_available'] else '✗'}")
        cls._logger.info(f"  Sleeper API: {'✓' if config['sleeper_api_available'] else '✗'}")

        if not config['odds_api_available']:
            cls._logger.warning(
                "THE_ODDS_API_KEY not found in environment. "
                "Vegas lines functionality will be limited."
            )

        return config

    @classmethod
    def reset_instances(cls):
        """Reset all singleton instances (useful for testing)."""
        cls._instances.clear()
        cls._logger.info("Reset all client instances")

    @classmethod
    def get_recommended_client(cls, data_type: str) -> Optional[BaseAPIClient]:
        """Get the recommended client for a specific data type.

        Args:
            data_type: Type of data needed ('teams', 'players', 'schedule',
                      'stats', 'results', 'vegas_lines', 'injuries')

        Returns:
            Recommended client instance or None if not available
        """
        recommendations = {
            "teams": "nfl_data",
            "players": "nfl_data",
            "schedule": "nfl_data",
            "stats": "nfl_data",
            "results": "nfl_data",
            "vegas_lines": "odds_api",
            "injuries": "sleeper_api",
        }

        client_name = recommendations.get(data_type.lower())
        if not client_name:
            cls._logger.warning(f"No recommendation for data type: {data_type}")
            return None

        try:
            return cls.get_client_by_name(client_name)
        except Exception as e:
            cls._logger.error(f"Failed to get recommended client for {data_type}: {e}")
            return None

    @classmethod
    def create_custom_client(
        cls,
        client_class: Type[BaseAPIClient],
        instance_name: str,
        *args,
        **kwargs
    ) -> BaseAPIClient:
        """Create a custom client instance.

        Args:
            client_class: Client class to instantiate
            instance_name: Unique name for this instance
            *args: Positional arguments for client constructor
            **kwargs: Keyword arguments for client constructor

        Returns:
            Created client instance
        """
        if instance_name in cls._instances:
            cls._logger.warning(f"Instance {instance_name} already exists, returning existing")
            return cls._instances[instance_name]

        try:
            cls._instances[instance_name] = client_class(*args, **kwargs)
            cls._logger.info(f"Created custom client: {instance_name}")
            return cls._instances[instance_name]
        except Exception as e:
            cls._logger.error(f"Failed to create custom client {instance_name}: {e}")
            raise APIError(f"Failed to create custom client {instance_name}: {str(e)}")


# Convenience functions for common use cases
def get_primary_data_client() -> FailoverManager:
    """Get the primary data client (failover manager) for production use."""
    return DataSourceFactory.get_failover_manager()


def get_nfl_data_client() -> NFLDataClient:
    """Get NFL Data Python client."""
    return DataSourceFactory.get_nfl_data_client()


def get_odds_client() -> OddsAPIClient:
    """Get The Odds API client."""
    return DataSourceFactory.get_odds_api_client()


def get_sleeper_client() -> SleeperAPIClient:
    """Get Sleeper API client."""
    return DataSourceFactory.get_sleeper_api_client()


def get_weather_client() -> NFLDataClient:
    """Get weather data client (currently uses NFL Data Python for basic weather)."""
    # TODO: Implement dedicated weather API client
    return DataSourceFactory.get_nfl_data_client()


__all__ = [
    "DataSourceFactory",
    "get_primary_data_client",
    "get_nfl_data_client",
    "get_odds_client",
    "get_sleeper_client",
    "get_weather_client",
]