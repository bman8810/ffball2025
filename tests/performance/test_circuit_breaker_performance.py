"""Performance tests for circuit breaker overhead and efficiency.

Tests the performance characteristics of the circuit breaker implementation
to ensure minimal overhead and efficient operation under various load conditions.
"""

import pytest
import time
import threading
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import patch, MagicMock

from src.lib.error_handling.circuit_breaker import (
    CircuitBreaker, CircuitBreakerManager, circuit_breaker_manager
)


@pytest.mark.performance
class TestCircuitBreakerPerformance:
    """Performance tests for circuit breaker implementation."""

    def setup_method(self):
        """Set up test environment before each test."""
        circuit_breaker_manager._breakers.clear()

    def test_circuit_breaker_call_overhead(self):
        """Test overhead of circuit breaker calls vs direct function calls."""
        cb = CircuitBreaker("performance_test")

        def fast_function():
            return "success"

        # Benchmark direct function calls
        start_time = time.time()
        for _ in range(1000):
            fast_function()
        direct_time = time.time() - start_time

        # Benchmark circuit breaker wrapped calls
        start_time = time.time()
        for _ in range(1000):
            cb.call(fast_function)
        cb_time = time.time() - start_time

        # Circuit breaker overhead should be minimal
        overhead_ratio = cb_time / direct_time
        assert overhead_ratio < 2.0, f"Circuit breaker overhead too high: {overhead_ratio:.2f}x"

        # Log performance metrics
        print(f"Direct calls: {direct_time:.4f}s")
        print(f"Circuit breaker calls: {cb_time:.4f}s")
        print(f"Overhead ratio: {overhead_ratio:.2f}x")

    def test_circuit_breaker_state_check_performance(self):
        """Test performance of circuit breaker state checks."""
        cb = CircuitBreaker("state_check_test")

        # Benchmark state checks
        start_time = time.time()
        for _ in range(10000):
            state = cb.get_state()
        state_check_time = time.time() - start_time

        # State checks should be very fast
        avg_time_per_check = state_check_time / 10000
        assert avg_time_per_check < 0.0001, f"State check too slow: {avg_time_per_check:.6f}s"

        print(f"10,000 state checks: {state_check_time:.4f}s")
        print(f"Average per check: {avg_time_per_check:.6f}s")

    def test_concurrent_circuit_breaker_performance(self):
        """Test circuit breaker performance under concurrent load."""
        cb = CircuitBreaker("concurrent_test")
        results = []
        errors = []

        def worker_function(worker_id, num_calls=100):
            """Worker function for concurrent testing."""
            try:
                worker_times = []

                def test_function():
                    return f"result_{worker_id}"

                for i in range(num_calls):
                    start_time = time.time()
                    result = cb.call(test_function)
                    call_time = time.time() - start_time
                    worker_times.append(call_time)

                results.append({
                    'worker_id': worker_id,
                    'call_count': num_calls,
                    'total_time': sum(worker_times),
                    'avg_time': statistics.mean(worker_times),
                    'max_time': max(worker_times),
                    'min_time': min(worker_times)
                })
            except Exception as e:
                errors.append((worker_id, str(e)))

        # Run concurrent workers
        num_workers = 20
        calls_per_worker = 100

        start_time = time.time()
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(worker_function, i, calls_per_worker)
                for i in range(num_workers)
            ]

            for future in as_completed(futures):
                future.result()  # Wait for completion

        total_time = time.time() - start_time

        # Verify no errors
        assert len(errors) == 0, f"Concurrent errors: {errors}"

        # Verify all workers completed
        assert len(results) == num_workers

        # Calculate performance metrics
        total_calls = num_workers * calls_per_worker
        avg_throughput = total_calls / total_time

        # Performance assertions
        assert avg_throughput > 1000, f"Throughput too low: {avg_throughput:.0f} calls/sec"
        assert total_time < 10, f"Total time too high: {total_time:.2f}s"

        # Calculate statistics
        all_avg_times = [r['avg_time'] for r in results]
        all_max_times = [r['max_time'] for r in results]

        print(f"Concurrent Performance Results:")
        print(f"  Total calls: {total_calls}")
        print(f"  Total time: {total_time:.2f}s")
        print(f"  Throughput: {avg_throughput:.0f} calls/sec")
        print(f"  Avg call time: {statistics.mean(all_avg_times):.6f}s")
        print(f"  Max call time: {max(all_max_times):.6f}s")

    def test_circuit_breaker_failure_handling_performance(self):
        """Test performance when circuit breaker handles failures."""
        cb = CircuitBreaker("failure_test", failure_threshold=100)  # High threshold

        def failing_function():
            raise Exception("Test failure")

        def successful_function():
            return "success"

        # Test mixed success/failure performance
        start_time = time.time()

        success_count = 0
        failure_count = 0

        for i in range(1000):
            try:
                if i % 10 == 0:  # 10% failure rate
                    cb.call(failing_function)
                else:
                    cb.call(successful_function)
                    success_count += 1
            except Exception:
                failure_count += 1

        mixed_time = time.time() - start_time

        # Performance should not degrade significantly with failures
        calls_per_second = 1000 / mixed_time
        assert calls_per_second > 500, f"Mixed call performance too low: {calls_per_second:.0f} calls/sec"

        print(f"Mixed Success/Failure Performance:")
        print(f"  Total time: {mixed_time:.4f}s")
        print(f"  Throughput: {calls_per_second:.0f} calls/sec")
        print(f"  Success count: {success_count}")
        print(f"  Failure count: {failure_count}")

    def test_circuit_breaker_open_state_performance(self):
        """Test performance when circuit breaker is in OPEN state."""
        cb = CircuitBreaker("open_state_test", failure_threshold=3)

        def failing_function():
            raise Exception("Test failure")

        # Open the circuit breaker
        for _ in range(3):
            try:
                cb.call(failing_function)
            except Exception:
                pass

        # Verify circuit is open
        state = cb.get_state()
        assert state.state.name == 'OPEN'

        def any_function():
            return "should not execute"

        # Test performance of blocked calls
        start_time = time.time()
        blocked_count = 0

        for _ in range(1000):
            try:
                cb.call(any_function)
            except Exception:  # Should be blocked
                blocked_count += 1

        blocked_time = time.time() - start_time

        # Blocked calls should be very fast
        blocked_calls_per_second = 1000 / blocked_time
        assert blocked_calls_per_second > 10000, f"Blocked calls too slow: {blocked_calls_per_second:.0f} calls/sec"
        assert blocked_count == 1000, "Not all calls were blocked"

        print(f"Open Circuit Performance:")
        print(f"  Blocked calls time: {blocked_time:.4f}s")
        print(f"  Blocked calls/sec: {blocked_calls_per_second:.0f}")

    def test_circuit_breaker_manager_performance(self):
        """Test performance of circuit breaker manager operations."""
        # Test creating multiple circuit breakers
        start_time = time.time()

        circuit_breakers = []
        for i in range(100):
            cb = circuit_breaker_manager.create_circuit_breaker(f"client_{i}")
            circuit_breakers.append(cb)

        creation_time = time.time() - start_time

        # Test retrieving circuit breakers
        start_time = time.time()

        for i in range(100):
            cb = circuit_breaker_manager.get_circuit_breaker(f"client_{i}")
            assert cb is not None

        retrieval_time = time.time() - start_time

        # Test getting all states
        start_time = time.time()
        all_states = circuit_breaker_manager.get_all_states()
        all_states_time = time.time() - start_time

        # Performance assertions
        assert creation_time < 1.0, f"Creation too slow: {creation_time:.2f}s"
        assert retrieval_time < 0.1, f"Retrieval too slow: {retrieval_time:.4f}s"
        assert all_states_time < 0.5, f"All states too slow: {all_states_time:.4f}s"
        assert len(all_states) == 100

        print(f"Circuit Breaker Manager Performance:")
        print(f"  Create 100 CBs: {creation_time:.4f}s")
        print(f"  Retrieve 100 CBs: {retrieval_time:.4f}s")
        print(f"  Get all states: {all_states_time:.4f}s")

    def test_memory_usage_with_many_circuit_breakers(self):
        """Test memory usage with many circuit breakers."""
        import psutil
        import os

        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create many circuit breakers
        circuit_breakers = []
        for i in range(1000):
            cb = circuit_breaker_manager.create_circuit_breaker(f"memory_test_{i}")
            circuit_breakers.append(cb)

            # Exercise each circuit breaker
            def test_function():
                return f"result_{i}"

            try:
                cb.call(test_function)
            except Exception:
                pass

        # Get memory after creating circuit breakers
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory

        # Memory usage should be reasonable
        memory_per_cb = memory_increase / 1000
        assert memory_per_cb < 0.1, f"Memory per CB too high: {memory_per_cb:.3f} MB"

        print(f"Memory Usage Test:")
        print(f"  Initial memory: {initial_memory:.1f} MB")
        print(f"  Final memory: {final_memory:.1f} MB")
        print(f"  Memory increase: {memory_increase:.1f} MB")
        print(f"  Memory per CB: {memory_per_cb:.3f} MB")

    def test_circuit_breaker_recovery_performance(self):
        """Test performance during circuit breaker recovery."""
        cb = CircuitBreaker("recovery_test", failure_threshold=3, recovery_timeout=1)

        def failing_function():
            raise Exception("Test failure")

        def successful_function():
            return "success"

        # Open the circuit
        for _ in range(3):
            try:
                cb.call(failing_function)
            except Exception:
                pass

        assert cb.get_state().state.name == 'OPEN'

        # Wait for recovery timeout
        time.sleep(1.1)

        # Test recovery performance
        recovery_times = []

        for i in range(10):
            start_time = time.time()
            try:
                result = cb.call(successful_function)
                recovery_time = time.time() - start_time
                recovery_times.append(recovery_time)
            except Exception:
                # May still be in recovery
                pass

        if recovery_times:
            avg_recovery_time = statistics.mean(recovery_times)
            max_recovery_time = max(recovery_times)

            # Recovery calls should be reasonably fast
            assert avg_recovery_time < 0.01, f"Recovery too slow: {avg_recovery_time:.4f}s"
            assert max_recovery_time < 0.05, f"Max recovery too slow: {max_recovery_time:.4f}s"

            print(f"Recovery Performance:")
            print(f"  Avg recovery time: {avg_recovery_time:.4f}s")
            print(f"  Max recovery time: {max_recovery_time:.4f}s")
            print(f"  Recovery attempts: {len(recovery_times)}")

    def test_circuit_breaker_with_timeouts_performance(self):
        """Test circuit breaker performance with timeout handling."""
        cb = CircuitBreaker("timeout_test", timeout=0.1)  # 100ms timeout

        def fast_function():
            return "fast"

        def slow_function():
            time.sleep(0.2)  # Slower than timeout
            return "slow"

        # Test fast function performance
        fast_times = []
        for _ in range(100):
            start_time = time.time()
            try:
                result = cb.call(fast_function)
                call_time = time.time() - start_time
                fast_times.append(call_time)
            except Exception:
                pass

        # Test slow function performance (should timeout)
        slow_times = []
        timeout_count = 0

        for _ in range(10):  # Fewer iterations for slow functions
            start_time = time.time()
            try:
                result = cb.call(slow_function)
                call_time = time.time() - start_time
                slow_times.append(call_time)
            except Exception:
                call_time = time.time() - start_time
                slow_times.append(call_time)
                timeout_count += 1

        # Performance analysis
        if fast_times:
            avg_fast_time = statistics.mean(fast_times)
            assert avg_fast_time < 0.01, f"Fast calls too slow: {avg_fast_time:.4f}s"

        if slow_times:
            avg_slow_time = statistics.mean(slow_times)
            # Slow calls should timeout around the timeout limit
            assert 0.08 <= avg_slow_time <= 0.15, f"Timeout behavior incorrect: {avg_slow_time:.4f}s"

        assert timeout_count > 0, "No timeouts detected"

        print(f"Timeout Performance:")
        print(f"  Fast calls avg: {statistics.mean(fast_times):.4f}s" if fast_times else "  No fast calls")
        print(f"  Slow calls avg: {statistics.mean(slow_times):.4f}s" if slow_times else "  No slow calls")
        print(f"  Timeout count: {timeout_count}")


@pytest.mark.performance
class TestCircuitBreakerScalability:
    """Scalability tests for circuit breaker under high load."""

    def test_high_volume_concurrent_load(self):
        """Test circuit breaker under high volume concurrent load."""
        cb = CircuitBreaker("scalability_test")

        def worker_function(calls_per_worker=1000):
            """Worker that makes many calls."""
            successes = 0
            failures = 0

            def test_function():
                return "success"

            for _ in range(calls_per_worker):
                try:
                    cb.call(test_function)
                    successes += 1
                except Exception:
                    failures += 1

            return successes, failures

        # High concurrency test
        num_workers = 50
        calls_per_worker = 1000
        total_expected_calls = num_workers * calls_per_worker

        start_time = time.time()

        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(worker_function, calls_per_worker)
                for _ in range(num_workers)
            ]

            results = [future.result() for future in as_completed(futures)]

        total_time = time.time() - start_time

        # Aggregate results
        total_successes = sum(successes for successes, failures in results)
        total_failures = sum(failures for successes, failures in results)
        total_calls = total_successes + total_failures

        # Performance metrics
        throughput = total_calls / total_time

        # Assertions
        assert total_calls == total_expected_calls
        assert total_successes > total_expected_calls * 0.95  # At least 95% success
        assert throughput > 5000, f"Throughput too low: {throughput:.0f} calls/sec"

        print(f"High Volume Load Test:")
        print(f"  Workers: {num_workers}")
        print(f"  Calls per worker: {calls_per_worker}")
        print(f"  Total calls: {total_calls}")
        print(f"  Total time: {total_time:.2f}s")
        print(f"  Throughput: {throughput:.0f} calls/sec")
        print(f"  Success rate: {total_successes/total_calls:.1%}")

    def test_long_running_performance_stability(self):
        """Test circuit breaker performance stability over time."""
        cb = CircuitBreaker("stability_test")

        def test_function():
            return "stable"

        # Run for extended period
        duration_seconds = 30
        call_interval = 0.001  # 1ms between calls

        start_time = time.time()
        call_times = []
        call_count = 0

        while time.time() - start_time < duration_seconds:
            call_start = time.time()
            try:
                cb.call(test_function)
                call_time = time.time() - call_start
                call_times.append(call_time)
                call_count += 1
            except Exception:
                pass

            time.sleep(call_interval)

        # Performance analysis
        avg_call_time = statistics.mean(call_times)
        max_call_time = max(call_times)
        min_call_time = min(call_times)

        # Performance should be stable
        assert avg_call_time < 0.001, f"Average call time degraded: {avg_call_time:.6f}s"
        assert max_call_time < 0.01, f"Max call time too high: {max_call_time:.6f}s"

        print(f"Stability Test ({duration_seconds}s):")
        print(f"  Total calls: {call_count}")
        print(f"  Avg call time: {avg_call_time:.6f}s")
        print(f"  Max call time: {max_call_time:.6f}s")
        print(f"  Min call time: {min_call_time:.6f}s")
        print(f"  Call rate: {call_count/duration_seconds:.0f} calls/sec")


@pytest.mark.performance
class TestCircuitBreakerBenchmarks:
    """Benchmark tests comparing circuit breaker performance."""

    def test_circuit_breaker_vs_try_catch_performance(self):
        """Compare circuit breaker performance vs simple try-catch."""

        def reliable_function():
            return "success"

        def unreliable_function():
            import random
            if random.random() < 0.1:  # 10% failure rate
                raise Exception("Random failure")
            return "success"

        # Benchmark try-catch approach
        start_time = time.time()
        try_catch_successes = 0

        for _ in range(1000):
            try:
                result = unreliable_function()
                try_catch_successes += 1
            except Exception:
                pass

        try_catch_time = time.time() - start_time

        # Benchmark circuit breaker approach
        cb = CircuitBreaker("benchmark_test", failure_threshold=50)  # High threshold

        start_time = time.time()
        cb_successes = 0

        for _ in range(1000):
            try:
                result = cb.call(unreliable_function)
                cb_successes += 1
            except Exception:
                pass

        cb_time = time.time() - start_time

        # Performance comparison
        overhead_ratio = cb_time / try_catch_time

        # Circuit breaker should not add excessive overhead
        assert overhead_ratio < 3.0, f"Circuit breaker overhead too high: {overhead_ratio:.2f}x"

        print(f"Performance Comparison:")
        print(f"  Try-catch: {try_catch_time:.4f}s ({try_catch_successes} successes)")
        print(f"  Circuit breaker: {cb_time:.4f}s ({cb_successes} successes)")
        print(f"  Overhead ratio: {overhead_ratio:.2f}x")

    def test_multiple_circuit_breakers_performance(self):
        """Test performance with multiple concurrent circuit breakers."""

        # Create multiple circuit breakers
        circuit_breakers = [
            CircuitBreaker(f"multi_cb_{i}")
            for i in range(10)
        ]

        def worker_function(cb_index, calls=100):
            """Worker for specific circuit breaker."""
            cb = circuit_breakers[cb_index]
            successes = 0

            def test_function():
                return f"result_{cb_index}"

            for _ in range(calls):
                try:
                    cb.call(test_function)
                    successes += 1
                except Exception:
                    pass

            return successes

        # Run workers concurrently
        start_time = time.time()

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                executor.submit(worker_function, i, 200)
                for i in range(10)
            ]

            results = [future.result() for future in as_completed(futures)]

        total_time = time.time() - start_time
        total_successes = sum(results)
        total_calls = 10 * 200

        # Performance assertions
        throughput = total_calls / total_time
        assert throughput > 2000, f"Multi-CB throughput too low: {throughput:.0f} calls/sec"
        assert total_successes == total_calls, "Not all calls succeeded"

        print(f"Multiple Circuit Breakers Test:")
        print(f"  Circuit breakers: 10")
        print(f"  Calls per CB: 200")
        print(f"  Total time: {total_time:.4f}s")
        print(f"  Throughput: {throughput:.0f} calls/sec")
        print(f"  Success rate: 100%")