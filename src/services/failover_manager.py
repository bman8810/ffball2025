"""API failover manager with priority-based source selection and circuit breaker pattern."""

import logging
import time
from typing import Dict, Any, List, Optional, Type, Callable, Union
from datetime import datetime, timedelta
import pandas as pd
from enum import Enum

from .base_client import BaseAPIClient, APIError, NetworkError, RateLimitError
from .nfl_data_client import NFLDataClient
from .odds_api_client import OddsAPIClient
from .sleeper_api_client import SleeperAPIClient


class SourcePriority(Enum):
    """Priority levels for data sources."""
    PRIMARY = 1
    BACKUP = 2
    FALLBACK = 3


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Circuit breaker tripped, not trying
    HALF_OPEN = "half_open"  # Testing if service is back


class DataSource:
    """Represents a data source with circuit breaker functionality."""

    def __init__(
        self,
        name: str,
        client: BaseAPIClient,
        priority: SourcePriority,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
    ):
        """Initialize data source.

        Args:
            name: Human-readable name for the source
            client: API client instance
            priority: Source priority level
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before trying half-open
        """
        self.name = name
        self.client = client
        self.priority = priority
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        # Circuit breaker state
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.last_success_time: Optional[datetime] = None

        self.logger = logging.getLogger(f"FailoverManager.{name}")

    def is_available(self) -> bool:
        """Check if the data source is available for requests."""
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.OPEN:
            # Check if we should transition to half-open
            if (self.last_failure_time and
                datetime.now() - self.last_failure_time > timedelta(seconds=self.recovery_timeout)):
                self.state = CircuitState.HALF_OPEN
                self.logger.info(f"Circuit breaker transitioning to HALF_OPEN for {self.name}")
                return True
            return False
        elif self.state == CircuitState.HALF_OPEN:
            return True
        return False

    def record_success(self):
        """Record a successful request."""
        self.failure_count = 0
        self.last_success_time = datetime.now()
        if self.state != CircuitState.CLOSED:
            self.state = CircuitState.CLOSED
            self.logger.info(f"Circuit breaker CLOSED for {self.name}")

    def record_failure(self, error: Exception):
        """Record a failed request."""
        self.failure_count += 1
        self.last_failure_time = datetime.now()

        # Don't count rate limit errors as failures
        if isinstance(error, RateLimitError):
            self.logger.warning(f"Rate limit hit for {self.name}, not counting as failure")
            return

        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.logger.error(
                f"Circuit breaker OPEN for {self.name} after {self.failure_count} failures"
            )

    def call(self, method_name: str, *args, **kwargs) -> Any:
        """Call a method on the client with circuit breaker protection."""
        if not self.is_available():
            raise APIError(f"Circuit breaker OPEN for {self.name}")

        try:
            method = getattr(self.client, method_name)
            result = method(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure(e)
            raise


class FailoverManager:
    """Manages failover between multiple data sources with priority-based selection."""

    def __init__(self):
        """Initialize failover manager with NFL data sources."""
        self.logger = logging.getLogger("FailoverManager")

        # Initialize data sources
        self.sources: Dict[str, List[DataSource]] = {
            "teams": [],
            "players": [],
            "schedule": [],
            "stats": [],
            "results": [],
            "vegas_lines": [],
            "injuries": [],
        }

        self._setup_data_sources()

    def _setup_data_sources(self):
        """Setup data sources based on the data coverage matrix."""
        try:
            # Teams: nfl-data-py (Primary) → Sleeper API (Backup)
            nfl_client = NFLDataClient()
            sleeper_client = SleeperAPIClient()

            self.sources["teams"] = [
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.PRIMARY),
                DataSource("Sleeper", sleeper_client, SourcePriority.BACKUP),
            ]

            # Players: nfl-data-py (Primary) → Sleeper API (Backup)
            self.sources["players"] = [
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.PRIMARY),
                DataSource("Sleeper", sleeper_client, SourcePriority.BACKUP),
            ]

            # Schedule: nfl-data-py (Primary) → The Odds API (Games only)
            self.sources["schedule"] = [
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.PRIMARY),
            ]

            # Stats: nfl-data-py (Primary) → Sleeper API (Backup)
            self.sources["stats"] = [
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.PRIMARY),
                DataSource("Sleeper", sleeper_client, SourcePriority.BACKUP),
            ]

            # Results: nfl-data-py (Primary) → The Odds API (Scores)
            self.sources["results"] = [
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.PRIMARY),
            ]

            # Vegas Lines: The Odds API (Primary) → No backup
            try:
                odds_client = OddsAPIClient(allow_missing_key=True)
                if odds_client._api_key_available:
                    self.sources["vegas_lines"] = [
                        DataSource("The-Odds-API", odds_client, SourcePriority.PRIMARY),
                    ]
                else:
                    self.logger.warning("Odds API key not available, skipping vegas lines source")
                    self.sources["vegas_lines"] = []
            except APIError as e:
                self.logger.warning(f"Could not initialize Odds API client: {e}")
                self.sources["vegas_lines"] = []

            # Injuries: Sleeper API (Primary) → nfl-data-py (Limited)
            self.sources["injuries"] = [
                DataSource("Sleeper", sleeper_client, SourcePriority.PRIMARY),
                DataSource("NFL-Data-Py", nfl_client, SourcePriority.BACKUP),
            ]

        except Exception as e:
            self.logger.error(f"Failed to setup data sources: {e}")
            raise APIError(f"Failed to setup data sources: {str(e)}")

    def _get_available_sources(self, data_type: str) -> List[DataSource]:
        """Get available sources for a data type, sorted by priority."""
        sources = self.sources.get(data_type, [])
        available = [source for source in sources if source.is_available()]
        return sorted(available, key=lambda x: x.priority.value)

    def _try_sources(
        self,
        data_type: str,
        method_name: str,
        *args,
        **kwargs
    ) -> pd.DataFrame:
        """Try sources in priority order until one succeeds."""
        available_sources = self._get_available_sources(data_type)

        if not available_sources:
            raise APIError(f"No available sources for {data_type}")

        last_error = None

        for source in available_sources:
            try:
                self.logger.info(f"Trying {source.name} for {data_type}")
                result = source.call(method_name, *args, **kwargs)

                # Log successful failover if not primary source
                if source.priority != SourcePriority.PRIMARY:
                    self.logger.warning(
                        f"Successfully failed over to {source.name} for {data_type}"
                    )

                return result

            except Exception as e:
                last_error = e
                self.logger.warning(f"Failed to get {data_type} from {source.name}: {e}")
                continue

        # All sources failed
        raise APIError(
            f"All sources failed for {data_type}. Last error: {str(last_error)}"
        )

    def get_teams(self, season: Optional[int] = None) -> pd.DataFrame:
        """Get teams data with automatic failover."""
        return self._try_sources("teams", "get_teams", season=season)

    def get_players(
        self,
        season: Optional[int] = None,
        team_id: Optional[str] = None,
        position: Optional[str] = None
    ) -> pd.DataFrame:
        """Get players data with automatic failover."""
        return self._try_sources(
            "players", "get_players",
            season=season, team_id=team_id, position=position
        )

    def get_schedule(self, season: int, week: Optional[int] = None) -> pd.DataFrame:
        """Get schedule data with automatic failover."""
        return self._try_sources("schedule", "get_schedule", season, week)

    def get_stats(
        self,
        season: int,
        week: Optional[int] = None,
        player_id: Optional[str] = None,
        position: Optional[str] = None
    ) -> pd.DataFrame:
        """Get stats data with automatic failover."""
        return self._try_sources(
            "stats", "get_stats",
            season, week=week, player_id=player_id, position=position
        )

    def get_game_results(self, season: int, week: Optional[int] = None) -> pd.DataFrame:
        """Get game results with automatic failover."""
        return self._try_sources("results", "get_game_results", season, week)

    def get_vegas_lines(self, **kwargs) -> pd.DataFrame:
        """Get Vegas lines data with automatic failover."""
        return self._try_sources("vegas_lines", "get_odds", **kwargs)

    def get_injuries(
        self,
        season: Optional[int] = None,
        week: Optional[int] = None,
        team_id: Optional[str] = None,
        player_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Get injuries data with automatic failover."""
        return self._try_sources(
            "injuries", "get_injuries",
            season=season, week=week, team_id=team_id, player_id=player_id
        )

    def get_health_status(self) -> Dict[str, Any]:
        """Get health status of all data sources."""
        status = {}

        for data_type, sources in self.sources.items():
            status[data_type] = []
            for source in sources:
                source_status = {
                    "name": source.name,
                    "priority": source.priority.name,
                    "circuit_state": source.state.value,
                    "failure_count": source.failure_count,
                    "last_success": source.last_success_time.isoformat() if source.last_success_time else None,
                    "last_failure": source.last_failure_time.isoformat() if source.last_failure_time else None,
                    "available": source.is_available(),
                }

                # Try health check if circuit is closed
                if source.state == CircuitState.CLOSED:
                    try:
                        source_status["health_check"] = source.client.health_check()
                    except Exception as e:
                        source_status["health_check"] = False
                        source_status["health_error"] = str(e)
                else:
                    source_status["health_check"] = False

                status[data_type].append(source_status)

        return status

    def reset_circuit_breakers(self, data_type: Optional[str] = None):
        """Reset circuit breakers for sources.

        Args:
            data_type: Specific data type to reset, or None for all
        """
        if data_type:
            sources_to_reset = self.sources.get(data_type, [])
        else:
            sources_to_reset = []
            for sources in self.sources.values():
                sources_to_reset.extend(sources)

        for source in sources_to_reset:
            source.state = CircuitState.CLOSED
            source.failure_count = 0
            self.logger.info(f"Reset circuit breaker for {source.name}")


__all__ = ["FailoverManager", "SourcePriority", "CircuitState"]