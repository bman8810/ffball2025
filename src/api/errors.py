"""Error tracking API endpoints for monitoring error events.

This module provides REST API endpoints for querying and managing
error events across all API clients in the system.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from ..lib.error_handling.error_tracker import error_tracker
from ..models.error_event import ErrorEvent, ErrorSeverity, ErrorCategory


def get_error_events(
    client_name: Optional[str] = None,
    since_hours: int = 24,
    severity: Optional[str] = None,
    category: Optional[str] = None,
    resolved: Optional[bool] = None,
    limit: int = 100
) -> Dict[str, Any]:
    """Get error events with filtering options.

    Args:
        client_name: Filter by specific client name
        since_hours: Hours to look back for events (default: 24)
        severity: Filter by severity level (low, medium, high, critical)
        category: Filter by error category
        resolved: Filter by resolution status
        limit: Maximum number of events to return

    Returns:
        Dictionary with error events and metadata

    Raises:
        ValueError: If parameters are invalid
    """
    # Validate parameters
    if since_hours <= 0 or since_hours > 168:  # Max 1 week
        raise ValueError("since_hours must be between 1 and 168 (1 week)")

    if limit <= 0 or limit > 1000:
        raise ValueError("limit must be between 1 and 1000")

    # Parse severity
    severity_enum = None
    if severity:
        try:
            severity_enum = ErrorSeverity(severity.lower())
        except ValueError:
            raise ValueError(f"Invalid severity: {severity}. Valid values: low, medium, high, critical")

    # Parse category
    category_enum = None
    if category:
        try:
            category_enum = ErrorCategory(category.lower())
        except ValueError:
            valid_categories = [cat.value for cat in ErrorCategory]
            raise ValueError(f"Invalid category: {category}. Valid values: {', '.join(valid_categories)}")

    # Calculate since timestamp
    since = datetime.utcnow() - timedelta(hours=since_hours)

    # Get filtered events
    events = error_tracker.get_events(
        client_name=client_name,
        since=since,
        severity=severity_enum,
        category=category_enum,
        resolved=resolved,
        limit=limit
    )

    # Get summary statistics
    stats = error_tracker.get_error_stats(client_name=client_name, time_window_hours=since_hours)

    return {
        "events": [event.to_dict() for event in events],
        "total_events": len(events),
        "stats": stats,
        "filters": {
            "client_name": client_name,
            "since_hours": since_hours,
            "severity": severity,
            "category": category,
            "resolved": resolved,
            "limit": limit
        },
        "timestamp": datetime.utcnow().isoformat()
    }


def get_error_stats(
    client_name: Optional[str] = None,
    time_window_hours: int = 24
) -> Dict[str, Any]:
    """Get error statistics and analytics.

    Args:
        client_name: Filter by specific client name
        time_window_hours: Time window for analysis (default: 24 hours)

    Returns:
        Dictionary with error statistics and trends

    Raises:
        ValueError: If parameters are invalid
    """
    if time_window_hours <= 0 or time_window_hours > 168:  # Max 1 week
        raise ValueError("time_window_hours must be between 1 and 168 (1 week)")

    # Get basic statistics
    stats = error_tracker.get_error_stats(
        client_name=client_name,
        time_window_hours=time_window_hours
    )

    # Get error patterns
    patterns = error_tracker.detect_error_patterns(min_occurrences=2)

    # Get health scores for all clients or specific client
    health_scores = {}
    if client_name:
        health_scores[client_name] = error_tracker.get_client_health_score(
            client_name, time_window_hours
        )
    else:
        # Get health scores for common clients
        common_clients = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']
        for client in common_clients:
            health_scores[client] = error_tracker.get_client_health_score(
                client, time_window_hours
            )

    return {
        "statistics": stats,
        "error_patterns": patterns,
        "health_scores": health_scores,
        "analysis_window": {
            "hours": time_window_hours,
            "start_time": (datetime.utcnow() - timedelta(hours=time_window_hours)).isoformat(),
            "end_time": datetime.utcnow().isoformat()
        },
        "timestamp": datetime.utcnow().isoformat()
    }


def resolve_error_event(event_id: str, resolution_notes: str) -> Dict[str, Any]:
    """Mark an error event as resolved.

    Args:
        event_id: ID of the error event to resolve
        resolution_notes: Notes describing how the error was resolved

    Returns:
        Dictionary with resolution status

    Raises:
        ValueError: If event_id or resolution_notes are invalid
    """
    if not event_id or not event_id.strip():
        raise ValueError("event_id is required")

    if not resolution_notes or not resolution_notes.strip():
        raise ValueError("resolution_notes are required")

    # Attempt to resolve the event
    success = error_tracker.mark_resolved(event_id, resolution_notes.strip())

    return {
        "event_id": event_id,
        "resolved": success,
        "resolution_notes": resolution_notes.strip() if success else None,
        "message": "Event marked as resolved" if success else "Event not found",
        "timestamp": datetime.utcnow().isoformat()
    }


def get_client_error_summary(client_name: str) -> Dict[str, Any]:
    """Get comprehensive error summary for a specific client.

    Args:
        client_name: Name of the API client

    Returns:
        Dictionary with client-specific error summary

    Raises:
        ValueError: If client_name is invalid
    """
    if not client_name or not client_name.strip():
        raise ValueError("client_name is required")

    client_name = client_name.strip().lower()

    # Get events for different time windows
    recent_events = error_tracker.get_events(
        client_name=client_name,
        since=datetime.utcnow() - timedelta(hours=1),
        limit=50
    )

    daily_events = error_tracker.get_events(
        client_name=client_name,
        since=datetime.utcnow() - timedelta(hours=24),
        limit=200
    )

    # Get statistics for different time windows
    hourly_stats = error_tracker.get_error_stats(client_name, 1)
    daily_stats = error_tracker.get_error_stats(client_name, 24)
    weekly_stats = error_tracker.get_error_stats(client_name, 168)

    # Get health scores for different time windows
    hourly_health = error_tracker.get_client_health_score(client_name, 1)
    daily_health = error_tracker.get_client_health_score(client_name, 24)
    weekly_health = error_tracker.get_client_health_score(client_name, 168)

    # Calculate trends
    health_trend = "stable"
    if hourly_health > daily_health:
        health_trend = "improving"
    elif hourly_health < daily_health:
        health_trend = "declining"

    return {
        "client_name": client_name,
        "recent_events": [event.to_dict() for event in recent_events[-10:]],  # Last 10 events
        "recent_event_count": len(recent_events),
        "daily_event_count": len(daily_events),
        "statistics": {
            "1_hour": hourly_stats,
            "24_hours": daily_stats,
            "7_days": weekly_stats
        },
        "health_scores": {
            "1_hour": round(hourly_health, 3),
            "24_hours": round(daily_health, 3),
            "7_days": round(weekly_health, 3),
            "trend": health_trend
        },
        "critical_issues": len([
            event for event in recent_events
            if event.severity == ErrorSeverity.CRITICAL and not event.resolved
        ]),
        "unresolved_issues": len([
            event for event in daily_events if not event.resolved
        ]),
        "timestamp": datetime.utcnow().isoformat()
    }


def clear_old_error_events(older_than_hours: int = 168) -> Dict[str, Any]:
    """Clear error events older than specified hours.

    Args:
        older_than_hours: Hours threshold for clearing events (default: 1 week)

    Returns:
        Dictionary with cleanup results

    Raises:
        ValueError: If older_than_hours is invalid
    """
    if older_than_hours <= 0 or older_than_hours > 8760:  # Max 1 year
        raise ValueError("older_than_hours must be between 1 and 8760 (1 year)")

    cleared_count = error_tracker.clear_old_events(older_than_hours)

    return {
        "cleared_count": cleared_count,
        "threshold_hours": older_than_hours,
        "cutoff_time": (datetime.utcnow() - timedelta(hours=older_than_hours)).isoformat(),
        "timestamp": datetime.utcnow().isoformat()
    }


__all__ = [
    "get_error_events",
    "get_error_stats",
    "resolve_error_event",
    "get_client_error_summary",
    "clear_old_error_events"
]