"""Token Bucket State model for API rate limiting.

This module defines the Pydantic model for tracking token bucket state
for rate limiting API clients, ensuring constitutional compliance with quota management.
"""

from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional, Dict, Any
import time


class TokenBucketState(BaseModel):
    """Token bucket state for rate limiting API clients.

    Implements a token bucket algorithm for rate limiting to ensure
    API quota compliance and prevent rate limit violations.

    Constitutional compliance:
    - Rate limiting: enforces 500/month limit for Odds API
    - Performance standards: prevents throttling that could exceed timeout limits
    - Data quality validation with Pydantic
    """

    client_name: str = Field(..., description="Name of the API client")
    capacity: int = Field(..., ge=1, description="Maximum number of tokens in bucket")
    tokens: float = Field(..., ge=0, description="Current number of tokens available")
    refill_rate: float = Field(..., gt=0, description="Tokens added per second")
    last_refill: datetime = Field(default_factory=datetime.utcnow, description="Last refill timestamp")
    tokens_consumed: int = Field(default=0, ge=0, description="Total tokens consumed")
    requests_made: int = Field(default=0, ge=0, description="Total requests made")

    @validator('tokens')
    def tokens_cannot_exceed_capacity(cls, v, values):
        """Validate that tokens don't exceed bucket capacity."""
        if 'capacity' in values and v > values['capacity']:
            raise ValueError(f'tokens ({v}) cannot exceed capacity ({values["capacity"]})')
        return v

    def can_consume(self, tokens_needed: int = 1) -> bool:
        """Check if requested tokens can be consumed.

        Args:
            tokens_needed: Number of tokens to check for availability

        Returns:
            True if tokens are available, False otherwise
        """
        self._refill_bucket()
        return self.tokens >= tokens_needed

    def consume(self, tokens_needed: int = 1) -> bool:
        """Attempt to consume tokens from the bucket.

        Args:
            tokens_needed: Number of tokens to consume

        Returns:
            True if tokens were successfully consumed, False if insufficient
        """
        if not self.can_consume(tokens_needed):
            return False

        self.tokens -= tokens_needed
        self.tokens_consumed += tokens_needed
        self.requests_made += 1
        return True

    def _refill_bucket(self) -> None:
        """Refill the bucket based on elapsed time and refill rate."""
        now = datetime.utcnow()
        elapsed_seconds = (now - self.last_refill).total_seconds()

        if elapsed_seconds > 0:
            tokens_to_add = elapsed_seconds * self.refill_rate
            self.tokens = min(self.capacity, self.tokens + tokens_to_add)
            self.last_refill = now

    def get_wait_time(self, tokens_needed: int = 1) -> float:
        """Calculate wait time until requested tokens are available.

        Args:
            tokens_needed: Number of tokens needed

        Returns:
            Wait time in seconds (0 if tokens are immediately available)
        """
        self._refill_bucket()

        if self.tokens >= tokens_needed:
            return 0.0

        tokens_needed_to_wait = tokens_needed - self.tokens
        return tokens_needed_to_wait / self.refill_rate

    def get_refill_time_for_capacity(self) -> float:
        """Calculate time to completely refill bucket from empty.

        Returns:
            Time in seconds to refill bucket to capacity
        """
        return self.capacity / self.refill_rate

    def reset(self) -> None:
        """Reset bucket to full capacity."""
        self.tokens = float(self.capacity)
        self.last_refill = datetime.utcnow()

    def get_usage_percentage(self) -> float:
        """Get current usage as percentage of capacity.

        Returns:
            Usage percentage (0.0 to 100.0)
        """
        self._refill_bucket()
        usage = (self.capacity - self.tokens) / self.capacity
        return min(100.0, max(0.0, usage * 100.0))

    def get_state_dict(self) -> Dict[str, Any]:
        """Get token bucket state as dictionary for API responses.

        Returns:
            Dict containing all state information
        """
        self._refill_bucket()
        return {
            'client_name': self.client_name,
            'capacity': self.capacity,
            'tokens_available': round(self.tokens, 2),
            'refill_rate': self.refill_rate,
            'last_refill': self.last_refill.isoformat(),
            'tokens_consumed': self.tokens_consumed,
            'requests_made': self.requests_made,
            'usage_percentage': round(self.get_usage_percentage(), 2),
            'can_make_request': self.can_consume(1),
            'time_to_next_token': round(self.get_wait_time(1), 2)
        }

    def to_dagster_metadata(self) -> Dict[str, Any]:
        """Convert to Dagster asset metadata format.

        Returns:
            Dict suitable for Dagster asset metadata
        """
        self._refill_bucket()
        return {
            "rate_limit_capacity": self.capacity,
            "tokens_available": round(self.tokens, 2),
            "refill_rate_per_second": self.refill_rate,
            "tokens_consumed_total": self.tokens_consumed,
            "requests_made_total": self.requests_made,
            "usage_percentage": round(self.get_usage_percentage(), 2),
            "can_make_request": self.can_consume(1)
        }

    @classmethod
    def for_odds_api(cls, client_name: str = "odds_api_client") -> 'TokenBucketState':
        """Create token bucket for The Odds API (500 requests/month limit).

        Args:
            client_name: Name of the client

        Returns:
            TokenBucketState configured for Odds API limits
        """
        # 500 requests per month = ~0.000192 requests per second
        # Use a capacity of 10 to allow bursts, refill slowly
        return cls(
            client_name=client_name,
            capacity=10,
            tokens=10.0,
            refill_rate=0.000192,  # ~500 requests per month
        )

    @classmethod
    def for_sleeper_api(cls, client_name: str = "sleeper_api_client") -> 'TokenBucketState':
        """Create token bucket for Sleeper API (more generous limits).

        Args:
            client_name: Name of the client

        Returns:
            TokenBucketState configured for Sleeper API limits
        """
        # Assume ~1000 requests per hour limit = ~0.278 requests per second
        return cls(
            client_name=client_name,
            capacity=50,
            tokens=50.0,
            refill_rate=0.278,
        )

    @classmethod
    def for_nfl_data(cls, client_name: str = "nfl_data_client") -> 'TokenBucketState':
        """Create token bucket for NFL Data Python (local caching, generous limits).

        Args:
            client_name: Name of the client

        Returns:
            TokenBucketState configured for NFL Data limits
        """
        # Local caching means fewer actual requests, allow higher burst
        return cls(
            client_name=client_name,
            capacity=100,
            tokens=100.0,
            refill_rate=1.0,  # 1 token per second
        )

    class Config:
        """Pydantic configuration."""
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
            float: lambda v: round(v, 4)
        }