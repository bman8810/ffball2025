# Contract: Sleeper League API

**Feature**: 004-live-teams-we
**Platform**: Sleeper
**Base URL**: `https://api.sleeper.app/v1`
**Authentication**: None (public API)
**Rate Limit**: 1000 req/min

## Endpoints

### 1. Get League Metadata

**Endpoint**: `GET /league/{league_id}`

**Description**: Fetch league configuration and settings

**Path Parameters**:
- `league_id` (string, required): Sleeper league identifier

**Response Schema**:
```json
{
  "league_id": "string",
  "name": "string",
  "season": "string (YYYY)",
  "season_type": "string (regular|post)",
  "status": "string (pre_draft|drafting|in_season|complete)",
  "settings": {
    "type": "int (0=redraft, 1=keeper, 2=dynasty)",
    "num_teams": "int",
    "playoff_week_start": "int"
  },
  "scoring_settings": {
    "pass_yd": "float",
    "pass_td": "float",
    "rec": "float (PPR scoring)",
    ...
  },
  "roster_positions": ["string (QB, RB, WR, TE, FLEX, K, DEF)"]
}
```

**Contract Test**:
```python
def test_sleeper_league_metadata_contract():
    """Verify Sleeper league metadata API response schema"""
    client = SleeperLeagueClient()
    response = client.get_league_metadata(TEST_LEAGUE_ID)

    # Required fields
    assert 'league_id' in response
    assert 'name' in response
    assert 'season' in response
    assert 'settings' in response
    assert 'roster_positions' in response

    # Type validation
    assert isinstance(response['league_id'], str)
    assert isinstance(response['season'], str)
    assert isinstance(response['roster_positions'], list)
    assert all(isinstance(pos, str) for pos in response['roster_positions'])

    # Settings validation
    settings = response['settings']
    assert 'num_teams' in settings
    assert isinstance(settings['num_teams'], int)
    assert 4 <= settings['num_teams'] <= 20
```

---

### 2. Get League Rosters

**Endpoint**: `GET /league/{league_id}/rosters`

**Description**: Fetch all team rosters in league

**Path Parameters**:
- `league_id` (string, required): Sleeper league identifier

**Response Schema**:
```json
[
  {
    "roster_id": "int",
    "owner_id": "string",
    "league_id": "string",
    "players": ["string (player_id)"],
    "starters": ["string (player_id)"],
    "reserve": ["string (player_id, IR)"],
    "taxi": ["string (player_id, taxi squad)"],
    "settings": {
      "wins": "int",
      "losses": "int",
      "ties": "int",
      "fpts": "float (points for)",
      "fpts_against": "float (points against)"
    },
    "metadata": {
      "team_name": "string"
    }
  }
]
```

**Contract Test**:
```python
def test_sleeper_league_rosters_contract():
    """Verify Sleeper rosters API response schema"""
    client = SleeperLeagueClient()
    response = client.get_league_rosters(TEST_LEAGUE_ID)

    # Should return list
    assert isinstance(response, list)
    assert len(response) >= 4  # Min 4 teams

    # Validate first roster
    roster = response[0]
    assert 'roster_id' in roster
    assert 'owner_id' in roster
    assert 'players' in roster
    assert 'starters' in roster

    # Players should be list of strings
    assert isinstance(roster['players'], list)
    assert all(isinstance(p, str) for p in roster['players'])

    # Settings should contain record
    settings = roster.get('settings', {})
    assert 'wins' in settings
    assert 'losses' in settings
    assert 'fpts' in settings
```

---

### 3. Get League Matchups (Weekly)

**Endpoint**: `GET /league/{league_id}/matchups/{week}`

**Description**: Fetch matchup data for specific week

**Path Parameters**:
- `league_id` (string, required): Sleeper league identifier
- `week` (int, required): NFL week number (1-18)

**Response Schema**:
```json
[
  {
    "roster_id": "int",
    "matchup_id": "int (pairing identifier)",
    "points": "float (total points scored)",
    "starters": ["string (player_id)"],
    "starters_points": ["float (points per starter)"],
    "players": ["string (player_id)"],
    "players_points": {"player_id": "float"}
  }
]
```

**Contract Test**:
```python
def test_sleeper_league_matchups_contract():
    """Verify Sleeper matchups API response schema"""
    client = SleeperLeagueClient()
    response = client.get_league_matchups(TEST_LEAGUE_ID, week=1)

    # Should return list
    assert isinstance(response, list)

    # Validate first matchup
    matchup = response[0]
    assert 'roster_id' in matchup
    assert 'matchup_id' in matchup
    assert 'points' in matchup
    assert 'starters' in matchup

    # Points should be non-negative
    assert matchup['points'] >= 0.0

    # Starters should match points
    assert len(matchup['starters']) == len(matchup.get('starters_points', []))
```

---

### 4. Get User Leagues (Discovery)

**Endpoint**: `GET /user/{user_id}/leagues/nfl/{season}`

**Description**: Discover all leagues user participates in for given season

**Path Parameters**:
- `user_id` (string, required): Sleeper user identifier
- `season` (int, required): NFL season year (e.g., 2025)

**Response Schema**:
```json
[
  {
    "league_id": "string",
    "name": "string",
    "season": "string",
    "settings": {"type": "int"},
    "roster_id": "int (user's roster in this league)"
  }
]
```

**Contract Test**:
```python
def test_sleeper_user_leagues_contract():
    """Verify Sleeper user leagues discovery API"""
    client = SleeperLeagueClient()
    response = client.get_user_leagues(TEST_USER_ID, season=2025)

    # Should return list (may be empty if no leagues)
    assert isinstance(response, list)

    if len(response) > 0:
        league = response[0]
        assert 'league_id' in league
        assert 'name' in league
        assert 'season' in league
        assert isinstance(league['league_id'], str)
```

---

## Error Handling

### HTTP Status Codes

- **200 OK**: Successful response
- **404 Not Found**: League/user not found
- **429 Too Many Requests**: Rate limit exceeded
- **500 Internal Server Error**: Sleeper API error

### Contract Tests for Error Cases

```python
def test_sleeper_league_not_found():
    """Verify 404 handling for non-existent league"""
    client = SleeperLeagueClient()

    with pytest.raises(LeagueNotFoundException):
        client.get_league_metadata("invalid_league_id")

def test_sleeper_rate_limit_retry():
    """Verify rate limit handling with retry"""
    client = SleeperLeagueClient()
    # Mock rate limit response
    # Verify exponential backoff retry logic
```

---

## Rate Limiting Strategy

**Limit**: 1000 req/min (documented limit)
**Safety Buffer**: Use 900 req/min max (10% buffer)
**Implementation**: Token bucket algorithm (reuse from Feature 003)

```python
class SleeperLeagueClient(SleeperEnhancedClient):
    """Extends Feature 003 client, inherits rate limiter"""

    def __init__(self):
        super().__init__()
        # Rate limiter already configured at 900 req/min
```

---

## Contract Test Suite

**Location**: `tests/contract/test_sleeper_league_api_contract.py`

**Test Cases**:
1. ✅ League metadata response schema
2. ✅ Rosters response schema
3. ✅ Matchups response schema
4. ✅ User leagues discovery schema
5. ✅ Error handling (404, 429, 500)
6. ✅ Rate limiting behavior
7. ✅ Data type validation (strings, ints, floats, lists)
8. ✅ Required field presence
9. ✅ Optional field handling (null/missing values)
10. ✅ Roster size limits (max 30 players)

**Execution**: `pytest tests/contract/test_sleeper_league_api_contract.py -v`

**Expected Initial Result**: ❌ FAIL (no implementation yet, contracts define expected behavior)