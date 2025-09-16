# Fantasy Football Projection System API Documentation

## Overview

The Fantasy Football Projection System provides a REST API for accessing player projections, waiver recommendations, league standings, and historical accuracy data. This document provides comprehensive documentation for all available endpoints.

**Base URL**: `https://api.ffball2025.com/v1`
**Authentication**: Bearer token required for all endpoints
**Content-Type**: `application/json`

## Table of Contents

- [Authentication](#authentication)
- [Common Parameters](#common-parameters)
- [Error Handling](#error-handling)
- [Rate Limits](#rate-limits)
- [Endpoints](#endpoints)
  - [Leagues](#leagues)
  - [Players](#players)
  - [Projections](#projections)
  - [Waivers](#waivers)
  - [Rankings](#rankings)
  - [Matchups](#matchups)
  - [Accuracy](#accuracy)
  - [Jobs](#jobs)

---

## Authentication

All API requests require authentication using Bearer tokens in the Authorization header:

```http
Authorization: Bearer your-api-token-here
```

**Example Request**:
```bash
curl -H "Authorization: Bearer abc123def456" \
     -H "Content-Type: application/json" \
     https://api.ffball2025.com/v1/leagues
```

---

## Common Parameters

### Query Parameters

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `season` | integer | NFL season year | `2024` |
| `week` | integer | NFL week (1-18 regular, 19-22 playoffs) | `5` |
| `position` | string | Player position filter | `QB`, `RB`, `WR`, `TE` |
| `league_id` | integer | League identifier | `12345` |
| `limit` | integer | Maximum results to return (default: 50, max: 500) | `100` |
| `offset` | integer | Results offset for pagination (default: 0) | `50` |

### Response Format

All responses follow this structure:

```json
{
  "success": true,
  "data": { /* endpoint-specific data */ },
  "metadata": {
    "count": 25,
    "total": 250,
    "offset": 0,
    "limit": 50
  },
  "timestamp": "2024-09-16T10:30:00Z"
}
```

---

## Error Handling

### Error Response Format

```json
{
  "success": false,
  "error": {
    "code": "INVALID_PARAMETER",
    "message": "Week must be between 1 and 22",
    "details": {
      "parameter": "week",
      "provided": 25,
      "valid_range": "1-22"
    }
  },
  "timestamp": "2024-09-16T10:30:00Z"
}
```

### Common Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHORIZED` | 401 | Invalid or missing authentication token |
| `FORBIDDEN` | 403 | Insufficient permissions for requested resource |
| `NOT_FOUND` | 404 | Requested resource does not exist |
| `INVALID_PARAMETER` | 400 | Invalid parameter value provided |
| `RATE_LIMITED` | 429 | Too many requests, rate limit exceeded |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

---

## Rate Limits

| Plan | Requests per minute | Daily limit |
|------|--------------------|-----------  |
| Free | 60 | 1,000 |
| Pro | 300 | 10,000 |
| Enterprise | 1,000 | 50,000 |

Rate limit headers are included in all responses:
- `X-RateLimit-Limit`: Requests per minute limit
- `X-RateLimit-Remaining`: Remaining requests in current window
- `X-RateLimit-Reset`: Unix timestamp when limit resets

---

## Endpoints

### Leagues

#### List Leagues

Get all leagues for authenticated user.

**Request**:
```http
GET /leagues
```

**Response**:
```json
{
  "success": true,
  "data": {
    "leagues": [
      {
        "id": 12345,
        "name": "Championship League",
        "scoring_type": "ppr",
        "roster_slots": {
          "QB": 1,
          "RB": 2,
          "WR": 3,
          "TE": 1,
          "FLEX": 2,
          "K": 1,
          "DEF": 1,
          "BENCH": 7
        },
        "created_at": "2024-08-15T14:30:00Z",
        "current_week": 5
      }
    ]
  }
}
```

#### Get League Details

**Request**:
```http
GET /leagues/{league_id}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "league": {
      "id": 12345,
      "name": "Championship League",
      "scoring_type": "ppr",
      "teams": [
        {
          "id": 1,
          "name": "Team Alpha",
          "owner": "john.doe@example.com",
          "wins": 3,
          "losses": 1,
          "points_for": 487.2,
          "points_against": 445.8
        }
      ],
      "settings": {
        "trade_deadline": "2024-11-19",
        "playoff_weeks": [15, 16, 17],
        "waiver_type": "faab",
        "faab_budget": 1000
      }
    }
  }
}
```

### Players

#### List Players

**Request**:
```http
GET /players?position=QB&active=true
```

**Parameters**:
- `position` (optional): Filter by position
- `team` (optional): Filter by team code
- `active` (optional): Filter active players (default: true)

**Response**:
```json
{
  "success": true,
  "data": {
    "players": [
      {
        "id": 1001,
        "name": "Josh Allen",
        "position": "QB",
        "team": "BUF",
        "active": true,
        "age": 28,
        "experience": 6,
        "college": "Wyoming"
      }
    ]
  }
}
```

#### Get Player Details

**Request**:
```http
GET /players/{player_id}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "player": {
      "id": 1001,
      "name": "Josh Allen",
      "position": "QB",
      "team": "BUF",
      "recent_stats": [
        {
          "week": 4,
          "season": 2024,
          "pass_yards": 321,
          "pass_touchdowns": 3,
          "interceptions": 1,
          "rush_yards": 42,
          "fantasy_points": 26.8
        }
      ],
      "season_stats": {
        "games": 4,
        "pass_yards": 1247,
        "pass_touchdowns": 11,
        "interceptions": 3,
        "total_fantasy_points": 98.5
      }
    }
  }
}
```

### Projections

#### Get Weekly Projections

Get player projections for a specific week and league.

**Request**:
```http
GET /projections?league_id=12345&season=2024&week=5&position=QB
```

**Parameters**:
- `league_id` (required): League identifier
- `season` (required): NFL season
- `week` (required): NFL week
- `position` (optional): Filter by position
- `min_projection` (optional): Minimum projected points
- `uncertainty` (optional): Include uncertainty bands (default: false)

**Response**:
```json
{
  "success": true,
  "data": {
    "projections": [
      {
        "player_id": 1001,
        "player_name": "Josh Allen",
        "position": "QB",
        "team": "BUF",
        "projected_points": 22.4,
        "projected_stats": {
          "pass_yards": 289,
          "pass_touchdowns": 2.1,
          "interceptions": 0.8,
          "rush_yards": 38,
          "rush_touchdowns": 0.3
        },
        "uncertainty": {
          "floor": 16.8,
          "ceiling": 28.1,
          "p10": 17.2,
          "p25": 19.5,
          "p50": 22.4,
          "p75": 25.3,
          "p90": 27.6
        },
        "confidence": 0.82,
        "last_updated": "2024-09-16T06:15:00Z"
      }
    ],
    "run_metadata": {
      "run_id": "2024_W05_20240916_061500",
      "generated_at": "2024-09-16T06:15:00Z",
      "model_version": "v2.1.0",
      "data_cutoff": "2024-09-15T23:59:59Z"
    }
  }
}
```

#### Get Player Projection History

**Request**:
```http
GET /projections/players/{player_id}/history?season=2024&weeks=1,2,3,4,5
```

**Response**:
```json
{
  "success": true,
  "data": {
    "player_id": 1001,
    "history": [
      {
        "week": 1,
        "projected_points": 21.8,
        "actual_points": 24.2,
        "accuracy": 89.1,
        "projection_date": "2024-09-03T06:00:00Z"
      }
    ]
  }
}
```

### Waivers

#### Get Waiver Recommendations

Get recommended waiver wire pickups for a league.

**Request**:
```http
GET /waivers?league_id=12345&season=2024&week=5&position=RB&limit=10
```

**Parameters**:
- `league_id` (required): League identifier
- `season` (required): NFL season
- `week` (required): NFL week
- `position` (optional): Filter by position
- `min_ownership` (optional): Minimum ownership percentage (0-100)
- `max_ownership` (optional): Maximum ownership percentage (0-100)
- `breakout_threshold` (optional): Minimum breakout score (0-100)

**Response**:
```json
{
  "success": true,
  "data": {
    "recommendations": [
      {
        "player_id": 2045,
        "player_name": "Kareem Hunt",
        "position": "RB",
        "team": "CLE",
        "ownership_percentage": 23.4,
        "breakout_score": 78.2,
        "projected_points": 14.7,
        "reason": "High-value handcuff with standalone upside",
        "factors": [
          {
            "type": "opportunity",
            "score": 85.0,
            "description": "Increased snap share expected"
          },
          {
            "type": "matchup",
            "score": 72.0,
            "description": "Favorable matchup vs weak run defense"
          },
          {
            "type": "trends",
            "score": 67.0,
            "description": "Target share trending upward"
          }
        ],
        "risk_level": "medium",
        "priority": 1
      }
    ],
    "summary": {
      "total_available": 156,
      "high_priority": 5,
      "breakout_candidates": 12,
      "handcuffs": 8
    }
  }
}
```

#### Get Waiver Wire Trends

**Request**:
```http
GET /waivers/trends?league_id=12345&weeks=3
```

**Response**:
```json
{
  "success": true,
  "data": {
    "trends": [
      {
        "player_id": 2045,
        "player_name": "Kareem Hunt",
        "ownership_change": +15.2,
        "breakout_score_change": +12.8,
        "weeks_trending": 2,
        "trend_direction": "up"
      }
    ]
  }
}
```

### Rankings

#### Get Player Rankings

**Request**:
```http
GET /rankings?league_id=12345&season=2024&week=5&position=RB&format=rest_of_season
```

**Parameters**:
- `format`: `weekly`, `rest_of_season`, `season_long`
- `scoring_type`: `standard`, `ppr`, `half_ppr` (overrides league default)

**Response**:
```json
{
  "success": true,
  "data": {
    "rankings": [
      {
        "rank": 1,
        "player_id": 1501,
        "player_name": "Christian McCaffrey",
        "position": "RB",
        "team": "SF",
        "projected_points": 18.9,
        "tier": 1,
        "tier_rank": 1,
        "adp": 1.2,
        "consensus_rank": 1,
        "rank_change": 0
      }
    ],
    "tiers": [
      {
        "tier": 1,
        "description": "Elite tier",
        "players": 2,
        "avg_points": 18.4
      }
    ]
  }
}
```

### Matchups

#### Get Team Matchup Analysis

**Request**:
```http
GET /matchups/teams/{team_id}?opponent={opponent_id}&week=5
```

**Response**:
```json
{
  "success": true,
  "data": {
    "matchup": {
      "team_id": 501,
      "team_name": "Team Alpha",
      "opponent_id": 502,
      "opponent_name": "Team Beta",
      "week": 5,
      "projected_score": 124.7,
      "opponent_projected_score": 118.3,
      "win_probability": 0.647,
      "position_advantages": [
        {
          "position": "QB",
          "advantage": +4.2,
          "description": "Strong QB advantage"
        }
      ],
      "key_matchups": [
        {
          "your_player": "Josh Allen",
          "opponent_player": "Derek Carr",
          "position": "QB",
          "advantage": +4.2,
          "confidence": 0.78
        }
      ]
    }
  }
}
```

#### Get Strength of Schedule

**Request**:
```http
GET /matchups/schedule?team_id=501&weeks=5,6,7,8
```

**Response**:
```json
{
  "success": true,
  "data": {
    "schedule": [
      {
        "week": 5,
        "opponent": "Team Beta",
        "difficulty": "medium",
        "win_probability": 0.647,
        "projected_margin": +6.4
      }
    ],
    "summary": {
      "avg_difficulty": "medium",
      "favorable_matchups": 2,
      "difficult_matchups": 1,
      "neutral_matchups": 1
    }
  }
}
```

### Accuracy

#### Get Projection Accuracy Stats

**Request**:
```http
GET /accuracy?season=2024&position=QB&weeks=1,2,3,4
```

**Response**:
```json
{
  "success": true,
  "data": {
    "accuracy_stats": {
      "overall": {
        "mae": 3.24,
        "rmse": 4.67,
        "r_squared": 0.72,
        "sample_size": 1247
      },
      "by_position": {
        "QB": {"mae": 3.12, "rmse": 4.45, "sample_size": 128},
        "RB": {"mae": 3.89, "rmse": 5.23, "sample_size": 312},
        "WR": {"mae": 3.45, "rmse": 4.91, "sample_size": 487},
        "TE": {"mae": 2.87, "rmse": 3.98, "sample_size": 320}
      },
      "vs_baseline": {
        "improvement": 12.3,
        "baseline_mae": 3.70,
        "our_mae": 3.24
      }
    },
    "uncertainty_calibration": {
      "within_50_pct_band": 0.52,
      "within_80_pct_band": 0.81,
      "within_90_pct_band": 0.89,
      "calibration_score": 0.84
    }
  }
}
```

#### Get Weekly Accuracy Trends

**Request**:
```http
GET /accuracy/trends?season=2024&weeks=1-10
```

**Response**:
```json
{
  "success": true,
  "data": {
    "weekly_trends": [
      {
        "week": 1,
        "mae": 3.45,
        "sample_size": 312,
        "improvement_vs_baseline": 8.2
      }
    ],
    "trend_analysis": {
      "direction": "improving",
      "slope": -0.12,
      "r_squared": 0.67,
      "significance": "p<0.05"
    }
  }
}
```

### Jobs

#### Trigger Projection Update

Manually trigger a projection update job.

**Request**:
```http
POST /jobs/projections
```

**Body**:
```json
{
  "league_id": 12345,
  "season": 2024,
  "week": 5,
  "priority": "high",
  "notify_completion": true
}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "proj_20240916_103045_abc123",
    "status": "queued",
    "estimated_completion": "2024-09-16T10:45:00Z",
    "progress_url": "/jobs/proj_20240916_103045_abc123/status"
  }
}
```

#### Get Job Status

**Request**:
```http
GET /jobs/{job_id}/status
```

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "proj_20240916_103045_abc123",
    "status": "completed",
    "started_at": "2024-09-16T10:30:45Z",
    "completed_at": "2024-09-16T10:42:18Z",
    "duration_seconds": 693,
    "results": {
      "projections_generated": 1247,
      "players_updated": 156,
      "leagues_affected": [12345],
      "run_id": "2024_W05_20240916_104218"
    },
    "logs": [
      {
        "timestamp": "2024-09-16T10:30:45Z",
        "level": "info",
        "message": "Starting projection generation for week 5"
      }
    ]
  }
}
```

---

## Example Request Flows

### Getting Weekly Projections for Your League

1. **Get your leagues**:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        https://api.ffball2025.com/v1/leagues
   ```

2. **Get projections for current week**:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        "https://api.ffball2025.com/v1/projections?league_id=12345&season=2024&week=5&uncertainty=true"
   ```

3. **Get waiver recommendations**:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        "https://api.ffball2025.com/v1/waivers?league_id=12345&season=2024&week=5&limit=20"
   ```

### Analyzing Projection Accuracy

1. **Get overall accuracy stats**:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        "https://api.ffball2025.com/v1/accuracy?season=2024&weeks=1,2,3,4"
   ```

2. **Check specific player accuracy**:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        "https://api.ffball2025.com/v1/projections/players/1001/history?season=2024"
   ```

---

## OpenAPI Specification

The complete OpenAPI 3.0 specification is available at:
- **Development**: `https://api-dev.ffball2025.com/docs/openapi.yaml`
- **Production**: `https://api.ffball2025.com/docs/openapi.yaml`

Interactive documentation is available at:
- **Swagger UI**: `https://api.ffball2025.com/docs`
- **ReDoc**: `https://api.ffball2025.com/redoc`

---

## SDK and Libraries

Official SDKs are available for popular languages:

- **Python**: `pip install ffball2025-sdk`
- **JavaScript/Node.js**: `npm install @ffball2025/sdk`
- **R**: `install.packages("ffball2025")`

### Python SDK Example

```python
from ffball2025 import FFBallClient

client = FFBallClient(api_token="your-token-here")

# Get projections
projections = client.projections.get_weekly(
    league_id=12345,
    season=2024,
    week=5,
    position="QB",
    uncertainty=True
)

# Get waiver recommendations
waivers = client.waivers.get_recommendations(
    league_id=12345,
    season=2024,
    week=5,
    limit=10
)
```

---

## Support

- **API Status**: `https://status.ffball2025.com`
- **Documentation**: `https://docs.ffball2025.com`
- **Support Email**: `api-support@ffball2025.com`
- **Developer Discord**: `https://discord.gg/ffball2025-dev`

For bug reports and feature requests, please use our GitHub issue tracker:
`https://github.com/ffball2025/api-issues`