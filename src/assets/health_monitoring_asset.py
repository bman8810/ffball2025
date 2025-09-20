"""Health monitoring Dagster asset for circuit breaker and client health tracking.

This asset collects and materializes health metrics from all API clients,
including circuit breaker states, health scores, and performance metrics
for constitutional compliance monitoring.
"""

from dagster import asset, MetadataValue, AssetMaterialization
from typing import Dict, Any, List
import pandas as pd
from datetime import datetime, timedelta

from ..lib.error_handling.circuit_breaker import circuit_breaker_manager
from ..lib.error_handling.health_monitor import health_monitor
from ..lib.error_handling.token_bucket import token_bucket_manager
from ..lib.error_handling.error_tracker import error_tracker


@asset(
    description="Circuit breaker and health monitoring data for all API clients",
    group_name="monitoring",
    compute_kind="health_check"
)
def health_monitoring_data() -> pd.DataFrame:
    """Collect health monitoring data from all API clients.

    Returns:
        DataFrame with circuit breaker states, health scores, and performance metrics
    """
    # Known API clients in the system
    api_clients = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']

    health_data = []

    for client_name in api_clients:
        try:
            # Collect circuit breaker state
            circuit_breaker = circuit_breaker_manager.get_circuit_breaker(client_name)
            cb_state = circuit_breaker.get_state() if circuit_breaker else None

            # Collect health status
            health_status = health_monitor.get_client_health(client_name)

            # Collect token bucket status
            token_bucket = token_bucket_manager.get_bucket(client_name)
            bucket_status = token_bucket.get_status() if token_bucket else None

            # Collect recent error statistics
            error_stats = error_tracker.get_error_stats(
                client_name=client_name,
                time_window_hours=1  # Last hour
            )

            # Calculate health score
            health_score = error_tracker.get_client_health_score(client_name, 24)

            # Compile health record
            health_record = {
                'client_name': client_name,
                'timestamp': datetime.utcnow(),

                # Circuit breaker metrics
                'circuit_breaker_state': cb_state.state.name if cb_state else 'UNKNOWN',
                'circuit_breaker_failure_count': cb_state.failure_count if cb_state else 0,
                'circuit_breaker_last_failure': cb_state.last_failure_time if cb_state else None,
                'circuit_breaker_next_attempt': cb_state.next_attempt_time if cb_state else None,

                # Health status metrics
                'health_status': health_status.status.value if health_status else 'unknown',
                'success_rate': health_status.success_rate if health_status else 0.0,
                'avg_response_time': health_status.avg_response_time if health_status else 0.0,
                'total_requests': health_status.total_requests if health_status else 0,
                'successful_requests': health_status.successful_requests if health_status else 0,
                'failed_requests': health_status.failed_requests if health_status else 0,
                'rate_limit_remaining': health_status.rate_limit_remaining if health_status else None,
                'is_performing_well': health_status.is_performing_well if health_status else False,

                # Token bucket metrics
                'rate_limit_capacity': bucket_status['capacity'] if bucket_status else 0,
                'rate_limit_tokens_available': bucket_status['tokens_available'] if bucket_status else 0,
                'rate_limit_refill_rate': bucket_status['refill_rate'] if bucket_status else 0,
                'rate_limit_can_make_request': bucket_status['can_make_request'] if bucket_status else True,
                'rate_limit_time_to_next_token': bucket_status['time_to_next_token'] if bucket_status else 0,

                # Error statistics
                'total_errors_1h': error_stats.get('total_errors', 0),
                'critical_errors_1h': error_stats.get('critical_errors', 0),
                'high_errors_1h': error_stats.get('high_errors', 0),
                'unresolved_errors_1h': error_stats.get('unresolved_errors', 0),
                'error_rate_1h': error_stats.get('error_rate', 0.0),

                # Constitutional compliance
                'health_score_24h': health_score,
                'constitutional_compliant': (
                    health_score >= 0.8 and  # Health score above 80%
                    (health_status.avg_response_time <= 30000 if health_status else True) and  # 30s timeout limit
                    (bucket_status['can_make_request'] if bucket_status else True)  # Not rate limited
                ),
                'meets_performance_standards': (
                    (health_status.avg_response_time <= 5000 if health_status else True) and  # 5s good performance
                    (health_status.success_rate >= 0.95 if health_status else True)  # 95% success rate
                ),
                'within_timeout_limits': (
                    health_status.avg_response_time <= 30000 if health_status else True
                ),
                'quota_usage_healthy': (
                    bucket_status['tokens_available'] / bucket_status['capacity'] > 0.1
                    if bucket_status and bucket_status['capacity'] > 0 else True
                )
            }

            health_data.append(health_record)

        except Exception as e:
            # Log error but continue with other clients
            error_record = {
                'client_name': client_name,
                'timestamp': datetime.utcnow(),
                'circuit_breaker_state': 'ERROR',
                'health_status': 'error',
                'error_message': str(e),
                'constitutional_compliant': False,
                'meets_performance_standards': False,
                'within_timeout_limits': False,
                'quota_usage_healthy': False
            }
            health_data.append(error_record)

    # Convert to DataFrame
    df = pd.DataFrame(health_data)

    # Calculate overall system health
    if not df.empty:
        system_health_score = df['health_score_24h'].mean()
        constitutional_compliance_rate = df['constitutional_compliant'].mean()
        performance_compliance_rate = df['meets_performance_standards'].mean()

        # Log materialization metadata
        context.log_event(
            AssetMaterialization(
                asset_key="health_monitoring_data",
                metadata={
                    "system_health_score": MetadataValue.float(system_health_score),
                    "constitutional_compliance_rate": MetadataValue.float(constitutional_compliance_rate),
                    "performance_compliance_rate": MetadataValue.float(performance_compliance_rate),
                    "clients_monitored": MetadataValue.int(len(df)),
                    "critical_issues": MetadataValue.int(
                        len(df[df['constitutional_compliant'] == False])
                    ),
                    "circuit_breakers_open": MetadataValue.int(
                        len(df[df['circuit_breaker_state'] == 'OPEN'])
                    ),
                    "clients_rate_limited": MetadataValue.int(
                        len(df[df['rate_limit_can_make_request'] == False])
                    ),
                    "avg_response_time_ms": MetadataValue.float(
                        df['avg_response_time'].mean()
                    ),
                    "overall_success_rate": MetadataValue.float(
                        df['success_rate'].mean()
                    )
                }
            )
        )

    return df


@asset(
    description="Circuit breaker state summary for dashboard visualization",
    group_name="monitoring",
    compute_kind="aggregation",
    deps=[health_monitoring_data]
)
def circuit_breaker_summary(health_monitoring_data: pd.DataFrame) -> Dict[str, Any]:
    """Create circuit breaker state summary for monitoring dashboards.

    Args:
        health_monitoring_data: Health monitoring DataFrame

    Returns:
        Summary dictionary with circuit breaker metrics
    """
    if health_monitoring_data.empty:
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'total_clients': 0,
            'clients_healthy': 0,
            'clients_open': 0,
            'clients_half_open': 0,
            'clients_closed': 0,
            'overall_status': 'unknown'
        }

    # Count circuit breaker states
    state_counts = health_monitoring_data['circuit_breaker_state'].value_counts().to_dict()

    total_clients = len(health_monitoring_data)
    clients_healthy = len(health_monitoring_data[
        health_monitoring_data['constitutional_compliant'] == True
    ])

    # Determine overall system status
    open_breakers = state_counts.get('OPEN', 0)
    if open_breakers > total_clients * 0.5:
        overall_status = 'critical'
    elif open_breakers > 0:
        overall_status = 'degraded'
    elif clients_healthy < total_clients * 0.8:
        overall_status = 'warning'
    else:
        overall_status = 'healthy'

    summary = {
        'timestamp': datetime.utcnow().isoformat(),
        'total_clients': total_clients,
        'clients_healthy': clients_healthy,
        'clients_open': state_counts.get('OPEN', 0),
        'clients_half_open': state_counts.get('HALF_OPEN', 0),
        'clients_closed': state_counts.get('CLOSED', 0),
        'clients_error': state_counts.get('ERROR', 0),
        'overall_status': overall_status,
        'constitutional_compliance_rate': health_monitoring_data['constitutional_compliant'].mean(),
        'performance_compliance_rate': health_monitoring_data['meets_performance_standards'].mean(),
        'avg_system_health_score': health_monitoring_data['health_score_24h'].mean(),
        'clients_rate_limited': len(health_monitoring_data[
            health_monitoring_data['rate_limit_can_make_request'] == False
        ]),
        'clients_with_critical_errors': len(health_monitoring_data[
            health_monitoring_data['critical_errors_1h'] > 0
        ])
    }

    return summary


@asset(
    description="Constitutional compliance monitoring for performance standards",
    group_name="compliance",
    compute_kind="validation",
    deps=[health_monitoring_data]
)
def constitutional_compliance_report(health_monitoring_data: pd.DataFrame) -> Dict[str, Any]:
    """Generate constitutional compliance report for performance standards.

    Args:
        health_monitoring_data: Health monitoring DataFrame

    Returns:
        Compliance report with violations and recommendations
    """
    if health_monitoring_data.empty:
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'overall_compliance': 'unknown',
            'violations': [],
            'recommendations': []
        }

    violations = []
    recommendations = []

    # Check 30-second timeout constitutional limit
    timeout_violations = health_monitoring_data[
        health_monitoring_data['within_timeout_limits'] == False
    ]
    if not timeout_violations.empty:
        for _, client in timeout_violations.iterrows():
            violations.append({
                'type': 'timeout_violation',
                'client': client['client_name'],
                'avg_response_time': client['avg_response_time'],
                'severity': 'critical',
                'message': f"Client {client['client_name']} exceeds 30-second constitutional timeout limit"
            })
            recommendations.append(f"Investigate {client['client_name']} performance issues")

    # Check quota usage health
    quota_violations = health_monitoring_data[
        health_monitoring_data['quota_usage_healthy'] == False
    ]
    if not quota_violations.empty:
        for _, client in quota_violations.iterrows():
            violations.append({
                'type': 'quota_violation',
                'client': client['client_name'],
                'tokens_available': client['rate_limit_tokens_available'],
                'capacity': client['rate_limit_capacity'],
                'severity': 'warning',
                'message': f"Client {client['client_name']} quota usage unhealthy (< 10% remaining)"
            })
            if client['client_name'] == 'odds_api_client':
                recommendations.append("Consider upgrading Odds API plan or optimizing usage")
            else:
                recommendations.append(f"Review {client['client_name']} request patterns")

    # Check circuit breaker health
    cb_violations = health_monitoring_data[
        health_monitoring_data['circuit_breaker_state'] == 'OPEN'
    ]
    if not cb_violations.empty:
        for _, client in cb_violations.iterrows():
            violations.append({
                'type': 'circuit_breaker_open',
                'client': client['client_name'],
                'failure_count': client['circuit_breaker_failure_count'],
                'severity': 'high',
                'message': f"Circuit breaker OPEN for {client['client_name']}"
            })
            recommendations.append(f"Investigate {client['client_name']} failures and reset if resolved")

    # Calculate overall compliance
    compliance_rate = health_monitoring_data['constitutional_compliant'].mean()
    if compliance_rate >= 0.95:
        overall_compliance = 'excellent'
    elif compliance_rate >= 0.8:
        overall_compliance = 'good'
    elif compliance_rate >= 0.6:
        overall_compliance = 'warning'
    else:
        overall_compliance = 'critical'

    return {
        'timestamp': datetime.utcnow().isoformat(),
        'overall_compliance': overall_compliance,
        'compliance_rate': compliance_rate,
        'total_violations': len(violations),
        'critical_violations': len([v for v in violations if v['severity'] == 'critical']),
        'violations': violations,
        'recommendations': recommendations,
        'constitutional_requirements': {
            'timeout_limit_seconds': 30,
            'min_health_score': 0.8,
            'min_success_rate': 0.95,
            'quota_warning_threshold': 0.1
        }
    }


__all__ = [
    "health_monitoring_data",
    "circuit_breaker_summary",
    "constitutional_compliance_report"
]