# Data Model: 2025 Weekly Data Pipeline Integration

**Feature**: 2025 Weekly Data Pipeline Integration
**Based on**: plan.md Phase 1 design

## Core Entity: Weekly2025Stats

**Schema Definition** (matching historical 24-column format):
```
player_id: str           # Primary key, Sleeper player ID
player_name: str         # Full player name
position: str            # QB, RB, WR, TE, K
team_id: str            # NFL team abbreviation
week: int               # Week number (1-22)
season: int             # 2025 (constant)
passing_yards: float    # Total passing yards
passing_tds: int        # Passing touchdowns
passing_interceptions: int  # Interceptions thrown
passing_attempts: int   # Pass attempts
passing_completions: int    # Completed passes
rushing_yards: float    # Total rushing yards
rushing_tds: int        # Rushing touchdowns
rushing_attempts: int   # Rushing attempts (carries)
rushing_fumbles: int    # Fumbles
receiving_yards: float  # Total receiving yards
receiving_tds: int      # Receiving touchdowns
receptions: int         # Total receptions
targets: int            # Total targets
fantasy_points: float   # Standard fantasy points
fantasy_points_ppr: float   # PPR fantasy points
games_played: int       # Games played in week (0 or 1)
```

**Data Types** (Pydantic model):
- All string fields: `str` with max length validation
- Numeric stats: `Optional[float]` (nullable for bye weeks)
- Count fields: `Optional[int]` with min value 0
- Week: `int` with range 1-22 validation
- Season: `int` with value 2025 validation

**Partitioning Strategy**:
- Season-based: `season=2025/`
- Week-based: `week=01/`, `week=02/`, etc.
- Storage path: `data/weekly_stats/season=2025/week=XX/weekly_stats.parquet`

## Supporting Entities

**PlayerRoster2025** (extends existing player data):
```
player_id: str          # Link to Weekly2025Stats
is_active: bool         # Currently active in 2025
last_updated: datetime  # Data freshness tracking
```

**ValidationResult2025**:
```
week: int               # Week validated
total_players: int      # Player count for week
validation_status: str  # PASS, FAIL, PARTIAL
error_count: int        # Number of validation errors
last_validated: datetime    # Validation timestamp
```

## Data Consistency Rules

**Historical Compatibility**:
- Column names MUST match historical data exactly
- Data types MUST be compatible with existing analytics
- Null handling MUST follow same patterns as 2020-2024 data

**Weekly Data Validation**:
- Each week must have complete roster data
- Fantasy points calculations must match historical methodology
- Missing stats default to 0.0 (not NULL) for consistency

**Freshness Requirements**:
- Data updated daily via Dagster schedule
- Maximum staleness: 24 hours for non-critical path
- Validation runs after each data update

## Entity Relationships

```
Weekly2025Stats 1:1 PlayerRoster2025 (via player_id)
Weekly2025Stats 1:many ValidationResult2025 (via week)
```

**Integration Points**:
- Links to existing `teams` table via `team_id`
- Compatible with existing `weekly_stats` schema (2020-2024)
- Supports existing analytics queries without modification