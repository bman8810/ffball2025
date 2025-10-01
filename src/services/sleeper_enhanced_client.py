"""
Enhanced Sleeper API client supporting all 151+ fields with rate limiting,
circuit breaker pattern, and comprehensive error handling.
"""
import time
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.lib.field_mapper import FieldMapper
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics
from src.services.base_client import BaseAPIClient


logger = logging.getLogger(__name__)


class CircuitBreakerState:
    """Circuit breaker state management"""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker for API reliability"""

    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitBreakerState.CLOSED

    def can_execute(self) -> bool:
        """Check if circuit breaker allows execution"""
        if self.state == CircuitBreakerState.CLOSED:
            return True
        elif self.state == CircuitBreakerState.OPEN:
            if self.last_failure_time and \
               time.time() - self.last_failure_time > self.timeout:
                self.state = CircuitBreakerState.HALF_OPEN
                return True
            return False
        else:  # HALF_OPEN
            return True

    def record_success(self):
        """Record successful operation"""
        self.failure_count = 0
        self.state = CircuitBreakerState.CLOSED

    def record_failure(self):
        """Record failed operation"""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.failure_threshold:
            self.state = CircuitBreakerState.OPEN


class RateLimiter:
    """Rate limiter for API requests"""

    def __init__(self, max_requests_per_minute: int = 900):
        self.max_requests_per_minute = max_requests_per_minute
        self.requests = []  # List of request timestamps

    def can_make_request(self) -> bool:
        """Check if request can be made within rate limit"""
        now = time.time()
        # Remove requests older than 1 minute
        self.requests = [req_time for req_time in self.requests
                        if now - req_time < 60]

        return len(self.requests) < self.max_requests_per_minute

    def record_request(self):
        """Record a request timestamp"""
        self.requests.append(time.time())

    def wait_time_until_next_request(self) -> float:
        """Calculate wait time until next request is allowed"""
        if self.can_make_request():
            return 0.0

        # Wait until oldest request is more than 1 minute old
        oldest_request = min(self.requests)
        return 60.0 - (time.time() - oldest_request)


class SleeperEnhancedClient(BaseAPIClient):
    """
    Enhanced Sleeper API client with comprehensive field support.

    Features:
    - 151+ field support from Sleeper API
    - Rate limiting (900 req/min)
    - Circuit breaker pattern
    - Exponential backoff
    - Data validation with enhanced model
    - Performance monitoring
    - Response caching
    """

    def __init__(self,
                 base_url: str = "https://api.sleeper.app/v1",
                 timeout: int = 30,
                 max_requests_per_minute: int = 900,
                 cache_enabled: bool = True,
                 cache_ttl: int = 300):  # 5 minutes
        super().__init__(
            base_url=base_url,
            timeout=timeout,
            rate_limit_requests=max_requests_per_minute,
            rate_limit_period=60  # per minute
        )

        # Rate limiting
        self.max_requests_per_minute = max_requests_per_minute
        self.rate_limiter = RateLimiter(max_requests_per_minute)

        # Circuit breaker
        self.circuit_breaker = CircuitBreaker()

        # Configuration
        self.timeout = timeout
        self.backoff_factor = 2.0
        self.max_backoff_time = 60.0

        # Field mapping
        self.field_mapper = FieldMapper()
        self.enhanced_model = EnhancedPlayerStatistics

        # Caching
        self.cache_enabled = cache_enabled
        self.cache_ttl = cache_ttl
        self._cache = {}

        # Performance monitoring
        self.success_count = 0
        self.failure_count = 0
        self.last_request_time = None
        self._request_times = []

        # Setup session with retry strategy
        self.session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=self.backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def get_enhanced_weekly_stats(self, season: int, week: int) -> pd.DataFrame:
        """
        Get enhanced weekly statistics for all players with 151+ fields.

        Args:
            season: NFL season year (2020-2025)
            week: Week number (1-22)

        Returns:
            DataFrame with enhanced player statistics
        """
        # Check circuit breaker
        if not self.circuit_breaker.can_execute():
            raise Exception("Circuit breaker is open - API temporarily unavailable")

        # Check cache first
        cache_key = f"weekly_stats_{season}_{week}"
        if self.cache_enabled:
            cached_result = self.get_cached_response(cache_key)
            if cached_result is not None:
                return cached_result

        try:
            # Fetch player metadata (cached separately for efficiency)
            player_metadata = self._fetch_player_metadata()

            # Fetch raw data from Sleeper API
            raw_data = self._fetch_sleeper_stats(season, week)

            # Transform to enhanced format (merging stats + metadata)
            enhanced_data = self._transform_to_enhanced_format(raw_data, season, week, player_metadata)

            # Convert to DataFrame
            df = pd.DataFrame(enhanced_data).T  # Transpose to have players as rows

            # Validate data
            validated_df = self._validate_enhanced_data(df)

            # Cache result
            if self.cache_enabled:
                self.set_cached_response(cache_key, validated_df)

            # Record success
            self.circuit_breaker.record_success()
            self.success_count += 1

            return validated_df

        except Exception as e:
            self.circuit_breaker.record_failure()
            self.failure_count += 1
            self.handle_api_error(500, str(e))
            raise

    def _fetch_sleeper_stats(self, season: int, week: int) -> Dict[str, Any]:
        """
        Fetch raw statistics from Sleeper API with rate limiting.

        Args:
            season: NFL season year
            week: Week number

        Returns:
            Raw stats data from Sleeper API
        """
        # Rate limiting check
        if not self.rate_limiter.can_make_request():
            wait_time = self.rate_limiter.wait_time_until_next_request()
            logger.info(f"Rate limit reached, waiting {wait_time:.2f} seconds")
            time.sleep(wait_time)

        # Record request
        self.rate_limiter.record_request()
        self.last_request_time = time.time()

        # Make API request
        endpoint = f"/stats/nfl/regular/{season}/{week}"
        start_time = time.time()

        try:
            response = self.session.get(
                f"{self.base_url}{endpoint}",
                timeout=self.timeout
            )
            response.raise_for_status()

            # Record timing
            request_time = time.time() - start_time
            self._request_times.append(request_time)

            return response.json()

        except requests.exceptions.HTTPError as e:
            self.handle_api_error(response.status_code, str(e))
            raise
        except requests.exceptions.RequestException as e:
            self.handle_api_error(500, f"Request failed: {str(e)}")
            raise

    def _fetch_player_metadata(self) -> Dict[str, Any]:
        """
        Fetch player metadata from Sleeper API with caching.

        Returns:
            Dict mapping player_id to player metadata
        """
        # Check cache first (players data changes infrequently)
        cache_key = "player_metadata"
        if self.cache_enabled:
            cached_metadata = self.get_cached_response(cache_key)
            if cached_metadata is not None:
                logger.info("Using cached player metadata")
                return cached_metadata

        # Rate limiting check
        if not self.rate_limiter.can_make_request():
            wait_time = self.rate_limiter.wait_time_until_next_request()
            logger.info(f"Rate limit reached, waiting {wait_time:.2f} seconds")
            time.sleep(wait_time)

        # Record request
        self.rate_limiter.record_request()

        # Make API request
        endpoint = "/players/nfl"
        logger.info(f"Fetching player metadata from {endpoint}")

        try:
            response = self.session.get(
                f"{self.base_url}{endpoint}",
                timeout=self.timeout
            )
            response.raise_for_status()

            metadata = response.json()
            logger.info(f"Fetched metadata for {len(metadata)} players")

            # Cache result (players data changes infrequently)
            if self.cache_enabled:
                self.set_cached_response(cache_key, metadata)

            return metadata

        except requests.exceptions.HTTPError as e:
            logger.warning(f"Failed to fetch player metadata: {e}")
            return {}  # Return empty dict on failure, stats will still work without metadata
        except requests.exceptions.RequestException as e:
            logger.warning(f"Request failed for player metadata: {e}")
            return {}

    def _transform_to_enhanced_format(self, raw_data: Dict[str, Any], season: int, week: int, player_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Transform raw Sleeper data to enhanced format.

        Args:
            raw_data: Raw data from Sleeper API (stats only)
            season: NFL season year
            week: Week number
            player_metadata: Player metadata from /players/nfl endpoint

        Returns:
            Enhanced format data with stats + metadata merged
        """
        enhanced_data = {}
        player_metadata = player_metadata or {}

        for player_id, player_stats in raw_data.items():
            # Start with raw Sleeper stats
            enhanced_player = player_stats.copy()

            # Merge player metadata if available
            if player_id in player_metadata:
                metadata = player_metadata[player_id]

                # Add essential metadata fields
                enhanced_player['player_name'] = metadata.get('full_name', '')
                enhanced_player['first_name'] = metadata.get('first_name', '')
                enhanced_player['last_name'] = metadata.get('last_name', '')
                enhanced_player['position'] = metadata.get('position', '')
                enhanced_player['team_id'] = metadata.get('team', '')  # Map 'team' to 'team_id'
                enhanced_player['status'] = metadata.get('status', '')
                enhanced_player['injury_status'] = metadata.get('injury_status', '')
                enhanced_player['age'] = metadata.get('age')
                enhanced_player['height'] = metadata.get('height', '')
                enhanced_player['weight'] = metadata.get('weight', '')
                enhanced_player['college'] = metadata.get('college', '')

            # Ensure required fields are present
            enhanced_player['player_id'] = player_id
            enhanced_player['week'] = week
            enhanced_player['season'] = season

            # Add derived/computed fields if needed
            if 'gp' not in enhanced_player and 'games_played' in enhanced_player:
                enhanced_player['gp'] = float(enhanced_player['games_played'])
            elif 'gp' not in enhanced_player:
                enhanced_player['gp'] = 1.0  # Default for weekly stats

            enhanced_data[player_id] = enhanced_player

        return enhanced_data

    def transform_to_enhanced_format(self, raw_data: Dict[str, Any], season: int = 2025, week: int = 1) -> Dict[str, Any]:
        """Public method for data transformation"""
        return self._transform_to_enhanced_format(raw_data, season, week)

    def _validate_enhanced_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Validate enhanced data using the enhanced model.

        Args:
            df: DataFrame with enhanced data

        Returns:
            Validated DataFrame
        """
        validated_rows = []

        for _, row in df.iterrows():
            try:
                # Convert row to dict and validate with model
                row_data = row.to_dict()

                # Remove NaN values
                row_data = {k: v for k, v in row_data.items()
                           if pd.notna(v)}

                # Validate with enhanced model
                validated_player = self.enhanced_model(**row_data)
                validated_rows.append(validated_player.model_dump())

            except Exception as e:
                logger.warning(f"Validation failed for player data: {e}")
                # Include original row with validation flag
                row_data = row.to_dict()
                row_data['_validation_failed'] = True
                validated_rows.append(row_data)

        return pd.DataFrame(validated_rows)

    def validate_enhanced_data(self, data: Any) -> Any:
        """Public method for data validation"""
        if isinstance(data, pd.DataFrame):
            return self._validate_enhanced_data(data)
        else:
            # Handle single record validation
            return self.enhanced_model(**data)

    def handle_api_error(self, status_code: int, message: str):
        """
        Handle API errors with appropriate logging and exceptions.

        Args:
            status_code: HTTP status code
            message: Error message
        """
        if status_code == 429:
            logger.warning(f"Rate limit exceeded: {message}")
            # Implement exponential backoff
            backoff_time = min(self.backoff_factor ** self.failure_count,
                             self.max_backoff_time)
            time.sleep(backoff_time)
        elif status_code == 404:
            logger.error(f"Resource not found: {message}")
        elif status_code >= 500:
            logger.error(f"Server error {status_code}: {message}")
        else:
            logger.error(f"API error {status_code}: {message}")

    def get_cached_response(self, key: str) -> Optional[pd.DataFrame]:
        """
        Get cached response if still valid.

        Args:
            key: Cache key

        Returns:
            Cached DataFrame or None
        """
        if not self.cache_enabled or key not in self._cache:
            return None

        cached_item = self._cache[key]
        if time.time() - cached_item['timestamp'] > self.cache_ttl:
            del self._cache[key]
            return None

        return cached_item['data']

    def set_cached_response(self, key: str, data: pd.DataFrame):
        """
        Cache response data.

        Args:
            key: Cache key
            data: Data to cache
        """
        if self.cache_enabled:
            self._cache[key] = {
                'data': data.copy(),
                'timestamp': time.time()
            }

    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get performance metrics for monitoring.

        Returns:
            Dictionary with performance metrics
        """
        total_requests = self.success_count + self.failure_count
        success_rate = (self.success_count / total_requests) if total_requests > 0 else 0.0

        avg_response_time = (sum(self._request_times) / len(self._request_times)
                           if self._request_times else 0.0)

        return {
            'total_requests': total_requests,
            'success_count': self.success_count,
            'failure_count': self.failure_count,
            'success_rate': success_rate,
            'average_response_time_seconds': avg_response_time,
            'circuit_breaker_state': self.circuit_breaker.state,
            'cache_size': len(self._cache),
            'last_request_time': self.last_request_time
        }

    def clear_cache(self):
        """Clear response cache"""
        self._cache.clear()

    def reset_performance_counters(self):
        """Reset performance monitoring counters"""
        self.success_count = 0
        self.failure_count = 0
        self._request_times.clear()

    def health_check(self) -> bool:
        """
        Check if the Sleeper API is healthy and accessible.

        Returns:
            True if API is healthy, False otherwise
        """
        try:
            # Simple health check - fetch players endpoint
            response = self.session.get(
                f"{self.base_url}/players/nfl",
                timeout=10
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.warning(f"Health check failed: {e}")
            return False

    def __str__(self) -> str:
        return f"SleeperEnhancedClient(rate_limit={self.max_requests_per_minute}/min)"

    def __repr__(self) -> str:
        return self.__str__()