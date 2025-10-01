# API Contract: Opportunity-Based Waiver Recommendations

**Feature**: 006-waiver-wire-ui
**Date**: 2025-09-30
**Version**: 1.0

## Overview

This contract defines the REST API endpoints for retrieving waiver recommendations with opportunity metrics, configuring scoring weights, and managing user preferences.

---

## Endpoints

### 1. GET /api/recommendations/waiver

**Purpose**: Retrieve waiver wire recommendations with opportunity metrics

**Query Parameters**:
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `league_id` | string | Yes | - | League identifier |
| `user_id` | string | Yes | - | User identifier |
| `platform` | string | Yes | - | Platform (sleeper/espn) |
| `position_filter` | string[] | No | all | Filter by positions (comma-separated: QB,RB,WR,TE) |
| `priority_filter` | string | No | all | Filter by priority (High/Medium/Low) |
| `sort_by` | string | No | recommendation_score | Sort field (recommendation_score/opportunity_score/projected_points/trend_score/player_name) |
| `include_opportunity` | boolean | No | true | Include opportunity metrics in response |
| `include_schedule` | boolean | No | true | Include schedule data |
| `include_trends` | boolean | No | true | Include trend indicators |

**Request Example**:
```http
GET /api/recommendations/waiver?league_id=league123&user_id=user456&platform=sleeper&position_filter=RB,WR&priority_filter=High&sort_by=opportunity_score
```

**Response 200 OK**:
```json
{
  "recommendations": [
    {
      "id": "waiver_league123_user456_6797",
      "league_id": "league123",
      "user_id": "user456",
      "platform": "sleeper",
      "player_id": "6797",
      "player_name": "Calvin Ridley",
      "position": "WR",
      "nfl_team": "TEN",

      "opportunity_score": 82.5,
      "efficiency_score": 45.2,
      "schedule_strength_score": 78.0,
      "trend_score": 85.0,
      "recommendation_score": 75.3,
      "positional_need_score": 60.0,

      "priority_level": "High",
      "is_breakout_candidate": true,
      "is_monitor_candidate": false,

      "rationale": "High target volume (9 targets/game), favorable upcoming schedule (vs ARI, vs JAX). Breakout candidate if efficiency improves.",

      "opportunity_metrics": {
        "player_id": "6797",
        "season": 2025,
        "week": 4,
        "targets_per_game": 9.2,
        "snap_percentage": 0.85,
        "target_share": 0.28,
        "red_zone_targets": 3,
        "opportunity_score": 82.5,
        "data_quality_score": 1.0
      },

      "trend_indicators": [
        {
          "metric_name": "target_share",
          "previous_value": 0.18,
          "current_value": 0.28,
          "absolute_change": 0.10,
          "percent_change": 0.56,
          "trend_direction": "up",
          "is_breakout": true
        }
      ],

      "schedule": {
        "player_team": "TEN",
        "position": "WR",
        "matchups": [
          {
            "week": 5,
            "opponent_team": "ARI",
            "is_bye_week": false,
            "defensive_ranking": 32,
            "matchup_label": "Favorable"
          },
          {
            "week": 6,
            "opponent_team": "JAX",
            "is_bye_week": false,
            "defensive_ranking": 29,
            "matchup_label": "Favorable"
          },
          {
            "week": 7,
            "opponent_team": "KC",
            "is_bye_week": false,
            "defensive_ranking": 3,
            "matchup_label": "Tough"
          },
          {
            "week": 8,
            "opponent_team": null,
            "is_bye_week": true
          }
        ],
        "schedule_strength_score": 78.0
      },

      "projected_points_4wk": 68.5,
      "injury_risk_score": 85.0,
      "recent_trend_score": 85.0,
      "available_on_waiver": true,

      "generated_at": "2025-09-30T12:00:00Z",
      "is_stale": false
    }
  ],
  "count": 1,
  "filters_applied": {
    "position": ["RB", "WR"],
    "priority": "High"
  },
  "scoring_config": {
    "opportunity_weight_pct": 35.0,
    "efficiency_weight_pct": 25.0,
    "schedule_weight_pct": 20.0,
    "trend_weight_pct": 15.0,
    "positional_need_weight_pct": 5.0,
    "is_custom": false
  }
}
```

**Response 400 Bad Request**:
```json
{
  "error": "ValidationError",
  "detail": "Invalid position_filter: FOO. Valid positions: QB, RB, WR, TE, K, DEF"
}
```

**Response 404 Not Found**:
```json
{
  "error": "LeagueNotFound",
  "detail": "League league123 not found for user user456"
}
```

**Response 500 Internal Server Error**:
```json
{
  "error": "DataFetchError",
  "detail": "Failed to retrieve player stats from Feature 003 Parquet storage"
}
```

---

### 2. POST /api/recommendations/waiver/refresh

**Purpose**: Force refresh of waiver recommendations (bypass cache)

**Request Body**:
```json
{
  "league_id": "league123",
  "user_id": "user456",
  "platform": "sleeper"
}
```

**Response 200 OK**:
```json
{
  "message": "Recommendations refreshed successfully",
  "count": 10,
  "generated_at": "2025-09-30T14:30:00Z"
}
```

**Response 400 Bad Request**:
```json
{
  "error": "ValidationError",
  "detail": "Missing required field: league_id"
}
```

---

### 3. GET /api/configuration/scoring

**Purpose**: Retrieve user's scoring weight configuration

**Query Parameters**:
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `user_id` | string | Yes | - | User identifier |
| `league_id` | string | No | null | Optional league-specific config |

**Request Example**:
```http
GET /api/configuration/scoring?user_id=user456&league_id=league123
```

**Response 200 OK**:
```json
{
  "user_id": "user456",
  "league_id": "league123",
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": true,
  "updated_at": "2025-09-30T12:00:00Z"
}
```

**Response 404 Not Found** (returns defaults if no custom config exists):
```json
{
  "user_id": "user456",
  "league_id": null,
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": null
}
```

---

### 4. PUT /api/configuration/scoring

**Purpose**: Update user's scoring weight configuration

**Request Body**:
```json
{
  "user_id": "user456",
  "league_id": "league123",
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0
}
```

**Response 200 OK**:
```json
{
  "user_id": "user456",
  "league_id": "league123",
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": true,
  "updated_at": "2025-09-30T14:45:00Z",
  "message": "Scoring configuration updated successfully"
}
```

**Response 400 Bad Request** (weights don't sum to 100%):
```json
{
  "error": "ValidationError",
  "detail": "Weights must sum to 100%, got 95.0%"
}
```

**Response 400 Bad Request** (negative weight):
```json
{
  "error": "ValidationError",
  "detail": "opportunity_weight_pct must be between 0 and 100, got -5.0"
}
```

---

### 5. POST /api/configuration/scoring/reset

**Purpose**: Reset user's scoring weights to system defaults

**Request Body**:
```json
{
  "user_id": "user456",
  "league_id": "league123"
}
```

**Response 200 OK**:
```json
{
  "user_id": "user456",
  "league_id": "league123",
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": "2025-09-30T14:50:00Z",
  "message": "Scoring configuration reset to defaults"
}
```

---

## Data Schemas

### ScoringConfiguration Schema
```json
{
  "type": "object",
  "required": ["user_id"],
  "properties": {
    "user_id": {"type": "string"},
    "league_id": {"type": ["string", "null"]},
    "opportunity_weight_pct": {"type": "number", "minimum": 0, "maximum": 100},
    "efficiency_weight_pct": {"type": "number", "minimum": 0, "maximum": 100},
    "schedule_weight_pct": {"type": "number", "minimum": 0, "maximum": 100},
    "trend_weight_pct": {"type": "number", "minimum": 0, "maximum": 100},
    "positional_need_weight_pct": {"type": "number", "minimum": 0, "maximum": 100},
    "is_custom": {"type": "boolean"},
    "updated_at": {"type": "string", "format": "date-time"}
  }
}
```

### WaiverRecommendation Schema
```json
{
  "type": "object",
  "required": ["id", "player_id", "opportunity_score", "recommendation_score"],
  "properties": {
    "id": {"type": "string"},
    "league_id": {"type": "string"},
    "user_id": {"type": "string"},
    "platform": {"type": "string", "enum": ["sleeper", "espn"]},
    "player_id": {"type": "string"},
    "player_name": {"type": "string"},
    "position": {"type": "string", "enum": ["QB", "RB", "WR", "TE", "K", "DEF"]},
    "nfl_team": {"type": "string"},

    "opportunity_score": {"type": "number", "minimum": 0, "maximum": 100},
    "efficiency_score": {"type": "number", "minimum": 0, "maximum": 100},
    "schedule_strength_score": {"type": "number", "minimum": 0, "maximum": 100},
    "trend_score": {"type": "number", "minimum": 0, "maximum": 100},
    "recommendation_score": {"type": "number", "minimum": 0, "maximum": 100},
    "positional_need_score": {"type": "number", "minimum": 0, "maximum": 100},

    "priority_level": {"type": "string", "enum": ["High", "Medium", "Low"]},
    "is_breakout_candidate": {"type": "boolean"},
    "is_monitor_candidate": {"type": "boolean"},

    "rationale": {"type": "string"},

    "opportunity_metrics": {"type": ["object", "null"]},
    "trend_indicators": {"type": "array", "items": {"type": "object"}},
    "schedule": {"type": ["object", "null"]},

    "projected_points_4wk": {"type": "number"},
    "injury_risk_score": {"type": "number"},
    "recent_trend_score": {"type": "number"},
    "available_on_waiver": {"type": "boolean"},

    "generated_at": {"type": "string", "format": "date-time"},
    "is_stale": {"type": "boolean"}
  }
}
```

---

## Error Handling

### Standard Error Response Format
```json
{
  "error": "ErrorType",
  "detail": "Human-readable error message",
  "field": "Optional field name if validation error",
  "timestamp": "2025-09-30T14:00:00Z"
}
```

### Error Types
- `ValidationError`: Invalid request parameters or body
- `LeagueNotFound`: League not found for user
- `DataFetchError`: Failed to retrieve data from Feature 003 or external APIs
- `CacheError`: Failed to read/write recommendation cache
- `ConfigurationError`: Failed to save/retrieve scoring configuration

---

## Rate Limiting

**Limits**:
- GET requests: 100 requests/minute per user
- POST/PUT requests: 20 requests/minute per user
- Refresh endpoint: 10 requests/minute per user (prevent cache abuse)

**Response Headers**:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1696089600 (Unix timestamp)
```

**Response 429 Too Many Requests**:
```json
{
  "error": "RateLimitExceeded",
  "detail": "Rate limit exceeded. Please wait 30 seconds before retrying.",
  "retry_after": 30
}
```

---

## Caching Strategy

**Cache Key**: `waiver_recommendations:{league_id}:{user_id}:{platform}`

**Cache Duration**: 48 hours (stale threshold per spec)

**Cache Invalidation**:
- Manual refresh (POST `/refresh`)
- User modifies scoring configuration (PUT `/configuration/scoring`)
- Automatic invalidation after 48 hours (marked as stale, not deleted)

---

**Status**: Contract Complete | **Next**: Contract tests
