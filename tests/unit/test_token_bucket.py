"""Unit tests for TokenBucket rate limiting algorithm.

Tests the core token bucket implementation including:
- Token consumption and refill logic
- Thread safety
- Rate limiting enforcement
- Edge cases and error conditions
"""

import pytest
import time
import threading
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from src.lib.error_handling.token_bucket import TokenBucket, TokenBucketManager, token_bucket_manager


class TestTokenBucket:
    """Test cases for TokenBucket class."""

    def test_initialization(self):
        """Test TokenBucket initialization with valid parameters."""
        bucket = TokenBucket(
            client_name="test_client",
            capacity=100,
            refill_rate=10.0
        )

        assert bucket.client_name == "test_client"
        assert bucket.capacity == 100
        assert bucket.tokens == 100  # Should start full
        assert bucket.refill_rate == 10.0
        assert bucket.last_refill is not None

    def test_initialization_invalid_parameters(self):
        """Test TokenBucket initialization with invalid parameters."""
        # Test zero capacity
        with pytest.raises(ValueError, match="Capacity must be positive"):
            TokenBucket("test", capacity=0, refill_rate=1.0)

        # Test negative capacity
        with pytest.raises(ValueError, match="Capacity must be positive"):
            TokenBucket("test", capacity=-1, refill_rate=1.0)

        # Test zero refill rate
        with pytest.raises(ValueError, match="Refill rate must be positive"):
            TokenBucket("test", capacity=100, refill_rate=0.0)

        # Test negative refill rate
        with pytest.raises(ValueError, match="Refill rate must be positive"):
            TokenBucket("test", capacity=100, refill_rate=-1.0)

    def test_can_consume_sufficient_tokens(self):
        """Test can_consume when sufficient tokens are available."""
        bucket = TokenBucket("test", capacity=100, refill_rate=1.0)

        # Should be able to consume less than capacity
        assert bucket.can_consume(50) is True
        assert bucket.can_consume(100) is True

        # Should not be able to consume more than capacity
        assert bucket.can_consume(101) is False

    def test_consume_tokens_success(self):
        """Test successful token consumption."""
        bucket = TokenBucket("test", capacity=100, refill_rate=1.0)

        # Consume some tokens
        result = bucket.consume(30)
        assert result is True
        assert bucket.tokens == 70

        # Consume more tokens
        result = bucket.consume(20)
        assert result is True
        assert bucket.tokens == 50

    def test_consume_tokens_insufficient(self):
        """Test token consumption when insufficient tokens available."""
        bucket = TokenBucket("test", capacity=10, refill_rate=1.0)

        # Try to consume more than available
        result = bucket.consume(15)
        assert result is False
        assert bucket.tokens == 10  # Should remain unchanged

        # Consume all available tokens
        result = bucket.consume(10)
        assert result is True
        assert bucket.tokens == 0

        # Try to consume when empty
        result = bucket.consume(1)
        assert result is False
        assert bucket.tokens == 0

    def test_refill_logic(self):
        """Test token refill logic over time."""
        bucket = TokenBucket("test", capacity=100, refill_rate=10.0)  # 10 tokens per second

        # Consume some tokens
        bucket.consume(50)
        assert bucket.tokens == 50

        # Mock time passage of 2 seconds
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 2.0):
            bucket._refill()

        # Should refill 20 tokens (10 tokens/sec * 2 sec)
        assert bucket.tokens == 70

    def test_refill_does_not_exceed_capacity(self):
        """Test that refill doesn't exceed bucket capacity."""
        bucket = TokenBucket("test", capacity=100, refill_rate=50.0)  # High refill rate

        # Start with partial tokens
        bucket.tokens = 80

        # Mock time passage of 1 second (would add 50 tokens)
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 1.0):
            bucket._refill()

        # Should be capped at capacity
        assert bucket.tokens == 100

    def test_get_status(self):
        """Test get_status method returns correct information."""
        bucket = TokenBucket("test", capacity=100, refill_rate=5.0)
        bucket.consume(30)

        status = bucket.get_status()

        assert status['capacity'] == 100
        assert status['tokens_available'] == 70
        assert status['refill_rate'] == 5.0
        assert status['can_make_request'] is True
        assert 'time_to_next_token' in status
        assert 'usage_percentage' in status

    def test_time_to_next_token(self):
        """Test time_to_next_token calculation."""
        bucket = TokenBucket("test", capacity=100, refill_rate=2.0)  # 2 tokens per second

        # Consume all tokens
        bucket.consume(100)
        assert bucket.tokens == 0

        time_to_next = bucket.time_to_next_token()
        # Should be 0.5 seconds (1 token / 2 tokens per second)
        assert abs(time_to_next - 0.5) < 0.01

    def test_reset(self):
        """Test bucket reset functionality."""
        bucket = TokenBucket("test", capacity=100, refill_rate=1.0)

        # Consume some tokens and track usage
        bucket.consume(50)
        bucket.requests_made = 10
        bucket.tokens_consumed_total = 50

        assert bucket.tokens == 50
        assert bucket.requests_made == 10
        assert bucket.tokens_consumed_total == 50

        # Reset bucket
        bucket.reset()

        assert bucket.tokens == 100  # Back to full capacity
        assert bucket.requests_made == 0
        assert bucket.tokens_consumed_total == 0

    def test_get_usage_stats(self):
        """Test usage statistics collection."""
        bucket = TokenBucket("test", capacity=100, refill_rate=1.0)

        # Simulate some usage
        bucket.consume(10)
        bucket.consume(20)
        bucket.consume(5)

        stats = bucket.get_usage_stats()

        assert stats['tokens_consumed_total'] == 35
        assert stats['requests_made_total'] == 3
        assert stats['average_tokens_per_request'] == 35 / 3
        assert stats['capacity'] == 100
        assert stats['current_tokens'] == 65

    def test_thread_safety(self):
        """Test thread safety of token bucket operations."""
        bucket = TokenBucket("test", capacity=1000, refill_rate=1.0)
        results = []
        errors = []

        def consume_tokens(thread_id, num_requests=50):
            """Worker function for thread safety test."""
            try:
                thread_results = []
                for i in range(num_requests):
                    result = bucket.consume(1)
                    thread_results.append(result)
                    time.sleep(0.001)  # Small delay to increase contention
                results.append((thread_id, thread_results))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads
        threads = []
        num_threads = 5
        requests_per_thread = 50

        for i in range(num_threads):
            thread = threading.Thread(target=consume_tokens, args=(i, requests_per_thread))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Count total successful consumptions
        total_successes = sum(sum(thread_results) for _, thread_results in results)

        # Verify total tokens consumed doesn't exceed what was available
        tokens_consumed = bucket.tokens_consumed_total
        assert tokens_consumed == total_successes
        assert tokens_consumed <= 1000  # Can't consume more than initial capacity

    def test_edge_case_zero_tokens_remaining(self):
        """Test edge case when exactly zero tokens remain."""
        bucket = TokenBucket("test", capacity=10, refill_rate=1.0)

        # Consume exactly all tokens
        result = bucket.consume(10)
        assert result is True
        assert bucket.tokens == 0

        # Should not be able to consume any more
        assert bucket.can_consume(1) is False
        assert bucket.consume(1) is False

    def test_fractional_tokens(self):
        """Test handling of fractional token amounts."""
        bucket = TokenBucket("test", capacity=100, refill_rate=0.5)  # 0.5 tokens per second

        # Mock time passage to get fractional refill
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 3.0):
            bucket._refill()
            # Should add 1.5 tokens (0.5 * 3)

        # Consume tokens to test fractional amounts
        bucket.consume(50)

        # Tokens should be handled as float
        assert isinstance(bucket.tokens, float)
        assert bucket.tokens > 50  # Should have some fractional amount > 50


class TestTokenBucketManager:
    """Test cases for TokenBucketManager class."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Clear any existing buckets
        token_bucket_manager.buckets.clear()

    def test_create_bucket(self):
        """Test creating a new token bucket."""
        bucket = token_bucket_manager.create_bucket(
            client_name="test_client",
            capacity=100,
            refill_rate=5.0
        )

        assert bucket is not None
        assert bucket.client_name == "test_client"
        assert bucket.capacity == 100
        assert bucket.refill_rate == 5.0

        # Should be retrievable
        retrieved = token_bucket_manager.get_bucket("test_client")
        assert retrieved is bucket

    def test_create_duplicate_bucket(self):
        """Test creating bucket with duplicate client name."""
        # Create first bucket
        bucket1 = token_bucket_manager.create_bucket("test_client", 100, 5.0)

        # Creating duplicate should return existing bucket
        bucket2 = token_bucket_manager.create_bucket("test_client", 200, 10.0)

        assert bucket1 is bucket2
        assert bucket1.capacity == 100  # Should keep original settings

    def test_get_nonexistent_bucket(self):
        """Test getting bucket that doesn't exist."""
        bucket = token_bucket_manager.get_bucket("nonexistent_client")
        assert bucket is None

    def test_remove_bucket(self):
        """Test removing a bucket."""
        # Create bucket
        token_bucket_manager.create_bucket("test_client", 100, 5.0)
        assert token_bucket_manager.get_bucket("test_client") is not None

        # Remove bucket
        removed = token_bucket_manager.remove_bucket("test_client")
        assert removed is True

        # Should no longer exist
        assert token_bucket_manager.get_bucket("test_client") is None

        # Removing non-existent bucket should return False
        removed = token_bucket_manager.remove_bucket("test_client")
        assert removed is False

    def test_list_buckets(self):
        """Test listing all buckets."""
        # Start with empty list
        buckets = token_bucket_manager.list_buckets()
        assert len(buckets) == 0

        # Create some buckets
        token_bucket_manager.create_bucket("client1", 100, 5.0)
        token_bucket_manager.create_bucket("client2", 200, 10.0)

        buckets = token_bucket_manager.list_buckets()
        assert len(buckets) == 2
        assert "client1" in buckets
        assert "client2" in buckets

    def test_get_all_status(self):
        """Test getting status of all buckets."""
        # Create test buckets
        token_bucket_manager.create_bucket("client1", 100, 5.0)
        token_bucket_manager.create_bucket("client2", 200, 10.0)

        # Consume some tokens
        bucket1 = token_bucket_manager.get_bucket("client1")
        bucket1.consume(30)

        all_status = token_bucket_manager.get_all_status()

        assert len(all_status) == 2
        assert "client1" in all_status
        assert "client2" in all_status

        # Check client1 status
        client1_status = all_status["client1"]
        assert client1_status['capacity'] == 100
        assert client1_status['tokens_available'] == 70

        # Check client2 status
        client2_status = all_status["client2"]
        assert client2_status['capacity'] == 200
        assert client2_status['tokens_available'] == 200  # Unchanged

    def test_reset_all_buckets(self):
        """Test resetting all buckets."""
        # Create and modify buckets
        token_bucket_manager.create_bucket("client1", 100, 5.0)
        token_bucket_manager.create_bucket("client2", 200, 10.0)

        bucket1 = token_bucket_manager.get_bucket("client1")
        bucket2 = token_bucket_manager.get_bucket("client2")

        bucket1.consume(50)
        bucket2.consume(100)

        assert bucket1.tokens == 50
        assert bucket2.tokens == 100

        # Reset all
        token_bucket_manager.reset_all()

        assert bucket1.tokens == 100  # Reset to capacity
        assert bucket2.tokens == 200  # Reset to capacity

    def test_manager_thread_safety(self):
        """Test thread safety of bucket manager operations."""
        results = []
        errors = []

        def create_and_use_bucket(thread_id):
            """Worker function for thread safety test."""
            try:
                client_name = f"client_{thread_id}"
                bucket = token_bucket_manager.create_bucket(client_name, 100, 1.0)

                # Use the bucket
                successes = 0
                for _ in range(10):
                    if bucket.consume(1):
                        successes += 1

                results.append((thread_id, successes))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads
        threads = []
        num_threads = 10

        for i in range(num_threads):
            thread = threading.Thread(target=create_and_use_bucket, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Verify all threads completed successfully
        assert len(results) == num_threads

        # Verify all buckets were created
        buckets = token_bucket_manager.list_buckets()
        assert len(buckets) == num_threads


class TestTokenBucketIntegration:
    """Integration tests for token bucket with realistic scenarios."""

    def test_api_rate_limiting_scenario(self):
        """Test realistic API rate limiting scenario."""
        # Create bucket for API with 100 requests per hour limit
        requests_per_hour = 100
        refill_rate = requests_per_hour / 3600  # Convert to per second

        bucket = TokenBucket(
            client_name="api_client",
            capacity=requests_per_hour,
            refill_rate=refill_rate
        )

        # Simulate burst of requests
        successful_requests = 0
        for i in range(150):  # Try to make more requests than allowed
            if bucket.consume(1):
                successful_requests += 1

        # Should only allow up to capacity
        assert successful_requests == requests_per_hour

        # Simulate waiting and getting more requests
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 3600):  # Wait 1 hour
            bucket._refill()

        # Should be able to make more requests after refill
        additional_requests = 0
        for i in range(50):
            if bucket.consume(1):
                additional_requests += 1

        assert additional_requests == 50  # All should succeed

    def test_gradual_consumption_with_refill(self):
        """Test gradual token consumption with periodic refill."""
        bucket = TokenBucket("test", capacity=10, refill_rate=1.0)  # 1 token per second

        # Consume some tokens
        assert bucket.consume(5) is True
        assert bucket.tokens == 5

        # Wait 2 seconds and refill
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 2.0):
            bucket._refill()

        # Should have 7 tokens (5 remaining + 2 refilled)
        assert bucket.tokens == 7

        # Consume more
        assert bucket.consume(7) is True
        assert bucket.tokens == 0

        # Should not be able to consume more
        assert bucket.consume(1) is False

    def test_constitutional_compliance_monitoring(self):
        """Test integration with constitutional compliance requirements."""
        # Create bucket for Odds API (500 requests per month limit)
        requests_per_month = 500
        refill_rate = requests_per_month / (30 * 24 * 3600)  # Convert to per second

        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=requests_per_month,
            refill_rate=refill_rate
        )

        # Simulate heavy usage
        bucket.consume(450)  # Use 90% of quota

        status = bucket.get_status()
        usage_percentage = status['usage_percentage']

        # Should trigger warning threshold (>80% usage)
        assert usage_percentage > 80

        # Should be able to get constitutional compliance status
        assert status['can_make_request'] is True
        assert status['tokens_available'] == 50

        # Verify we can monitor quota health
        quota_healthy = status['tokens_available'] / status['capacity'] > 0.1
        assert quota_healthy is False  # Should be below 10% threshold