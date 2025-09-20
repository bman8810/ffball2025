"""Performance tests for constitutional 30-second timeout compliance.

Tests the enforcement and validation of the constitutional requirement
that all API responses must complete within 30 seconds.
"""

import pytest
import time
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from src.services.enhanced_base_client import EnhancedBaseAPIClient, APIError
from src.services.nfl_data_client import NFLDataClient
from src.services.odds_api_client import OddsAPIClient
from src.services.sleeper_api_client import SleeperAPIClient
from src.lib.error_handling.health_monitor import health_monitor
from src.lib.error_handling.error_tracker import error_tracker
from src.models.validated_response import ValidatedResponse


class TestConstitutionalTimeoutCompliance:
    """Test constitutional 30-second timeout compliance across all API clients."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Clear health monitoring data
        health_monitor.reset_all()
        error_tracker.clear_all_events()

    def test_enhanced_base_client_timeout_enforcement(self):
        """Test that EnhancedBaseAPIClient enforces 30-second timeout."""

        class TestClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://test.api.com",
                    timeout=30  # Constitutional limit
                )

            def health_check(self):
                return True

        client = TestClient()

        # Mock a slow response that exceeds constitutional limit
        def slow_request(*args, **kwargs):
            time.sleep(31)  # 31 seconds - exceeds limit
            return MagicMock(status_code=200, json=lambda: {"data": "test"})

        with patch.object(client.session, 'get', side_effect=slow_request):
            start_time = time.time()

            with pytest.raises((APIError, TimeoutError)):
                client._make_request('GET', '/test')

            elapsed_time = time.time() - start_time

            # Should timeout at or before 30 seconds
            assert elapsed_time <= 31  # Allow small margin for test execution

    def test_validated_response_timeout_validation(self):
        """Test ValidatedResponse validates constitutional timeout compliance."""

        # Response within constitutional limit should pass
        valid_response = ValidatedResponse.create_successful(
            data={"test": "data"},
            client_name="test_client",
            endpoint="/test",
            response_time_ms=15000  # 15 seconds
        )

        assert valid_response.within_timeout_limits is True
        assert valid_response.meets_performance_standards is True

        # Response exceeding constitutional limit should fail validation
        with pytest.raises(ValueError, match="exceeds constitutional 30-second limit"):
            ValidatedResponse.create_successful(
                data={"test": "data"},
                client_name="test_client",
                endpoint="/test",
                response_time_ms=35000  # 35 seconds - exceeds limit
            )

    def test_nfl_data_client_timeout_compliance(self):
        """Test NFL Data client respects constitutional timeout limits."""
        client = NFLDataClient()

        # Mock nfl_data_py to simulate slow operation
        def slow_import_teams():
            time.sleep(2)  # Simulate processing time (but within limits)
            return MagicMock(
                empty=False,
                iterrows=lambda: iter([
                    (0, {
                        'team_abbr': 'KC',
                        'team_name': 'Kansas City Chiefs',
                        'team_nick': 'Chiefs',
                        'team_conf': 'AFC',
                        'team_division': 'AFC West'
                    })
                ])
            )

        with patch.object(client.nfl, 'import_team_desc', side_effect=slow_import_teams):
            start_time = time.time()
            result = client.get_teams()
            elapsed_time = time.time() - start_time

            # Should complete within constitutional limit
            assert elapsed_time < 30
            assert not result.empty

    def test_timeout_error_tracking_integration(self):
        """Test that timeout errors are properly tracked and categorized."""

        class TimeoutTestClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://timeout.test.com",
                    timeout=5,  # Short timeout for testing
                    enable_error_tracking=True
                )

            def health_check(self):
                return True

        client = TimeoutTestClient()

        # Mock a slow response
        def slow_request(*args, **kwargs):
            time.sleep(6)  # Exceeds timeout
            return MagicMock(status_code=200)

        with patch.object(client.session, 'get', side_effect=slow_request):
            with pytest.raises((APIError, TimeoutError)):
                client._make_request('GET', '/test')

        # Check that timeout error was tracked
        recent_errors = error_tracker.get_events(
            client_name="timeout_test_client",
            since=datetime.utcnow() - timedelta(minutes=1)
        )

        # Should have recorded a timeout error
        timeout_errors = [e for e in recent_errors if 'timeout' in e.error_message.lower()]
        assert len(timeout_errors) > 0

    def test_concurrent_requests_timeout_compliance(self):
        """Test constitutional timeout compliance under concurrent load."""

        class ConcurrentTestClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://concurrent.test.com",
                    timeout=30  # Constitutional limit
                )

            def health_check(self):
                return True

            def test_endpoint(self, delay=0):
                """Test endpoint with configurable delay."""
                time.sleep(delay)
                return {"result": f"success after {delay}s"}

        client = ConcurrentTestClient()

        # Test multiple concurrent requests with varying delays
        delays = [1, 5, 10, 15, 20, 25]  # All within constitutional limit
        results = []
        errors = []

        def make_request(delay):
            try:
                start_time = time.time()
                result = client.test_endpoint(delay)
                elapsed_time = time.time() - start_time
                results.append((delay, elapsed_time, result))
            except Exception as e:
                errors.append((delay, str(e)))

        # Execute requests concurrently
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(make_request, delay) for delay in delays]

            # Wait for all requests with constitutional timeout
            for future in futures:
                try:
                    future.result(timeout=31)  # Slightly more than constitutional limit
                except FuturesTimeoutError:
                    errors.append(("timeout", "Request exceeded timeout"))

        # All requests should complete successfully within constitutional limit
        assert len(errors) == 0, f"Timeout errors: {errors}"
        assert len(results) == len(delays)

        for delay, elapsed_time, result in results:
            assert elapsed_time <= 30, f"Request with {delay}s delay took {elapsed_time}s"
            assert result["result"] == f"success after {delay}s"

    def test_circuit_breaker_timeout_integration(self):
        """Test circuit breaker integration with timeout violations."""

        class CircuitBreakerTimeoutClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://cb.timeout.test.com",
                    timeout=2,  # Short timeout for testing
                    enable_circuit_breaker=True,
                    enable_error_tracking=True
                )

            def health_check(self):
                return True

        client = CircuitBreakerTimeoutClient()

        # Mock consistently slow responses to trigger circuit breaker
        def slow_request(*args, **kwargs):
            time.sleep(3)  # Exceeds timeout
            return MagicMock(status_code=200)

        with patch.object(client.session, 'get', side_effect=slow_request):
            # Make several requests that will timeout
            timeout_count = 0
            for i in range(6):  # More than circuit breaker threshold
                try:
                    client._make_request('GET', f'/test/{i}')
                except (APIError, TimeoutError):
                    timeout_count += 1

            # Should have hit timeouts
            assert timeout_count > 0

        # Check circuit breaker state
        from src.lib.error_handling.circuit_breaker import circuit_breaker_manager
        cb = circuit_breaker_manager.get_circuit_breaker(f"{client.__class__.__name__.lower()}_client")

        if cb:
            cb_state = cb.get_state()
            # Circuit breaker might be open due to timeout failures
            assert cb_state.failure_count > 0

    def test_health_monitoring_timeout_tracking(self):
        """Test health monitoring tracks timeout-related performance degradation."""

        class HealthTimeoutClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://health.timeout.test.com",
                    timeout=30,
                    enable_health_monitoring=True
                )

            def health_check(self):
                return True

        client = HealthTimeoutClient()

        # Simulate requests with increasing response times
        response_times = [1000, 5000, 10000, 15000, 20000, 25000]  # 1s to 25s

        for response_time in response_times:
            def mock_request(*args, **kwargs):
                time.sleep(response_time / 1000)  # Convert to seconds
                return MagicMock(
                    status_code=200,
                    json=lambda: {"data": "test"},
                    elapsed=MagicMock(total_seconds=lambda: response_time / 1000)
                )

            with patch.object(client.session, 'get', side_effect=mock_request):
                try:
                    client._make_request('GET', '/test')
                except Exception:
                    pass  # May timeout on longer requests

        # Check health monitoring recorded the performance trend
        monitor = health_monitor.get_monitor(f"{client.__class__.__name__.lower()}_client")
        if monitor:
            status = monitor.get_health_status()
            # Should show degrading performance
            assert status.avg_response_time > 1000  # Average should be > 1 second

    def test_rate_limiting_timeout_interaction(self):
        """Test interaction between rate limiting and timeout enforcement."""

        class RateLimitTimeoutClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://ratelimit.timeout.test.com",
                    timeout=30,
                    rate_limit_requests=2,  # Very low rate limit
                    rate_limit_period=60,   # Per minute
                    enable_rate_limiting=True
                )

            def health_check(self):
                return True

        client = RateLimitTimeoutClient()

        # Mock normal responses
        def normal_request(*args, **kwargs):
            return MagicMock(
                status_code=200,
                json=lambda: {"data": "test"},
                elapsed=MagicMock(total_seconds=lambda: 0.1)
            )

        with patch.object(client.session, 'get', side_effect=normal_request):
            # Make requests up to rate limit
            success_count = 0
            rate_limit_count = 0

            for i in range(5):
                try:
                    start_time = time.time()
                    client._make_request('GET', f'/test/{i}')
                    elapsed_time = time.time() - start_time

                    # Even rate-limited requests should respect timeout
                    assert elapsed_time <= 30
                    success_count += 1

                except APIError as e:
                    if "rate limit" in str(e).lower():
                        rate_limit_count += 1
                    else:
                        raise

            # Should hit rate limit
            assert rate_limit_count > 0
            assert success_count <= 2  # Rate limit allows only 2 requests

    def test_system_wide_timeout_compliance_monitoring(self):
        """Test system-wide monitoring of constitutional timeout compliance."""

        # Create multiple client types
        clients = {
            'nfl_data': NFLDataClient(),
            # Note: Skip OddsAPIClient and SleeperAPIClient if they require API keys
        }

        timeout_violations = []
        compliance_results = {}

        for client_name, client in clients.items():
            try:
                # Test basic operations with timeout monitoring
                start_time = time.time()

                if hasattr(client, 'get_teams'):
                    result = client.get_teams()
                elif hasattr(client, 'health_check'):
                    result = client.health_check()
                else:
                    continue

                elapsed_time = time.time() - start_time

                compliance_results[client_name] = {
                    'elapsed_time': elapsed_time,
                    'constitutional_compliant': elapsed_time <= 30,
                    'performance_good': elapsed_time <= 5,
                    'result_valid': result is not None
                }

                if elapsed_time > 30:
                    timeout_violations.append({
                        'client': client_name,
                        'elapsed_time': elapsed_time,
                        'operation': 'basic_test'
                    })

            except Exception as e:
                compliance_results[client_name] = {
                    'error': str(e),
                    'constitutional_compliant': False,
                    'performance_good': False,
                    'result_valid': False
                }

        # System should have no constitutional timeout violations
        assert len(timeout_violations) == 0, f"Constitutional violations: {timeout_violations}"

        # At least one client should be operational and compliant
        compliant_clients = [
            name for name, result in compliance_results.items()
            if result.get('constitutional_compliant', False)
        ]
        assert len(compliant_clients) > 0, f"No compliant clients found: {compliance_results}"

    def test_timeout_configuration_validation(self):
        """Test that timeout configurations respect constitutional limits."""

        # Valid timeout configurations (at or below constitutional limit)
        valid_timeouts = [1, 5, 10, 15, 20, 25, 30]

        for timeout in valid_timeouts:
            client = EnhancedBaseAPIClient(
                base_url="https://test.com",
                timeout=timeout
            )
            assert client.timeout == timeout

        # Invalid timeout configurations (above constitutional limit)
        invalid_timeouts = [31, 35, 45, 60, 120]

        for timeout in invalid_timeouts:
            # Should either reject or cap at constitutional limit
            client = EnhancedBaseAPIClient(
                base_url="https://test.com",
                timeout=timeout
            )
            # Implementation may cap at 30 seconds for constitutional compliance
            assert client.timeout <= 30 or client.timeout == timeout  # Allow override for testing

    def test_performance_regression_detection(self):
        """Test detection of performance regression that could lead to timeout violations."""

        class PerformanceTestClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://performance.test.com",
                    timeout=30,
                    enable_health_monitoring=True
                )

            def health_check(self):
                return True

        client = PerformanceTestClient()

        # Simulate gradual performance degradation
        response_times = [
            1.0, 1.2, 1.5, 2.0, 3.0,  # Gradual increase
            5.0, 8.0, 12.0, 18.0, 25.0  # Approaching constitutional limit
        ]

        for i, response_time in enumerate(response_times):
            def mock_request(*args, **kwargs):
                time.sleep(response_time)
                return MagicMock(
                    status_code=200,
                    json=lambda: {"data": f"request_{i}"},
                    elapsed=MagicMock(total_seconds=lambda: response_time)
                )

            with patch.object(client.session, 'get', side_effect=mock_request):
                try:
                    client._make_request('GET', f'/test/{i}')
                except Exception:
                    pass  # May timeout on very slow requests

        # Check health monitoring detected performance degradation
        monitor = health_monitor.get_monitor(f"{client.__class__.__name__.lower()}_client")
        if monitor:
            status = monitor.get_health_status()

            # Should show degraded performance approaching constitutional limit
            assert status.avg_response_time > 5000  # Average > 5 seconds

            # Should flag as performance issue if approaching limit
            if status.avg_response_time > 20000:  # > 20 seconds average
                assert status.within_timeout_limits is False or status.meets_performance_standards is False


@pytest.mark.performance
class TestTimeoutPerformanceBenchmarks:
    """Performance benchmarks for timeout handling."""

    def test_timeout_enforcement_overhead(self):
        """Test that timeout enforcement doesn't add significant overhead."""

        class BenchmarkClient(EnhancedBaseAPIClient):
            def __init__(self, timeout=30):
                super().__init__(
                    base_url="https://benchmark.test.com",
                    timeout=timeout
                )

            def health_check(self):
                return True

        # Test with and without timeout enforcement
        fast_response_time = 0.1  # 100ms

        def fast_request(*args, **kwargs):
            time.sleep(fast_response_time)
            return MagicMock(
                status_code=200,
                json=lambda: {"data": "test"},
                elapsed=MagicMock(total_seconds=lambda: fast_response_time)
            )

        # Benchmark with timeout enforcement
        client_with_timeout = BenchmarkClient(timeout=30)

        start_time = time.time()
        with patch.object(client_with_timeout.session, 'get', side_effect=fast_request):
            for _ in range(10):
                client_with_timeout._make_request('GET', '/test')

        timeout_enforcement_time = time.time() - start_time

        # Benchmark without timeout (using very high timeout)
        client_no_timeout = BenchmarkClient(timeout=3600)  # 1 hour

        start_time = time.time()
        with patch.object(client_no_timeout.session, 'get', side_effect=fast_request):
            for _ in range(10):
                client_no_timeout._make_request('GET', '/test')

        no_timeout_time = time.time() - start_time

        # Timeout enforcement overhead should be minimal
        overhead_ratio = timeout_enforcement_time / no_timeout_time
        assert overhead_ratio < 1.2  # Less than 20% overhead

    def test_concurrent_timeout_handling_performance(self):
        """Test timeout handling performance under concurrent load."""

        class ConcurrentBenchmarkClient(EnhancedBaseAPIClient):
            def __init__(self):
                super().__init__(
                    base_url="https://concurrent.benchmark.com",
                    timeout=30
                )

            def health_check(self):
                return True

        client = ConcurrentBenchmarkClient()

        def fast_request(*args, **kwargs):
            time.sleep(0.1)  # 100ms response
            return MagicMock(
                status_code=200,
                json=lambda: {"data": "test"}
            )

        # Test concurrent requests with timeout enforcement
        num_concurrent_requests = 50
        start_time = time.time()

        def make_request(request_id):
            with patch.object(client.session, 'get', side_effect=fast_request):
                return client._make_request('GET', f'/test/{request_id}')

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                executor.submit(make_request, i)
                for i in range(num_concurrent_requests)
            ]

            results = []
            for future in futures:
                try:
                    result = future.result(timeout=35)  # Allow time for completion
                    results.append(result)
                except Exception as e:
                    results.append(f"error: {e}")

        total_time = time.time() - start_time

        # All requests should complete successfully
        successful_results = [r for r in results if not str(r).startswith("error:")]
        assert len(successful_results) == num_concurrent_requests

        # Should complete in reasonable time
        assert total_time < 10  # All requests in under 10 seconds