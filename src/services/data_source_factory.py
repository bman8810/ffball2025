"""Data source factory for client instantiation with singleton pattern and configuration."""

import os
import logging
from typing import Dict, Optional, Type, Any, Union
from functools import lru_cache

from .enhanced_base_client import EnhancedBaseAPIClient, APIError
# from .nfl_data_client import NFLDataClient  # Temporarily disabled - missing team.py model
from .odds_api_client import OddsAPIClient
# from .sleeper_api_client import SleeperAPIClient  # Temporarily disabled - missing team.py model
# from .failover_manager import FailoverManager  # Temporarily disabled - depends on NFLDataClient
from ..lib.error_handling.circuit_breaker import circuit_breaker_manager, CircuitBreakerError
from ..lib.error_handling.health_monitor import health_monitor
from ..lib.error_handling.error_tracker import error_tracker


class DataSourceFactory:
    """Factory for creating and managing API client instances with error handling integration.

    Provides enhanced client instances with circuit breaker, health monitoring,
    and error tracking capabilities for constitutional compliance.
    """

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
    def get_client_by_name(cls, client_name: str, **kwargs) -> EnhancedBaseAPIClient:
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
    def get_all_clients(cls) -> Dict[str, EnhancedBaseAPIClient]:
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
        """Perform comprehensive health check on all available clients.

        Returns:
            Dictionary with enhanced health status for each client including
            circuit breaker state, health scores, and error analytics
        """
        health_status = {}
        clients = cls.get_all_clients()

        for name, client in clients.items():
            try:
                # Basic health check
                is_healthy = client.health_check()

                # Enhanced health monitoring data
                health_monitor_status = health_monitor.get_client_health(f"{name}_client")
                circuit_breaker = circuit_breaker_manager.get_circuit_breaker(f"{name}_client")
                cb_state = circuit_breaker.get_state() if circuit_breaker else None

                # Get recent error statistics
                error_stats = error_tracker.get_error_stats(f"{name}_client", time_window_hours=1)
                health_score = error_tracker.get_client_health_score(f"{name}_client", 24)

                health_status[name] = {
                    "healthy": is_healthy,
                    "circuit_breaker_state": cb_state.state.name if cb_state else "UNKNOWN",
                    "circuit_breaker_failure_count": cb_state.failure_count if cb_state else 0,
                    "health_score_24h": health_score,
                    "success_rate": health_monitor_status.success_rate if health_monitor_status else None,
                    "avg_response_time_ms": health_monitor_status.avg_response_time if health_monitor_status else None,
                    "errors_last_hour": error_stats.get('total_errors', 0),
                    "constitutional_compliant": (
                        is_healthy and
                        (cb_state.state.name != 'OPEN' if cb_state else True) and
                        health_score >= 0.8 and
                        (health_monitor_status.avg_response_time <= 30000 if health_monitor_status else True)
                    ),
                    "error": None,
                }
            except Exception as e:
                # Record error but also try to get partial health data
                error_stats = error_tracker.get_error_stats(f"{name}_client", time_window_hours=1)

                health_status[name] = {
                    "healthy": False,
                    "circuit_breaker_state": "ERROR",
                    "circuit_breaker_failure_count": 0,
                    "health_score_24h": 0.0,
                    "success_rate": 0.0,
                    "avg_response_time_ms": None,
                    "errors_last_hour": error_stats.get('total_errors', 0),
                    "constitutional_compliant": False,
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
    def get_recommended_client(cls, data_type: str, require_healthy: bool = True) -> Optional[EnhancedBaseAPIClient]:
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
            client = cls.get_client_by_name(client_name)

            # Check if client is healthy if required
            if require_healthy:
                client_key = f"{client_name}_client"
                circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)

                # Don't return client if circuit breaker is OPEN
                if circuit_breaker:
                    cb_state = circuit_breaker.get_state()
                    if cb_state.state.name == 'OPEN':
                        cls._logger.warning(f"Circuit breaker OPEN for {client_name}, not returning client")
                        return None

                # Check health score
                health_score = error_tracker.get_client_health_score(client_key, 1)  # Last hour
                if health_score < 0.5:  # Very low health score
                    cls._logger.warning(f"Low health score ({health_score:.2f}) for {client_name}")
                    if health_score < 0.2:  # Critically low
                        return None

            return client
        except CircuitBreakerError:
            cls._logger.warning(f"Circuit breaker prevented access to {client_name}")
            return None
        except Exception as e:
            cls._logger.error(f"Failed to get recommended client for {data_type}: {e}")
            return None

    @classmethod
    def create_custom_client(
        cls,
        client_class: Type[EnhancedBaseAPIClient],
        instance_name: str,
        *args,
        **kwargs
    ) -> EnhancedBaseAPIClient:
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

    @classmethod
    def get_failover_client_for_data_type(cls, data_type: str) -> Optional[EnhancedBaseAPIClient]:
        """Get a healthy client for data type with automatic failover.

        Args:
            data_type: Type of data needed

        Returns:
            Healthy client instance with failover if primary is unavailable
        """
        # Define failover strategies for each data type
        failover_strategies = {
            "teams": ["nfl_data", "sleeper_api"],  # Teams data available from both
            "players": ["nfl_data", "sleeper_api"],  # Player data from both
            "schedule": ["nfl_data", "sleeper_api"],  # Schedule from both
            "stats": ["nfl_data"],  # Stats primarily from NFL Data
            "results": ["nfl_data", "sleeper_api"],  # Results from both
            "vegas_lines": ["odds_api"],  # Only from Odds API
            "injuries": ["sleeper_api", "nfl_data"],  # Primarily Sleeper, fallback NFL Data
        }

        client_names = failover_strategies.get(data_type.lower(), [])
        if not client_names:
            cls._logger.warning(f"No failover strategy defined for data type: {data_type}")
            return cls.get_recommended_client(data_type, require_healthy=False)

        # Try each client in order until we find a healthy one
        for client_name in client_names:
            try:
                client = cls.get_client_by_name(client_name)
                client_key = f"{client_name}_client"

                # Check circuit breaker state
                circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)
                if circuit_breaker:
                    cb_state = circuit_breaker.get_state()
                    if cb_state.state.name == 'OPEN':
                        cls._logger.info(f"Circuit breaker OPEN for {client_name}, trying next option")
                        continue

                # Check health score
                health_score = error_tracker.get_client_health_score(client_key, 1)
                if health_score < 0.3:  # Very unhealthy
                    cls._logger.info(f"Low health score ({health_score:.2f}) for {client_name}, trying next option")
                    continue

                cls._logger.info(f"Selected {client_name} for {data_type} (health score: {health_score:.2f})")
                return client

            except Exception as e:
                cls._logger.warning(f"Failed to get {client_name} for {data_type}: {e}")
                continue

        cls._logger.error(f"No healthy clients available for {data_type}")
        return None

    @classmethod
    def get_multi_source_data(
        cls,
        data_type: str,
        primary_client: Optional[str] = None,
        include_backups: bool = True
    ) -> Dict[str, Any]:
        """Get data from multiple sources for comparison and validation.

        Args:
            data_type: Type of data needed
            primary_client: Preferred client to try first
            include_backups: Whether to include backup sources

        Returns:
            Dictionary with data from multiple sources and metadata
        """
        results = {
            'primary_data': None,
            'backup_data': [],
            'sources_used': [],
            'errors': [],
            'timestamp': logging.getLogger().name,
            'data_quality_score': 0.0
        }

        # Define which clients can provide each data type
        data_source_map = {
            "teams": ["nfl_data", "sleeper_api"],
            "players": ["nfl_data", "sleeper_api"],
            "schedule": ["nfl_data", "sleeper_api"],
            "stats": ["nfl_data"],
            "results": ["nfl_data", "sleeper_api"],
            "vegas_lines": ["odds_api"],
            "injuries": ["sleeper_api"]
        }

        available_sources = data_source_map.get(data_type.lower(), [])
        if not available_sources:
            results['errors'].append(f"No sources available for data type: {data_type}")
            return results

        # Reorder sources to put primary first if specified
        if primary_client and primary_client in available_sources:
            available_sources = [primary_client] + [s for s in available_sources if s != primary_client]

        # Try to get data from each source
        for i, source_name in enumerate(available_sources):
            if not include_backups and i > 0 and results['primary_data'] is not None:
                break

            try:
                client = cls.get_client_by_name(source_name)
                client_key = f"{source_name}_client"

                # Check if source is healthy enough
                circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)
                if circuit_breaker:
                    cb_state = circuit_breaker.get_state()
                    if cb_state.state.name == 'OPEN':
                        results['errors'].append(f"Circuit breaker OPEN for {source_name}")
                        continue

                # Health check would go here - for now just record that we used this source
                results['sources_used'].append(source_name)

                # For demonstration, we're not actually calling the client methods here
                # In real implementation, you would call the appropriate method based on data_type
                # e.g., client.get_teams(), client.get_players(), etc.

                if results['primary_data'] is None:
                    results['primary_data'] = {'source': source_name, 'status': 'available'}
                else:
                    results['backup_data'].append({'source': source_name, 'status': 'available'})

            except Exception as e:
                error_msg = f"Error getting {data_type} from {source_name}: {str(e)}"
                results['errors'].append(error_msg)
                cls._logger.warning(error_msg)

        # Calculate data quality score based on sources available and their health
        if results['sources_used']:
            total_health = 0
            for source in results['sources_used']:
                client_key = f"{source}_client"
                health_score = error_tracker.get_client_health_score(client_key, 1)
                total_health += health_score

            results['data_quality_score'] = total_health / len(results['sources_used'])

        return results

    @classmethod
    def reset_circuit_breakers(cls, client_name: Optional[str] = None) -> Dict[str, bool]:
        """Reset circuit breakers for specified client or all clients.

        Args:
            client_name: Specific client to reset, or None for all clients

        Returns:
            Dictionary showing reset status for each client
        """
        reset_results = {}

        if client_name:
            # Reset specific client
            client_key = f"{client_name}_client"
            try:
                circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)
                if circuit_breaker:
                    circuit_breaker.reset()
                    reset_results[client_name] = True
                    cls._logger.info(f"Reset circuit breaker for {client_name}")
                else:
                    reset_results[client_name] = False
                    cls._logger.warning(f"No circuit breaker found for {client_name}")
            except Exception as e:
                reset_results[client_name] = False
                cls._logger.error(f"Failed to reset circuit breaker for {client_name}: {e}")
        else:
            # Reset all clients
            client_names = ["nfl_data", "odds_api", "sleeper_api"]
            for name in client_names:
                client_key = f"{name}_client"
                try:
                    circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)
                    if circuit_breaker:
                        circuit_breaker.reset()
                        reset_results[name] = True
                        cls._logger.info(f"Reset circuit breaker for {name}")
                    else:
                        reset_results[name] = False
                except Exception as e:
                    reset_results[name] = False
                    cls._logger.error(f"Failed to reset circuit breaker for {name}: {e}")

        return reset_results

    @classmethod
    def get_system_health_summary(cls) -> Dict[str, Any]:
        """Get comprehensive system health summary for monitoring.

        Returns:
            System health summary with all error handling components
        """
        summary = {
            'timestamp': logging.getLogger().name,
            'overall_health': 'unknown',
            'clients': {},
            'circuit_breakers': {},
            'error_summary': {},
            'constitutional_compliance': {
                'compliant_clients': 0,
                'total_clients': 0,
                'compliance_rate': 0.0
            }
        }

        # Get health status for all clients
        health_status = cls.health_check_all()
        summary['clients'] = health_status

        # Calculate overall health
        total_clients = len(health_status)
        healthy_clients = sum(1 for status in health_status.values() if status['healthy'])
        compliant_clients = sum(1 for status in health_status.values() if status['constitutional_compliant'])

        summary['constitutional_compliance']['total_clients'] = total_clients
        summary['constitutional_compliance']['compliant_clients'] = compliant_clients
        summary['constitutional_compliance']['compliance_rate'] = (
            compliant_clients / total_clients if total_clients > 0 else 0.0
        )

        # Determine overall health
        if healthy_clients == total_clients and compliant_clients == total_clients:
            summary['overall_health'] = 'excellent'
        elif healthy_clients >= total_clients * 0.8:
            summary['overall_health'] = 'good'
        elif healthy_clients >= total_clients * 0.5:
            summary['overall_health'] = 'degraded'
        else:
            summary['overall_health'] = 'critical'

        # Get circuit breaker summary
        for client_name in ["nfl_data", "odds_api", "sleeper_api"]:
            client_key = f"{client_name}_client"
            circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_key)
            if circuit_breaker:
                cb_state = circuit_breaker.get_state()
                summary['circuit_breakers'][client_name] = {
                    'state': cb_state.state.name,
                    'failure_count': cb_state.failure_count,
                    'last_failure': cb_state.last_failure_time.isoformat() if cb_state.last_failure_time else None
                }

        # Get error summary
        total_errors_1h = 0
        for client_name in ["nfl_data", "odds_api", "sleeper_api"]:
            client_key = f"{client_name}_client"
            error_stats = error_tracker.get_error_stats(client_key, 1)
            total_errors_1h += error_stats.get('total_errors', 0)

        summary['error_summary'] = {
            'total_errors_last_hour': total_errors_1h,
            'error_rate_threshold_exceeded': total_errors_1h > 30  # More than 30 errors/hour system-wide
        }

        return summary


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