"""Base client class with common functionality for all API clients."""

import time
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type, Union
from datetime import datetime, timedelta
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ..lib.error_handling.retry_config import RetryConfig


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


class BaseAPIClient(ABC):
    """Base class for all API clients with common functionality."""

    def __init__(
        self,
        base_url: str,
        api_key: Optional[str] = None,
        rate_limit_requests: int = 100,
        rate_limit_period: int = 3600,  # 1 hour
        timeout: int = 30,
        max_retries: int = 3,
        retry_config: Optional[RetryConfig] = None,
    ):
        """Initialize base API client.

        Args:
            base_url: Base URL for the API
            api_key: API key if required
            rate_limit_requests: Number of requests allowed per period
            rate_limit_period: Time period in seconds for rate limiting
            timeout: Request timeout in seconds
            max_retries: Maximum number of retries for failed requests
            retry_config: Custom retry configuration (defaults to RetryConfig())
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        self.logger = logging.getLogger(self.__class__.__name__)

        # Rate limiting
        self.rate_limit_requests = rate_limit_requests
        self.rate_limit_period = rate_limit_period
        self.request_timestamps = []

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

        # Enhanced retry configuration
        self.retry_config = retry_config or RetryConfig()

        # Set default headers
        self.session.headers.update({
            "User-Agent": "NFL-Data-Ingestion-System/1.0",
            "Accept": "application/json",
        })

    def _check_rate_limit(self) -> None:
        """Check if we're within rate limits."""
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
    ) -> Dict[str, Any]:
        """Make HTTP request with rate limiting and error handling.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (will be appended to base_url)
            params: Query parameters
            data: Form data
            json: JSON data

        Returns:
            Response data as dictionary

        Raises:
            RateLimitError: If rate limit is exceeded
            DataNotFoundError: If resource is not found (404)
            NetworkError: If network error occurs
            APIError: If other API error occurs
        """
        # Check rate limits
        self._check_rate_limit()

        # Prepare URL and headers
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = self._get_auth_headers()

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
                return response.json()
            except ValueError as e:
                # Re-raise JSON parsing errors for proper handling by clients
                raise

        except requests.exceptions.Timeout:
            raise NetworkError(f"Request timeout after {self.timeout} seconds")
        except requests.exceptions.ConnectionError as e:
            # Re-raise connection errors as-is for proper handling by clients
            raise
        except requests.exceptions.HTTPError as e:
            # Re-raise HTTP errors as-is for proper handling by clients
            raise
        except requests.exceptions.RequestException as e:
            raise APIError(f"Request failed: {str(e)}")

    def _make_request_with_retry(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make HTTP request with exponential backoff retry logic.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (will be appended to base_url)
            params: Query parameters
            data: Form data
            json: JSON data

        Returns:
            Response data as dictionary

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

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Make GET request."""
        return self._make_request("GET", endpoint, params=params)

    def post(
        self,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make POST request."""
        return self._make_request("POST", endpoint, data=data, json=json)

    @abstractmethod
    def health_check(self) -> bool:
        """Check if the API is healthy and accessible."""
        pass

    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Get current rate limit status."""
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


__all__ = [
    "BaseAPIClient",
    "APIError",
    "RateLimitError",
    "DataNotFoundError",
    "NetworkError",
    "CircuitBreakerError",
    "AuthenticationError",
    "ValidationError"
]