# Data Model: Enhanced Waiver Wire Recommendations

**Feature**: 006-waiver-wire-ui
**Date**: 2025-09-30
**Phase**: 1 (Design)

## Overview

This document defines the data entities, relationships, validation rules, and state transitions for the opportunity-based waiver wire recommendation system.

---

## Entity Definitions

### 1. OpportunityMetrics

**Purpose**: Represents volume-based playing time and usage data for a player

**Fields**:
```python
class OpportunityMetrics(BaseModel):
    """Opportunity metrics for a player in a given week."""

    player_id: str = Field(..., description="Sleeper player ID")
    season: int = Field(..., ge=2020, le=2030, description="NFL season year")
    week: int = Field(..., ge=1, le=18, description="NFL week number")

    # Volume metrics
    targets_per_game: Optional[float] = Field(None, ge=0.0, description="Targets per game (WR/TE)")
    carries_per_game: Optional[float] = Field(None, ge=0.0, description="Carries per game (RB)")
    snap_count: Optional[int] = Field(None, ge=0, description="Total snaps played")
    snap_percentage: Optional[float] = Field(None, ge=0.0, le=1.0, description="% of offensive snaps")

    # Share metrics
    target_share: Optional[float] = Field(None, ge=0.0, le=1.0, description="% of team targets (WR/TE)")
    touch_share: Optional[float] = Field(None, ge=0.0, le=1.0, description="% of team touches (RB)")

    # Red zone usage
    red_zone_touches: Optional[int] = Field(None, ge=0, description="Touches inside opponent 20")
    red_zone_targets: Optional[int] = Field(None, ge=0, description="Targets inside opponent 20")

    # Calculated opportunity score
    opportunity_score: float = Field(..., ge=0.0, le=100.0, description="Calculated opportunity score (0-100)")

    # Data quality
    data_quality_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Completeness metric")

    class Config:
        json_schema_extra = {
            "example": {
                "player_id": "6797",
                "season": 2025,
                "week": 4,
                "targets_per_game": 9.2,
                "carries_per_game": None,
                "snap_count": 58,
                "snap_percentage": 0.85,
                "target_share": 0.28,
                "touch_share": None,
                "red_zone_touches": 0,
                "red_zone_targets": 3,
                "opportunity_score": 82.5,
                "data_quality_score": 1.0
            }
        }
```

**Validation Rules**:
- At least one of `targets_per_game` or `carries_per_game` must be non-null (position-dependent)
- `snap_percentage` must be ≤1.0 (100%)
- `target_share` and `touch_share` must be ≤1.0 (100%)
- `opportunity_score` calculated based on available metrics (gracefully handles nulls)

**Relationships**:
- **Belongs to**: Player (via `player_id`)
- **Source**: Feature 003 Parquet data (`data/historical/season=YYYY/week=WW/stats.parquet`)

**Data Source**: Derived from Feature 003 `EnhancedPlayerStatistics`

---

### 2. PlayerTrend

**Purpose**: Represents week-over-week changes in opportunity metrics

**Fields**:
```python
class PlayerTrend(BaseModel):
    """Week-over-week trend for a specific opportunity metric."""

    player_id: str = Field(..., description="Sleeper player ID")
    metric_name: Literal["snap_percentage", "target_share", "targets_per_game", "carries_per_game"] = Field(...)
    season: int = Field(..., ge=2020, le=2030)
    week_current: int = Field(..., ge=1, le=18)
    week_previous: int = Field(..., ge=1, le=18)

    # Trend values
    previous_value: Optional[float] = Field(None, description="Metric value in previous period")
    current_value: float = Field(..., description="Metric value in current period")
    absolute_change: float = Field(..., description="Current - Previous")
    percent_change: Optional[float] = Field(None, description="(Current - Previous) / Previous")

    # Trend classification
    trend_direction: Literal["up", "stable", "down"] = Field(...)
    is_breakout: bool = Field(default=False, description="Meets breakout threshold criteria")

    class Config:
        json_schema_extra = {
            "example": {
                "player_id": "6797",
                "metric_name": "snap_percentage",
                "season": 2025,
                "week_current": 4,
                "week_previous": 2,
                "previous_value": 0.62,
                "current_value": 0.85,
                "absolute_change": 0.23,
                "percent_change": 0.37,  # 37% increase
                "trend_direction": "up",
                "is_breakout": True  # >25% increase
            }
        }
```

**Validation Rules**:
- `week_current` > `week_previous` (chronological order)
- `percent_change` calculated only if `previous_value` is not null and >0
- `trend_direction`:
  - "up" if `percent_change` > 0.05 (5% threshold)
  - "down" if `percent_change` < -0.05
  - "stable" otherwise
- `is_breakout` determined by position-specific thresholds:
  - Snap-based: `percent_change` >= 0.25 (25%) AND `current_value` >= 0.50
  - Target-based (WR/TE): `absolute_change` >= 0.20 (20pp) AND (`current_value` > 7.0 OR `absolute_change` > 3.5)

**Relationships**:
- **Belongs to**: Player (via `player_id`)
- **Derived from**: OpportunityMetrics (week-over-week comparison)

---

### 3. DefensiveRanking

**Purpose**: Represents how well a defense performs against specific positions

**Fields**:
```python
class DefensiveRanking(BaseModel):
    """Position-specific defensive ranking."""

    defense_team: str = Field(..., min_length=2, max_length=3, description="NFL team abbreviation (e.g., 'SF')")
    position: Literal["QB", "RB", "WR", "TE"] = Field(...)
    season: int = Field(..., ge=2020, le=2030)
    week_end: int = Field(..., ge=1, le=18, description="Last week included in ranking")

    # Ranking metrics
    rank: int = Field(..., ge=1, le=32, description="1=toughest, 32=easiest")
    points_allowed_avg: float = Field(..., ge=0.0, description="Avg fantasy points allowed (PPR)")
    games_analyzed: int = Field(..., ge=1, le=17, description="Number of games in rolling window")

    # Matchup classification
    matchup_label: Literal["Favorable", "Average", "Tough"] = Field(...)

    class Config:
        json_schema_extra = {
            "example": {
                "defense_team": "SF",
                "position": "WR",
                "season": 2025,
                "week_end": 4,
                "rank": 3,
                "points_allowed_avg": 12.4,
                "games_analyzed": 4,
                "matchup_label": "Tough"
            }
        }
```

**Validation Rules**:
- `rank` must be 1-32 (NFL has 32 teams)
- `matchup_label` derived from `rank`:
  - "Tough": rank 1-9 (top 9 defenses)
  - "Average": rank 10-19
  - "Favorable": rank 20-32 (bottom 13 defenses)
- `games_analyzed` typically 4 (rolling 4-week window per research.md)

**Relationships**:
- **Used by**: Schedule (for matchup favorability calculation)
- **Source**: Aggregated from Feature 003 player stats (opponent defense field)

---

### 4. Schedule

**Purpose**: Represents upcoming opponents for a player's team

**Fields**:
```python
class Schedule(BaseModel):
    """Upcoming opponent schedule for a player."""

    player_id: str = Field(..., description="Sleeper player ID")
    player_team: str = Field(..., min_length=2, max_length=3, description="Player's NFL team")
    position: Literal["QB", "RB", "WR", "TE"] = Field(...)

    # Schedule entries (next 4 weeks)
    matchups: List["ScheduleMatchup"] = Field(..., min_length=1, max_length=4)

    # Aggregate schedule strength
    schedule_strength_score: float = Field(..., ge=0.0, le=100.0, description="0=tough, 100=easy")

class ScheduleMatchup(BaseModel):
    """Single upcoming game."""

    week: int = Field(..., ge=1, le=18)
    opponent_team: str = Field(..., min_length=2, max_length=3)
    is_bye_week: bool = Field(default=False)
    defensive_ranking: Optional[int] = Field(None, ge=1, le=32)
    matchup_label: Optional[Literal["Favorable", "Average", "Tough"]] = Field(None)
    is_estimated: bool = Field(default=False, description="True if ranking unavailable")

    class Config:
        json_schema_extra = {
            "example": {
                "week": 5,
                "opponent_team": "ARI",
                "is_bye_week": False,
                "defensive_ranking": 32,
                "matchup_label": "Favorable",
                "is_estimated": False
            }
        }
```

**Validation Rules**:
- If `is_bye_week` is True, `opponent_team`, `defensive_ranking`, and `matchup_label` should be null
- `matchup_label` must align with `defensive_ranking`:
  - "Tough": 1-9
  - "Average": 10-19
  - "Favorable": 20-32
- `schedule_strength_score` calculated as average matchup favorability (excluding bye weeks)

**Relationships**:
- **Belongs to**: Player (via `player_id`)
- **References**: DefensiveRanking (via `defensive_ranking`)

---

### 5. ScoringConfiguration

**Purpose**: Represents user's custom scoring weight preferences

**Fields**:
```python
class ScoringConfiguration(BaseModel):
    """User's scoring weight configuration."""

    user_id: str = Field(..., description="User identifier")
    league_id: Optional[str] = Field(None, description="Optional league-specific config")

    # Weight percentages (must sum to 100%)
    opportunity_weight_pct: float = Field(default=35.0, ge=0.0, le=100.0)
    efficiency_weight_pct: float = Field(default=25.0, ge=0.0, le=100.0)
    schedule_weight_pct: float = Field(default=20.0, ge=0.0, le=100.0)
    trend_weight_pct: float = Field(default=15.0, ge=0.0, le=100.0)
    positional_need_weight_pct: float = Field(default=5.0, ge=0.0, le=100.0)

    # Metadata
    is_custom: bool = Field(default=False, description="True if weights differ from defaults")
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @model_validator(mode='after')
    def validate_weights_sum(self):
        """Ensure weights sum to 100%."""
        total = (
            self.opportunity_weight_pct +
            self.efficiency_weight_pct +
            self.schedule_weight_pct +
            self.trend_weight_pct +
            self.positional_need_weight_pct
        )
        if abs(total - 100.0) > 0.01:  # Float comparison tolerance
            raise ValueError(f"Weights must sum to 100%, got {total:.2f}%")
        return self

    @model_validator(mode='after')
    def set_is_custom_flag(self):
        """Automatically set is_custom if weights differ from defaults."""
        defaults = {
            "opportunity": 35.0,
            "efficiency": 25.0,
            "schedule": 20.0,
            "trend": 15.0,
            "positional_need": 5.0
        }
        self.is_custom = not (
            abs(self.opportunity_weight_pct - defaults["opportunity"]) < 0.01 and
            abs(self.efficiency_weight_pct - defaults["efficiency"]) < 0.01 and
            abs(self.schedule_weight_pct - defaults["schedule"]) < 0.01 and
            abs(self.trend_weight_pct - defaults["trend"]) < 0.01 and
            abs(self.positional_need_weight_pct - defaults["positional_need"]) < 0.01
        )
        return self

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "user_123",
                "league_id": "league_456",
                "opportunity_weight_pct": 40.0,
                "efficiency_weight_pct": 30.0,
                "schedule_weight_pct": 15.0,
                "trend_weight_pct": 10.0,
                "positional_need_weight_pct": 5.0,
                "is_custom": True,
                "updated_at": "2025-09-30T12:00:00Z"
            }
        }
```

**Validation Rules**:
- All weight percentages must be non-negative
- Sum of all weights must equal 100% (±0.01 tolerance for floating-point precision)
- `is_custom` automatically set based on comparison to default weights

**Relationships**:
- **Belongs to**: User (via `user_id`)
- **Used by**: WaiverRecommendation (for score calculation)

**Storage**: SQLite `scoring_configurations` table with composite key `(user_id, league_id)`

---

### 6. WaiverRecommendation (Extended)

**Purpose**: Represents a complete waiver wire suggestion with opportunity-based scoring

**Note**: This extends the existing `WaiverRecommendation` model from Feature 005

**New/Modified Fields**:
```python
class WaiverRecommendation(BaseModel):
    """Extended waiver recommendation with opportunity metrics."""

    # Existing fields from Feature 005
    id: str = Field(..., description="Deterministic ID: waiver_{league_id}_{user_id}_{player_id}")
    league_id: str
    user_id: str
    platform: Literal["sleeper", "espn"]
    player_id: str
    player_name: str
    position: Literal["QB", "RB", "WR", "TE", "K", "DEF"]
    nfl_team: str

    # NEW: Opportunity-based scoring
    opportunity_score: float = Field(..., ge=0.0, le=100.0, description="Volume-based opportunity score")
    efficiency_score: float = Field(..., ge=0.0, le=100.0, description="Production efficiency score")
    schedule_strength_score: float = Field(..., ge=0.0, le=100.0, description="Upcoming matchup favorability")
    trend_score: float = Field(..., ge=0.0, le=100.0, description="Week-over-week improvement")

    # Existing fields (modified calculation)
    recommendation_score: float = Field(..., ge=0.0, le=100.0, description="Overall weighted score")
    positional_need_score: float = Field(..., ge=0.0, le=100.0)

    # NEW: Classification and indicators
    priority_level: Literal["High", "Medium", "Low"] = Field(...)
    is_breakout_candidate: bool = Field(default=False)
    is_monitor_candidate: bool = Field(default=False, description="Low opp, high eff")

    # NEW: Rationale and trend data
    rationale: str = Field(..., description="Human-readable explanation")
    trend_indicators: List[PlayerTrend] = Field(default_factory=list)
    opportunity_metrics: Optional[OpportunityMetrics] = Field(None)
    schedule: Optional[Schedule] = Field(None)

    # NEW: Data freshness
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    is_stale: bool = Field(default=False, description="True if >48 hours old")

    # Existing fields
    projected_points_4wk: float
    injury_risk_score: float
    recent_trend_score: float
    available_on_waiver: bool = Field(default=True)

    @computed_field
    @property
    def priority_level_computed(self) -> Literal["High", "Medium", "Low"]:
        """Compute priority level from opportunity score."""
        if self.opportunity_score >= 75.0:
            return "High"
        elif self.opportunity_score >= 50.0:
            return "Medium"
        else:
            return "Low"

    @model_validator(mode='after')
    def check_staleness(self):
        """Mark recommendation as stale if >48 hours old."""
        age = datetime.utcnow() - self.generated_at
        self.is_stale = age > timedelta(hours=48)
        return self

    class Config:
        json_schema_extra = {
            "example": {
                "id": "waiver_league123_user456_6797",
                "league_id": "league123",
                "user_id": "user456",
                "platform": "sleeper",
                "player_id": "6797",
                "player_name": "Josh Allen",
                "position": "QB",
                "nfl_team": "BUF",
                "opportunity_score": 82.5,
                "efficiency_score": 91.2,
                "schedule_strength_score": 68.0,
                "trend_score": 75.0,
                "recommendation_score": 81.4,
                "positional_need_score": 40.0,
                "priority_level": "High",
                "is_breakout_candidate": False,
                "is_monitor_candidate": False,
                "rationale": "High target volume, favorable schedule",
                "generated_at": "2025-09-30T12:00:00Z",
                "is_stale": False,
                "projected_points_4wk": 82.5,
                "injury_risk_score": 90.0,
                "recent_trend_score": 75.0,
                "available_on_waiver": True
            }
        }
```

**Validation Rules**:
- `priority_level` derived from `opportunity_score`: High (75+), Medium (50-74), Low (<50)
- `is_breakout_candidate` set if any `trend_indicators` has `is_breakout=True`
- `is_monitor_candidate` set if `opportunity_score < 50` AND `efficiency_score > 70`
- `is_stale` automatically calculated based on `generated_at` timestamp
- `recommendation_score` calculated using user's `ScoringConfiguration` weights

**Relationships**:
- **Aggregates**: OpportunityMetrics, PlayerTrend, Schedule
- **Uses**: ScoringConfiguration (for weighted score calculation)
- **Belongs to**: User, League

---

## Entity Relationships Diagram

```
┌─────────────────────────┐
│ ScoringConfiguration    │
│ (user preferences)      │
├─────────────────────────┤
│ user_id (PK)            │
│ league_id (PK, nullable)│
│ opportunity_weight_pct  │
│ efficiency_weight_pct   │
│ schedule_weight_pct     │
│ trend_weight_pct        │
│ positional_need_pct     │
└─────────────────────────┘
            │
            │ used by
            ↓
┌─────────────────────────┐         ┌──────────────────────┐
│ WaiverRecommendation    │◄───────│ OpportunityMetrics   │
│ (aggregated entity)     │aggregates│ (player volume)      │
├─────────────────────────┤         ├──────────────────────┤
│ id (PK)                 │         │ player_id            │
│ player_id               │         │ season, week         │
│ opportunity_score       │         │ targets_per_game     │
│ efficiency_score        │         │ snap_percentage      │
│ schedule_strength_score │         │ target_share         │
│ trend_score             │         │ opportunity_score    │
│ recommendation_score    │         └──────────────────────┘
│ priority_level          │
│ is_breakout_candidate   │         ┌──────────────────────┐
│ is_monitor_candidate    │◄───────│ PlayerTrend          │
│ rationale               │aggregates│ (week-over-week)     │
│ generated_at            │         ├──────────────────────┤
│ is_stale                │         │ player_id            │
└─────────────────────────┘         │ metric_name          │
            │                        │ previous_value       │
            │ aggregates             │ current_value        │
            ↓                        │ percent_change       │
┌─────────────────────────┐         │ is_breakout          │
│ Schedule                │         └──────────────────────┘
│ (upcoming opponents)    │
├─────────────────────────┤         ┌──────────────────────┐
│ player_id               │references│ DefensiveRanking     │
│ matchups[]              │────────►│ (defense vs position)│
│ schedule_strength_score │         ├──────────────────────┤
└─────────────────────────┘         │ defense_team         │
                                     │ position             │
                                     │ rank (1-32)          │
                                     │ points_allowed_avg   │
                                     │ matchup_label        │
                                     └──────────────────────┘
```

**Key Relationships**:
- **ScoringConfiguration → WaiverRecommendation**: 1:N (one config used by many recommendations)
- **OpportunityMetrics → WaiverRecommendation**: 1:1 (one player's metrics per recommendation)
- **PlayerTrend → WaiverRecommendation**: 1:N (multiple trends per player)
- **Schedule → DefensiveRanking**: N:N (schedule references multiple defenses)

---

## State Transitions

### ScoringConfiguration Lifecycle
```
┌──────────┐
│ Default  │ User first visits
└────┬─────┘
     │
     ├─────► User modifies weights ─────► ┌────────┐
     │                                     │ Custom │
     │                                     └────┬───┘
     │                                          │
     └─────◄ User resets to defaults ──────────┘
```

**States**:
- **Default**: Weights match system defaults (35/25/20/15/5), `is_custom=False`
- **Custom**: User has modified weights, `is_custom=True`

**Transitions**:
- Default → Custom: User saves modified weights via PUT `/api/configuration/scoring`
- Custom → Default: User clicks "Reset to Defaults" via POST `/api/configuration/scoring/reset`

---

### WaiverRecommendation Freshness Lifecycle
```
┌──────────┐
│ Fresh    │ generated_at within 48 hours
│ (valid)  │
└────┬─────┘
     │
     │ Time passes (>48 hours)
     ↓
┌──────────┐
│ Stale    │ User sees warning
│ (warning)│
└────┬─────┘
     │
     │ User clicks "Refresh"
     ↓
┌──────────┐
│ Fresh    │ New recommendations generated
│ (valid)  │
└──────────┘
```

**States**:
- **Fresh**: `is_stale=False`, `generated_at` within 48 hours
- **Stale**: `is_stale=True`, `generated_at` > 48 hours ago

**Transitions**:
- Fresh → Stale: Automatic (time-based check on model instantiation)
- Stale → Fresh: User-initiated refresh triggers new recommendation generation

---

## Data Sources and Derivation

### OpportunityMetrics
**Source**: Feature 003 Parquet files (`data/historical/season=YYYY/week=WW/stats.parquet`)
**Derivation**:
```python
# Read from Feature 003
df = pd.read_parquet("data/historical/season=2025/week=04/stats.parquet")

# Extract relevant fields
opportunity_metrics = OpportunityMetrics(
    player_id=row["player_id"],
    season=row["season"],
    week=row["week"],
    targets_per_game=row.get("targets"),  # Field from Feature 003
    carries_per_game=row.get("carries"),
    snap_count=row.get("snap_count"),
    snap_percentage=row.get("snap_percentage"),
    target_share=row.get("target_share"),
    red_zone_touches=row.get("red_zone_touches"),
    opportunity_score=calculate_opportunity_score(row)  # Calculated
)
```

### PlayerTrend
**Source**: Week-over-week comparison of OpportunityMetrics
**Derivation**:
```python
# Compare current week vs 2 weeks prior
current_metrics = get_opportunity_metrics(player_id, season, week_current)
previous_metrics = get_opportunity_metrics(player_id, season, week_current - 2)

trend = PlayerTrend(
    player_id=player_id,
    metric_name="snap_percentage",
    week_current=week_current,
    week_previous=week_current - 2,
    previous_value=previous_metrics.snap_percentage,
    current_value=current_metrics.snap_percentage,
    absolute_change=current_metrics.snap_percentage - previous_metrics.snap_percentage,
    percent_change=(current_metrics.snap_percentage - previous_metrics.snap_percentage) / previous_metrics.snap_percentage,
    trend_direction="up" if percent_change > 0.05 else "down" if percent_change < -0.05 else "stable",
    is_breakout=check_breakout_threshold(metric_name, percent_change, current_value)
)
```

### DefensiveRanking
**Source**: Aggregated from Feature 003 player stats (opponent defense)
**Derivation**:
```python
# Aggregate fantasy points allowed by defense, position, rolling 4 weeks
for defense_team in nfl_teams:
    for position in ["QB", "RB", "WR", "TE"]:
        # Query Feature 003 data
        points_allowed = df[
            (df["opponent_defense"] == defense_team) &
            (df["position"] == position) &
            (df["week"].between(current_week - 4, current_week))
        ]["fantasy_points_ppr"].mean()

        ranking = DefensiveRanking(
            defense_team=defense_team,
            position=position,
            season=2025,
            week_end=current_week,
            rank=calculate_rank(points_allowed),  # Rank 1-32
            points_allowed_avg=points_allowed,
            games_analyzed=4,
            matchup_label=determine_matchup_label(rank)
        )
```

---

## Storage Strategy

### SQLite Tables

#### `scoring_configurations`
```sql
CREATE TABLE scoring_configurations (
    user_id TEXT NOT NULL,
    league_id TEXT,
    opportunity_weight_pct REAL NOT NULL DEFAULT 35.0,
    efficiency_weight_pct REAL NOT NULL DEFAULT 25.0,
    schedule_weight_pct REAL NOT NULL DEFAULT 20.0,
    trend_weight_pct REAL NOT NULL DEFAULT 15.0,
    positional_need_weight_pct REAL NOT NULL DEFAULT 5.0,
    is_custom INTEGER NOT NULL DEFAULT 0,  -- SQLite boolean
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, league_id)
);

CREATE INDEX idx_scoring_user ON scoring_configurations(user_id);
```

#### `waiver_recommendations` (extended from Feature 005)
```sql
-- Add new columns to existing table
ALTER TABLE waiver_recommendations ADD COLUMN opportunity_score REAL;
ALTER TABLE waiver_recommendations ADD COLUMN efficiency_score REAL;
ALTER TABLE waiver_recommendations ADD COLUMN schedule_strength_score REAL;
ALTER TABLE waiver_recommendations ADD COLUMN trend_score REAL;
ALTER TABLE waiver_recommendations ADD COLUMN priority_level TEXT;
ALTER TABLE waiver_recommendations ADD COLUMN is_breakout_candidate INTEGER DEFAULT 0;
ALTER TABLE waiver_recommendations ADD COLUMN is_monitor_candidate INTEGER DEFAULT 0;
ALTER TABLE waiver_recommendations ADD COLUMN generated_at TEXT;
ALTER TABLE waiver_recommendations ADD COLUMN is_stale INTEGER DEFAULT 0;

CREATE INDEX idx_waiver_staleness ON waiver_recommendations(generated_at);
CREATE INDEX idx_waiver_priority ON waiver_recommendations(priority_level);
```

### Parquet Storage
**OpportunityMetrics, PlayerTrend, DefensiveRanking, Schedule**: Derived on-demand from Feature 003 Parquet, not stored separately (unless performance requires caching)

---

**Status**: Phase 1 Data Model Complete | **Next**: Contracts generation
