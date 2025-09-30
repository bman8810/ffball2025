# Contract: ESPN League API (via espn-api library)

**Feature**: 004-live-teams-we
**Platform**: ESPN
**Library**: `espn-api` (v0.37.0+)
**Authentication**: SWID + ESPN_S2 cookies
**Rate Limit**: Informal (library handles backoff)

## Library Interface

### Initialization

```python
from espn_api.football import League

# Public league
league = League(league_id=123456, year=2025)

# Private league (requires cookies)
league = League(
    league_id=123456,
    year=2025,
    espn_s2='AEC...cookie_value',
    swid='{03JF...FWFWF-044G}'
)
```

**Contract Test**:
```python
def test_espn_league_initialization():
    """Verify ESPN league object creation"""
    league = League(
        league_id=TEST_LEAGUE_ID,
        year=2025,
        espn_s2=TEST_ESPN_S2,
        swid=TEST_SWID
    )

    assert league is not None
    assert league.league_id == TEST_LEAGUE_ID
    assert league.year == 2025
```

---

## League Properties

### 1. League Settings

**Property**: `league.settings`

**Schema**:
```python
{
    'name': str,  # League name
    'reg_season_count': int,  # Regular season weeks
    'team_count': int,  # Number of teams
    'playoff_team_count': int,  # Teams in playoffs
    'veto_votes_required': int,
    'keeper_count': int,  # 0 = redraft, >0 = keeper
    'scoring_type': str,  # 'PPR', 'STANDARD', etc.
}
```

**Contract Test**:
```python
def test_espn_league_settings_contract():
    """Verify ESPN league settings structure"""
    league = create_test_league()
    settings = league.settings

    # Required fields
    assert hasattr(settings, 'name')
    assert hasattr(settings, 'reg_season_count')
    assert hasattr(settings, 'team_count')

    # Type validation
    assert isinstance(settings.name, str)
    assert isinstance(settings.team_count, int)
    assert 4 <= settings.team_count <= 20

    # Keeper detection (for filtering)
    assert hasattr(settings, 'keeper_count')
    assert isinstance(settings.keeper_count, int)
```

---

### 2. Teams List

**Property**: `league.teams`

**Returns**: `List[Team]`

**Team Schema**:
```python
{
    'team_id': int,
    'team_name': str,
    'team_abbrev': str,
    'owner': str,  # Owner display name
    'wins': int,
    'losses': int,
    'ties': int,
    'standing': int,  # League rank
    'points_for': float,
    'points_against': float,
    'roster': List[Player],  # Complete roster
}
```

**Player Schema** (nested in roster):
```python
{
    'playerId': int,  # ESPN player ID
    'name': str,
    'position': str,  # 'QB', 'RB', etc.
    'slot_position': str,  # 'QB', 'RB', 'FLEX', 'BE' (bench), 'IR'
    'projected_points': float,
    'points': float  # Season total
}
```

**Contract Test**:
```python
def test_espn_teams_contract():
    """Verify ESPN teams list structure"""
    league = create_test_league()
    teams = league.teams

    # Should have teams
    assert isinstance(teams, list)
    assert len(teams) >= 4

    # Validate first team
    team = teams[0]
    assert hasattr(team, 'team_id')
    assert hasattr(team, 'team_name')
    assert hasattr(team, 'owner')
    assert hasattr(team, 'wins')
    assert hasattr(team, 'losses')
    assert hasattr(team, 'roster')

    # Validate roster
    roster = team.roster
    assert isinstance(roster, list)

    if len(roster) > 0:
        player = roster[0]
        assert hasattr(player, 'playerId')
        assert hasattr(player, 'name')
        assert hasattr(player, 'position')
        assert hasattr(player, 'slot_position')
```

---

### 3. Box Scores (Weekly)

**Method**: `league.box_scores(week: int)`

**Returns**: `List[BoxScore]`

**BoxScore Schema**:
```python
{
    'home_team': Team,
    'home_score': float,
    'home_lineup': List[Player],  # Starters only
    'away_team': Team,
    'away_score': float,
    'away_lineup': List[Player],  # Starters only
}
```

**Contract Test**:
```python
def test_espn_box_scores_contract():
    """Verify ESPN box scores structure"""
    league = create_test_league()
    box_scores = league.box_scores(week=1)

    # Should have matchups
    assert isinstance(box_scores, list)
    assert len(box_scores) > 0

    # Validate first matchup
    matchup = box_scores[0]
    assert hasattr(matchup, 'home_team')
    assert hasattr(matchup, 'away_team')
    assert hasattr(matchup, 'home_score')
    assert hasattr(matchup, 'away_score')

    # Scores should be non-negative
    assert matchup.home_score >= 0.0
    assert matchup.away_score >= 0.0

    # Teams should have lineups
    assert hasattr(matchup, 'home_lineup')
    assert isinstance(matchup.home_lineup, list)
```

---

### 4. Recent Activity (Transactions)

**Method**: `league.recent_activity(size: int = 50)`

**Returns**: `List[Activity]`

**Activity Schema**:
```python
{
    'date': datetime,
    'actions': List[dict],  # Add/drop/trade actions
    'teams': List[Team],  # Teams involved
}
```

**Contract Test**:
```python
def test_espn_recent_activity_contract():
    """Verify ESPN transactions structure"""
    league = create_test_league()
    activities = league.recent_activity(size=20)

    # Should return list (may be empty early season)
    assert isinstance(activities, list)

    if len(activities) > 0:
        activity = activities[0]
        assert hasattr(activity, 'date')
        assert hasattr(activity, 'actions')

        # Actions should be list of dicts
        assert isinstance(activity.actions, list)
```

---

## Authentication

### SWID and ESPN_S2 Cookie Extraction

**SWID**: ESPN user identifier (format: `{XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX}`)
**ESPN_S2**: Session cookie (long alphanumeric string)

**Retrieval**:
1. Log into ESPN Fantasy Football in browser
2. Open browser developer tools (F12)
3. Go to Application/Storage → Cookies → espn.com
4. Find `SWID` and `espn_s2` cookies
5. Copy values

**Storage**: Store in `.env` file (encrypted at rest per NFR-013)

```bash
# .env
ESPN_SWID="{03JFJHW-FWFWF-044G}"
ESPN_S2="AEC...very_long_cookie_value"
```

**Contract Test**:
```python
def test_espn_authentication_failure():
    """Verify authentication error handling"""
    with pytest.raises(Exception):  # Library raises generic exception
        League(
            league_id=TEST_LEAGUE_ID,
            year=2025,
            espn_s2='invalid',
            swid='invalid'
        )

def test_espn_cookie_expiration():
    """Verify expired cookie handling"""
    # Cookies typically expire after 2 years
    # Test with expired cookies should fail gracefully
    with pytest.raises(Exception):
        league = League(
            league_id=TEST_LEAGUE_ID,
            year=2025,
            espn_s2=EXPIRED_ESPN_S2,
            swid=EXPIRED_SWID
        )
        _ = league.teams  # Force API call
```

---

## League Type Detection

**Regular League Detection**:
```python
def is_regular_league(league: League) -> bool:
    """Check if league is regular (redraft)"""
    # Keeper leagues have keeper_count > 0
    if league.settings.keeper_count > 0:
        return False

    # Dynasty detection (not always exposed, conservative check)
    if hasattr(league.settings, 'is_dynasty') and league.settings.is_dynasty:
        return False

    return True
```

**Contract Test**:
```python
def test_espn_league_type_detection():
    """Verify league type identification"""
    league = create_test_league()

    # Should be able to determine if regular
    keeper_count = league.settings.keeper_count
    assert isinstance(keeper_count, int)
    assert keeper_count >= 0

    # For test league (redraft), should be 0
    assert keeper_count == 0
```

---

## Player ID Mapping

ESPN player IDs must be mapped to Sleeper canonical IDs:

```python
from src.lib.player_id_mapper import PlayerIDMapper

def map_espn_roster_to_sleeper(espn_roster: List[Player]) -> List[str]:
    """Convert ESPN roster to Sleeper player IDs"""
    mapper = PlayerIDMapper()
    sleeper_ids = []

    for espn_player in espn_roster:
        sleeper_id = mapper.espn_to_sleeper(espn_player.playerId)

        if sleeper_id:
            sleeper_ids.append(sleeper_id)
        else:
            logger.warning(
                f"Could not map ESPN player {espn_player.playerId} "
                f"({espn_player.name}), skipping"
            )

    return sleeper_ids
```

**Contract Test**:
```python
def test_espn_player_id_mapping():
    """Verify ESPN to Sleeper player ID mapping"""
    mapper = PlayerIDMapper()

    # Test known player (Patrick Mahomes)
    # ESPN ID: 3139477, Sleeper ID: '4881'
    sleeper_id = mapper.espn_to_sleeper(3139477)
    assert sleeper_id == '4881'

    # Test invalid ID
    sleeper_id = mapper.espn_to_sleeper(99999999)
    assert sleeper_id is None  # No mapping found
```

---

## Error Handling

### Common Errors

**PrivateLeagueException**: Raised when accessing private league without cookies
**InvalidLeagueException**: Raised when league_id doesn't exist
**ConnectionError**: Network/API connectivity issues

**Contract Tests**:
```python
def test_espn_private_league_without_auth():
    """Verify private league requires authentication"""
    with pytest.raises(Exception):
        league = League(league_id=PRIVATE_LEAGUE_ID, year=2025)
        _ = league.teams  # Should fail

def test_espn_invalid_league():
    """Verify invalid league handling"""
    with pytest.raises(Exception):
        league = League(league_id=99999999, year=2025)
        _ = league.teams
```

---

## Rate Limiting

**Informal Limits**: ESPN doesn't publish official rate limits
**Library Behavior**: espn-api library includes automatic backoff/retry
**Best Practice**: Respect reasonable request frequency (1-2 req/sec per league)

**Contract Test**:
```python
def test_espn_rate_limiting_retry():
    """Verify library handles rate limiting gracefully"""
    league = create_test_league()

    # Rapid requests should not fail (library handles backoff)
    for _ in range(10):
        _ = league.teams
        _ = league.box_scores(week=1)

    # Should complete without exceptions
```

---

## Contract Test Suite

**Location**: `tests/contract/test_espn_league_api_contract.py`

**Test Cases**:
1. ✅ League initialization (public and private)
2. ✅ League settings schema
3. ✅ Teams list schema
4. ✅ Box scores schema
5. ✅ Recent activity schema
6. ✅ Authentication error handling
7. ✅ Expired cookie detection
8. ✅ League type detection (keeper vs redraft)
9. ✅ Player ID mapping (ESPN → Sleeper)
10. ✅ Rate limiting/retry behavior

**Execution**: `pytest tests/contract/test_espn_league_api_contract.py -v`

**Expected Initial Result**: ❌ FAIL (no implementation yet, contracts define expected behavior)