# API Contract: Waiver Recommendations

**Feature**: 006-waiver-wire-ui
**Endpoint**: `GET /api/waiver/recommendations`

## Request

### Query Parameters
- `league_id` (required): string - League identifier
- `user_id` (required): string - User identifier
- `position` (optional): CSV of positions (e.g., "QB,RB,WR")
- `priority` (optional): CSV of priorities ("High", "Medium", "Low")
- `sort_by` (optional): "recommendation_score" | "opportunity_score" | "projected_points" | "trend_score" | "player_name" (default: "recommendation_score")
- `force_refresh` (optional): boolean - Bypass cache

### Example
```http
GET /api/waiver/recommendations?league_id=123&user_id=456&position=WR,TE&priority=High&sort_by=opportunity_score
```

## Response

### Success (200 OK)
```json
{
  "recommendations": [
    {
      "id": "waiver_123_456_6797",
      "player_id": "6797",
      "player_name": "Josh Allen",
      "position": "QB",
      "nfl_team": "BUF",
      "opportunity_score": 82.5,
      "efficiency_score": 91.2,
      "schedule_strength_score": 68.0,
      "trend_score": 75.0,
      "recommendation_score": 81.4,
      "priority_level": "High",
      "is_breakout_candidate": false,
      "is_monitor_candidate": false,
      "rationale": "High snap percentage (85%), strong target volume (9.2/game), favorable 4-week schedule",
      "generated_at": "2025-09-30T12:00:00Z",
      "is_stale": false,
      "opportunity_metrics": {
        "targets_per_game": 9.2,
        "snap_percentage": 0.85,
        "target_share": 0.28,
        "red_zone_targets": 3
      },
      "schedule": {
        "matchups": [
          {
            "week": 5,
            "opponent_team": "ARI",
            "defensive_ranking": 32,
            "matchup_label": "Favorable"
          }
        ],
        "schedule_strength_score": 68.0
      },
      "trend_indicators": [
        {
          "metric_name": "snap_percentage",
          "previous_value": 0.62,
          "current_value": 0.85,
          "percent_change": 0.37,
          "trend_direction": "up",
          "is_breakout": true
        }
      ]
    }
  ],
  "count": 1,
  "filters_applied": {
    "positions": ["WR", "TE"],
    "priorities": ["High"]
  },
  "sort_by": "opportunity_score",
  "cache_status": "hit",
  "generated_at": "2025-09-30T12:00:00Z"
}
```

### Schema Validation
- `recommendations`: array of WaiverRecommendation objects (required)
- `count`: integer e 0 (required)
- `filters_applied`: object (required)
- `generated_at`: ISO 8601 timestamp (required)
- Each recommendation MUST have all scores between 0-100
- `priority_level` MUST be one of ["High", "Medium", "Low"]

### Error Responses

**400 Bad Request** - Missing required parameters
```json
{
  "error": "Missing required parameter: league_id"
}
```

**404 Not Found** - League not found
```json
{
  "error": "League not found: 123"
}
```

**500 Internal Server Error** - Scoring calculation failed
```json
{
  "error": "Failed to generate recommendations",
  "detail": "Insufficient player data for opportunity calculation"
}
```
