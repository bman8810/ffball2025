"""Health monitoring API endpoints for API client error handling.

This module provides REST API endpoints for monitoring API client health,
circuit breaker states, and system performance metrics.
"""

from typing import Dict, Any, Optional
from datetime import datetime

from ..models.client_health_status import ClientHealthStatus, HealthStatus
from ..models.circuit_breaker_state import CircuitBreakerState, CircuitState


# Global health monitoring state (in production this would use persistent storage)
_client_health_cache: Dict[str, ClientHealthStatus] = {}
_circuit_breaker_cache: Dict[str, CircuitBreakerState] = {}

# Valid client names from the system
VALID_CLIENTS = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']


def get_health_status() -> Dict[str, Any]:
    """
    Get system health status.

    Returns:
        Dictionary with health status information

    Raises:
        HTTPException: If health check fails
    """
    # Enhanced health check with API client monitoring
    return get_system_health_summary()


def get_client_health(client_name: str) -> Dict[str, Any]:
    """Get API client health status.

    Args:
        client_name: Name of the API client

    Returns:
        Dictionary containing client health information

    Raises:
        ValueError: If client_name is not valid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    # Get or create health status
    if client_name not in _client_health_cache:
        _client_health_cache[client_name] = ClientHealthStatus.create_initial(client_name)

    health_status = _client_health_cache[client_name]

    # Update circuit breaker state if available
    if client_name in _circuit_breaker_cache:
        cb_state = _circuit_breaker_cache[client_name]
        health_status.update_circuit_breaker_state(cb_state.state)

    return health_status.to_dict()


def get_circuit_breaker_state(client_name: str) -> Dict[str, Any]:
    """Get circuit breaker state for API client.

    Args:
        client_name: Name of the API client

    Returns:
        Dictionary containing circuit breaker state information

    Raises:
        ValueError: If client_name is not valid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    # Get or create circuit breaker state
    if client_name not in _circuit_breaker_cache:
        _circuit_breaker_cache[client_name] = CircuitBreakerState(client_name=client_name)

    cb_state = _circuit_breaker_cache[client_name]
    return cb_state.get_state_dict()


def set_circuit_breaker_state(client_name: str, state: str, reason: str) -> Dict[str, Any]:
    """Manually set circuit breaker state (admin operation).

    Args:
        client_name: Name of the API client
        state: Desired circuit breaker state ('closed', 'open', 'half_open')
        reason: Reason for manual state change

    Returns:
        Dictionary containing updated circuit breaker state

    Raises:
        ValueError: If client_name or state is not valid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    if state not in ['closed', 'open', 'half_open']:
        raise ValueError(f"Invalid state: {state}. Valid states: ['closed', 'open', 'half_open']")

    # Get or create circuit breaker state
    if client_name not in _circuit_breaker_cache:
        _circuit_breaker_cache[client_name] = CircuitBreakerState(client_name=client_name)

    cb_state = _circuit_breaker_cache[client_name]

    # Update state
    if state == 'closed':
        cb_state.state = CircuitState.CLOSED
        cb_state.failure_count = 0
        cb_state.success_count = 0
    elif state == 'open':
        cb_state.state = CircuitState.OPEN
        cb_state.last_failure_time = datetime.utcnow()
    elif state == 'half_open':
        cb_state.state = CircuitState.HALF_OPEN
        cb_state.success_count = 0

    # Log the manual change (in production, this would go to proper logging)
    print(f"Manual circuit breaker state change: {client_name} -> {state}. Reason: {reason}")

    return cb_state.get_state_dict()


def update_client_health_with_request(client_name: str, success: bool, response_time: float) -> None:
    """Update client health status with a new request result.

    This function is called by API clients to report request outcomes.

    Args:
        client_name: Name of the API client
        success: Whether the request was successful
        response_time: Response time in seconds
    """
    if client_name not in VALID_CLIENTS:
        return  # Silently ignore invalid clients in this internal function

    # Get or create health status
    if client_name not in _client_health_cache:
        _client_health_cache[client_name] = ClientHealthStatus.create_initial(client_name)

    health_status = _client_health_cache[client_name]
    health_status.update_with_request(success, response_time)

    # Also update circuit breaker state
    if client_name not in _circuit_breaker_cache:
        _circuit_breaker_cache[client_name] = CircuitBreakerState(client_name=client_name)

    cb_state = _circuit_breaker_cache[client_name]
    if success:
        cb_state.record_success()
    else:
        cb_state.record_failure()

    # Update health status with circuit breaker state
    health_status.update_circuit_breaker_state(cb_state.state)


def get_system_health_summary() -> Dict[str, Any]:
    """Get overall system health summary.

    Returns:
        Dictionary containing system-wide health metrics
    """
    all_health = {}
    for client_name in VALID_CLIENTS:
        try:
            all_health[client_name] = get_client_health(client_name)
        except Exception as e:
            # Return error status for problematic clients
            all_health[client_name] = {
                'client_name': client_name,
                'status': 'unhealthy',
                'error': str(e)
            }

    healthy_count = sum(1 for health in all_health.values() if health.get('status') == 'healthy')
    total_count = len(VALID_CLIENTS)

    overall_status = 'healthy' if healthy_count == total_count else \
                    'degraded' if healthy_count > 0 else \
                    'unhealthy'

    return {
        "status": overall_status,
        "timestamp": datetime.utcnow().isoformat(),
        "last_refresh": datetime.utcnow().isoformat(),
        "data_freshness": {
            client: health.get('last_success', datetime.utcnow().isoformat())
            for client, health in all_health.items()
        },
        "healthy_clients": healthy_count,
        "total_clients": total_count,
        "clients": all_health
    }