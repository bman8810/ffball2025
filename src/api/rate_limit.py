"""Rate limiting API endpoints for monitoring and managing API quotas.

This module provides REST API endpoints for querying rate limit status,
token bucket states, and quota management across all API clients.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from ..lib.error_handling.token_bucket import token_bucket_manager
from ..lib.error_handling.health_monitor import health_monitor


# Valid client names from the system
VALID_CLIENTS = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']


def get_rate_limit_status(client_name: str) -> Dict[str, Any]:
    """Get rate limit status for a specific API client.

    Args:
        client_name: Name of the API client

    Returns:
        Dictionary containing rate limit status information

    Raises:
        ValueError: If client_name is not valid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    # Get token bucket status
    bucket = token_bucket_manager.get_bucket(client_name)
    if not bucket:
        return {
            "client_name": client_name,
            "status": "not_configured",
            "message": "Rate limiting not configured for this client",
            "timestamp": datetime.utcnow().isoformat()
        }

    bucket_status = bucket.get_status()
    usage_stats = bucket.get_usage_stats()

    # Get health status for context
    health_status = health_monitor.get_client_health(client_name)
    health_dict = health_status.to_dict() if health_status else {}

    # Calculate quota usage percentage and projections
    tokens_consumed = usage_stats.get('tokens_consumed_total', 0)
    capacity = bucket_status.get('capacity', 1)
    usage_percentage = (tokens_consumed / capacity) * 100 if capacity > 0 else 0

    # Calculate refill information
    refill_rate = bucket_status.get('refill_rate', 0)
    tokens_available = bucket_status.get('tokens_available', 0)
    time_to_full = (capacity - tokens_available) / refill_rate if refill_rate > 0 else 0

    return {
        "client_name": client_name,
        "rate_limit": {
            "capacity": bucket_status.get('capacity'),
            "tokens_available": bucket_status.get('tokens_available'),
            "refill_rate": bucket_status.get('refill_rate'),
            "refill_rate_description": f"{refill_rate * 3600:.2f} tokens per hour" if refill_rate > 0 else "No refill",
            "can_make_request": bucket_status.get('can_make_request'),
            "time_to_next_token": bucket_status.get('time_to_next_token'),
            "time_to_full_capacity": round(time_to_full, 2)
        },
        "usage": {
            "tokens_consumed_total": usage_stats.get('tokens_consumed_total'),
            "requests_made_total": usage_stats.get('requests_made_total'),
            "usage_percentage": round(usage_percentage, 2),
            "average_tokens_per_request": usage_stats.get('average_tokens_per_request', 0)
        },
        "health_context": {
            "status": health_dict.get('status'),
            "success_rate": health_dict.get('success_rate'),
            "avg_response_time": health_dict.get('avg_response_time'),
            "rate_limit_remaining": health_dict.get('rate_limit_remaining')
        },
        "constitutional_compliance": {
            "within_quota": usage_percentage < 90,  # Warning at 90% usage
            "performance_compliant": health_dict.get('is_performing_well', False),
            "quota_type": get_quota_description(client_name)
        },
        "timestamp": datetime.utcnow().isoformat()
    }


def get_all_rate_limits() -> Dict[str, Any]:
    """Get rate limit status for all API clients.

    Returns:
        Dictionary containing rate limit status for all clients
    """
    all_status = {}
    summary = {
        "total_clients": len(VALID_CLIENTS),
        "clients_with_quota_issues": 0,
        "clients_at_capacity": 0,
        "clients_healthy": 0
    }

    for client_name in VALID_CLIENTS:
        try:
            client_status = get_rate_limit_status(client_name)
            all_status[client_name] = client_status

            # Update summary statistics
            usage_percentage = client_status.get('usage', {}).get('usage_percentage', 0)
            can_make_request = client_status.get('rate_limit', {}).get('can_make_request', True)
            is_healthy = client_status.get('constitutional_compliance', {}).get('within_quota', True)

            if usage_percentage >= 90:
                summary["clients_with_quota_issues"] += 1

            if not can_make_request:
                summary["clients_at_capacity"] += 1

            if is_healthy and can_make_request:
                summary["clients_healthy"] += 1

        except Exception as e:
            all_status[client_name] = {
                "client_name": client_name,
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }

    # Calculate overall system health
    health_percentage = (summary["clients_healthy"] / summary["total_clients"]) * 100
    overall_status = "healthy"
    if health_percentage < 50:
        overall_status = "critical"
    elif health_percentage < 75:
        overall_status = "degraded"

    return {
        "overall_status": overall_status,
        "summary": summary,
        "health_percentage": round(health_percentage, 1),
        "clients": all_status,
        "timestamp": datetime.utcnow().isoformat()
    }


def reset_rate_limit(client_name: str, reason: str = "Manual reset") -> Dict[str, Any]:
    """Reset rate limit bucket for a specific client.

    Args:
        client_name: Name of the API client
        reason: Reason for the reset

    Returns:
        Dictionary with reset status

    Raises:
        ValueError: If client_name is not valid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    if not reason or not reason.strip():
        reason = "Manual reset"

    # Get token bucket
    bucket = token_bucket_manager.get_bucket(client_name)
    if not bucket:
        return {
            "client_name": client_name,
            "success": False,
            "message": "Rate limiting not configured for this client",
            "timestamp": datetime.utcnow().isoformat()
        }

    # Get status before reset
    before_status = bucket.get_status()

    # Reset the bucket
    bucket.reset()

    # Get status after reset
    after_status = bucket.get_status()

    return {
        "client_name": client_name,
        "success": True,
        "reason": reason.strip(),
        "before_reset": {
            "tokens_available": before_status.get('tokens_available'),
            "usage_percentage": before_status.get('usage_percentage')
        },
        "after_reset": {
            "tokens_available": after_status.get('tokens_available'),
            "usage_percentage": after_status.get('usage_percentage')
        },
        "message": f"Rate limit reset for {client_name}",
        "timestamp": datetime.utcnow().isoformat()
    }


def get_quota_projections(client_name: str, days_ahead: int = 30) -> Dict[str, Any]:
    """Get quota usage projections for a client.

    Args:
        client_name: Name of the API client
        days_ahead: Number of days to project ahead

    Returns:
        Dictionary with quota projections

    Raises:
        ValueError: If parameters are invalid
    """
    if client_name not in VALID_CLIENTS:
        raise ValueError(f"Invalid client name: {client_name}. Valid clients: {VALID_CLIENTS}")

    if days_ahead <= 0 or days_ahead > 365:
        raise ValueError("days_ahead must be between 1 and 365")

    # Get current token bucket status
    bucket = token_bucket_manager.get_bucket(client_name)
    if not bucket:
        return {
            "client_name": client_name,
            "error": "Rate limiting not configured for this client",
            "timestamp": datetime.utcnow().isoformat()
        }

    bucket_status = bucket.get_status()
    usage_stats = bucket.get_usage_stats()

    # Calculate current usage rate (tokens per day)
    tokens_consumed = usage_stats.get('tokens_consumed_total', 0)
    requests_made = usage_stats.get('requests_made_total', 0)

    # Simple projection based on current usage (this could be enhanced with historical data)
    if requests_made > 0:
        tokens_per_request = tokens_consumed / requests_made
        # Assume current request rate continues
        daily_requests = requests_made  # This is a simplification
        daily_token_usage = daily_requests * tokens_per_request
    else:
        daily_token_usage = 0

    # Project usage for the specified period
    projected_usage = daily_token_usage * days_ahead
    capacity = bucket_status.get('capacity', 1)
    refill_rate = bucket_status.get('refill_rate', 0)
    total_refill = refill_rate * 86400 * days_ahead  # seconds in a day * days

    net_usage = projected_usage - total_refill
    will_exceed_quota = net_usage > capacity

    # Calculate when quota might be exceeded
    days_until_quota_exceeded = None
    if daily_token_usage > (refill_rate * 86400):  # Daily usage > daily refill
        net_daily_usage = daily_token_usage - (refill_rate * 86400)
        current_available = bucket_status.get('tokens_available', 0)
        days_until_quota_exceeded = current_available / net_daily_usage if net_daily_usage > 0 else None

    return {
        "client_name": client_name,
        "projection_period": f"{days_ahead} days",
        "current_status": {
            "tokens_available": bucket_status.get('tokens_available'),
            "capacity": capacity,
            "usage_percentage": bucket_status.get('usage_percentage')
        },
        "usage_analysis": {
            "tokens_consumed_total": tokens_consumed,
            "requests_made_total": requests_made,
            "estimated_daily_usage": round(daily_token_usage, 2),
            "estimated_daily_refill": round(refill_rate * 86400, 2)
        },
        "projections": {
            "projected_total_usage": round(projected_usage, 2),
            "projected_total_refill": round(total_refill, 2),
            "net_usage": round(net_usage, 2),
            "will_exceed_quota": will_exceed_quota,
            "days_until_quota_exceeded": round(days_until_quota_exceeded, 1) if days_until_quota_exceeded else None
        },
        "recommendations": get_quota_recommendations(client_name, will_exceed_quota, days_until_quota_exceeded),
        "timestamp": datetime.utcnow().isoformat()
    }


def get_quota_description(client_name: str) -> str:
    """Get human-readable quota description for a client.

    Args:
        client_name: Name of the API client

    Returns:
        String describing the quota limits
    """
    quota_descriptions = {
        "odds_api_client": "500 requests per month (The Odds API free tier)",
        "sleeper_api_client": "100 requests per minute (conservative rate limiting)",
        "nfl_data_client": "60 requests per minute (local caching available)"
    }
    return quota_descriptions.get(client_name, "Unknown quota configuration")


def get_quota_recommendations(client_name: str, will_exceed: bool, days_until_exceeded: Optional[float]) -> List[str]:
    """Get recommendations based on quota projections.

    Args:
        client_name: Name of the API client
        will_exceed: Whether quota will be exceeded
        days_until_exceeded: Days until quota exceeded (if applicable)

    Returns:
        List of recommendation strings
    """
    recommendations = []

    if will_exceed:
        recommendations.append("⚠️ Quota will be exceeded at current usage rate")

        if days_until_exceeded and days_until_exceeded < 7:
            recommendations.append("🚨 Quota exhaustion within 1 week - immediate action required")
        elif days_until_exceeded and days_until_exceeded < 30:
            recommendations.append("⚠️ Quota exhaustion within 1 month - monitor usage closely")

        if client_name == "odds_api_client":
            recommendations.extend([
                "Consider upgrading to paid The Odds API plan",
                "Implement more aggressive caching to reduce API calls",
                "Prioritize essential data fetching only"
            ])
        else:
            recommendations.extend([
                "Review usage patterns for optimization opportunities",
                "Consider implementing request batching",
                "Add more intelligent caching"
            ])
    else:
        recommendations.append("✅ Current usage is within sustainable limits")

        if client_name == "odds_api_client":
            recommendations.append("Monitor usage carefully due to low monthly quota")

    return recommendations


__all__ = [
    "get_rate_limit_status",
    "get_all_rate_limits",
    "reset_rate_limit",
    "get_quota_projections"
]