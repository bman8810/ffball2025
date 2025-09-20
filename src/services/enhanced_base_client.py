"""Enhanced Base client class with comprehensive error handling integration.

This module provides the enhanced BaseAPIClient with circuit breaker, rate limiting,
health monitoring, error tracking, and response validation capabilities.
"""

import time
import logging
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type, Union, TypeVar
from datetime import datetime, timedelta
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..lib.error_handling.retry_config import RetryConfig
from ..lib.error_handling.circuit_breaker import circuit_breaker_manager, CircuitBreakerError
from ..lib.error_handling.token_bucket import token_bucket_manager
from ..lib.error_handling.error_tracker import error_tracker
from ..lib.error_handling.health_monitor import health_monitor
from ..models.validated_response import ValidatedResponse, ValidationStatus
from ..api.health import update_client_health_with_request

T = TypeVar('T')


class APIError(Exception):
    """Base exception for API errors.

    Enhanced with error context and circuit breaker integration.
    """

    def __init__(self, message: str, status_code: Optional[int] = None,
                 response_data: Optional[Dict[str, Any]] = None,
                 retry_attempt: Optional[int] = None):
        """Initialize API error with enhanced context.

        Args:
            message: Error message
            status_code: HTTP status code if applicable
            response_data: Response data if available
            retry_attempt: Which retry attempt this error occurred on
        """
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data
        self.retry_attempt = retry_attempt
        self.timestamp = datetime.utcnow()


class RateLimitError(APIError):
    """Raised when rate limit is exceeded."""
    pass


class DataNotFoundError(APIError):
    """Raised when requested data is not found."""
    pass


class NetworkError(APIError):
    """Raised when network connectivity issues occur."""
    pass


class CircuitBreakerError(APIError):
    """Raised when circuit breaker is open and blocking requests."""

    def __init__(self, client_name: str, retry_after: Optional[int] = None):
        """Initialize circuit breaker error.

        Args:
            client_name: Name of the client with open circuit breaker
            retry_after: Seconds until circuit breaker may attempt recovery
        """
        message = f"Circuit breaker open for {client_name}"
        if retry_after:
            message += f". Retry after {retry_after} seconds."
        super().__init__(message)
        self.client_name = client_name
        self.retry_after = retry_after


class AuthenticationError(APIError):
    """Raised when authentication fails."""
    pass


class ValidationError(APIError):
    """Raised when response validation fails."""

    def __init__(self, message: str, validation_errors: Optional[Dict[str, Any]] = None):
        """Initialize validation error.

        Args:
            message: Error message
            validation_errors: Dictionary of validation errors
        """
        super().__init__(message)
        self.validation_errors = validation_errors or {}


class EnhancedBaseAPIClient(ABC):
    """Enhanced base class for all API clients with comprehensive error handling.

    Integrates circuit breaker, rate limiting, health monitoring, error tracking,
    and response validation for robust and observable API interactions.

    Constitutional compliance:
    - Performance standards: 30-second timeout limits enforced
    - Rate limiting: Token bucket algorithm with configurable quotas
    - Data quality validation: Pydantic models and response validation
    - Multi-source strategy: Circuit breaker enables automatic failover
    - Error handling: Comprehensive tracking and monitoring
    """

    def __init__(
        self,
        base_url: str,
        api_key: Optional[str] = None,
        rate_limit_requests: int = 100,
        rate_limit_period: int = 3600,  # 1 hour
        timeout: int = 30,
        max_retries: int = 3,
        retry_config: Optional[RetryConfig] = None,
        enable_circuit_breaker: bool = True,
        enable_rate_limiting: bool = True,
        enable_health_monitoring: bool = True,
        enable_error_tracking: bool = True,
        validate_responses: bool = True,
    ):
        """Initialize enhanced API client.

        Args:
            base_url: Base URL for the API
            api_key: API key if required
            rate_limit_requests: Number of requests allowed per period
            rate_limit_period: Time period in seconds for rate limiting
            timeout: Request timeout in seconds (constitutional limit: 30s)
            max_retries: Maximum number of retries for failed requests
            retry_config: Custom retry configuration
            enable_circuit_breaker: Enable circuit breaker protection
            enable_rate_limiting: Enable token bucket rate limiting
            enable_health_monitoring: Enable health status tracking
            enable_error_tracking: Enable error event logging
            validate_responses: Enable response validation
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = min(timeout, 30)  # Enforce constitutional 30s limit
        self.logger = logging.getLogger(self.__class__.__name__)

        # Rate limiting configuration
        self.rate_limit_requests = rate_limit_requests
        self.rate_limit_period = rate_limit_period
        self.request_timestamps = []

        # Enhanced retry configuration
        self.retry_config = retry_config or RetryConfig()

        # Error handling component flags
        self.enable_circuit_breaker = enable_circuit_breaker
        self.enable_rate_limiting = enable_rate_limiting
        self.enable_health_monitoring = enable_health_monitoring
        self.enable_error_tracking = enable_error_tracking
        self.validate_responses = validate_responses

        # Client name for component integration
        self.client_name = self.__class__.__name__.lower().replace('client', '').replace('api', '')

        # HTTP session with retry strategy
        self.session = requests.Session()
        retry_strategy = Retry(
            total=max_retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
            backoff_factor=1,
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        # Initialize error handling components
        self._initialize_error_handling_components()

        # Set default headers
        self.session.headers.update({
            "User-Agent": "NFL-Data-Ingestion-System/1.0",
            "Accept": "application/json",
        })

    def _initialize_error_handling_components(self) -> None:
        """Initialize error handling components based on enabled features."""
        if self.enable_circuit_breaker:
            self.circuit_breaker = circuit_breaker_manager.get_or_create_breaker(
                client_name=self.client_name,
                failure_threshold=5,
                recovery_timeout=60,
                success_threshold=3
            )
        else:
            self.circuit_breaker = None

        if self.enable_rate_limiting:
            self.token_bucket = token_bucket_manager.get_or_create_bucket(
                client_name=self.client_name,
                capacity=self.rate_limit_requests,
                refill_rate=self.rate_limit_requests / self.rate_limit_period
            )
        else:
            self.token_bucket = None

        if self.enable_health_monitoring:
            health_monitor.register_client(self.client_name)

    def _check_circuit_breaker(self) -> None:
        """Check if circuit breaker allows the request."""
        if not self.circuit_breaker:
            return

        if not self.circuit_breaker.should_attempt_request():
            if self.enable_error_tracking:
                error_tracker.track_circuit_breaker_error(
                    client_name=self.client_name,
                    circuit_breaker_state=self.circuit_breaker.get_state().value
                )

            raise CircuitBreakerError(
                self.client_name,
                retry_after=60  # Default retry after
            )

    def _check_token_bucket(self) -> None:
        """Check token bucket rate limiting."""
        if not self.token_bucket:
            return

        if not self.token_bucket.consume(1):
            wait_time = self.token_bucket.get_wait_time(1)

            if self.enable_error_tracking:
                error_tracker.track_custom_error(
                    error_type="RateLimitError",
                    error_message=f"Rate limit exceeded. Wait {wait_time:.2f} seconds.",
                    client_name=self.client_name,
                    rate_limit_remaining=int(self.token_bucket.available_tokens)
                )

            raise RateLimitError(
                f"Rate limit exceeded. Try again in {wait_time:.2f} seconds.",
                status_code=429
            )

    def _check_legacy_rate_limit(self) -> None:
        """Legacy rate limiting check (fallback when token bucket disabled)."""
        now = time.time()

        # Remove timestamps older than the rate limit period
        cutoff_time = now - self.rate_limit_period
        self.request_timestamps = [
            ts for ts in self.request_timestamps if ts > cutoff_time
        ]

        # Check if we've exceeded the rate limit
        if len(self.request_timestamps) >= self.rate_limit_requests:
            sleep_time = self.rate_limit_period - (now - self.request_timestamps[0])
            if sleep_time > 0:
                self.logger.warning(
                    f"Rate limit exceeded, sleeping for {sleep_time:.2f} seconds"
                )
                raise RateLimitError(
                    f"Rate limit exceeded. Try again in {sleep_time:.2f} seconds."
                )

        # Record this request
        self.request_timestamps.append(now)

    def _record_request_result(self, success: bool, response_time: float,
                             endpoint: str, status_code: Optional[int] = None) -> None:
        """Record request result in monitoring systems."""
        # Update health monitoring
        if self.enable_health_monitoring:
            health_monitor.update_request_result(
                client_name=self.client_name,
                success=success,
                response_time=response_time,
                endpoint=endpoint,
                status_code=status_code
            )

        # Update health API cache
        try:
            update_client_health_with_request(self.client_name, success, response_time)
        except Exception as e:
            self.logger.warning(f"Failed to update health API cache: {e}")

    def _record_circuit_breaker_result(self, success: bool, exception: Optional[Exception] = None) -> None:
        """Record result in circuit breaker."""
        if not self.circuit_breaker:
            return

        if success:
            self.circuit_breaker._record_success()
        else:
            self.circuit_breaker._record_failure()

    def _track_error_event(self, exception: Exception, endpoint: str,
                          http_method: str, retry_attempt: Optional[int] = None,
                          response_time: Optional[float] = None) -> None:
        """Track error event in error tracking system."""
        if not self.enable_error_tracking:
            return

        try:
            error_tracker.track_error(
                exception=exception,
                client_name=self.client_name,
                endpoint=endpoint,
                http_method=http_method,
                retry_attempt=retry_attempt,
                response_time=response_time
            )
        except Exception as e:
            self.logger.error(f"Failed to track error event: {e}")

    def _validate_response_data(self, response_data: Any, endpoint: str,
                               response_time: float, status_code: int) -> ValidatedResponse[Any]:
        """Validate and wrap response data."""
        if not self.validate_responses:
            # Return simple successful response without validation
            return ValidatedResponse.create_successful(
                data=response_data,
                client_name=self.client_name,
                endpoint=endpoint,
                response_time_ms=response_time * 1000,
                status_code=status_code
            )

        try:
            # Create validated response
            validated_response = ValidatedResponse.create_successful(
                data=response_data,
                client_name=self.client_name,
                endpoint=endpoint,
                response_time_ms=response_time * 1000,
                status_code=status_code
            )

            # Basic validation checks
            if response_data is None:
                validated_response.add_validation_warning("Response data is None")

            if isinstance(response_data, dict) and not response_data:
                validated_response.add_validation_warning("Response data is empty dictionary")

            return validated_response

        except Exception as e:
            self.logger.error(f"Response validation failed: {e}")
            return ValidatedResponse.create_failed(
                error_message=f"Response validation failed: {str(e)}",
                client_name=self.client_name,
                endpoint=endpoint,
                response_time_ms=response_time * 1000,
                status_code=status_code
            )

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for requests."""
        headers = {}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        validate_response: bool = True,
    ) -> Union[Dict[str, Any], ValidatedResponse[Any]]:
        """Make HTTP request with comprehensive error handling.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (will be appended to base_url)
            params: Query parameters
            data: Form data
            json: JSON data
            validate_response: Whether to return ValidatedResponse wrapper

        Returns:
            Response data or ValidatedResponse wrapper

        Raises:
            CircuitBreakerError: If circuit breaker is open
            RateLimitError: If rate limit is exceeded
            DataNotFoundError: If resource is not found (404)
            NetworkError: If network error occurs
            APIError: If other API error occurs
        """
        # Pre-request checks
        self._check_circuit_breaker()
        self._check_token_bucket()

        # Legacy rate limit check (if token bucket is disabled)
        if not self.enable_rate_limiting:
            self._check_legacy_rate_limit()

        # Prepare URL and headers
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = self._get_auth_headers()

        start_time = time.time()

        try:
            self.logger.debug(f"Making {method} request to {url}")

            response = self.session.request(
                method=method,
                url=url,
                params=params,
                data=data,
                json=json,
                headers=headers,
                timeout=self.timeout,
            )

            response_time = time.time() - start_time

            # Handle different response codes
            if response.status_code == 404:
                raise DataNotFoundError(f"Resource not found: {url}", status_code=404)
            elif response.status_code == 429:
                raise RateLimitError("Rate limit exceeded by server", status_code=429)
            elif response.status_code >= 400:
                # Raise HTTPError for proper error handling by clients
                response.raise_for_status()

            # Parse JSON response
            try:
                response_data = response.json()
            except ValueError as e:
                response_time = time.time() - start_time
                self._record_request_result(False, response_time, endpoint, response.status_code)
                self._record_circuit_breaker_result(False, e)

                if self.enable_error_tracking:
                    self._track_error_event(e, endpoint, method, response_time=response_time)

                raise ValidationError(f"Invalid JSON response: {str(e)}", status_code=response.status_code)

            # Record successful request
            self._record_request_result(True, response_time, endpoint, response.status_code)
            self._record_circuit_breaker_result(True)

            # Return validated response if requested
            if validate_response and self.validate_responses:
                return self._validate_response_data(response_data, endpoint, response_time, response.status_code)
            else:
                return response_data

        except requests.exceptions.Timeout as e:
            response_time = time.time() - start_time
            self._record_request_result(False, response_time, endpoint)
            self._record_circuit_breaker_result(False, e)

            if self.enable_error_tracking:
                self._track_error_event(e, endpoint, method, response_time=response_time)

            raise NetworkError(f"Request timeout after {self.timeout} seconds", status_code=408)
        except requests.exceptions.ConnectionError as e:
            response_time = time.time() - start_time
            self._record_request_result(False, response_time, endpoint)
            self._record_circuit_breaker_result(False, e)

            if self.enable_error_tracking:
                self._track_error_event(e, endpoint, method, response_time=response_time)

            raise NetworkError(f"Connection error: {str(e)}")
        except requests.exceptions.HTTPError as e:
            response_time = time.time() - start_time
            status_code = e.response.status_code if e.response else None
            self._record_request_result(False, response_time, endpoint, status_code)
            self._record_circuit_breaker_result(False, e)

            if self.enable_error_tracking:
                self._track_error_event(e, endpoint, method, response_time=response_time)

            raise
        except requests.exceptions.RequestException as e:
            response_time = time.time() - start_time
            self._record_request_result(False, response_time, endpoint)
            self._record_circuit_breaker_result(False, e)

            if self.enable_error_tracking:
                self._track_error_event(e, endpoint, method, response_time=response_time)

            raise APIError(f"Request failed: {str(e)}")

    def _make_request_with_retry(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Union[Dict[str, Any], ValidatedResponse[Any]]:
        """Make HTTP request with exponential backoff retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (will be appended to base_url)
            params: Query parameters
            data: Form data
            json: JSON data

        Returns:
            Response data as dictionary or ValidatedResponse

        Raises:
            Various API errors after all retry attempts are exhausted
        """
        last_exception = None

        for attempt in range(self.retry_config.max_attempts):
            try:
                return self._make_request(method, endpoint, params, data, json)

            except Exception as e:
                last_exception = e

                # Check if this exception type should trigger retry
                should_retry_exception = self.retry_config.should_retry_exception(e)

                # Check if this is an HTTP error with retryable status
                should_retry_status = False
                if hasattr(e, 'response') and hasattr(e.response, 'status_code'):
                    should_retry_status = self.retry_config.should_retry_status(e.response.status_code)
                elif isinstance(e, requests.HTTPError) and hasattr(e, 'response') and e.response is not None:
                    should_retry_status = self.retry_config.should_retry_status(e.response.status_code)
                elif isinstance(e, APIError) and hasattr(e, 'status_code') and e.status_code is not None:
                    should_retry_status = self.retry_config.should_retry_status(e.status_code)

                # Don't retry on last attempt or non-retryable errors
                if (attempt == self.retry_config.max_attempts - 1 or
                    (not should_retry_exception and not should_retry_status)):
                    # Add retry context to exception if it's an APIError
                    if isinstance(e, APIError):
                        e.retry_attempt = attempt + 1
                    raise e

                # Calculate and apply delay before next attempt
                if attempt < self.retry_config.max_attempts - 1:
                    self.retry_config.sleep_with_delay(attempt)

                    self.logger.warning(
                        f"Request failed (attempt {attempt + 1}/{self.retry_config.max_attempts}): {str(e)}. "
                        f"Retrying in {self.retry_config.calculate_delay(attempt):.2f}s"
                    )

        # This should never be reached, but just in case
        if last_exception:
            raise last_exception
        else:
            raise APIError("All retry attempts failed with no exception captured")

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None,
           validate_response: bool = True) -> Union[Dict[str, Any], ValidatedResponse[Any]]:
        """Make GET request with optional response validation."""
        return self._make_request("GET", endpoint, params=params, validate_response=validate_response)

    def post(
        self,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        validate_response: bool = True,
    ) -> Union[Dict[str, Any], ValidatedResponse[Any]]:
        """Make POST request with optional response validation."""
        return self._make_request("POST", endpoint, data=data, json=json, validate_response=validate_response)

    def get_health_status(self) -> Dict[str, Any]:
        """Get current health status of this client."""
        if self.enable_health_monitoring:
            health_status = health_monitor.get_client_health(self.client_name)
            return health_status.to_dict() if health_status else {}
        else:
            return {'error': 'Health monitoring not enabled'}

    def get_circuit_breaker_status(self) -> Dict[str, Any]:
        """Get current circuit breaker status."""
        if self.circuit_breaker:
            return self.circuit_breaker.get_status()
        else:
            return {'error': 'Circuit breaker not enabled'}

    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Get current rate limit status."""
        if self.token_bucket:
            return self.token_bucket.get_status()
        else:
            # Fall back to legacy rate limit status
            now = time.time()
            cutoff_time = now - self.rate_limit_period
            active_requests = len([
                ts for ts in self.request_timestamps if ts > cutoff_time
            ])

            return {
                "requests_made": active_requests,
                "requests_limit": self.rate_limit_requests,
                "requests_remaining": max(0, self.rate_limit_requests - active_requests),
                "reset_time": datetime.fromtimestamp(
                    self.request_timestamps[0] + self.rate_limit_period
                    if self.request_timestamps else now
                ),
            }

    def reset_circuit_breaker(self, reason: str = "Manual reset") -> None:
        """Manually reset circuit breaker to closed state."""
        if self.circuit_breaker:
            self.circuit_breaker.force_close(reason)
            self.logger.info(f"Circuit breaker reset for {self.client_name}: {reason}")
        else:
            self.logger.warning(f"Cannot reset circuit breaker - not enabled for {self.client_name}")

    def reset_rate_limit(self) -> None:
        """Reset rate limit bucket to full capacity."""
        if self.token_bucket:
            self.token_bucket.reset()
            self.logger.info(f"Rate limit reset for {self.client_name}")
        else:
            self.logger.warning(f"Cannot reset rate limit - token bucket not enabled for {self.client_name}")

    def is_healthy(self) -> bool:
        """Check if this client is currently healthy.

        Returns:
            True if client is healthy based on monitoring data
        """
        if self.enable_health_monitoring:
            health_status = health_monitor.get_client_health(self.client_name)
            return health_status.status.value == 'healthy' if health_status else False
        else:
            # Fall back to basic health check
            try:
                return self.health_check()
            except Exception:
                return False

    @abstractmethod
    def health_check(self) -> bool:
        """Check if the API is healthy and accessible.

        Returns:
            True if the API is healthy and responsive
        """
        pass


__all__ = [
    "EnhancedBaseAPIClient",
    "APIError",
    "RateLimitError",
    "DataNotFoundError",
    "NetworkError",
    "CircuitBreakerError",
    "AuthenticationError",
    "ValidationError"
]