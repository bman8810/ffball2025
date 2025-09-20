"""Error tracking Dagster asset for collecting and analyzing error events.

This asset materializes error event data from the error tracker,
providing analytics, trend detection, and alert generation for
error monitoring and incident response.
"""

from dagster import asset, MetadataValue, AssetMaterialization
from typing import Dict, Any, List, Optional
import pandas as pd
from datetime import datetime, timedelta

from ..lib.error_handling.error_tracker import error_tracker
from ..models.error_event import ErrorSeverity, ErrorCategory


@asset(
    description="Error event data collection and analysis for all API clients",
    group_name="monitoring",
    compute_kind="error_analytics"
)
def error_tracking_data() -> pd.DataFrame:
    """Collect and analyze error events from all API clients.

    Returns:
        DataFrame with error events and analytics for the last 24 hours
    """
    # Collect error events for the last 24 hours
    since = datetime.utcnow() - timedelta(hours=24)

    # Get all error events (no client filter)
    error_events = error_tracker.get_events(
        since=since,
        limit=1000  # Get up to 1000 recent events
    )

    if not error_events:
        # Return empty DataFrame with expected columns
        return pd.DataFrame(columns=[
            'event_id', 'timestamp', 'client_name', 'error_category', 'severity',
            'error_type', 'error_message', 'endpoint', 'response_code', 'resolved',
            'resolution_time', 'context'
        ])

    # Convert error events to DataFrame records
    error_data = []
    for event in error_events:
        error_record = {
            'event_id': event.event_id,
            'timestamp': event.timestamp,
            'client_name': event.client_name,
            'error_category': event.error_category.value,
            'severity': event.severity.value,
            'error_type': event.error_type,
            'error_message': event.error_message,
            'endpoint': event.endpoint,
            'response_code': event.response_code,
            'resolved': event.resolved,
            'resolution_time': event.resolution_time,
            'resolution_notes': event.resolution_notes,
            'retry_count': event.retry_count,
            'circuit_breaker_state': event.circuit_breaker_state,
            'rate_limit_exceeded': event.rate_limit_exceeded,
            'context': event.context
        }
        error_data.append(error_record)

    df = pd.DataFrame(error_data)

    # Add time-based columns for analysis
    df['hour'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.day_name()
    df['age_hours'] = (datetime.utcnow() - df['timestamp']).dt.total_seconds() / 3600

    # Calculate error analytics
    if not df.empty:
        total_errors = len(df)
        critical_errors = len(df[df['severity'] == 'critical'])
        unresolved_errors = len(df[df['resolved'] == False])
        error_rate_1h = len(df[df['age_hours'] <= 1])
        error_rate_24h = len(df)

        # Error distribution by client
        client_errors = df['client_name'].value_counts().to_dict()

        # Error distribution by category
        category_errors = df['error_category'].value_counts().to_dict()

        # Error distribution by severity
        severity_errors = df['severity'].value_counts().to_dict()

        # Average resolution time for resolved errors
        resolved_df = df[df['resolved'] == True]
        avg_resolution_time = (
            resolved_df['resolution_time'] - resolved_df['timestamp']
        ).dt.total_seconds().mean() / 60 if not resolved_df.empty else 0

        # Detect error patterns
        error_patterns = error_tracker.detect_error_patterns(min_occurrences=3)

        # Log materialization metadata
        context.log_event(
            AssetMaterialization(
                asset_key="error_tracking_data",
                metadata={
                    "total_errors_24h": MetadataValue.int(total_errors),
                    "critical_errors_24h": MetadataValue.int(critical_errors),
                    "unresolved_errors": MetadataValue.int(unresolved_errors),
                    "error_rate_1h": MetadataValue.int(error_rate_1h),
                    "avg_resolution_time_minutes": MetadataValue.float(avg_resolution_time),
                    "error_patterns_detected": MetadataValue.int(len(error_patterns)),
                    "most_errors_client": MetadataValue.text(
                        max(client_errors, key=client_errors.get) if client_errors else "none"
                    ),
                    "most_common_category": MetadataValue.text(
                        max(category_errors, key=category_errors.get) if category_errors else "none"
                    ),
                    "clients_with_errors": MetadataValue.int(df['client_name'].nunique()),
                    "error_spike_detected": MetadataValue.bool(error_rate_1h > 10)
                }
            )
        )

    return df


@asset(
    description="Error analytics and trend analysis",
    group_name="monitoring",
    compute_kind="analytics",
    deps=[error_tracking_data]
)
def error_analytics_summary(error_tracking_data: pd.DataFrame) -> Dict[str, Any]:
    """Generate error analytics summary with trends and insights.

    Args:
        error_tracking_data: Error events DataFrame

    Returns:
        Analytics summary with trends, patterns, and alerts
    """
    if error_tracking_data.empty:
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'summary': {
                'total_errors': 0,
                'error_rate_trend': 'stable',
                'most_problematic_client': None,
                'alert_level': 'green'
            },
            'trends': {},
            'patterns': [],
            'recommendations': []
        }

    df = error_tracking_data

    # Calculate error trends by hour
    hourly_errors = df.groupby('hour').size().to_dict()

    # Calculate error trends by client
    client_trends = df.groupby(['client_name', 'hour']).size().unstack(fill_value=0)

    # Identify peak error hours
    peak_hours = sorted(hourly_errors.items(), key=lambda x: x[1], reverse=True)[:3]

    # Identify most problematic client
    client_error_counts = df['client_name'].value_counts()
    most_problematic_client = client_error_counts.index[0] if not client_error_counts.empty else None

    # Calculate error rate trend (last 6 hours vs previous 6 hours)
    recent_errors = len(df[df['age_hours'] <= 6])
    previous_errors = len(df[(df['age_hours'] > 6) & (df['age_hours'] <= 12)])

    if previous_errors == 0:
        error_rate_trend = 'new' if recent_errors > 0 else 'stable'
    else:
        trend_ratio = recent_errors / previous_errors
        if trend_ratio > 1.5:
            error_rate_trend = 'increasing'
        elif trend_ratio < 0.5:
            error_rate_trend = 'decreasing'
        else:
            error_rate_trend = 'stable'

    # Determine alert level
    critical_errors = len(df[df['severity'] == 'critical'])
    unresolved_errors = len(df[df['resolved'] == False])

    if critical_errors > 5 or unresolved_errors > 20:
        alert_level = 'red'
    elif critical_errors > 2 or unresolved_errors > 10 or error_rate_trend == 'increasing':
        alert_level = 'yellow'
    else:
        alert_level = 'green'

    # Generate recommendations
    recommendations = []

    if most_problematic_client:
        client_errors = client_error_counts[most_problematic_client]
        if client_errors > 10:
            recommendations.append(f"Investigate {most_problematic_client} - {client_errors} errors in 24h")

    if critical_errors > 0:
        recommendations.append(f"Address {critical_errors} critical errors immediately")

    if unresolved_errors > 5:
        recommendations.append(f"Resolve {unresolved_errors} outstanding error events")

    if error_rate_trend == 'increasing':
        recommendations.append("Error rate is increasing - monitor for system issues")

    # Detect error patterns
    error_patterns = []

    # Check for error spikes by hour
    avg_hourly_errors = sum(hourly_errors.values()) / len(hourly_errors) if hourly_errors else 0
    for hour, count in hourly_errors.items():
        if count > avg_hourly_errors * 2:
            error_patterns.append({
                'type': 'hourly_spike',
                'description': f"Error spike at hour {hour} ({count} errors)",
                'severity': 'medium' if count > avg_hourly_errors * 3 else 'low'
            })

    # Check for repeated error messages
    message_counts = df['error_message'].value_counts()
    for message, count in message_counts.head(5).items():
        if count >= 5:  # Same error message 5+ times
            error_patterns.append({
                'type': 'repeated_error',
                'description': f"Repeated error: {message[:100]}... ({count} occurrences)",
                'severity': 'high' if count >= 10 else 'medium'
            })

    return {
        'timestamp': datetime.utcnow().isoformat(),
        'summary': {
            'total_errors': len(df),
            'critical_errors': critical_errors,
            'unresolved_errors': unresolved_errors,
            'error_rate_trend': error_rate_trend,
            'most_problematic_client': most_problematic_client,
            'alert_level': alert_level,
            'avg_resolution_time_minutes': (
                df[df['resolved'] == True]['resolution_time'] -
                df[df['resolved'] == True]['timestamp']
            ).dt.total_seconds().mean() / 60 if len(df[df['resolved'] == True]) > 0 else 0
        },
        'trends': {
            'hourly_distribution': hourly_errors,
            'peak_error_hours': [{'hour': h, 'count': c} for h, c in peak_hours],
            'client_error_counts': client_error_counts.to_dict(),
            'category_distribution': df['error_category'].value_counts().to_dict(),
            'severity_distribution': df['severity'].value_counts().to_dict()
        },
        'patterns': error_patterns,
        'recommendations': recommendations,
        'time_analysis': {
            'recent_6h_errors': recent_errors,
            'previous_6h_errors': previous_errors,
            'trend_ratio': recent_errors / previous_errors if previous_errors > 0 else None
        }
    }


@asset(
    description="Error event alerts and notifications",
    group_name="monitoring",
    compute_kind="alerting",
    deps=[error_analytics_summary]
)
def error_alert_summary(error_analytics_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Generate error alerts and notifications for incident response.

    Args:
        error_analytics_summary: Error analytics summary

    Returns:
        Alert summary with actionable notifications
    """
    alerts = []
    notifications = []

    summary = error_analytics_summary.get('summary', {})
    trends = error_analytics_summary.get('trends', {})
    patterns = error_analytics_summary.get('patterns', [])

    alert_level = summary.get('alert_level', 'green')
    critical_errors = summary.get('critical_errors', 0)
    unresolved_errors = summary.get('unresolved_errors', 0)

    # Critical alerts
    if critical_errors > 5:
        alerts.append({
            'level': 'critical',
            'type': 'high_critical_error_count',
            'message': f"{critical_errors} critical errors in the last 24 hours",
            'action_required': 'Immediate investigation required',
            'urgency': 'high'
        })

    if unresolved_errors > 20:
        alerts.append({
            'level': 'critical',
            'type': 'high_unresolved_count',
            'message': f"{unresolved_errors} unresolved errors",
            'action_required': 'Review and resolve outstanding errors',
            'urgency': 'high'
        })

    # Warning alerts
    if summary.get('error_rate_trend') == 'increasing':
        alerts.append({
            'level': 'warning',
            'type': 'increasing_error_rate',
            'message': 'Error rate is increasing compared to previous period',
            'action_required': 'Monitor system health and investigate causes',
            'urgency': 'medium'
        })

    # Pattern-based alerts
    high_severity_patterns = [p for p in patterns if p.get('severity') == 'high']
    if high_severity_patterns:
        for pattern in high_severity_patterns:
            alerts.append({
                'level': 'warning',
                'type': 'error_pattern_detected',
                'message': pattern['description'],
                'action_required': 'Investigate pattern and implement fixes',
                'urgency': 'medium'
            })

    # Client-specific alerts
    most_problematic = summary.get('most_problematic_client')
    if most_problematic:
        client_count = trends.get('client_error_counts', {}).get(most_problematic, 0)
        if client_count > 15:
            alerts.append({
                'level': 'warning',
                'type': 'client_error_spike',
                'message': f"{most_problematic} has {client_count} errors",
                'action_required': f'Investigate {most_problematic} health and configuration',
                'urgency': 'medium'
            })

    # Generate notifications based on alert level
    if alert_level == 'red':
        notifications.append({
            'type': 'email',
            'recipients': ['ops-team@company.com'],
            'subject': 'CRITICAL: High error rate detected in Fantasy Football API',
            'message': f'Critical errors: {critical_errors}, Unresolved: {unresolved_errors}'
        })
        notifications.append({
            'type': 'slack',
            'channel': '#alerts',
            'message': f'🚨 CRITICAL: Fantasy Football API error alert - {len(alerts)} active alerts'
        })
    elif alert_level == 'yellow':
        notifications.append({
            'type': 'slack',
            'channel': '#monitoring',
            'message': f'⚠️ WARNING: Fantasy Football API monitoring - {len(alerts)} active alerts'
        })

    return {
        'timestamp': datetime.utcnow().isoformat(),
        'alert_level': alert_level,
        'total_alerts': len(alerts),
        'critical_alerts': len([a for a in alerts if a['level'] == 'critical']),
        'warning_alerts': len([a for a in alerts if a['level'] == 'warning']),
        'alerts': alerts,
        'notifications': notifications,
        'next_review_time': (datetime.utcnow() + timedelta(hours=1)).isoformat(),
        'escalation_required': alert_level == 'red' and len(alerts) > 3
    }


__all__ = [
    "error_tracking_data",
    "error_analytics_summary",
    "error_alert_summary"
]