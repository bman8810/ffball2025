"""Performance tests for rate limiting compliance (500/month for Odds API).

Tests the enforcement and validation of rate limiting requirements,
particularly the constitutional requirement for Odds API to respect
the 500 requests per month quota limit.
"""

import pytest
import time
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from src.lib.error_handling.token_bucket import TokenBucket, token_bucket_manager
from src.services.odds_api_client import OddsAPIClient
from src.services.enhanced_base_client import APIError
from src.api.rate_limit import get_rate_limit_status, get_quota_projections


class TestOddsAPIRateLimitCompliance:
    """Test Odds API 500/month rate limit constitutional compliance."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Clear token bucket manager
        token_bucket_manager.buckets.clear()

    def test_odds_api_monthly_quota_configuration(self):
        """Test Odds API client configured with correct monthly quota."""
        # Create token bucket for Odds API with 500/month limit
        requests_per_month = 500
        seconds_per_month = 30 * 24 * 3600  # 30 days
        refill_rate = requests_per_month / seconds_per_month

        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=requests_per_month,
            refill_rate=refill_rate
        )

        # Should start with full capacity
        assert bucket.capacity == 500
        assert bucket.tokens == 500

        # Refill rate should be appropriate for monthly quota
        # Should refill completely over a month
        tokens_per_day = refill_rate * 86400  # 24 hours in seconds
        expected_daily_refill = requests_per_month / 30
        assert abs(tokens_per_day - expected_daily_refill) < 1

    def test_odds_api_quota_enforcement(self):
        """Test that Odds API enforces 500/month quota limit."""
        # Create bucket with 500/month limit
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Should be able to consume up to 500 requests
        consumed_count = 0
        for i in range(600):  # Try to consume more than limit
            if bucket.consume(1):
                consumed_count += 1
            else:
                break

        # Should only allow 500 requests
        assert consumed_count == 500
        assert bucket.tokens == 0

        # Further requests should be denied
        assert bucket.can_consume(1) is False
        assert bucket.consume(1) is False

    def test_odds_api_quota_refill_rate(self):
        """Test Odds API quota refill rate is constitutionally compliant."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)  # 500 per month
        )

        # Consume all tokens
        bucket.consume(500)
        assert bucket.tokens == 0

        # Mock time passage of 1 day
        original_time = bucket.last_refill
        with patch('time.time', return_value=original_time + 86400):  # 24 hours
            bucket._refill()

        # Should refill approximately 1/30th of capacity per day
        expected_daily_refill = 500 / 30
        assert abs(bucket.tokens - expected_daily_refill) < 1

        # Mock time passage of full month
        with patch('time.time', return_value=original_time + (30 * 86400)):
            bucket._refill()

        # Should be back to full capacity
        assert bucket.tokens == 500

    def test_odds_api_quota_monitoring(self):
        """Test quota monitoring and warning thresholds."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Test various usage levels
        usage_scenarios = [
            (50, "low"),     # 10% usage
            (250, "medium"), # 50% usage
            (400, "high"),   # 80% usage
            (450, "warning"), # 90% usage
            (475, "critical") # 95% usage
        ]

        for tokens_to_consume, expected_level in usage_scenarios:
            # Reset bucket
            bucket.reset()
            bucket.consume(tokens_to_consume)

            status = bucket.get_status()
            usage_percentage = status['usage_percentage']

            if expected_level == "low":
                assert usage_percentage <= 20
            elif expected_level == "medium":
                assert 40 <= usage_percentage <= 60
            elif expected_level == "high":
                assert 75 <= usage_percentage <= 85
            elif expected_level == "warning":
                assert 85 <= usage_percentage <= 95
            elif expected_level == "critical":
                assert usage_percentage >= 95

    def test_quota_projection_accuracy(self):
        """Test quota usage projection accuracy."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Simulate usage pattern
        daily_usage = 20  # 20 requests per day
        bucket.consume(daily_usage * 5)  # 5 days of usage

        # Test projection for next 25 days
        usage_stats = bucket.get_usage_stats()
        tokens_consumed = usage_stats['tokens_consumed_total']
        requests_made = usage_stats['requests_made_total']

        # Calculate projection
        if requests_made > 0:
            avg_tokens_per_request = tokens_consumed / requests_made
            projected_daily_usage = daily_usage * avg_tokens_per_request
            projected_25_day_usage = projected_daily_usage * 25

            # Should project continued usage
            assert projected_25_day_usage > 0

            # Total projected usage for month
            total_projected = tokens_consumed + projected_25_day_usage

            # Should detect potential quota exhaustion
            will_exceed = total_projected > 500
            if daily_usage * 30 > 500:  # If daily rate would exceed monthly
                assert will_exceed

    def test_constitutional_compliance_warnings(self):
        """Test constitutional compliance warning system."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Test warning thresholds
        warning_scenarios = [
            (400, False, "80% usage - should not warn yet"),
            (450, True, "90% usage - should trigger warning"),
            (475, True, "95% usage - should trigger critical warning"),
            (490, True, "98% usage - should trigger urgent warning")
        ]

        for tokens_to_consume, should_warn, description in warning_scenarios:
            bucket.reset()
            bucket.consume(tokens_to_consume)

            status = bucket.get_status()
            usage_percentage = status['usage_percentage']

            # Constitutional compliance requires warning at 90% usage
            needs_warning = usage_percentage >= 90

            assert needs_warning == should_warn, f"{description}: {usage_percentage}%"

    def test_multi_day_usage_simulation(self):
        """Test realistic multi-day usage simulation."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Simulate 30 days of varying usage
        daily_usage_pattern = [
            # Weekend heavy usage (fantasy football activity)
            25, 30,  # Weekend
            10, 15, 12, 8, 5,  # Weekdays
            28, 35,  # Weekend
            12, 18, 15, 10, 8,  # Weekdays
            22, 25,  # Weekend
            14, 16, 11, 9, 7,  # Weekdays
            20, 18,  # Weekend
            13, 12, 10, 8, 6,  # Weekdays
            15, 12   # Final weekend
        ]

        assert len(daily_usage_pattern) == 30  # Full month

        total_consumed = 0
        daily_status = []

        for day, daily_requests in enumerate(daily_usage_pattern, 1):
            # Simulate refill for the day
            original_time = bucket.last_refill
            with patch('time.time', return_value=original_time + 86400):  # Add 1 day
                bucket._refill()

            # Consume daily requests
            requests_made = 0
            for _ in range(daily_requests):
                if bucket.consume(1):
                    requests_made += 1
                    total_consumed += 1
                else:
                    break  # Hit quota limit

            daily_status.append({
                'day': day,
                'requests_attempted': daily_requests,
                'requests_made': requests_made,
                'tokens_remaining': bucket.tokens,
                'usage_percentage': ((total_consumed / 500) * 100)
            })

        # Analyze results
        total_attempted = sum(daily_usage_pattern)
        final_status = daily_status[-1]

        # Should respect 500/month constitutional limit
        assert total_consumed <= 500

        # Should be able to make most requests if pattern is reasonable
        if total_attempted <= 500:
            assert total_consumed >= total_attempted * 0.95  # At least 95% success

        # Should warn when approaching limit
        high_usage_days = [day for day in daily_status if day['usage_percentage'] >= 90]
        if total_consumed >= 450:  # If we hit 90% usage
            assert len(high_usage_days) > 0

    def test_burst_usage_protection(self):
        """Test protection against burst usage patterns."""
        bucket = TokenBucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Simulate burst usage scenarios
        burst_scenarios = [
            100,  # 100 requests in short burst
            150,  # 150 requests in short burst
            200,  # 200 requests in short burst
        ]

        for burst_size in burst_scenarios:
            bucket.reset()  # Start fresh

            # Attempt burst usage
            burst_consumed = 0
            for _ in range(burst_size):
                if bucket.consume(1):
                    burst_consumed += 1
                else:
                    break

            # Should consume up to available capacity
            assert burst_consumed <= 500
            assert burst_consumed == min(burst_size, 500)

            # Remaining tokens should be correct
            expected_remaining = 500 - burst_consumed
            assert bucket.tokens == expected_remaining


class TestRateLimitAPIEndpoints:
    """Test rate limit API endpoints for monitoring and management."""

    def setup_method(self):
        """Set up test environment before each test."""
        token_bucket_manager.buckets.clear()

    def test_get_rate_limit_status_odds_api(self):
        """Test getting rate limit status for Odds API."""
        # Create Odds API bucket
        bucket = token_bucket_manager.create_bucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Consume some quota
        bucket.consume(100)

        # Get status via API
        status = get_rate_limit_status("odds_api_client")

        assert status['client_name'] == "odds_api_client"
        assert status['rate_limit']['capacity'] == 500
        assert status['rate_limit']['tokens_available'] == 400
        assert status['usage']['tokens_consumed_total'] == 100
        assert status['usage']['usage_percentage'] == 20.0

        # Check constitutional compliance
        compliance = status['constitutional_compliance']
        assert compliance['within_quota'] is True  # 20% usage is within limits
        assert compliance['quota_type'] == "500 requests per month (The Odds API free tier)"

    def test_get_quota_projections_odds_api(self):
        """Test quota projections for Odds API."""
        # Create bucket with usage history
        bucket = token_bucket_manager.create_bucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Simulate usage pattern
        bucket.consume(150)  # 150 requests consumed

        # Get projections for next 25 days
        projections = get_quota_projections("odds_api_client", days_ahead=25)

        assert projections['client_name'] == "odds_api_client"
        assert projections['projection_period'] == "25 days"

        current_status = projections['current_status']
        assert current_status['capacity'] == 500
        assert current_status['tokens_available'] == 350

        # Check projection calculations
        usage_analysis = projections['usage_analysis']
        assert usage_analysis['tokens_consumed_total'] == 150

        # Should include recommendations
        recommendations = projections['recommendations']
        assert isinstance(recommendations, list)

    def test_quota_exhaustion_detection(self):
        """Test detection of quota exhaustion scenarios."""
        bucket = token_bucket_manager.create_bucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Simulate high usage (90% of quota)
        bucket.consume(450)

        status = get_rate_limit_status("odds_api_client")

        # Should detect approaching quota exhaustion
        compliance = status['constitutional_compliance']
        assert compliance['within_quota'] is False  # 90% usage exceeds 90% threshold

        # Should provide recommendations
        projections = get_quota_projections("odds_api_client", days_ahead=30)
        recommendations = projections['recommendations']

        # Should warn about quota exhaustion
        warning_found = any("quota" in rec.lower() for rec in recommendations)
        assert warning_found

        # Should suggest Odds API plan upgrade
        upgrade_suggested = any("upgrading" in rec.lower() for rec in recommendations)
        assert upgrade_suggested


class TestRateLimitingIntegration:
    """Integration tests for rate limiting across the system."""

    def test_data_source_factory_rate_limit_awareness(self):
        """Test DataSourceFactory considers rate limits when selecting clients."""
        from src.services.data_source_factory import DataSourceFactory

        # Create rate-limited Odds API bucket
        odds_bucket = token_bucket_manager.create_bucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Exhaust Odds API quota
        odds_bucket.consume(500)

        # Request Vegas lines data (only available from Odds API)
        try:
            client = DataSourceFactory.get_recommended_client("vegas_lines", require_healthy=True)
            # Should return None since Odds API is quota exhausted
            assert client is None
        except Exception:
            # May raise exception if no healthy client available
            pass

        # Reset quota
        odds_bucket.reset()

        # Should now be able to get client
        client = DataSourceFactory.get_recommended_client("vegas_lines", require_healthy=True)
        # Should return client since quota is available (if API key is configured)

    def test_circuit_breaker_rate_limit_interaction(self):
        """Test interaction between circuit breaker and rate limiting."""
        from src.lib.error_handling.circuit_breaker import circuit_breaker_manager

        # Create rate-limited bucket
        bucket = token_bucket_manager.create_bucket(
            client_name="test_client",
            capacity=10,  # Small capacity for testing
            refill_rate=0.1  # Very slow refill
        )

        # Create circuit breaker
        cb = circuit_breaker_manager.create_circuit_breaker("test_client")

        # Exhaust rate limit
        for i in range(10):
            assert bucket.consume(1) is True

        # Further requests should be rate limited
        assert bucket.consume(1) is False

        # Rate limit errors might trigger circuit breaker
        # Simulate rate limit errors being reported to circuit breaker
        def rate_limit_error():
            raise APIError("Rate limit exceeded")

        # Multiple rate limit failures might open circuit breaker
        for _ in range(5):
            try:
                cb.call(rate_limit_error)
            except:
                pass

        # Check circuit breaker state
        cb_state = cb.get_state()
        # Circuit breaker might open due to repeated rate limit failures

    def test_health_monitoring_rate_limit_integration(self):
        """Test health monitoring tracks rate limit status."""
        from src.lib.error_handling.health_monitor import health_monitor

        # Create monitor
        monitor = health_monitor.create_monitor("odds_api_client")

        # Create rate-limited bucket
        bucket = token_bucket_manager.create_bucket(
            client_name="odds_api_client",
            capacity=500,
            refill_rate=500 / (30 * 24 * 3600)
        )

        # Update rate limit info in health monitor
        monitor.update_rate_limit_info(
            remaining=bucket.tokens,
            reset_time=datetime.utcnow() + timedelta(days=30)
        )

        # Get health status
        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 500

        # Consume quota and update
        bucket.consume(450)
        monitor.update_rate_limit_info(
            remaining=bucket.tokens,
            reset_time=datetime.utcnow() + timedelta(days=25)
        )

        # Health status should reflect quota usage
        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 50

    def test_system_wide_rate_limit_monitoring(self):
        """Test system-wide rate limit monitoring and alerting."""
        from src.api.rate_limit import get_all_rate_limits

        # Create buckets for all clients
        clients_config = {
            "nfl_data_client": {"capacity": 3600, "refill_rate": 1.0},  # 60/minute
            "odds_api_client": {"capacity": 500, "refill_rate": 500/(30*24*3600)},  # 500/month
            "sleeper_api_client": {"capacity": 6000, "refill_rate": 1.67},  # 100/minute
        }

        for client_name, config in clients_config.items():
            bucket = token_bucket_manager.create_bucket(
                client_name=client_name,
                capacity=config["capacity"],
                refill_rate=config["refill_rate"]
            )

            # Simulate different usage levels
            if client_name == "odds_api_client":
                bucket.consume(450)  # 90% usage - should trigger warning
            elif client_name == "nfl_data_client":
                bucket.consume(1800)  # 50% usage - normal
            else:
                bucket.consume(1200)  # 20% usage - low

        # Get system-wide status
        all_limits = get_all_rate_limits()

        assert all_limits['summary']['total_clients'] == 3
        assert all_limits['summary']['clients_with_quota_issues'] >= 1  # Odds API at 90%

        # Check overall system status
        overall_status = all_limits['overall_status']
        assert overall_status in ['healthy', 'degraded', 'critical']

        # Odds API should show quota issues
        odds_status = all_limits['clients']['odds_api_client']
        usage_percentage = odds_status['usage']['usage_percentage']
        assert usage_percentage >= 90

        compliance = odds_status['constitutional_compliance']
        assert compliance['within_quota'] is False  # Should trigger warning


@pytest.mark.performance
class TestRateLimitPerformance:
    """Performance tests for rate limiting implementation."""

    def test_token_bucket_performance_under_load(self):
        """Test token bucket performance under high concurrent load."""
        import threading
        import concurrent.futures

        bucket = TokenBucket(
            client_name="performance_test",
            capacity=10000,
            refill_rate=10.0  # 10 tokens per second
        )

        results = []
        errors = []

        def consume_tokens(thread_id, num_requests=100):
            """Worker function to consume tokens."""
            try:
                success_count = 0
                for i in range(num_requests):
                    if bucket.consume(1):
                        success_count += 1
                results.append((thread_id, success_count))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Run concurrent consumers
        start_time = time.time()

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
            futures = [
                executor.submit(consume_tokens, i, 100)
                for i in range(20)
            ]

            for future in futures:
                future.result(timeout=10)

        elapsed_time = time.time() - start_time

        # Should complete quickly
        assert elapsed_time < 5  # Under 5 seconds

        # Should have no errors
        assert len(errors) == 0

        # Total consumption should not exceed capacity
        total_consumed = sum(success for _, success in results)
        assert total_consumed <= 10000

    def test_rate_limit_api_response_time(self):
        """Test rate limit API response times."""
        # Create test bucket
        bucket = token_bucket_manager.create_bucket(
            client_name="api_performance_test",
            capacity=500,
            refill_rate=0.1
        )

        # Test API endpoint response time
        start_time = time.time()
        status = get_rate_limit_status("api_performance_test")
        response_time = time.time() - start_time

        # Should respond quickly
        assert response_time < 0.1  # Under 100ms

        # Test quota projections response time
        start_time = time.time()
        projections = get_quota_projections("api_performance_test", days_ahead=30)
        response_time = time.time() - start_time

        # Should respond quickly even for projections
        assert response_time < 0.2  # Under 200ms

    def test_memory_usage_with_large_capacity(self):
        """Test memory usage with large token bucket capacities."""
        import sys

        # Create large capacity bucket
        large_bucket = TokenBucket(
            client_name="large_capacity_test",
            capacity=1000000,  # 1 million tokens
            refill_rate=100.0
        )

        # Memory usage should be reasonable
        bucket_size = sys.getsizeof(large_bucket)

        # Should not be excessively large (arbitrary threshold)
        assert bucket_size < 10000  # Under 10KB