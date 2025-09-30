# Research: Live Team Data Integration

**Feature**: 004-live-teams-we
**Date**: 2025-09-29
**Status**: Complete

## Research Questions & Decisions

### 1. ESPN API Integration

**Question**: How should we authenticate and fetch data from ESPN fantasy leagues?

**Decision**: Use `espn-api` Python library with SWID + ESPN_S2 cookie authentication

**Rationale**:
- Mature, actively maintained open-source library (3,000+ GitHub stars)
- Clean Python interface abstracts ESPN's internal API complexity
- Handles cookie-based authentication (SWID + ESPN_S2)
- Provides structured data models for leagues, teams, rosters, matchups
- Well-documented with wiki: https://github.com/cwendt94/espn-api/wiki
- Supports all required data: rosters, scores, standings, transactions, settings
- Active community support for API changes

**Alternatives Considered**:
1. **Direct ESPN API calls**: Rejected
   - ESPN's fantasy API is undocumented and changes frequently
   - Cookie auth is complex to implement correctly
   - Would require reverse-engineering API endpoints
   - High maintenance burden

2. **espn-fantasy-wrapper**: Rejected
   - Outdated library (last update 2019)
   - Missing transaction and advanced features
   - Limited community support

**Implementation Notes**:
```python
from espn_api.football import League

# Public league (league_id + year only)
league = League(league_id=123456, year=2025)

# Private league (requires cookies)
league = League(
    league_id=123456,
    year=2025,
    espn_s2='AEC...cookie_value',
    swid='{03JF...FWFWF-044G}'
)

# Access data
teams = league.teams  # List[Team] with rosters
box_scores = league.box_scores(week=1)  # Scores/matchups
activities = league.recent_activity(size=50)  # Transactions
```

**Rate Limiting**: ESPN API has informal limits, library handles backoff automatically

---

### 2. Sleeper API Patterns

**Question**: How should we structure Sleeper API integration for league data?

**Decision**: Extend existing `SleeperEnhancedClient` pattern with league-specific methods

**Rationale**:
- Feature 003 already established Sleeper API integration patterns
- Public REST API, no authentication required for league data
- Simple, well-documented endpoints
- Rate limit: 1000 req/min (already handling in Feature 003)
- Consistent JSON response format
- Can reuse existing retry logic, error handling, rate limiting

**API Endpoints Needed**:
```
GET https://api.sleeper.app/v1/league/{league_id}
→ League metadata (name, season, type, settings, roster_positions)

GET https://api.sleeper.app/v1/league/{league_id}/rosters
→ Array of team rosters (owner_id, players[], starters[], reserve[], taxi[])

GET https://api.sleeper.app/v1/league/{league_id}/matchups/{week}
→ Array of matchups (team rosters, scores, starters for specific week)

GET https://api.sleeper.app/v1/league/{league_id}/transactions/{round}
→ Array of transactions (adds, drops, trades for specific week)

GET https://api.sleeper.app/v1/user/{user_id}/leagues/nfl/{season}
→ Array of league_ids user participates in (for discovery)
```

**Alternatives Considered**:
1. **sleeper-api-wrapper library**: Rejected
   - Adds minimal value over direct requests
   - Extra dependency without significant abstraction
   - Direct API calls more maintainable

2. **GraphQL**: Rejected
   - Sleeper doesn't offer GraphQL API
   - REST endpoints sufficient for use case

**Implementation Pattern**:
```python
class SleeperLeagueClient(SleeperEnhancedClient):
    """Extends Feature 003 client with league-specific operations"""

    def get_league_metadata(self, league_id: str) -> dict:
        """Fetch league settings and configuration"""
        return self._make_request(f"/league/{league_id}")

    def get_league_rosters(self, league_id: str) -> List[dict]:
        """Fetch all team rosters in league"""
        return self._make_request(f"/league/{league_id}/rosters")

    def get_user_leagues(self, user_id: str, season: int) -> List[str]:
        """Discover all leagues user participates in"""
        leagues = self._make_request(f"/user/{user_id}/leagues/nfl/{season}")
        return [league['league_id'] for league in leagues]
```

**Rate Limiting Strategy**:
- Reuse Feature 003's rate limiter (900 req/min max)
- Batch league requests when possible
- Cache league metadata (changes infrequently)
- Parallel fetching for multiple leagues (respect rate limits)

---

### 3. League Type Detection

**Question**: How should we identify and filter regular leagues vs dynasty/keeper?

**Decision**: Check platform-specific league type field, process only regular/redraft leagues

**Rationale**:
- Both platforms expose league type in metadata
- Simple string comparison filter
- Early exit saves unnecessary API calls
- Consistent approach across platforms

**Implementation**:

**Sleeper**:
```python
league_metadata = client.get_league_metadata(league_id)
league_type = league_metadata.get('settings', {}).get('type', '').lower()

if league_type not in ['redraft', 'standard', '']:  # '' means standard
    logger.warning(f"Skipping non-regular league {league_id} (type: {league_type})")
    return None  # Skip dynasty, keeper, etc.
```

**ESPN**:
```python
from espn_api.football import League

league = League(league_id, year, espn_s2, swid)

if league.settings.keeper_count > 0 or getattr(league.settings, 'is_dynasty', False):
    logger.warning(f"Skipping non-regular league {league_id}")
    return None
```

**Supported League Types**:
- ✅ Redraft (standard annual draft)
- ✅ Standard (default redraft)
- ❌ Dynasty (multi-year rosters)
- ❌ Keeper (limited multi-year players)
- ❌ Best Ball (no weekly lineup changes)

**Edge Cases**:
- Missing league type field → Assume standard, process
- Unknown league type → Log warning, skip
- Hybrid formats → Skip (err on side of caution)

---

### 4. Snapshot Retention Strategy

**Question**: How should we implement 7-day snapshot retention with Parquet storage?

**Decision**: Date-partitioned Parquet files with Dagster scheduled cleanup asset

**Rationale**:
- Parquet already established in Feature 003
- Date-based partitioning natural for retention policies
- Dagster scheduler perfect for recurring cleanup tasks
- No external dependencies (cron, database TTL)
- Atomic operations (delete entire date partition)

**Storage Structure**:
```
data/leagues/
├── sleeper/
│   └── {league_id}/
│       ├── 2025-09-29/
│       │   └── snapshot.parquet
│       ├── 2025-09-30/
│       │   └── snapshot.parquet
│       └── metadata.json  # League name, settings (kept indefinitely)
└── espn/
    └── {league_id}/
        ├── 2025-09-29/
        │   └── snapshot.parquet
        └── metadata.json
```

**Snapshot Data Model** (Parquet schema):
```python
{
    'snapshot_timestamp': datetime,
    'league_id': str,
    'platform': str,  # 'sleeper' or 'espn'
    'week': int,
    'teams': [  # Nested struct
        {
            'team_id': str,
            'name': str,
            'owner': str,
            'record': {'wins': int, 'losses': int, 'ties': int},
            'standing': int,
            'points_for': float,
            'points_against': float
        }
    ],
    'rosters': [  # Nested struct
        {
            'team_id': str,
            'players': [str],  # player_ids (Sleeper canonical)
            'starters': [str],
            'bench': [str],
            'ir': [str],
            'taxi': [str]  # Sleeper only
        }
    ],
    'scores': [  # Current week only
        {
            'team_id': str,
            'matchup_id': int,
            'points': float
        }
    ]
}
```

**Cleanup Asset** (Dagster scheduled):
```python
@asset(
    name="league_snapshot_cleanup",
    description="Purge league snapshots older than 7 days",
)
@schedule(cron_schedule="0 2 * * *")  # Daily at 2am
def league_snapshot_cleanup_asset(context: AssetExecutionContext):
    """Delete snapshots older than 7 days, preserve metadata"""
    cutoff_date = datetime.now() - timedelta(days=7)

    for platform in ['sleeper', 'espn']:
        platform_dir = Path(f"data/leagues/{platform}")
        for league_dir in platform_dir.iterdir():
            for date_dir in league_dir.iterdir():
                if date_dir.name == 'metadata.json':
                    continue  # Preserve metadata

                snapshot_date = datetime.strptime(date_dir.name, '%Y-%m-%d')
                if snapshot_date < cutoff_date:
                    shutil.rmtree(date_dir)
                    context.log.info(f"Deleted old snapshot: {date_dir}")
```

**Alternatives Considered**:
1. **Database with TTL**: Rejected
   - Requires database setup (unnecessary complexity)
   - Parquet sufficient for read-heavy workload

2. **Manual cleanup script**: Rejected
   - Error-prone (manual execution)
   - Dagster scheduler more reliable

3. **Versioned snapshots (v1, v2, etc.)**: Rejected
   - Harder to implement retention logic
   - Date-based more intuitive for 7-day window

---

### 5. Player ID Mapping

**Question**: How should we handle different player ID systems across ESPN and Sleeper?

**Decision**: Use Sleeper player_id as canonical identifier, maintain ESPN→Sleeper mapping table

**Rationale**:
- Feature 003 already uses Sleeper player_id as standard
- Sleeper IDs stable across seasons
- ESPN IDs platform-specific, less suitable as canonical
- Mapping enables cross-platform analytics
- Failed mappings non-blocking (log warnings)

**Mapping Implementation**:

**Mapping Table** (`src/lib/player_id_mapper.py`):
```python
class PlayerIDMapper:
    """Bidirectional mapping between ESPN and Sleeper player IDs"""

    def __init__(self):
        # Load from espn-api library's player database
        from espn_api.football import Player
        self._espn_to_sleeper = {}  # {espn_id: sleeper_player_id}
        self._sleeper_to_espn = {}  # {sleeper_player_id: espn_id}
        self._load_mappings()

    def espn_to_sleeper(self, espn_id: int) -> Optional[str]:
        """Convert ESPN player ID to Sleeper player ID"""
        sleeper_id = self._espn_to_sleeper.get(espn_id)
        if not sleeper_id:
            logger.warning(f"No mapping found for ESPN player {espn_id}")
        return sleeper_id

    def sleeper_to_espn(self, sleeper_id: str) -> Optional[int]:
        """Convert Sleeper player ID to ESPN player ID"""
        return self._sleeper_to_espn.get(sleeper_id)

    def _load_mappings(self):
        """Build mapping from player names (fuzzy match)"""
        # ESPN player database
        espn_players = self._fetch_espn_players()
        # Sleeper player database (from Feature 003)
        sleeper_players = self._fetch_sleeper_players()

        # Match by: (name, position, team)
        for espn_player in espn_players:
            match = self._find_best_match(espn_player, sleeper_players)
            if match:
                self._espn_to_sleeper[espn_player.id] = match.player_id
                self._sleeper_to_espn[match.player_id] = espn_player.id
```

**Mapping Strategy**:
1. **Exact name match**: "Patrick Mahomes" → player_id
2. **Fuzzy match**: "P. Mahomes" → "Patrick Mahomes" (90%+ similarity)
3. **Position + Team validation**: Ensure matching position/team
4. **Manual overrides**: Config file for edge cases (name changes, etc.)

**Handling Unmapped Players**:
```python
def map_espn_roster(espn_roster: List[int]) -> List[str]:
    """Map ESPN roster to Sleeper player IDs"""
    mapped = []
    mapper = PlayerIDMapper()

    for espn_id in espn_roster:
        sleeper_id = mapper.espn_to_sleeper(espn_id)
        if sleeper_id:
            mapped.append(sleeper_id)
        else:
            # Log warning but don't block entire roster
            logger.warning(f"Could not map ESPN player {espn_id}, skipping")

    return mapped
```

**Alternatives Considered**:
1. **Use ESPN IDs as canonical**: Rejected
   - Feature 003 already standardized on Sleeper IDs
   - Would require refactoring existing codebase
   - Sleeper IDs more stable

2. **UUID mapping**: Rejected
   - Adds complexity without clear benefit
   - Harder to debug (opaque IDs)
   - Breaks compatibility with Feature 003

3. **No mapping (keep separate)**: Rejected
   - Defeats purpose of cross-league analytics
   - User requested shared player data

---

## Technology Selections

### Core Dependencies

**espn-api** (v0.37.0+)
- **Purpose**: ESPN fantasy league integration
- **License**: MIT
- **Installation**: `pip install espn-api`
- **Stability**: Mature, 3+ years active development
- **Docs**: https://github.com/cwendt94/espn-api

**requests** (v2.31.0+)
- **Purpose**: Sleeper API HTTP calls (already in Feature 003)
- **License**: Apache 2.0
- **Installation**: Already installed
- **Stability**: Industry standard

**pydantic** (v2.0+)
- **Purpose**: Data validation (already in Feature 003)
- **License**: MIT
- **Installation**: Already installed
- **Stability**: v2 stable, widely adopted

**pandas** + **pyarrow** (already in Feature 003)
- **Purpose**: Parquet read/write, data processing
- **License**: BSD-3-Clause
- **Installation**: Already installed
- **Stability**: Industry standard

### Development Dependencies

**pytest** (already in Feature 003)
- **Purpose**: Test framework
- **Installation**: Already installed

**pytest-mock** (v3.12.0+)
- **Purpose**: Mocking for unit tests
- **Installation**: `pip install pytest-mock`
- **Stability**: Mature, pytest ecosystem

---

## Open Questions & Future Considerations

### Resolved Questions
- ✅ ESPN authentication method → SWID + ESPN_S2 cookies
- ✅ Sleeper API integration pattern → Extend existing client
- ✅ League type detection → Platform-specific metadata fields
- ✅ Snapshot retention → Date-partitioned Parquet with cleanup asset
- ✅ Player ID mapping → Sleeper canonical, maintain ESPN mapping

### Deferred Questions (Out of Scope)
- ❓ Real-time updates during games → Deferred (daily + on-demand sufficient for MVP)
- ❓ Historical cross-season analysis → Deferred (current season only per spec)
- ❓ Dynasty/keeper league support → Deferred (regular leagues only per spec)
- ❓ Mobile app integration → Deferred (data pipeline focus)
- ❓ Automated waiver recommendations → Deferred (analytics feature, separate from data collection)

---

**Phase 0 Complete** ✅
**Next**: Phase 1 (Design & Contracts)