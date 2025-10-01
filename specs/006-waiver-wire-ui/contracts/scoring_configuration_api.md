# API Contract: Scoring Configuration

**Feature**: 006-waiver-wire-ui
**Endpoints**: Scoring weight configuration management

## GET /api/config/scoring-weights/{user_id}

### Request
**Path Parameters**:
- `user_id` (required): string - User identifier

**Query Parameters**:
- `league_id` (optional): string - League-specific config

### Response (200 OK)
```json
{
  "user_id": "user_123",
  "league_id": null,
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": "2025-09-30T12:00:00Z"
}
```

### Schema Validation
- All weight fields MUST be floats between 0-100
- Sum of all weights MUST equal 100.0 (±0.01 tolerance)
- `is_custom`: boolean (auto-calculated)

## PUT /api/config/scoring-weights/{user_id}

### Request
```json
{
  "league_id": null,
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0
}
```

### Response (200 OK)
```json
{
  "user_id": "user_123",
  "league_id": null,
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": true,
  "updated_at": "2025-09-30T13:00:00Z"
}
```

### Error (400 Bad Request) - Weights don't sum to 100%
```json
{
  "error": "Weights must sum to 100%, got 95.0%"
}
```

## POST /api/config/scoring-weights/{user_id}/reset

### Response (200 OK)
```json
{
  "user_id": "user_123",
  "league_id": null,
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": "2025-09-30T14:00:00Z"
}
```

### Behavior
- Resets all weights to default values (35/25/20/15/5)
- Sets `is_custom=false`
- Updates `updated_at` timestamp
