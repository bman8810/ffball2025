# Data Model: Team Roster & League Stats Dashboard

**Feature**: 007-ui-ux-to
**Date**: 2025-10-01
**Status**: Complete

## Overview

This feature primarily **consumes** existing data models from Features 003 (Player Statistics) and 004 (League/Roster Management). New models are minimal and focused on UI state and API request/response shapes.

---

## Frontend Data Models (TypeScript)

### 1. DashboardView

**Purpose**: Top-level state for the entire dashboard page

```typescript
interface DashboardView {
  selectedLeagueId: string;
  roster: RosterData;
  waiverWirePlayers: WaiverPlayerData[];
  leagueStats: LeagueStatisticsData;
  lastRefreshTime: Date;
  isLoading: boolean;
  error: string | null;
}
```

**Fields**:
- `selectedLeagueId`: Currently selected league from dropdown
- `roster`: User's team roster (starters/bench/IR)
- `waiverWirePlayers`: Available players for pickup
- `leagueStats`: Comprehensive league statistics
- `lastRefreshTime`: Timestamp of last data fetch (displayed in UI)
- `isLoading`: Loading state for data fetching
- `error`: Error message if data fetch fails

**Relationships**:
- Contains `RosterData` (1:1)
- Contains `WaiverPlayerData[]` (1:many)
- Contains `LeagueStatisticsData` (1:1)

---

### 2. RosterData

**Purpose**: Represents user's team roster with position-based organization

```typescript
interface RosterData {
  teamId: string;
  teamName: string;
  starters: RosterSlot[];
  bench: RosterSlot[];
  ir: RosterSlot[] | null; // null if league doesn't support IR
  totalPoints: number;
  weeklyRank: number;
}

interface RosterSlot {
  position: string; // "QB", "RB", "WR", "TE", "FLEX", "K", "DEF"
  player: PlayerData | null; // null if empty slot
  isLocked: boolean; // true if player has already played this week
}

interface PlayerData {
  playerId: string;
  fullName: string;
  position: string;
  nflTeam: string;
  fantasyPoints: number;
  projectedPoints: number;
  injuryStatus: "Healthy" | "Questionable" | "Doubtful" | "Out" | "IR";
  stats: PlayerStats;
}

interface PlayerStats {
  passingYards?: number;
  passingTDs?: number;
  rushingYards?: number;
  rushingTDs?: number;
  receptions?: number;
  receivingYards?: number;
  receivingTDs?: number;
  // ... other stats from Feature 003
}
```

**Validation Rules**:
- `starters` must have at least 1 slot
- `bench` must have at least 1 slot
- `ir` is null if league doesn't support IR (conditionally rendered)
- `position` must be valid fantasy position
- `injuryStatus` must be one of 5 enum values

**Source**: Backend combines Feature 004 `Roster` with Feature 003 `EnhancedPlayerStatistics`

---

### 3. WaiverPlayerData

**Purpose**: Represents available players on waiver wire

```typescript
interface WaiverPlayerData extends PlayerData {
  availabilityStatus: "Waiver" | "FreeAgent";
  waiverPriority: number | null; // null if free agent
  percentOwned: number; // 0-100
  trendingDirection: "up" | "down" | "stable";
  recommendationScore: number | null; // From Feature 006 if available
}
```

**Fields** (extends `PlayerData`):
- `availabilityStatus`: Whether on waivers or free agent
- `waiverPriority`: User's priority in waiver order (null for free agents)
- `percentOwned`: Ownership percentage across platform
- `trendingDirection`: Recent add/drop trend
- `recommendationScore`: Optional score from Feature 006 waiver recommendations

**Validation Rules**:
- `percentOwned` must be 0-100
- `waiverPriority` is null if `availabilityStatus === "FreeAgent"`

**Source**: Backend filters Feature 003 player stats by "not rostered" using Feature 004 data

---

### 4. LeagueStatisticsData

**Purpose**: Comprehensive league-wide statistics

```typescript
interface LeagueStatisticsData {
  leagueId: string;
  leagueName: string;
  currentWeek: number;
  standings: TeamStanding[];
  weeklyLeaders: WeeklyLeaders;
  seasonLeaders: SeasonLeaders;
  playoffPicture: PlayoffPicture;
  headToHead: HeadToHeadRecord[];
}

interface TeamStanding {
  teamId: string;
  teamName: string;
  wins: number;
  losses: number;
  ties: number;
  pointsFor: number;
  pointsAgainst: number;
  rank: number;
}

interface WeeklyLeaders {
  topScoringTeam: {
    teamId: string;
    teamName: string;
    points: number;
  };
  topScoringPlayer: {
    playerId: string;
    playerName: string;
    position: string;
    points: number;
  };
  mostTransactions: {
    teamId: string;
    teamName: string;
    transactionCount: number;
  };
}

interface SeasonLeaders {
  highestTotalPoints: TeamStanding;
  mostWins: TeamStanding;
  mostTransactions: {
    teamId: string;
    teamName: string;
    totalTransactions: number;
  };
}

interface PlayoffPicture {
  playoffTeams: string[]; // team IDs currently in playoff spots
  playoffCutoff: number; // wins needed for playoff spot
  clinched: string[]; // team IDs that have clinched
  eliminated: string[]; // team IDs that are eliminated
}

interface HeadToHeadRecord {
  team1Id: string;
  team1Name: string;
  team2Id: string;
  team2Name: string;
  team1Wins: number;
  team2Wins: number;
  ties: number;
}
```

**Validation Rules**:
- `standings` must be sorted by rank
- `rank` must be unique and sequential (1, 2, 3, ...)
- Playoff picture calculations must match league settings

**Source**: Backend aggregates Feature 004 league snapshots across all weeks

---

### 5. FilterState

**Purpose**: UI state for waiver wire filtering and sorting

```typescript
interface FilterState {
  positionFilter: string[]; // ["QB", "RB"] or [] for all
  teamFilter: string[]; // ["BUF", "KC"] or [] for all
  availabilityFilter: "all" | "waiver" | "free_agent";
  searchQuery: string;
  sortColumn: keyof WaiverPlayerData;
  sortDirection: "asc" | "desc";
  currentPage: number;
  pageSize: number;
}
```

**Validation Rules**:
- `positionFilter` values must be valid positions
- `teamFilter` values must be valid NFL team abbreviations
- `sortColumn` must be sortable field
- `currentPage` must be >= 1
- `pageSize` must be 10, 25, 50, or 100

**Persistence**: Stored in URL query params for shareable links

---

### 6. LeagueOption

**Purpose**: League selector dropdown options

```typescript
interface LeagueOption {
  leagueId: string;
  leagueName: string;
  platform: "sleeper" | "espn";
  userTeamId: string;
  isActive: boolean;
}
```

**Fields**:
- `leagueId`: Unique league identifier
- `leagueName`: Display name for dropdown
- `platform`: Source platform (Sleeper or ESPN)
- `userTeamId`: User's team ID within this league
- `isActive`: Whether league is currently active (current season)

**Source**: Backend reads from Feature 004 `user_league_configs` table

---

## Backend Data Models (Python/Pydantic)

**Note**: Backend primarily uses existing models from Features 003/004. New models are API request/response shapes only.

### 7. RosterRequest

**Purpose**: API request validation for roster endpoint

```python
from pydantic import BaseModel, Field

class RosterRequest(BaseModel):
    league_id: str = Field(..., min_length=1)
    user_team_id: str = Field(..., min_length=1)
```

### 8. WaiverWireRequest

**Purpose**: API request validation for waiver wire endpoint

```python
class WaiverWireRequest(BaseModel):
    league_id: str = Field(..., min_length=1)
    position_filter: list[str] | None = None
    team_filter: list[str] | None = None
    search: str | None = Field(None, max_length=100)
    sort_by: str = Field(default="fantasyPoints", pattern="^[a-zA-Z_]+$")
    sort_dir: str = Field(default="desc", pattern="^(asc|desc)$")
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
```

### 9. RosterResponse

**Purpose**: API response shape for roster endpoint

```python
class RosterSlotResponse(BaseModel):
    position: str
    player: dict | None  # PlayerData from Feature 003
    is_locked: bool

class RosterResponse(BaseModel):
    team_id: str
    team_name: str
    starters: list[RosterSlotResponse]
    bench: list[RosterSlotResponse]
    ir: list[RosterSlotResponse] | None  # null if league doesn't support IR
    total_points: float
    weekly_rank: int
```

---

## Data Relationships

```
DashboardView
├── selectedLeagueId → LeagueOption
├── roster → RosterData
│   ├── starters[].player → PlayerData (from Feature 003)
│   ├── bench[].player → PlayerData (from Feature 003)
│   └── ir[].player → PlayerData (from Feature 003)
├── waiverWirePlayers[] → WaiverPlayerData
│   └── extends PlayerData (from Feature 003)
└── leagueStats → LeagueStatisticsData
    ├── standings[] → TeamStanding (from Feature 004)
    ├── weeklyLeaders → derived from Feature 003/004
    ├── seasonLeaders → derived from Feature 003/004
    ├── playoffPicture → calculated from standings
    └── headToHead[] → derived from Feature 004 matchups
```

---

## State Transitions

### Roster State
1. **Empty**: No players rostered (new league)
2. **Partial**: Some slots filled, some empty
3. **Full**: All slots filled
4. **Locked**: Players have started (no lineup changes until next week)

### Waiver Player State
1. **Available**: Can be added immediately (free agent)
2. **On Waivers**: Requires waiver claim (processes overnight)
3. **Pending**: User has submitted claim, awaiting processing
4. **Rostered**: No longer available (on another team)

### League Stats State
1. **Pre-Season**: No games played, no stats
2. **In-Season**: Active week-by-week updates
3. **Playoffs**: Subset of teams, different standings calculation
4. **Post-Season**: Final standings, historical data

---

## Data Caching Strategy

**Frontend (React Query)**:
- Roster data: 5-minute stale time
- Waiver wire: 5-minute stale time
- League stats: 5-minute stale time
- League selector options: 1-hour stale time (rarely changes)

**Backend (FastAPI)**:
- League stats: 5-minute in-memory cache (aligned with frontend refresh)
- Roster/waiver data: No caching (fetched on-demand from Parquet)

---

## Data Quality Metrics

All data inherits quality scores from Features 003/004:
- Player stats: Feature 003 data quality score (0.0-1.0)
- League data: Feature 004 data quality score (0.0-1.0)

**Thresholds**:
- < 0.7: Display warning to user
- < 0.5: Block display, show error message

---

## Summary

- **6 new frontend TypeScript interfaces** (DashboardView, RosterData, WaiverPlayerData, LeagueStatisticsData, FilterState, LeagueOption)
- **3 new backend Pydantic models** (RosterRequest, WaiverWireRequest, RosterResponse)
- **Primary data sources**: Feature 003 (EnhancedPlayerStatistics), Feature 004 (League/Roster/Team)
- **No new database tables** (uses existing Parquet storage + SQLite user configs)

**Phase 1 Data Model Complete** ✅
