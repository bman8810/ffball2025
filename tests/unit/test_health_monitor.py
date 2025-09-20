"""Unit tests for HealthMonitor calculations and functionality.

Tests the HealthMonitor implementation including:
- Health score calculations
- Success rate tracking
- Response time monitoring
- Client health status management
- Thread safety
"""

import pytest
import time
import threading
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

from src.lib.error_handling.health_monitor import (
    HealthMonitor, health_monitor
)
from src.models.client_health_status import ClientHealthStatus, HealthStatus


class TestHealthMonitor:
    """Test cases for HealthMonitor class."""

    def test_initialization(self):
        """Test HealthMonitor initialization."""
        monitor = HealthMonitor("test_client")

        assert monitor.client_name == "test_client"
        assert monitor.total_requests == 0
        assert monitor.successful_requests == 0
        assert monitor.failed_requests == 0
        assert monitor.total_response_time == 0.0
        assert len(monitor.recent_requests) == 0

    def test_record_success(self):
        """Test recording successful requests."""
        monitor = HealthMonitor("test_client")

        # Record successful requests
        monitor.record_success(100.0)  # 100ms response time
        monitor.record_success(200.0)  # 200ms response time

        assert monitor.total_requests == 2
        assert monitor.successful_requests == 2
        assert monitor.failed_requests == 0
        assert monitor.total_response_time == 300.0
        assert len(monitor.recent_requests) == 2

    def test_record_failure(self):
        """Test recording failed requests."""
        monitor = HealthMonitor("test_client")

        # Record failed requests
        monitor.record_failure(500.0)  # 500ms response time before failure
        monitor.record_failure(1000.0)  # 1000ms response time before failure

        assert monitor.total_requests == 2
        assert monitor.successful_requests == 0
        assert monitor.failed_requests == 2
        assert monitor.total_response_time == 1500.0
        assert len(monitor.recent_requests) == 2

    def test_mixed_success_and_failure(self):
        """Test recording mix of successful and failed requests."""
        monitor = HealthMonitor("test_client")

        # Record mixed requests
        monitor.record_success(100.0)
        monitor.record_failure(200.0)
        monitor.record_success(150.0)
        monitor.record_failure(300.0)
        monitor.record_success(120.0)

        assert monitor.total_requests == 5
        assert monitor.successful_requests == 3
        assert monitor.failed_requests == 2
        assert monitor.total_response_time == 870.0

    def test_success_rate_calculation(self):
        """Test success rate calculation."""
        monitor = HealthMonitor("test_client")

        # No requests - should return 1.0 (100%)
        assert monitor.get_success_rate() == 1.0

        # All successful
        monitor.record_success(100.0)
        monitor.record_success(200.0)
        assert monitor.get_success_rate() == 1.0

        # Mixed requests
        monitor.record_failure(300.0)
        assert monitor.get_success_rate() == 2/3  # 2 successes out of 3

        # All failures
        monitor.record_failure(400.0)
        monitor.record_failure(500.0)
        assert monitor.get_success_rate() == 2/5  # 2 successes out of 5

    def test_average_response_time_calculation(self):
        """Test average response time calculation."""
        monitor = HealthMonitor("test_client")

        # No requests - should return 0.0
        assert monitor.get_avg_response_time() == 0.0

        # Single request
        monitor.record_success(100.0)
        assert monitor.get_avg_response_time() == 100.0

        # Multiple requests
        monitor.record_success(200.0)
        monitor.record_failure(300.0)
        assert monitor.get_avg_response_time() == 200.0  # (100 + 200 + 300) / 3

    def test_health_status_excellent(self):
        """Test health status calculation for excellent health."""
        monitor = HealthMonitor("test_client")

        # Record excellent performance
        for _ in range(10):
            monitor.record_success(50.0)  # Fast responses

        status = monitor.get_health_status()

        assert status.status == HealthStatus.EXCELLENT
        assert status.success_rate == 1.0
        assert status.avg_response_time == 50.0
        assert status.is_performing_well is True

    def test_health_status_good(self):
        """Test health status calculation for good health."""
        monitor = HealthMonitor("test_client")

        # Record good performance (some failures, reasonable response times)
        for _ in range(9):
            monitor.record_success(100.0)
        monitor.record_failure(150.0)  # 90% success rate

        status = monitor.get_health_status()

        assert status.status == HealthStatus.GOOD
        assert status.success_rate == 0.9
        assert status.avg_response_time == 105.0
        assert status.is_performing_well is True

    def test_health_status_fair(self):
        """Test health status calculation for fair health."""
        monitor = HealthMonitor("test_client")

        # Record fair performance (more failures, slower responses)
        for _ in range(7):
            monitor.record_success(200.0)
        for _ in range(3):
            monitor.record_failure(300.0)  # 70% success rate

        status = monitor.get_health_status()

        assert status.status == HealthStatus.FAIR
        assert status.success_rate == 0.7
        assert status.avg_response_time == 230.0

    def test_health_status_poor(self):
        """Test health status calculation for poor health."""
        monitor = HealthMonitor("test_client")

        # Record poor performance (many failures, slow responses)
        for _ in range(4):
            monitor.record_success(1000.0)  # Slow responses
        for _ in range(6):
            monitor.record_failure(2000.0)  # 40% success rate

        status = monitor.get_health_status()

        assert status.status == HealthStatus.POOR
        assert status.success_rate == 0.4
        assert status.avg_response_time == 1600.0
        assert status.is_performing_well is False

    def test_health_status_critical(self):
        """Test health status calculation for critical health."""
        monitor = HealthMonitor("test_client")

        # Record critical performance (mostly failures, very slow)
        monitor.record_success(3000.0)  # Very slow response
        for _ in range(9):
            monitor.record_failure(5000.0)  # 10% success rate

        status = monitor.get_health_status()

        assert status.status == HealthStatus.CRITICAL
        assert status.success_rate == 0.1
        assert status.avg_response_time == 4800.0
        assert status.is_performing_well is False

    def test_recent_requests_window(self):
        """Test recent requests sliding window."""
        monitor = HealthMonitor("test_client", window_size=3)

        # Add more requests than window size
        monitor.record_success(100.0)
        monitor.record_success(200.0)
        monitor.record_success(300.0)
        monitor.record_failure(400.0)  # Should push out first request

        assert len(monitor.recent_requests) == 3
        assert monitor.total_requests == 4  # Total still tracks all requests

        # Check that recent calculations use only window
        # Recent: [200.0, 300.0, 400.0] - 2 successes, 1 failure
        recent_success_rate = monitor.get_recent_success_rate()
        assert recent_success_rate == 2/3

    def test_uptime_calculation(self):
        """Test uptime percentage calculation."""
        monitor = HealthMonitor("test_client")

        # Mock start time to 1 hour ago
        with patch.object(monitor, 'start_time', datetime.utcnow() - timedelta(hours=1)):
            # Record some downtime
            downtime_start = datetime.utcnow() - timedelta(minutes=30)
            downtime_end = datetime.utcnow() - timedelta(minutes=20)
            monitor.record_downtime(downtime_start, downtime_end)

            uptime_percentage = monitor.get_uptime_percentage()

            # 10 minutes downtime out of 60 minutes = 83.33% uptime
            expected_uptime = (60 - 10) / 60
            assert abs(uptime_percentage - expected_uptime) < 0.01

    def test_constitutional_compliance(self):
        """Test constitutional compliance checking."""
        monitor = HealthMonitor("test_client")

        # Record constitutional compliant requests (under 30 seconds)
        for _ in range(5):
            monitor.record_success(5000.0)  # 5 seconds

        status = monitor.get_health_status()
        assert status.within_timeout_limits is True

        # Record constitutional violation (over 30 seconds)
        monitor.record_failure(35000.0)  # 35 seconds

        status = monitor.get_health_status()
        # Should still be compliant since average is under limit
        assert status.within_timeout_limits is True

        # Record many slow requests to bring average over limit
        for _ in range(10):
            monitor.record_failure(40000.0)  # 40 seconds each

        status = monitor.get_health_status()
        assert status.within_timeout_limits is False

    def test_reset_metrics(self):
        """Test resetting health metrics."""
        monitor = HealthMonitor("test_client")

        # Record some data
        monitor.record_success(100.0)
        monitor.record_failure(200.0)
        monitor.record_downtime(
            datetime.utcnow() - timedelta(minutes=10),
            datetime.utcnow() - timedelta(minutes=5)
        )

        assert monitor.total_requests == 2
        assert monitor.successful_requests == 1
        assert monitor.failed_requests == 1
        assert len(monitor.downtime_periods) == 1

        # Reset metrics
        monitor.reset()

        assert monitor.total_requests == 0
        assert monitor.successful_requests == 0
        assert monitor.failed_requests == 0
        assert monitor.total_response_time == 0.0
        assert len(monitor.recent_requests) == 0
        assert len(monitor.downtime_periods) == 0

    def test_thread_safety(self):
        """Test thread safety of health monitor operations."""
        monitor = HealthMonitor("test_client")
        results = []
        errors = []

        def record_requests(thread_id, num_requests=50):
            """Worker function for thread safety test."""
            try:
                for i in range(num_requests):
                    if i % 2 == 0:
                        monitor.record_success(100.0 + i)
                    else:
                        monitor.record_failure(200.0 + i)

                # Get status to test concurrent reads
                status = monitor.get_health_status()
                results.append((thread_id, status.total_requests))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads
        threads = []
        num_threads = 5
        requests_per_thread = 50

        for i in range(num_threads):
            thread = threading.Thread(target=record_requests, args=(i, requests_per_thread))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Verify final state is consistent
        final_status = monitor.get_health_status()
        expected_total = num_threads * requests_per_thread
        assert final_status.total_requests == expected_total

        # Check that success rate is approximately 50%
        assert abs(final_status.success_rate - 0.5) < 0.1

    def test_rate_limit_tracking(self):
        """Test rate limit remaining tracking."""
        monitor = HealthMonitor("test_client")

        # Set initial rate limit info
        monitor.update_rate_limit_info(remaining=100, reset_time=datetime.utcnow() + timedelta(hours=1))

        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 100

        # Update rate limit info
        monitor.update_rate_limit_info(remaining=50, reset_time=datetime.utcnow() + timedelta(minutes=30))

        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 50

    def test_error_rate_calculation(self):
        """Test error rate calculation over time windows."""
        monitor = HealthMonitor("test_client")

        # Record requests with timestamps
        base_time = datetime.utcnow()

        # Mock request times
        with patch('datetime.datetime') as mock_datetime:
            mock_datetime.utcnow.return_value = base_time

            # Record some successes and failures
            monitor.record_success(100.0)
            monitor.record_success(150.0)

            mock_datetime.utcnow.return_value = base_time + timedelta(minutes=30)
            monitor.record_failure(200.0)
            monitor.record_failure(250.0)

            mock_datetime.utcnow.return_value = base_time + timedelta(hours=1)
            monitor.record_success(120.0)

        # Check error rates for different time windows
        recent_error_rate = monitor.get_error_rate(time_window_minutes=30)
        total_error_rate = monitor.get_error_rate(time_window_minutes=60)

        # Recent 30 minutes should have higher error rate
        assert recent_error_rate >= total_error_rate


class TestHealthMonitorManager:
    """Test cases for HealthMonitorManager class."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Clear any existing monitors
        health_monitor.monitors.clear()

    def test_create_monitor(self):
        """Test creating a new health monitor."""
        monitor = health_monitor.create_monitor("test_client")

        assert monitor is not None
        assert monitor.client_name == "test_client"

        # Should be retrievable
        retrieved = health_monitor.get_monitor("test_client")
        assert retrieved is monitor

    def test_create_duplicate_monitor(self):
        """Test creating monitor with duplicate client name."""
        # Create first monitor
        monitor1 = health_monitor.create_monitor("test_client")

        # Creating duplicate should return existing monitor
        monitor2 = health_monitor.create_monitor("test_client")

        assert monitor1 is monitor2

    def test_get_nonexistent_monitor(self):
        """Test getting monitor that doesn't exist."""
        monitor = health_monitor.get_monitor("nonexistent_client")
        assert monitor is None

    def test_remove_monitor(self):
        """Test removing a monitor."""
        # Create monitor
        health_monitor.create_monitor("test_client")
        assert health_monitor.get_monitor("test_client") is not None

        # Remove monitor
        removed = health_monitor.remove_monitor("test_client")
        assert removed is True

        # Should no longer exist
        assert health_monitor.get_monitor("test_client") is None

        # Removing non-existent monitor should return False
        removed = health_monitor.remove_monitor("test_client")
        assert removed is False

    def test_list_monitors(self):
        """Test listing all monitors."""
        # Start with empty list
        monitors = health_monitor.list_monitors()
        assert len(monitors) == 0

        # Create some monitors
        health_monitor.create_monitor("client1")
        health_monitor.create_monitor("client2")

        monitors = health_monitor.list_monitors()
        assert len(monitors) == 2
        assert "client1" in monitors
        assert "client2" in monitors

    def test_get_all_health_status(self):
        """Test getting health status of all monitors."""
        # Create test monitors
        monitor1 = health_monitor.create_monitor("client1")
        monitor2 = health_monitor.create_monitor("client2")

        # Record different health patterns
        for _ in range(10):
            monitor1.record_success(100.0)

        for _ in range(5):
            monitor2.record_success(200.0)
        for _ in range(5):
            monitor2.record_failure(300.0)

        all_status = health_monitor.get_all_health_status()

        assert len(all_status) == 2
        assert "client1" in all_status
        assert "client2" in all_status

        # Check health status
        client1_status = all_status["client1"]
        client2_status = all_status["client2"]

        assert client1_status.success_rate == 1.0
        assert client2_status.success_rate == 0.5

    def test_reset_all_monitors(self):
        """Test resetting all monitors."""
        # Create and populate monitors
        monitor1 = health_monitor.create_monitor("client1")
        monitor2 = health_monitor.create_monitor("client2")

        monitor1.record_success(100.0)
        monitor1.record_failure(200.0)
        monitor2.record_success(150.0)
        monitor2.record_failure(250.0)

        assert monitor1.total_requests == 2
        assert monitor2.total_requests == 2

        # Reset all
        health_monitor.reset_all()

        assert monitor1.total_requests == 0
        assert monitor2.total_requests == 0

    def test_get_system_health_summary(self):
        """Test getting system-wide health summary."""
        # Create monitors with different health levels
        excellent_monitor = health_monitor.create_monitor("excellent_client")
        poor_monitor = health_monitor.create_monitor("poor_client")

        # Excellent performance
        for _ in range(10):
            excellent_monitor.record_success(50.0)

        # Poor performance
        for _ in range(2):
            poor_monitor.record_success(1000.0)
        for _ in range(8):
            poor_monitor.record_failure(2000.0)

        summary = health_monitor.get_system_health_summary()

        assert summary['total_clients'] == 2
        assert summary['healthy_clients'] >= 1  # At least excellent client
        assert summary['unhealthy_clients'] >= 1  # At least poor client
        assert 'overall_health_score' in summary
        assert 'constitutional_compliance_rate' in summary

    def test_manager_thread_safety(self):
        """Test thread safety of health monitor manager operations."""
        results = []
        errors = []

        def create_and_use_monitor(thread_id):
            """Worker function for thread safety test."""
            try:
                client_name = f"client_{thread_id}"
                monitor = health_monitor.create_monitor(client_name)

                # Use the monitor
                for i in range(10):
                    if i % 2 == 0:
                        monitor.record_success(100.0)
                    else:
                        monitor.record_failure(200.0)

                status = monitor.get_health_status()
                results.append((thread_id, status.total_requests))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads
        threads = []
        num_threads = 10

        for i in range(num_threads):
            thread = threading.Thread(target=create_and_use_monitor, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Verify all threads completed successfully
        assert len(results) == num_threads

        # Verify all monitors were created
        monitors = health_monitor.list_monitors()
        assert len(monitors) == num_threads


class TestHealthMonitorIntegration:
    """Integration tests for health monitor with realistic scenarios."""

    def test_api_client_lifecycle(self):
        """Test health monitor through API client lifecycle."""
        monitor = HealthMonitor("api_client")

        # Initial deployment - fast, successful requests
        for _ in range(50):
            monitor.record_success(80.0)

        initial_status = monitor.get_health_status()
        assert initial_status.status == HealthStatus.EXCELLENT

        # Service degradation - slower responses, some failures
        for _ in range(20):
            monitor.record_success(500.0)  # Slower but successful
        for _ in range(10):
            monitor.record_failure(1000.0)  # Some failures

        degraded_status = monitor.get_health_status()
        assert degraded_status.status in [HealthStatus.GOOD, HealthStatus.FAIR]

        # Service outage - mostly failures
        for _ in range(30):
            monitor.record_failure(3000.0)

        outage_status = monitor.get_health_status()
        assert outage_status.status in [HealthStatus.POOR, HealthStatus.CRITICAL]

        # Recovery - gradual improvement
        for _ in range(100):
            monitor.record_success(100.0)

        recovery_status = monitor.get_health_status()
        assert recovery_status.status in [HealthStatus.EXCELLENT, HealthStatus.GOOD]

    def test_constitutional_compliance_monitoring(self):
        """Test health monitor for constitutional compliance scenarios."""
        monitor = HealthMonitor("constitutional_client")

        # Normal operation within constitutional limits
        for _ in range(20):
            monitor.record_success(5000.0)  # 5 seconds

        status = monitor.get_health_status()
        assert status.within_timeout_limits is True
        assert status.is_performing_well is True

        # Borderline constitutional compliance (approaching 30s limit)
        for _ in range(10):
            monitor.record_success(25000.0)  # 25 seconds

        status = monitor.get_health_status()
        assert status.within_timeout_limits is True  # Still under average

        # Constitutional violations
        for _ in range(5):
            monitor.record_failure(45000.0)  # 45 seconds (violation)

        status = monitor.get_health_status()
        # May or may not violate depending on overall average

    def test_rate_limiting_scenario(self):
        """Test health monitor in rate limiting scenarios."""
        monitor = HealthMonitor("rate_limited_client")

        # Normal operation with rate limit info
        monitor.update_rate_limit_info(
            remaining=500,
            reset_time=datetime.utcnow() + timedelta(hours=24)
        )

        for _ in range(10):
            monitor.record_success(100.0)

        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 500

        # Approaching rate limit
        monitor.update_rate_limit_info(
            remaining=10,
            reset_time=datetime.utcnow() + timedelta(hours=1)
        )

        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 10

        # Rate limit exceeded - should show in health status
        monitor.update_rate_limit_info(
            remaining=0,
            reset_time=datetime.utcnow() + timedelta(hours=1)
        )

        # Record rate limit failures
        for _ in range(5):
            monitor.record_failure(50.0)  # Fast failures due to rate limiting

        status = monitor.get_health_status()
        assert status.rate_limit_remaining == 0
        assert status.success_rate < 1.0

    def test_error_pattern_detection(self):
        """Test health monitor's ability to detect error patterns."""
        monitor = HealthMonitor("pattern_client")

        # Normal operation
        for _ in range(50):
            monitor.record_success(100.0)

        # Sudden spike in errors (incident pattern)
        for _ in range(20):
            monitor.record_failure(200.0)

        # Check that recent error rate is high
        recent_error_rate = monitor.get_error_rate(time_window_minutes=10)
        total_error_rate = monitor.get_error_rate(time_window_minutes=60)

        assert recent_error_rate > total_error_rate
        assert recent_error_rate > 0.5  # More than 50% errors recently

    def test_multi_client_comparison(self):
        """Test comparing health across multiple clients."""
        # Create monitors for different API clients
        nfl_monitor = health_monitor.create_monitor("nfl_data_client")
        odds_monitor = health_monitor.create_monitor("odds_api_client")
        sleeper_monitor = health_monitor.create_monitor("sleeper_api_client")

        # NFL Data - excellent performance (local caching)
        for _ in range(100):
            nfl_monitor.record_success(50.0)

        # Odds API - good but rate limited
        for _ in range(80):
            odds_monitor.record_success(200.0)
        for _ in range(20):
            odds_monitor.record_failure(300.0)  # Some rate limit failures

        # Sleeper API - fair performance
        for _ in range(60):
            sleeper_monitor.record_success(300.0)
        for _ in range(40):
            sleeper_monitor.record_failure(500.0)

        # Get system summary
        summary = health_monitor.get_system_health_summary()

        assert summary['total_clients'] == 3

        # Check individual health status
        all_status = health_monitor.get_all_health_status()

        nfl_status = all_status['nfl_data_client']
        odds_status = all_status['odds_api_client']
        sleeper_status = all_status['sleeper_api_client']

        # NFL should be best
        assert nfl_status.success_rate >= odds_status.success_rate
        assert nfl_status.success_rate >= sleeper_status.success_rate

        # Response times should reflect expected performance
        assert nfl_status.avg_response_time < odds_status.avg_response_time
        assert odds_status.avg_response_time < sleeper_status.avg_response_time