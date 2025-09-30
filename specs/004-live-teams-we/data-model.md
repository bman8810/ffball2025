# Data Model: Live Team Data Integration

**Feature**: 004-live-teams-we
**Date**: 2025-09-29
**Status**: Complete

## Overview

This data model extends Feature 003's player statistics foundation with league-level entities. All entities use Pydantic v2 for validation and support Parquet serialization for storage.

**Key Design Principles**:
1. **Shared Player Model**: Leverage Feature 003's `EnhancedPlayerStatistics` (255+ fields) as single source of truth
2. **Platform Agnostic**: Entities work across Sleeper and ESPN with platform-specific serializers
3. **Temporal Snapshots**: Capture point-in-time state for 7-day retention window
4. **Validation First**: Pydantic models enforce data quality at ingestion

---

## Entity Relationships

```
LeagueSnapshot (1:N Teams, 1:N Rosters, weekly data)
    │
    ├─→ League (metadata: name, settings, platform)
    │
    ├─→ Team (1:N per League)
    │   ├─ team_id, name, owner
    │   ├─ record, standings, points
    │   └─→ Roster (1:1 with Team)
    │
    └─→ Roster (players list)
        └─→ Player (Feature 003: EnhancedPlayerStatistics)
            └─ player_id (Sleeper canonical), 255+ stat fields
```

---

## Core Entities

### 1. League

**Purpose**: Represents a fantasy football league on Sleeper or ESPN platform

**Pydantic Model**:
```python
from pydantic import BaseModel, Field, field_validator
from typing import Literal, Optional
from datetime import datetime

class League(BaseModel):
    """Fantasy football league metadata"""

    # Identity
    league_id: str = Field(..., description="Platform-specific league identifier")
    platform: Literal['sleeper', 'espn'] = Field(..., description="Source platform")
    season: int = Field(..., ge=2000, le=2100, description="NFL season year")

    # Metadata
    name: str = Field(..., min_length=1, max_length=200, description="League name")
    league_type: Literal['redraft', 'standard'] = Field('standard', description="League type (regular only)")
    status: Literal['active', 'completed', 'archived'] = Field('active', description="League status")

    # Configuration
    team_count: int = Field(..., ge=4, le=20, description="Number of teams in league")
    roster_positions: list[str] = Field(..., description="Position slots (e.g., ['QB', 'RB', 'RB', 'WR', ...])")
    scoring_type: Literal['standard', 'ppr', 'half_ppr'] = Field('standard', description="Scoring system")

    # Settings (nested)
    settings: dict = Field(default_factory=dict, description="Platform-specific league settings")

    # Timestamps
    created_at: Optional[datetime] = Field(None, description="League creation time")
    last_updated: datetime = Field(default_factory=datetime.now, description="Last metadata update")

    @field_validator('league_type')
    @classmethod
    def validate_regular_only(cls, v):
        """Ensure only regular leagues are processed"""
        if v not in ['redraft', 'standard']:
            raise ValueError(f"Only regular leagues supported, got: {v}")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "league_id": "123456789",
                "platform": "sleeper",
                "season": 2025,
                "name": "Sunday Funday League",
                "league_type": "redraft",
                "status": "active",
                "team_count": 12,
                "roster_positions": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "DEF", "K"],
                "scoring_type": "ppr"
            }
        }
```

**Storage**:
- **Location**: `data/leagues/{platform}/{league_id}/metadata.json`
- **Retention**: Indefinite (league metadata preserved beyond 7-day snapshot window)
- **Format**: JSON (lightweight, metadata changes infrequently)

**Validation Rules**:
- `league_id`: Platform-specific, treated as opaque string
- `league_type`: Must be 'redraft' or 'standard' (dynasty/keeper rejected)
- `team_count`: 4-20 teams (standard fantasy league range)
- `roster_positions`: Must contain at least 1 position, max 30 slots

---

### 2. Team

**Purpose**: Represents a single team within a league

**Pydantic Model**:
```python
class TeamRecord(BaseModel):
    """Team win/loss/tie record"""
    wins: int = Field(0, ge=0, description="Total wins")
    losses: int = Field(0, ge=0, description="Total losses")
    ties: int = Field(0, ge=0, description="Total ties")

class Team(BaseModel):
    """Fantasy football team within a league"""

    # Identity
    team_id: str = Field(..., description="Platform-specific team identifier")
    league_id: str = Field(..., description="Parent league identifier")
    platform: Literal['sleeper', 'espn'] = Field(..., description="Source platform")

    # Metadata
    name: str = Field(..., min_length=1, max_length=100, description="Team name")
    owner_name: str = Field(..., min_length=1, max_length=100, description="Owner display name")
    owner_id: Optional[str] = Field(None, description="Platform-specific owner user ID")

    # Performance
    record: TeamRecord = Field(..., description="Win/loss/tie record")
    standing: Optional[int] = Field(None, ge=1, description="Current league rank")
    points_for: float = Field(0.0, ge=0.0, description="Total points scored")
    points_against: float = Field(0.0, ge=0.0, description="Total points allowed")

    # Timestamps
    last_updated: datetime = Field(default_factory=datetime.now, description="Last data refresh")

    @property
    def win_percentage(self) -> float:
        """Calculate win percentage"""
        total_games = self.record.wins + self.record.losses + self.record.ties
        if total_games == 0:
            return 0.0
        return (self.record.wins + 0.5 * self.record.ties) / total_games

    class Config:
        json_schema_extra = {
            "example": {
                "team_id": "987654321",
                "league_id": "123456789",
                "platform": "sleeper",
                "name": "The Touchdown Makers",
                "owner_name": "John Doe",
                "record": {"wins": 5, "losses": 2, "ties": 0},
                "standing": 3,
                "points_for": 892.5,
                "points_against": 785.2
            }
        }
```

**Storage**:
- **Location**: Embedded in `LeagueSnapshot` Parquet files
- **Retention**: 7 days (part of snapshot lifecycle)
- **Format**: Parquet nested struct

**Validation Rules**:
- `name`: 1-100 characters (most platforms enforce similar limits)
- `standing`: 1 to N (where N = team_count in league)
- `points_for/against`: Non-negative floats (can be 0.0 before season starts)
- `record`: All fields non-negative integers

---

### 3. Roster

**Purpose**: Represents the complete player composition of a team

**Pydantic Model**:
```python
from typing import Literal

class RosterSlot(BaseModel):
    """Single roster slot with player and designation"""
    player_id: str = Field(..., description="Sleeper canonical player ID")
    designation: Literal['starter', 'bench', 'ir', 'taxi'] = Field(..., description="Roster designation")
    position: Optional[str] = Field(None, description="Position (QB, RB, WR, TE, K, DEF)")

class Roster(BaseModel):
    """Complete team roster with all players"""

    # Identity
    team_id: str = Field(..., description="Parent team identifier")
    league_id: str = Field(..., description="Parent league identifier")
    platform: Literal['sleeper', 'espn'] = Field(..., description="Source platform")

    # Players (comprehensive)
    slots: list[RosterSlot] = Field(default_factory=list, description="All roster slots")

    # Quick access lists (computed from slots)
    @property
    def starters(self) -> list[str]:
        """Player IDs in starting lineup"""
        return [slot.player_id for slot in self.slots if slot.designation == 'starter']

    @property
    def bench(self) -> list[str]:
        """Player IDs on bench"""
        return [slot.player_id for slot in self.slots if slot.designation == 'bench']

    @property
    def ir(self) -> list[str]:
        """Player IDs on injured reserve"""
        return [slot.player_id for slot in self.slots if slot.designation == 'ir']

    @property
    def taxi(self) -> list[str]:
        """Player IDs on taxi squad (Sleeper only)"""
        return [slot.player_id for slot in self.slots if slot.designation == 'taxi']

    @property
    def all_players(self) -> list[str]:
        """All player IDs (all designations)"""
        return [slot.player_id for slot in self.slots]

    # Timestamps
    last_updated: datetime = Field(default_factory=datetime.now, description="Last roster change")

    @field_validator('slots')
    @classmethod
    def validate_roster_size(cls, v):
        """Ensure roster size is reasonable"""
        if len(v) > 30:  # Max roster size
            raise ValueError(f"Roster size {len(v)} exceeds maximum of 30")
        return v

    @field_validator('slots')
    @classmethod
    def validate_player_ids(cls, v):
        """Ensure all player IDs are valid Sleeper format"""
        for slot in v:
            if not slot.player_id or not isinstance(slot.player_id, str):
                raise ValueError(f"Invalid player_id: {slot.player_id}")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "team_id": "987654321",
                "league_id": "123456789",
                "platform": "sleeper",
                "slots": [
                    {"player_id": "4881", "designation": "starter", "position": "QB"},
                    {"player_id": "4983", "designation": "starter", "position": "RB"},
                    {"player_id": "7547", "designation": "bench", "position": "WR"},
                    {"player_id": "9226", "designation": "ir", "position": "TE"}
                ]
            }
        }
```

**Storage**:
- **Location**: Embedded in `LeagueSnapshot` Parquet files
- **Retention**: 7 days (part of snapshot lifecycle)
- **Format**: Parquet nested struct

**Validation Rules**:
- `slots`: Max 30 players (covers largest league configurations)
- `player_id`: Must be valid Sleeper player ID (non-empty string)
- `designation`: One of ['starter', 'bench', 'ir', 'taxi']
- Starters count must match league roster configuration (validated at snapshot level)

**Player ID Integration**:
- All `player_id` values are Sleeper canonical IDs
- ESPN player IDs mapped to Sleeper IDs via `PlayerIDMapper` (see research.md)
- Failed mappings logged as warnings, roster still valid (may be incomplete)

---

### 4. LeagueSnapshot

**Purpose**: Point-in-time capture of complete league state (teams, rosters, scores)

**Pydantic Model**:
```python
class WeeklyScore(BaseModel):
    """Team score for specific week"""
    team_id: str = Field(..., description="Team identifier")
    matchup_id: int = Field(..., ge=1, description="Matchup pairing ID")
    points: float = Field(0.0, ge=0.0, description="Points scored this week")

class LeagueSnapshot(BaseModel):
    """Complete league state at a point in time"""

    # Identity & Timing
    snapshot_timestamp: datetime = Field(default_factory=datetime.now, description="When snapshot was taken")
    league_id: str = Field(..., description="League identifier")
    platform: Literal['sleeper', 'espn'] = Field(..., description="Source platform")
    season: int = Field(..., ge=2000, le=2100, description="Season year")
    week: int = Field(..., ge=1, le=18, description="Current NFL week")

    # Complete State
    teams: list[Team] = Field(..., min_length=4, max_length=20, description="All teams in league")
    rosters: list[Roster] = Field(..., description="All team rosters")
    weekly_scores: list[WeeklyScore] = Field(default_factory=list, description="Scores for current week")

    # Metadata
    fetch_duration_ms: Optional[float] = Field(None, ge=0.0, description="Time to fetch all data")
    data_quality_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Completeness metric (0-1)")

    @field_validator('teams', 'rosters')
    @classmethod
    def validate_team_roster_match(cls, v, info):
        """Ensure every team has a corresponding roster"""
        if info.field_name == 'rosters':
            teams = info.data.get('teams', [])
            team_ids = {team.team_id for team in teams}
            roster_team_ids = {roster.team_id for roster in v}

            if team_ids != roster_team_ids:
                missing = team_ids - roster_team_ids
                extra = roster_team_ids - team_ids
                raise ValueError(
                    f"Team/Roster mismatch. Missing rosters: {missing}, Extra rosters: {extra}"
                )
        return v

    @property
    def snapshot_date(self) -> str:
        """Date string for file naming (YYYY-MM-DD)"""
        return self.snapshot_timestamp.strftime('%Y-%m-%d')

    @property
    def team_count(self) -> int:
        """Number of teams in snapshot"""
        return len(self.teams)

    @property
    def total_players(self) -> int:
        """Total unique players across all rosters"""
        all_player_ids = set()
        for roster in self.rosters:
            all_player_ids.update(roster.all_players)
        return len(all_player_ids)

    def to_parquet(self, output_path: Path):
        """Serialize snapshot to Parquet file"""
        import pandas as pd

        # Convert to DataFrame (nested structs preserved)
        data = {
            'snapshot_timestamp': self.snapshot_timestamp,
            'league_id': self.league_id,
            'platform': self.platform,
            'season': self.season,
            'week': self.week,
            'teams': [team.dict() for team in self.teams],
            'rosters': [roster.dict() for roster in self.rosters],
            'weekly_scores': [score.dict() for score in self.weekly_scores],
            'fetch_duration_ms': self.fetch_duration_ms,
            'data_quality_score': self.data_quality_score
        }

        df = pd.DataFrame([data])
        df.to_parquet(output_path, index=False, compression='snappy')

    @classmethod
    def from_parquet(cls, input_path: Path) -> 'LeagueSnapshot':
        """Deserialize snapshot from Parquet file"""
        import pandas as pd

        df = pd.read_parquet(input_path)
        row = df.iloc[0]

        return cls(
            snapshot_timestamp=row['snapshot_timestamp'],
            league_id=row['league_id'],
            platform=row['platform'],
            season=row['season'],
            week=row['week'],
            teams=[Team(**team_dict) for team_dict in row['teams']],
            rosters=[Roster(**roster_dict) for roster_dict in row['rosters']],
            weekly_scores=[WeeklyScore(**score_dict) for score_dict in row['weekly_scores']],
            fetch_duration_ms=row.get('fetch_duration_ms'),
            data_quality_score=row.get('data_quality_score')
        )

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot_timestamp": "2025-09-29T14:30:00Z",
                "league_id": "123456789",
                "platform": "sleeper",
                "season": 2025,
                "week": 4,
                "teams": [{"team_id": "987654321", "name": "Team A", ...}],
                "rosters": [{"team_id": "987654321", "slots": [...]}],
                "weekly_scores": [{"team_id": "987654321", "matchup_id": 1, "points": 125.4}],
                "fetch_duration_ms": 1250.5,
                "data_quality_score": 0.98
            }
        }
```

**Storage**:
- **Location**: `data/leagues/{platform}/{league_id}/{YYYY-MM-DD}/snapshot.parquet`
- **Retention**: 7 days (daily cleanup asset purges older snapshots)
- **Format**: Parquet with nested structs (Snappy compression)

**Validation Rules**:
- `teams`: 4-20 teams (standard league sizes)
- `rosters`: Must match team count (1:1 relationship)
- `week`: 1-18 (NFL regular season + playoffs)
- `data_quality_score`: 0.0-1.0 (optional completeness metric)

**Data Quality Metrics**:
```python
def calculate_data_quality_score(snapshot: LeagueSnapshot) -> float:
    """Calculate completeness score (0.0-1.0)"""
    checks = [
        len(snapshot.teams) == len(snapshot.rosters),  # All teams have rosters
        all(len(r.starters) > 0 for r in snapshot.rosters),  # All rosters have starters
        len(snapshot.weekly_scores) > 0,  # Scores available for current week
        all(team.standing is not None for team in snapshot.teams),  # Standings populated
    ]
    return sum(checks) / len(checks)
```

---

## Integration with Feature 003

### Shared Player Model

**EnhancedPlayerStatistics** (from Feature 003) serves as the canonical player data source:

```python
# Feature 003 model (reference only, not duplicated)
class EnhancedPlayerStatistics(BaseModel):
    """255+ field player statistics model (Feature 003)"""
    player_id: str  # Sleeper canonical ID
    player_name: str
    position: str
    team_id: str  # NFL team
    # ... 251 more fields (passing_yards, rush_btkl, rec_air_yd, etc.)
```

**Cross-Referencing Roster to Player Stats**:
```python
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics
from src.models.roster import Roster

def enrich_roster_with_stats(
    roster: Roster,
    player_stats: dict[str, EnhancedPlayerStatistics]
) -> dict:
    """Attach player statistics to roster for analytics"""
    enriched = []

    for slot in roster.slots:
        player_id = slot.player_id
        stats = player_stats.get(player_id)

        if stats:
            enriched.append({
                'player_id': player_id,
                'designation': slot.designation,
                'position': slot.position,
                'player_name': stats.player_name,
                'nfl_team': stats.team_id,
                'fantasy_points_ppr': stats.fantasy_points_ppr,
                'passing_yards': stats.passing_yards,
                'rushing_yards': stats.rushing_yards,
                # ... all 255+ fields available
            })
        else:
            # Player not in Feature 003 database (rare: new players, etc.)
            logger.warning(f"Player {player_id} not found in stats database")
            enriched.append({
                'player_id': player_id,
                'designation': slot.designation,
                'position': slot.position,
                'player_name': 'Unknown',
                'nfl_team': None,
                'fantasy_points_ppr': 0.0
            })

    return {'roster': enriched}
```

**Benefits**:
- Single source of truth for player data (Feature 003)
- League data (Feature 004) references players via `player_id`
- Cross-league analytics enabled (same player across multiple leagues)
- No data duplication (player stats stored once)

---

## Validation Strategy

### Input Validation (Pydantic)

All models use Pydantic v2 field validators:
- Type checking (str, int, float, datetime, Literal)
- Range validation (ge, le, min_length, max_length)
- Custom validators (@field_validator)
- Nested model validation (recursive)

### Data Quality Validation

**LeagueDataValidator** (`src/services/league_data_validator.py`):
```python
class LeagueDataValidator:
    """Cross-platform data quality checks"""

    def validate_snapshot(self, snapshot: LeagueSnapshot) -> ValidationReport:
        """Run comprehensive validation checks"""
        checks = [
            self._check_team_roster_consistency(snapshot),
            self._check_player_id_validity(snapshot),
            self._check_starter_position_match(snapshot),
            self._check_score_completeness(snapshot),
            self._check_standing_uniqueness(snapshot)
        ]
        return ValidationReport(checks=checks)

    def _check_player_id_validity(self, snapshot: LeagueSnapshot) -> CheckResult:
        """Verify all player_ids exist in Feature 003 database"""
        from src.services.sleeper_enhanced_client import SleeperEnhancedClient

        client = SleeperEnhancedClient()
        valid_player_ids = set(client.get_all_player_ids())

        invalid_ids = []
        for roster in snapshot.rosters:
            for player_id in roster.all_players:
                if player_id not in valid_player_ids:
                    invalid_ids.append(player_id)

        if invalid_ids:
            return CheckResult(
                passed=False,
                message=f"Found {len(invalid_ids)} invalid player IDs",
                details={'invalid_ids': invalid_ids}
            )
        return CheckResult(passed=True, message="All player IDs valid")
```

---

## Storage Schema

### Parquet Schema (LeagueSnapshot)

```
snapshot_timestamp: timestamp[us]
league_id: string
platform: string (dict encoded)
season: int32
week: int16
fetch_duration_ms: double
data_quality_score: double

teams: list<struct<
    team_id: string,
    league_id: string,
    platform: string,
    name: string,
    owner_name: string,
    owner_id: string,
    record: struct<wins: int32, losses: int32, ties: int32>,
    standing: int16,
    points_for: double,
    points_against: double,
    last_updated: timestamp[us]
>>

rosters: list<struct<
    team_id: string,
    league_id: string,
    platform: string,
    slots: list<struct<
        player_id: string,
        designation: string,
        position: string
    >>,
    last_updated: timestamp[us]
>>

weekly_scores: list<struct<
    team_id: string,
    matchup_id: int32,
    points: double
>>
```

**Compression**: Snappy (balanced speed/compression)
**Encoding**: Dictionary encoding for strings (platform, designation, position)
**Size Estimate**: ~50-200 KB per snapshot (12-team league, compressed)

---

## Platform-Specific Adapters

### Sleeper Adapter

```python
from src.services.sleeper_league_client import SleeperLeagueClient

class SleeperLeagueAdapter:
    """Convert Sleeper API responses to domain models"""

    def __init__(self):
        self.client = SleeperLeagueClient()

    def fetch_snapshot(self, league_id: str, week: int) -> LeagueSnapshot:
        """Fetch and convert Sleeper league to snapshot"""
        # Fetch data
        league_meta = self.client.get_league_metadata(league_id)
        rosters_data = self.client.get_league_rosters(league_id)
        matchups_data = self.client.get_league_matchups(league_id, week)

        # Convert to models
        league = self._parse_league(league_meta)
        teams = self._parse_teams(rosters_data, matchups_data)
        rosters = self._parse_rosters(rosters_data)
        scores = self._parse_scores(matchups_data)

        return LeagueSnapshot(
            league_id=league_id,
            platform='sleeper',
            season=league_meta['season'],
            week=week,
            teams=teams,
            rosters=rosters,
            weekly_scores=scores
        )

    def _parse_rosters(self, rosters_data: list[dict]) -> list[Roster]:
        """Convert Sleeper roster format to domain model"""
        rosters = []
        for roster_data in rosters_data:
            slots = []

            # Starters
            for player_id in roster_data.get('starters', []):
                slots.append(RosterSlot(
                    player_id=player_id,
                    designation='starter',
                    position=self._lookup_position(player_id)
                ))

            # Bench (players not in starters)
            all_players = set(roster_data.get('players', []))
            starters = set(roster_data.get('starters', []))
            bench_players = all_players - starters - set(roster_data.get('reserve', [])) - set(roster_data.get('taxi', []))

            for player_id in bench_players:
                slots.append(RosterSlot(
                    player_id=player_id,
                    designation='bench',
                    position=self._lookup_position(player_id)
                ))

            # IR
            for player_id in roster_data.get('reserve', []):
                slots.append(RosterSlot(
                    player_id=player_id,
                    designation='ir',
                    position=self._lookup_position(player_id)
                ))

            # Taxi
            for player_id in roster_data.get('taxi', []):
                slots.append(RosterSlot(
                    player_id=player_id,
                    designation='taxi',
                    position=self._lookup_position(player_id)
                ))

            rosters.append(Roster(
                team_id=roster_data['roster_id'],
                league_id=roster_data['league_id'],
                platform='sleeper',
                slots=slots
            ))

        return rosters
```

### ESPN Adapter

```python
from espn_api.football import League as ESPNLeague
from src.lib.player_id_mapper import PlayerIDMapper

class ESPNLeagueAdapter:
    """Convert ESPN API responses to domain models"""

    def __init__(self):
        self.mapper = PlayerIDMapper()

    def fetch_snapshot(
        self,
        league_id: int,
        year: int,
        week: int,
        espn_s2: str,
        swid: str
    ) -> LeagueSnapshot:
        """Fetch and convert ESPN league to snapshot"""
        # Fetch via espn-api library
        espn_league = ESPNLeague(league_id, year, espn_s2, swid)

        # Convert to models
        teams = self._parse_teams(espn_league.teams)
        rosters = self._parse_rosters(espn_league.teams)
        scores = self._parse_scores(espn_league.box_scores(week))

        return LeagueSnapshot(
            league_id=str(league_id),
            platform='espn',
            season=year,
            week=week,
            teams=teams,
            rosters=rosters,
            weekly_scores=scores
        )

    def _parse_rosters(self, espn_teams: list) -> list[Roster]:
        """Convert ESPN roster format to domain model"""
        rosters = []
        for espn_team in espn_teams:
            slots = []

            # Starters (lineup)
            for espn_player in espn_team.roster:
                # Map ESPN ID to Sleeper ID
                sleeper_id = self.mapper.espn_to_sleeper(espn_player.playerId)

                if not sleeper_id:
                    logger.warning(f"Could not map ESPN player {espn_player.playerId}, skipping")
                    continue

                # Determine designation
                if espn_player.slot_position == 'BE':
                    designation = 'bench'
                elif espn_player.slot_position == 'IR':
                    designation = 'ir'
                else:
                    designation = 'starter'

                slots.append(RosterSlot(
                    player_id=sleeper_id,  # Mapped to Sleeper canonical ID
                    designation=designation,
                    position=espn_player.position
                ))

            rosters.append(Roster(
                team_id=str(espn_team.team_id),
                league_id=str(espn_team.league_id),
                platform='espn',
                slots=slots
            ))

        return rosters
```

---

## Phase 1 Complete ✅

**Deliverables**:
- ✅ Data model specification (this document)
- ✅ Pydantic models defined (League, Team, Roster, LeagueSnapshot)
- ✅ Validation strategy documented
- ✅ Platform adapters designed
- ✅ Integration with Feature 003 specified

**Next**: Generate API contracts and contract tests