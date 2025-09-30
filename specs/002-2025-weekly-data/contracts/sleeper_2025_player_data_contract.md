# Contract: Sleeper 2025 Player Data

**API Endpoint**: `GET https://api.sleeper.app/v1/players/nfl`
**Purpose**: Current 2025 NFL player roster data
**Usage**: Foundation for weekly stats collection

## Request Contract

**HTTP Method**: GET
**Authentication**: None required
**Rate Limit**: Respectful polling (existing FailoverManager)
**Timeout**: 30 seconds

## Response Contract

**HTTP Status**: 200 OK
**Content-Type**: application/json

**Expected Structure**:
```json
{
  "player_id": {
    "player_id": "string",
    "full_name": "string",
    "position": "QB|RB|WR|TE|K|DEF",
    "team": "string|null",
    "active": true,
    "years_exp": number,
    "college": "string",
    "height": "string",
    "weight": number,
    "age": number,
    "birth_date": "string",
    "number": number
  }
}
```

## Validation Rules

**Required Fields**:
- `player_id`: Must be present and non-empty
- `full_name`: Must be present for active players
- `position`: Must be one of fantasy positions (QB, RB, WR, TE, K)
- `active`: Must be true for current season
- `team`: Must be present (non-null) for active players

**Data Quality Checks**:
- Active players must have valid team assignments
- Position must match fantasy football positions only
- Player count should be ~800-900 active fantasy players
- Response time should be <5 seconds under normal conditions

## Error Handling

**Expected Failures**:
- HTTP 429: Rate limit exceeded → FailoverManager retry logic
- HTTP 500: Server error → FailoverManager fallback
- Timeout: Network issues → Circuit breaker pattern
- Empty response: Data unavailable → Log warning, use cached data

**Fallback Strategy**:
- Use cached player data from previous successful fetch
- Log data staleness warnings
- Continue with existing player roster if API unavailable

## Data Transformation

**Sleeper → Internal Format**:
```python
{
    'player_id': sleeper_data['player_id'],
    'player_name': sleeper_data['full_name'],
    'position': sleeper_data['position'],
    'team_id': sleeper_data['team'],
    'jersey_number': sleeper_data.get('number'),
    'years_exp': sleeper_data.get('years_exp', 0),
    'is_active': sleeper_data.get('active', False)
}
```

## Testing Contract

**Mock Response Example**:
```json
{
  "2449": {
    "player_id": "2449",
    "full_name": "Josh Allen",
    "position": "QB",
    "team": "BUF",
    "active": true,
    "years_exp": 6,
    "college": "Wyoming",
    "height": "77",
    "weight": 237,
    "age": 27,
    "birth_date": "1996-05-21",
    "number": 17
  }
}
```

**Contract Test Scenarios**:
1. **Valid Response**: API returns expected player data structure
2. **Missing Required Fields**: API returns player without required fields
3. **Invalid Position**: API returns player with non-fantasy position
4. **Network Timeout**: API request exceeds timeout threshold
5. **Rate Limit**: API returns 429 status code
6. **Empty Response**: API returns empty object