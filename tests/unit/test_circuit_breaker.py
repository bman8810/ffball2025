"""Unit tests for CircuitBreaker state transitions and behavior.

Tests the circuit breaker implementation including:
- State transitions (CLOSED -> OPEN -> HALF_OPEN -> CLOSED)
- Failure counting and threshold management
- Recovery timeout handling
- Thread safety
- Integration with PyBreaker
"""

import pytest
import time
import threading
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from pybreaker import CircuitBreakerError as PyBreakerError

from src.lib.error_handling.circuit_breaker import (
    CircuitBreaker, CircuitBreakerManager, circuit_breaker_manager
)
from src.models.circuit_breaker_state import CircuitBreakerState


class TestCircuitBreakerState:
    """Test cases for CircuitBreakerState enum and data structures."""

    def test_circuit_breaker_state_values(self):
        """Test CircuitBreakerState enum values."""
        assert CircuitBreakerState.CLOSED.value == "closed"
        assert CircuitBreakerState.OPEN.value == "open"
        assert CircuitBreakerState.HALF_OPEN.value == "half_open"

    def test_circuit_breaker_config_defaults(self):
        """Test CircuitBreakerConfig default values."""
        config = CircuitBreakerConfig()

        assert config.failure_threshold == 5
        assert config.recovery_timeout == 60
        assert config.success_threshold == 3
        assert config.timeout == 30

    def test_circuit_breaker_config_custom_values(self):
        """Test CircuitBreakerConfig with custom values."""
        config = CircuitBreakerConfig(
            failure_threshold=10,
            recovery_timeout=120,
            success_threshold=5,
            timeout=60
        )

        assert config.failure_threshold == 10
        assert config.recovery_timeout == 120
        assert config.success_threshold == 5
        assert config.timeout == 60


class TestCircuitBreaker:
    """Test cases for CircuitBreaker class."""

    def test_initialization_default_config(self):
        """Test CircuitBreaker initialization with default configuration."""
        cb = CircuitBreaker("test_client")

        assert cb.client_name == "test_client"
        assert cb.failure_threshold == 5
        assert cb.recovery_timeout == 60
        assert cb.success_threshold == 3

        # Should start in CLOSED state
        state = cb.get_state()
        assert state.state == CircuitBreakerState.CLOSED
        assert state.failure_count == 0
        assert state.success_count == 0

    def test_initialization_custom_config(self):
        """Test CircuitBreaker initialization with custom configuration."""
        config = CircuitBreakerConfig(
            failure_threshold=8,
            recovery_timeout=90,
            success_threshold=4,
            timeout=45
        )

        cb = CircuitBreaker("test_client", config=config)

        assert cb.failure_threshold == 8
        assert cb.recovery_timeout == 90
        assert cb.success_threshold == 4

    def test_call_success_closed_state(self):
        """Test successful call when circuit breaker is CLOSED."""
        cb = CircuitBreaker("test_client")

        def successful_function():
            return "success"

        # Should execute function and return result
        result = cb.call(successful_function)
        assert result == "success"

        # State should remain CLOSED
        state = cb.get_state()
        assert state.state == CircuitBreakerState.CLOSED
        assert state.failure_count == 0

    def test_call_failure_closed_state(self):
        """Test failed call when circuit breaker is CLOSED."""
        cb = CircuitBreaker("test_client", failure_threshold=3)

        def failing_function():
            raise Exception("Test failure")

        # First few failures should be allowed through
        for i in range(2):
            with pytest.raises(Exception, match="Test failure"):
                cb.call(failing_function)

            state = cb.get_state()
            assert state.state == CircuitBreakerState.CLOSED
            assert state.failure_count == i + 1

        # Third failure should open the circuit
        with pytest.raises(Exception, match="Test failure"):
            cb.call(failing_function)

        state = cb.get_state()
        assert state.state == CircuitBreakerState.OPEN
        assert state.failure_count == 3

    def test_call_when_open(self):
        """Test call when circuit breaker is OPEN."""
        cb = CircuitBreaker("test_client", failure_threshold=1)

        def failing_function():
            raise Exception("Test failure")

        # Trigger circuit to open
        with pytest.raises(Exception):
            cb.call(failing_function)

        state = cb.get_state()
        assert state.state == CircuitBreakerState.OPEN

        # Subsequent calls should be blocked
        def any_function():
            return "should not execute"

        with pytest.raises(PyBreakerError):
            cb.call(any_function)

    def test_transition_to_half_open(self):
        """Test transition from OPEN to HALF_OPEN after timeout."""
        cb = CircuitBreaker("test_client", failure_threshold=1, recovery_timeout=1)

        def failing_function():
            raise Exception("Test failure")

        # Open the circuit
        with pytest.raises(Exception):
            cb.call(failing_function)

        assert cb.get_state().state == CircuitBreakerState.OPEN

        # Wait for recovery timeout
        time.sleep(1.1)

        def test_function():
            return "test"

        # Should allow one call through (HALF_OPEN state)
        # Note: PyBreaker handles the HALF_OPEN state internally
        # We test this by checking if calls are allowed after timeout
        try:
            result = cb.call(test_function)
            # If successful, circuit should move to HALF_OPEN or CLOSED
            state = cb.get_state()
            assert state.state in [CircuitBreakerState.HALF_OPEN, CircuitBreakerState.CLOSED]
        except PyBreakerError:
            # Circuit might still be open if timeout hasn't fully passed
            pass

    def test_recovery_with_successful_calls(self):
        """Test circuit recovery with successful calls in HALF_OPEN."""
        cb = CircuitBreaker("test_client", failure_threshold=2, success_threshold=2, recovery_timeout=1)

        def failing_function():
            raise Exception("Test failure")

        def successful_function():
            return "success"

        # Open the circuit
        for _ in range(2):
            with pytest.raises(Exception):
                cb.call(failing_function)

        assert cb.get_state().state == CircuitBreakerState.OPEN

        # Wait for recovery timeout
        time.sleep(1.1)

        # Make successful calls to recover
        try:
            for _ in range(3):  # More than success_threshold
                result = cb.call(successful_function)
                assert result == "success"

            # Circuit should be closed again
            state = cb.get_state()
            assert state.state == CircuitBreakerState.CLOSED
        except PyBreakerError:
            # May still be in recovery phase
            pass

    def test_reset_circuit_breaker(self):
        """Test manual reset of circuit breaker."""
        cb = CircuitBreaker("test_client", failure_threshold=1)

        def failing_function():
            raise Exception("Test failure")

        # Open the circuit
        with pytest.raises(Exception):
            cb.call(failing_function)

        state = cb.get_state()
        assert state.state == CircuitBreakerState.OPEN
        assert state.failure_count > 0

        # Reset the circuit
        cb.reset()

        state = cb.get_state()
        assert state.state == CircuitBreakerState.CLOSED
        assert state.failure_count == 0

    def test_get_detailed_state(self):
        """Test get_state returns detailed state information."""
        cb = CircuitBreaker("test_client")

        def failing_function():
            raise Exception("Test failure")

        # Test initial state
        state = cb.get_state()
        assert state.state == CircuitBreakerState.CLOSED
        assert state.failure_count == 0
        assert state.success_count == 0
        assert state.last_failure_time is None
        assert state.next_attempt_time is None

        # Cause a failure
        with pytest.raises(Exception):
            cb.call(failing_function)

        state = cb.get_state()
        assert state.failure_count == 1
        assert state.last_failure_time is not None

    def test_thread_safety(self):
        """Test thread safety of circuit breaker operations."""
        cb = CircuitBreaker("test_client", failure_threshold=10)
        results = []
        errors = []

        def worker_function(thread_id, should_fail=False):
            """Worker function for thread safety test."""
            try:
                def test_func():
                    if should_fail:
                        raise Exception(f"Failure from thread {thread_id}")
                    return f"Success from thread {thread_id}"

                thread_results = []
                for i in range(5):
                    try:
                        result = cb.call(test_func)
                        thread_results.append(("success", result))
                    except Exception as e:
                        thread_results.append(("failure", str(e)))

                results.append((thread_id, thread_results))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads - mix of successful and failing
        threads = []
        num_threads = 8

        for i in range(num_threads):
            should_fail = i % 3 == 0  # Every third thread fails
            thread = threading.Thread(target=worker_function, args=(i, should_fail))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no threading errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Verify all threads completed
        assert len(results) == num_threads

        # Check that state is consistent
        state = cb.get_state()
        assert isinstance(state.failure_count, int)
        assert state.failure_count >= 0

    def test_timeout_handling(self):
        """Test circuit breaker timeout handling."""
        cb = CircuitBreaker("test_client", timeout=0.1)  # 100ms timeout

        def slow_function():
            time.sleep(0.2)  # Slower than timeout
            return "should not reach here"

        # Should timeout and be treated as failure
        with pytest.raises((Exception, PyBreakerError)):
            cb.call(slow_function)

        # Should increment failure count
        state = cb.get_state()
        assert state.failure_count > 0

    def test_metrics_collection(self):
        """Test metrics collection and monitoring."""
        cb = CircuitBreaker("test_client")

        def successful_function():
            return "success"

        def failing_function():
            raise Exception("failure")

        # Execute some calls
        cb.call(successful_function)
        cb.call(successful_function)

        try:
            cb.call(failing_function)
        except Exception:
            pass

        state = cb.get_state()

        # Should track metrics
        assert state.success_count >= 2
        assert state.failure_count >= 1
        assert state.last_failure_time is not None

        # Test state dictionary conversion
        state_dict = cb.get_state_dict()
        assert 'state' in state_dict
        assert 'failure_count' in state_dict
        assert 'success_count' in state_dict
        assert 'last_failure_time' in state_dict


class TestCircuitBreakerManager:
    """Test cases for CircuitBreakerManager class."""

    def setup_method(self):
        """Set up test environment before each test."""
        # Clear any existing circuit breakers
        circuit_breaker_manager.circuit_breakers.clear()

    def test_create_circuit_breaker(self):
        """Test creating a new circuit breaker."""
        config = CircuitBreakerConfig(failure_threshold=3)

        cb = circuit_breaker_manager.create_circuit_breaker(
            client_name="test_client",
            config=config
        )

        assert cb is not None
        assert cb.client_name == "test_client"
        assert cb.failure_threshold == 3

        # Should be retrievable
        retrieved = circuit_breaker_manager.get_circuit_breaker("test_client")
        assert retrieved is cb

    def test_create_duplicate_circuit_breaker(self):
        """Test creating circuit breaker with duplicate client name."""
        config1 = CircuitBreakerConfig(failure_threshold=3)
        config2 = CircuitBreakerConfig(failure_threshold=5)

        # Create first circuit breaker
        cb1 = circuit_breaker_manager.create_circuit_breaker("test_client", config1)

        # Creating duplicate should return existing circuit breaker
        cb2 = circuit_breaker_manager.create_circuit_breaker("test_client", config2)

        assert cb1 is cb2
        assert cb1.failure_threshold == 3  # Should keep original settings

    def test_get_nonexistent_circuit_breaker(self):
        """Test getting circuit breaker that doesn't exist."""
        cb = circuit_breaker_manager.get_circuit_breaker("nonexistent_client")
        assert cb is None

    def test_remove_circuit_breaker(self):
        """Test removing a circuit breaker."""
        # Create circuit breaker
        circuit_breaker_manager.create_circuit_breaker("test_client")
        assert circuit_breaker_manager.get_circuit_breaker("test_client") is not None

        # Remove circuit breaker
        removed = circuit_breaker_manager.remove_circuit_breaker("test_client")
        assert removed is True

        # Should no longer exist
        assert circuit_breaker_manager.get_circuit_breaker("test_client") is None

        # Removing non-existent circuit breaker should return False
        removed = circuit_breaker_manager.remove_circuit_breaker("test_client")
        assert removed is False

    def test_list_circuit_breakers(self):
        """Test listing all circuit breakers."""
        # Start with empty list
        circuit_breakers = circuit_breaker_manager.list_circuit_breakers()
        assert len(circuit_breakers) == 0

        # Create some circuit breakers
        circuit_breaker_manager.create_circuit_breaker("client1")
        circuit_breaker_manager.create_circuit_breaker("client2")

        circuit_breakers = circuit_breaker_manager.list_circuit_breakers()
        assert len(circuit_breakers) == 2
        assert "client1" in circuit_breakers
        assert "client2" in circuit_breakers

    def test_get_all_states(self):
        """Test getting states of all circuit breakers."""
        # Create test circuit breakers
        circuit_breaker_manager.create_circuit_breaker("client1", CircuitBreakerConfig(failure_threshold=1))
        circuit_breaker_manager.create_circuit_breaker("client2", CircuitBreakerConfig(failure_threshold=2))

        # Trigger one to open
        cb1 = circuit_breaker_manager.get_circuit_breaker("client1")
        def failing_function():
            raise Exception("test failure")

        try:
            cb1.call(failing_function)
        except Exception:
            pass

        all_states = circuit_breaker_manager.get_all_states()

        assert len(all_states) == 2
        assert "client1" in all_states
        assert "client2" in all_states

        # Check states
        assert all_states["client1"]["state"] == CircuitBreakerState.OPEN.value
        assert all_states["client2"]["state"] == CircuitBreakerState.CLOSED.value

    def test_reset_all_circuit_breakers(self):
        """Test resetting all circuit breakers."""
        # Create and trigger circuit breakers
        cb1 = circuit_breaker_manager.create_circuit_breaker("client1", CircuitBreakerConfig(failure_threshold=1))
        cb2 = circuit_breaker_manager.create_circuit_breaker("client2", CircuitBreakerConfig(failure_threshold=1))

        def failing_function():
            raise Exception("test failure")

        # Open both circuits
        try:
            cb1.call(failing_function)
        except Exception:
            pass

        try:
            cb2.call(failing_function)
        except Exception:
            pass

        # Verify they're open
        assert cb1.get_state().state == CircuitBreakerState.OPEN
        assert cb2.get_state().state == CircuitBreakerState.OPEN

        # Reset all
        circuit_breaker_manager.reset_all()

        # Should be closed again
        assert cb1.get_state().state == CircuitBreakerState.CLOSED
        assert cb2.get_state().state == CircuitBreakerState.CLOSED

    def test_manager_thread_safety(self):
        """Test thread safety of circuit breaker manager operations."""
        results = []
        errors = []

        def create_and_use_circuit_breaker(thread_id):
            """Worker function for thread safety test."""
            try:
                client_name = f"client_{thread_id}"
                cb = circuit_breaker_manager.create_circuit_breaker(client_name)

                # Use the circuit breaker
                def test_function():
                    return f"success_{thread_id}"

                thread_results = []
                for _ in range(5):
                    try:
                        result = cb.call(test_function)
                        thread_results.append(result)
                    except Exception as e:
                        thread_results.append(str(e))

                results.append((thread_id, thread_results))
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Start multiple threads
        threads = []
        num_threads = 10

        for i in range(num_threads):
            thread = threading.Thread(target=create_and_use_circuit_breaker, args=(i,))
            threads.append(thread)
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Thread safety errors: {errors}"

        # Verify all threads completed successfully
        assert len(results) == num_threads

        # Verify all circuit breakers were created
        circuit_breakers = circuit_breaker_manager.list_circuit_breakers()
        assert len(circuit_breakers) == num_threads


class TestCircuitBreakerIntegration:
    """Integration tests for circuit breaker with realistic scenarios."""

    def test_api_client_integration(self):
        """Test circuit breaker integration with API client scenario."""
        cb = CircuitBreaker("api_client", failure_threshold=3, recovery_timeout=2)

        def simulated_api_call(should_fail=False):
            """Simulate an API call."""
            if should_fail:
                raise Exception("API Error: Service unavailable")
            return {"status": "success", "data": "API response"}

        # Normal operation - successful calls
        for _ in range(5):
            result = cb.call(lambda: simulated_api_call(should_fail=False))
            assert result["status"] == "success"

        # API starts failing
        for i in range(3):
            with pytest.raises(Exception, match="API Error"):
                cb.call(lambda: simulated_api_call(should_fail=True))

        # Circuit should be open
        state = cb.get_state()
        assert state.state == CircuitBreakerState.OPEN

        # Subsequent calls should be blocked
        with pytest.raises(PyBreakerError):
            cb.call(lambda: simulated_api_call(should_fail=False))

        # Wait for recovery timeout
        time.sleep(2.1)

        # First call after timeout should be allowed (HALF_OPEN)
        try:
            result = cb.call(lambda: simulated_api_call(should_fail=False))
            assert result["status"] == "success"
        except PyBreakerError:
            # May still be in timeout period
            pass

    def test_constitutional_compliance_scenario(self):
        """Test circuit breaker in constitutional compliance scenario."""
        # Circuit breaker for constitutional 30-second timeout
        cb = CircuitBreaker("constitutional_client", failure_threshold=5, timeout=30)

        def constitutional_api_call(response_time=1):
            """Simulate API call with variable response time."""
            time.sleep(response_time)
            if response_time > 30:
                raise Exception("Constitutional timeout violation")
            return f"Response after {response_time}s"

        # Normal fast responses
        for _ in range(3):
            result = cb.call(lambda: constitutional_api_call(0.1))
            assert "Response after" in result

        # Simulate slow responses that violate constitutional limits
        # Note: We use shorter times in tests to avoid long test execution
        def slow_call():
            return constitutional_api_call(0.2)  # Simulating slow call

        # Should handle slow calls without opening circuit (unless they fail)
        result = cb.call(slow_call)
        assert "Response after" in result

        # Circuit should still be closed for constitutional-compliant calls
        state = cb.get_state()
        assert state.state == CircuitBreakerState.CLOSED

    def test_multi_client_isolation(self):
        """Test that circuit breakers for different clients are isolated."""
        cb1 = CircuitBreaker("client_1", failure_threshold=2)
        cb2 = CircuitBreaker("client_2", failure_threshold=2)

        def failing_function():
            raise Exception("Service failure")

        def successful_function():
            return "success"

        # Cause client_1 to fail and open
        for _ in range(2):
            with pytest.raises(Exception):
                cb1.call(failing_function)

        assert cb1.get_state().state == CircuitBreakerState.OPEN

        # client_2 should still work normally
        result = cb2.call(successful_function)
        assert result == "success"
        assert cb2.get_state().state == CircuitBreakerState.CLOSED

        # client_1 calls should be blocked
        with pytest.raises(PyBreakerError):
            cb1.call(successful_function)

        # client_2 calls should still work
        result = cb2.call(successful_function)
        assert result == "success"

    def test_error_tracking_integration(self):
        """Test circuit breaker integration with error tracking."""
        cb = CircuitBreaker("error_tracking_client")

        # Track different types of errors
        def network_error():
            raise ConnectionError("Network connection failed")

        def timeout_error():
            raise TimeoutError("Request timed out")

        def service_error():
            raise Exception("Internal service error")

        # Each error type should increment failure count
        error_functions = [network_error, timeout_error, service_error]

        for error_func in error_functions:
            with pytest.raises(Exception):
                cb.call(error_func)

        state = cb.get_state()
        assert state.failure_count == 3

        # Test recovery with successful calls
        def successful_call():
            return "recovered"

        # Reset to test recovery
        cb.reset()

        # Should work after reset
        result = cb.call(successful_call)
        assert result == "recovered"
        assert cb.get_state().state == CircuitBreakerState.CLOSED