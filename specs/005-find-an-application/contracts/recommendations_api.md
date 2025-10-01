# API Contract: Recommendations Endpoints

**Feature**: 005-find-an-application
**Base URL**: `/api/v1`
**Authentication**: Cookie-based session (credentials stored in user_league_configs)

---

## Endpoints

### 1. GET /recommendations/waiver

**Purpose**: Get waiver wire player recommendations for a league

**Request**:
```http
GET /api/v1/recommendations/waiver?league_id=123456789&platform=sleeper&user_team_id=team_abc&force_refresh=false
```

**Query Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| league_id | string | Yes | League identifier |
| platform | string | Yes | Platform: "sleeper" or "espn" |
| user_team_id | string | Yes | User's team ID within the league |
| position_filter | string[] | No | Filter by positions (e.g., "QB,RB") |
| max_results | integer | No | Max recommendations (default: 10, max: 50) |
| force_refresh | boolean | No | Bypass 1-hour cache (default: false) |

**Response (200 OK)**:
```json
{
  "recommendations": [
    {
      "id": "rec_waiver_abc123",
      "league_id": "123456789",
      "user_id": "session_xyz",
      "platform": "sleeper",
      "player_id": "8111",
      "player_name": "Josh Allen",
      "position": "QB",
      "nfl_team": "BUF",
      "recommendation_score": 87.5,
      "projected_points_4wk": 98.4,
      "positional_need_score": 0.85,
      "schedule_strength_score": 0.92,
      "injury_risk_score": 0.95,
      "recent_trend_score": 0.88,
      "rationale": "QB1 upside with favorable schedule (vs TB, @MIA, vs NYJ, vs TEN). Your current QB depth weak.",
      "available_on_waiver": true,
      "created_at": "2025-09-30T12:00:00Z"
    }
  ],
  "metadata": {
    "total_count": 25,
    "returned_count": 10,
    "cache_hit": true,
    "generated_at": "2025-09-30T11:30:00Z"
  }
}
```

**Error Responses**:

**400 Bad Request** - Invalid parameters
```json
{
  "error": "validation_error",
  "message": "Invalid platform: must be 'sleeper' or 'espn'",
  "details": {
    "field": "platform",
    "value": "yahoo"
  }
}
```

**404 Not Found** - League not configured
```json
{
  "error": "league_not_found",
  "message": "League configuration not found. Please add league first.",
  "details": {
    "league_id": "123456789",
    "platform": "sleeper"
  }
}
```

**500 Internal Server Error** - API failure
```json
{
  "error": "external_api_error",
  "message": "Failed to fetch league data from Sleeper API",
  "details": {
    "platform": "sleeper",
    "status_code": 503
  }
}
```

---

### 2. GET /recommendations/trades

**Purpose**: Get trade recommendations for a league

**Request**:
```http
GET /api/v1/recommendations/trades?league_id=123456789&platform=sleeper&user_team_id=team_abc&max_results=5
```

**Query Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| league_id | string | Yes | League identifier |
| platform | string | Yes | Platform: "sleeper" or "espn" |
| user_team_id | string | Yes | User's team ID within the league |
| max_results | integer | No | Max recommendations (default: 5, max: 20) |
| force_refresh | boolean | No | Bypass 1-hour cache (default: false) |

**Response (200 OK)**:
```json
{
  "recommendations": [
    {
      "id": "rec_trade_xyz789",
      "league_id": "123456789",
      "user_id": "session_xyz",
      "platform": "sleeper",
      "user_team_id": "team_abc",
      "partner_team_id": "team_partner_5",
      "partner_team_name": "Team Awesome",
      "players_out": [
        {
          "player_id": "4034",
          "player_name": "Derrick Henry",
          "position": "RB",
          "projected_points_ros": 156.8
        }
      ],
      "players_in": [
        {
          "player_id": "8111",
          "player_name": "Josh Allen",
          "position": "QB",
          "projected_points_ros": 285.2
        }
      ],
      "fairness_score": 0.88,
      "user_value_gain": 15.4,
      "partner_value_gain": 12.1,
      "positional_fit_score": 0.92,
      "schedule_optimization_score": 0.75,
      "user_benefit": "Upgrades QB position significantly. You have RB depth to spare (3 startable RBs).",
      "partner_benefit": "Partner weak at RB (starting handcuffs). Has QB depth (Mahomes backup to Allen).",
      "trade_type": "buy_low",
      "created_at": "2025-09-30T12:00:00Z"
    }
  ],
  "metadata": {
    "total_count": 12,
    "returned_count": 5,
    "cache_hit": false,
    "generated_at": "2025-09-30T12:00:00Z"
  }
}
```

**Error Responses**: Same as waiver endpoint (400, 404, 500)

---

### 3. GET /leagues

**Purpose**: List user's configured leagues

**Request**:
```http
GET /api/v1/leagues?active_only=true
```

**Query Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| active_only | boolean | No | Return only active leagues (default: true) |

**Response (200 OK)**:
```json
{
  "leagues": [
    {
      "id": "config_abc123",
      "user_id": "session_xyz",
      "platform": "sleeper",
      "league_id": "123456789",
      "league_name": "My Awesome League",
      "active": true,
      "notification_enabled": false,
      "created_at": "2025-09-30T10:00:00Z",
      "updated_at": "2025-09-30T10:00:00Z"
    },
    {
      "id": "config_xyz789",
      "user_id": "session_xyz",
      "platform": "espn",
      "league_id": "12345",
      "league_name": "ESPN Dynasty League",
      "active": true,
      "notification_enabled": true,
      "created_at": "2025-09-30T11:00:00Z",
      "updated_at": "2025-09-30T11:00:00Z"
    }
  ],
  "metadata": {
    "total_count": 2,
    "active_count": 2
  }
}
```

**Note**: Credentials field is NEVER returned in response (security)

---

### 4. POST /leagues

**Purpose**: Add a new league configuration

**Request**:
```http
POST /api/v1/leagues
Content-Type: application/json

{
  "platform": "sleeper",
  "league_id": "123456789",
  "credentials": {
    "user_id": "987654321"
  }
}
```

**Request Body (Sleeper)**:
```json
{
  "platform": "sleeper",
  "league_id": "123456789",
  "credentials": {
    "user_id": "987654321"
  },
  "notification_enabled": false
}
```

**Request Body (ESPN)**:
```json
{
  "platform": "espn",
  "league_id": "12345",
  "credentials": {
    "swid": "{ABC-123-DEF-456}",
    "espn_s2": "LONG_ESPN_S2_TOKEN"
  },
  "notification_enabled": true
}
```

**Response (201 Created)**:
```json
{
  "id": "config_new123",
  "user_id": "session_xyz",
  "platform": "sleeper",
  "league_id": "123456789",
  "league_name": "Fetched League Name",
  "active": true,
  "notification_enabled": false,
  "created_at": "2025-09-30T14:00:00Z",
  "updated_at": "2025-09-30T14:00:00Z"
}
```

**Error Responses**:

**400 Bad Request** - Invalid credentials
```json
{
  "error": "invalid_credentials",
  "message": "Failed to validate credentials with Sleeper API",
  "details": {
    "platform": "sleeper",
    "user_id": "invalid_id"
  }
}
```

**409 Conflict** - League already configured
```json
{
  "error": "league_exists",
  "message": "League already configured for this user",
  "details": {
    "league_id": "123456789",
    "platform": "sleeper",
    "existing_config_id": "config_abc123"
  }
}
```

---

### 5. DELETE /leagues/{config_id}

**Purpose**: Remove a league configuration

**Request**:
```http
DELETE /api/v1/leagues/config_abc123
```

**Response (204 No Content)**:
```
(empty body)
```

**Error Responses**:

**404 Not Found** - Config not found
```json
{
  "error": "config_not_found",
  "message": "League configuration not found",
  "details": {
    "config_id": "config_invalid"
  }
}
```

---

### 6. GET /users/config

**Purpose**: Get current user's settings

**Request**:
```http
GET /api/v1/users/config
```

**Response (200 OK)**:
```json
{
  "user_id": "session_xyz",
  "leagues_count": 2,
  "active_leagues_count": 2,
  "notification_enabled_global": true,
  "created_at": "2025-09-30T10:00:00Z"
}
```

---

## Common Response Headers

All responses include:
```http
Content-Type: application/json
X-Request-ID: req_abc123xyz
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1696089600
```

---

## Rate Limiting

- **Limit**: 100 requests per hour per user session
- **Recommendations**: Cached for 1 hour (reduces backend load)
- **429 Response** (rate limit exceeded):
```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many requests. Please try again later.",
  "details": {
    "limit": 100,
    "reset_at": "2025-09-30T13:00:00Z"
  }
}
```

---

## Authentication Flow

1. **User configures league** via `POST /leagues`
   - Credentials stored encrypted in SQLite
   - Session cookie issued with user_id

2. **Subsequent requests** include session cookie
   - Backend decrypts credentials from database
   - Validates credentials with platform API
   - Generates/fetches recommendations

3. **No explicit login/logout**
   - Session-based (browser localStorage)
   - Cookie expires after 7 days of inactivity

---

## Caching Strategy

| Endpoint | Cache Duration | Cache Key |
|----------|----------------|-----------|
| GET /recommendations/waiver | 1 hour | `{league_id}:{user_team_id}:waiver` |
| GET /recommendations/trades | 1 hour | `{league_id}:{user_team_id}:trades` |
| GET /leagues | No cache | N/A |

**Cache Invalidation**: Automatic after 1 hour OR force_refresh=true

---

## Contract Test Coverage

Contract tests MUST verify:
- [ ] All endpoints return 200/201/204 for valid requests
- [ ] All required query/body parameters enforced
- [ ] Invalid parameters return 400 with error details
- [ ] Non-existent resources return 404
- [ ] Response schemas match documented JSON structures
- [ ] Rate limiting returns 429 after 100 requests
- [ ] Credentials never exposed in responses
- [ ] Cache headers present (X-Cache-Hit: true/false)
