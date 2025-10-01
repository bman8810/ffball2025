# Dashboard API Contracts

**Feature**: 007-ui-ux-to
**Date**: 2025-10-01
**Status**: Complete

## Overview

This document defines the HTTP API contracts for the Team Roster & League Stats Dashboard feature. All endpoints follow REST conventions and return JSON responses.

---

## Base URL

```
http://localhost:8002/api/dashboard
```

---

## 1. GET /roster

**Purpose**: Retrieve user's team roster with starters, bench, and IR slots

### Request

```http
GET /api/dashboard/roster?league_id={league_id}&user_team_id={user_team_id}
```

**Query Parameters**:
- `league_id` (required): String, league identifier
- `user_team_id` (required): String, user's team identifier within league

**Headers**:
```
Accept: application/json
```

### Response (200 OK)

```json
{
  "team_id": "12345",
  "team_name": "Fantasy Champions",
  "starters": [
    {
      "position": "QB",
      "player": {
        "player_id": "8111",
        "full_name": "Josh Allen",
        "position": "QB",
        "nfl_team": "BUF",
        "fantasy_points": 28.4,
        "projected_points": 25.3,
        "injury_status": "Healthy",
        "stats": {
          "passing_yards": 325,
          "passing_tds": 3,
          "rushing_yards": 45,
          "rushing_tds": 1
        }
      },
      "is_locked": false
    }
  ],
  "bench": [
    {
      "position": "BN",
      "player": {
        "player_id": "4034",
        "full_name": "Derrick Henry",
        "position": "RB",
        "nfl_team": "BAL",
        "fantasy_points": 18.2,
        "projected_points": 20.1,
        "injury_status": "Healthy",
        "stats": {
          "rushing_yards": 102,
          "rushing_tds": 1,
          "receptions": 2,
          "receiving_yards": 8
        }
      },
      "is_locked": true
    }
  ],
  "ir": [
    {
      "position": "IR",
      "player": {
        "player_id": "5678",
        "full_name": "Injured Player",
        "position": "WR",
        "nfl_team": "LAR",
        "fantasy_points": 0,
        "projected_points": 0,
        "injury_status": "IR",
        "stats": {}
      },
      "is_locked": false
    }
  ],
  "total_points": 125.6,
  "weekly_rank": 3
}
```

**Note**: `ir` field is `null` if league doesn't support IR slots

### Error Responses

**404 Not Found**:
```json
{
  "detail": "League not found: invalid_league_id"
}
```

**500 Internal Server Error**:
```json
{
  "detail": "Failed to load roster data: {error_message}"
}
```

---

## 2. GET /waiver-wire

**Purpose**: Retrieve available waiver wire players with filtering and sorting

### Request

```http
GET /api/dashboard/waiver-wire?league_id={league_id}&position_filter=QB,RB&sort_by=fantasy_points&sort_dir=desc&limit=50&offset=0
```

**Query Parameters**:
- `league_id` (required): String, league identifier
- `position_filter` (optional): Comma-separated positions (e.g., "QB,RB,WR")
- `team_filter` (optional): Comma-separated NFL teams (e.g., "BUF,KC,SF")
- `search` (optional): String, player name search (max 100 chars)
- `sort_by` (optional): String, sort column (default: "fantasy_points")
- `sort_dir` (optional): String, "asc" or "desc" (default: "desc")
- `limit` (optional): Integer, 1-500 (default: 50)
- `offset` (optional): Integer, >= 0 (default: 0)

### Response (200 OK)

```json
{
  "players": [
    {
      "player_id": "9876",
      "full_name": "Available Player",
      "position": "WR",
      "nfl_team": "MIA",
      "fantasy_points": 15.6,
      "projected_points": 14.2,
      "injury_status": "Healthy",
      "availability_status": "FreeAgent",
      "waiver_priority": null,
      "percent_owned": 45.2,
      "trending_direction": "up",
      "recommendation_score": 87.5,
      "stats": {
        "receptions": 6,
        "receiving_yards": 96,
        "receiving_tds": 1
      }
    }
  ],
  "total_count": 327,
  "page": 1,
  "page_size": 50,
  "has_more": true
}
```

### Error Responses

**400 Bad Request**:
```json
{
  "detail": "Invalid sort_dir: must be 'asc' or 'desc'"
}
```

**500 Internal Server Error**:
```json
{
  "detail": "Failed to load waiver wire data: {error_message}"
}
```

---

## 3. GET /league-stats

**Purpose**: Retrieve comprehensive league statistics

### Request

```http
GET /api/dashboard/league-stats?league_id={league_id}
```

**Query Parameters**:
- `league_id` (required): String, league identifier

### Response (200 OK)

```json
{
  "league_id": "league_123",
  "league_name": "Fantasy Football 2025",
  "current_week": 4,
  "standings": [
    {
      "team_id": "team_1",
      "team_name": "Champions",
      "wins": 3,
      "losses": 0,
      "ties": 0,
      "points_for": 485.6,
      "points_against": 412.3,
      "rank": 1
    }
  ],
  "weekly_leaders": {
    "top_scoring_team": {
      "team_id": "team_2",
      "team_name": "High Scorers",
      "points": 156.8
    },
    "top_scoring_player": {
      "player_id": "8111",
      "player_name": "Josh Allen",
      "position": "QB",
      "points": 32.4
    },
    "most_transactions": {
      "team_id": "team_3",
      "team_name": "Wheelers Dealers",
      "transaction_count": 5
    }
  },
  "season_leaders": {
    "highest_total_points": {
      "team_id": "team_1",
      "team_name": "Champions",
      "points_for": 485.6
    },
    "most_wins": {
      "team_id": "team_1",
      "team_name": "Champions",
      "wins": 3
    },
    "most_transactions": {
      "team_id": "team_3",
      "team_name": "Wheelers Dealers",
      "total_transactions": 18
    }
  },
  "playoff_picture": {
    "playoff_teams": ["team_1", "team_2", "team_4", "team_6"],
    "playoff_cutoff": 3,
    "clinched": [],
    "eliminated": []
  },
  "head_to_head": [
    {
      "team1_id": "team_1",
      "team1_name": "Champions",
      "team2_id": "team_2",
      "team2_name": "High Scorers",
      "team1_wins": 1,
      "team2_wins": 0,
      "ties": 0
    }
  ]
}
```

### Error Responses

**404 Not Found**:
```json
{
  "detail": "League not found: invalid_league_id"
}
```

**500 Internal Server Error**:
```json
{
  "detail": "Failed to compute league stats: {error_message}"
}
```

---

## 4. GET /leagues

**Purpose**: Retrieve list of user's configured leagues

### Request

```http
GET /api/dashboard/leagues?user_id={user_id}
```

**Query Parameters**:
- `user_id` (optional): String, user identifier (defaults to current authenticated user)

### Response (200 OK)

```json
{
  "leagues": [
    {
      "league_id": "league_123",
      "league_name": "Fantasy Football 2025",
      "platform": "sleeper",
      "user_team_id": "team_456",
      "is_active": true
    },
    {
      "league_id": "league_789",
      "league_name": "Work League",
      "platform": "espn",
      "user_team_id": "team_012",
      "is_active": true
    }
  ]
}
```

### Error Responses

**500 Internal Server Error**:
```json
{
  "detail": "Failed to load user leagues: {error_message}"
}
```

---

## Common Response Headers

All successful responses include:
```
Content-Type: application/json
Cache-Control: max-age=300 (5 minutes)
```

---

## Rate Limiting

- **Limit**: 100 requests per minute per user
- **Header**: `X-RateLimit-Remaining: {count}`
- **429 Response**:
```json
{
  "detail": "Rate limit exceeded. Try again in 60 seconds."
}
```

---

## Authentication

- All endpoints require valid user authentication (existing auth from Features 003/004)
- Backend validates user owns requested `league_id` / `user_team_id`

---

## Versioning

- API Version: `v1` (implicit in `/api/dashboard` path)
- Breaking changes will introduce `/api/v2/dashboard`

---

## Contract Test Files

**Backend**:
- `tests/contract/test_dashboard_roster_api.py`
- `tests/contract/test_dashboard_waiver_wire_api.py`
- `tests/contract/test_dashboard_league_stats_api.py`
- `tests/contract/test_dashboard_leagues_api.py`

**Frontend**:
- `tests/e2e/dashboard.spec.ts` (Playwright E2E tests)

---

**Contract Complete** ✅
