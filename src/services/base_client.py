"""Base client class with common functionality for all API clients."""

import time
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type
from datetime import datetime, timedelta
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class APIError(Exception):
    """Base exception for API errors."""
    pass


class RateLimitError(APIError):
    """Raised when rate limit is exceeded."""
    pass


class DataNotFoundError(APIError):
    """Raised when requested data is not found."""
    pass


class NetworkError(APIError):
    """Raised when network connectivity issues occur."""
    pass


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
    ):
        """Initialize base API client.

        Args:
            base_url: Base URL for the API
            api_key: API key if required
            rate_limit_requests: Number of requests allowed per period
            rate_limit_period: Time period in seconds for rate limiting
            timeout: Request timeout in seconds
            max_retries: Maximum number of retries for failed requests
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
                raise DataNotFoundError(f"Resource not found: {url}")
            elif response.status_code == 429:
                raise RateLimitError("Rate limit exceeded by server")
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
    "NetworkError"
]