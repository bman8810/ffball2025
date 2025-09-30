# Data Model: Fantasy Football Recommendation Application

**Feature**: 005-find-an-application
**Date**: 2025-09-30
**Phase**: 1 (Design & Contracts)

## Entity Relationship Overview

```
User (browser session)
  └─> has many UserLeagueConfig
        ├─> references League (via Platform API)
        │     └─> contains many Team
        │           └─> has Roster (contains Players)
        └─> generates WaiverRecommendation[]
        └─> generates TradeRecommendation[]

EnhancedPlayerStatistics (Feature 003)
  └─> used by RecommendationEngine

LeagueSnapshot (Feature 004)
  └─> used by RecommendationEngine
```

---

## Core Entities

### 1. WaiverRecommendation

**Purpose**: Suggested player to pick up from waiver wire

**Fields**:
```python
class WaiverRecommendation(BaseModel):
    """Waiver wire player recommendation."""

    id: str = Field(..., description="UUID for recommendation")
    league_id: str = Field(..., description="League identifier")
    user_id: str = Field(..., description="User identifier (session-based)")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Player information
    player_id: str = Field(..., description="Sleeper canonical player ID")
    player_name: str = Field(..., min_length=1, description="Player full name")
    position: str = Field(..., pattern="^(QB|RB|WR|TE|K|DEF)$", description="Position")
    nfl_team: str = Field(..., description="NFL team abbreviation")

    # Recommendation scoring
    recommendation_score: float = Field(..., ge=0.0, le=100.0, description="Overall recommendation score (0-100)")
    projected_points_4wk: float = Field(..., ge=0.0, description="Projected points next 4 weeks")
    positional_need_score: float = Field(..., ge=0.0, le=1.0, description="How badly position is needed (0-1)")
    schedule_strength_score: float = Field(..., ge=0.0, le=1.0, description="Schedule favorability (0-1)")
    injury_risk_score: float = Field(..., ge=0.0, le=1.0, description="Injury risk (0=high risk, 1=low risk)")
    recent_trend_score: float = Field(..., ge=0.0, le=1.0, description="Recent performance trend (0-1)")

    # Contextual information
    rationale: str = Field(..., min_length=10, description="Human-readable explanation")
    available_on_waiver: bool = Field(default=True, description="Is player currently available")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Recommendation timestamp")

    # Validation
    @field_validator("player_id")
    @classmethod
    def validate_player_id(cls, v: str) -> str:
        if not v or len(v) < 3:
            raise ValueError("player_id must be valid Sleeper ID")
        return v

    @field_validator("rationale")
    @classmethod
    def validate_rationale(cls, v: str) -> str:
        if len(v) < 10:
            raise ValueError("Rationale must be at least 10 characters")
        return v

    # Computed property
    @property
    def priority_tier(self) -> Literal["high", "medium", "low"]:
        """Classify recommendation urgency."""
        if self.recommendation_score >= 75:
            return "high"
        elif self.recommendation_score >= 50:
            return "medium"
        else:
            return "low"
```

**Example**:
```json
{
  "id": "rec_waiver_abc123",
  "league_id": "sleeper_123456789",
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
```

---

### 2. TradeRecommendation

**Purpose**: Suggested trade between user and another league team

**Fields**:
```python
class TradePlayer(BaseModel):
    """Player involved in trade."""
    player_id: str = Field(..., description="Sleeper canonical player ID")
    player_name: str = Field(..., description="Player full name")
    position: str = Field(..., description="Position")
    projected_points_ros: float = Field(..., description="Rest-of-season projection")


class TradeRecommendation(BaseModel):
    """Trade recommendation between user and another team."""

    id: str = Field(..., description="UUID for recommendation")
    league_id: str = Field(..., description="League identifier")
    user_id: str = Field(..., description="User identifier")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")

    # Trade parties
    user_team_id: str = Field(..., description="User's team ID")
    partner_team_id: str = Field(..., description="Trade partner team ID")
    partner_team_name: str = Field(..., description="Partner team name")

    # Players involved
    players_out: list[TradePlayer] = Field(..., min_length=1, description="Players user sends away")
    players_in: list[TradePlayer] = Field(..., min_length=1, description="Players user receives")

    # Trade scoring
    fairness_score: float = Field(..., ge=0.0, le=1.0, description="Trade fairness (0=unfair, 1=perfectly fair)")
    user_value_gain: float = Field(..., description="Projected points gained by user (can be negative)")
    partner_value_gain: float = Field(..., description="Projected points gained by partner")
    positional_fit_score: float = Field(..., ge=0.0, le=1.0, description="How well trade fills needs (0-1)")
    schedule_optimization_score: float = Field(..., ge=0.0, le=1.0, description="Bye week/schedule alignment (0-1)")

    # Contextual information
    user_benefit: str = Field(..., min_length=10, description="Why trade helps user")
    partner_benefit: str = Field(..., min_length=10, description="Why trade helps partner")
    trade_type: Literal["win_now", "sell_high", "buy_low", "balanced"] = Field(..., description="Trade strategy type")

    created_at: datetime = Field(default_factory=datetime.utcnow, description="Recommendation timestamp")

    # Validation
    @field_validator("players_out", "players_in")
    @classmethod
    def validate_player_lists(cls, v: list[TradePlayer]) -> list[TradePlayer]:
        if not v:
            raise ValueError("Trade must include at least one player")
        return v

    @field_validator("fairness_score")
    @classmethod
    def validate_fairness(cls, v: float) -> float:
        if v < 0.6:
            raise ValueError("Trade must have fairness score >= 0.6 (too lopsided)")
        return v

    # Computed property
    @property
    def is_mutually_beneficial(self) -> bool:
        """Both teams gain value."""
        return self.user_value_gain > 0 and self.partner_value_gain > 0
```

**Example**:
```json
{
  "id": "rec_trade_xyz789",
  "league_id": "sleeper_123456789",
  "user_id": "session_xyz",
  "platform": "sleeper",
  "user_team_id": "team_user",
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
```

---

### 3. UserLeagueConfig

**Purpose**: Store user's league credentials and settings

**Fields**:
```python
class SleeperCredentials(BaseModel):
    """Sleeper authentication credentials."""
    user_id: str = Field(..., description="Sleeper user ID")


class ESPNCredentials(BaseModel):
    """ESPN authentication credentials."""
    swid: str = Field(..., description="SWID cookie value")
    espn_s2: str = Field(..., description="ESPN_S2 cookie value")


class UserLeagueConfig(BaseModel):
    """User's fantasy league configuration."""

    id: str = Field(..., description="UUID for config")
    user_id: str = Field(..., description="User identifier (session-based)")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    league_id: str = Field(..., description="League identifier")
    league_name: str | None = Field(None, description="Human-readable league name")

    # Platform-specific credentials (encrypted in storage)
    credentials: SleeperCredentials | ESPNCredentials = Field(..., description="Auth credentials")

    # User preferences
    active: bool = Field(default=True, description="Is league currently active")
    notification_enabled: bool = Field(default=False, description="Enable recommendation notifications")

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Validation
    @field_validator("league_id")
    @classmethod
    def validate_league_id(cls, v: str) -> str:
        if not v or len(v) < 3:
            raise ValueError("league_id must be valid")
        return v

    class Config:
        # Discriminated union for credentials
        use_enum_values = True
```

**Example (Sleeper)**:
```json
{
  "id": "config_abc123",
  "user_id": "session_xyz",
  "platform": "sleeper",
  "league_id": "123456789",
  "league_name": "My Awesome League",
  "credentials": {
    "user_id": "987654321"
  },
  "active": true,
  "notification_enabled": false,
  "created_at": "2025-09-30T10:00:00Z",
  "updated_at": "2025-09-30T10:00:00Z"
}
```

**Example (ESPN)**:
```json
{
  "id": "config_xyz789",
  "user_id": "session_xyz",
  "platform": "espn",
  "league_id": "12345",
  "league_name": "ESPN Dynasty League",
  "credentials": {
    "swid": "{ABC-123-DEF-456}",
    "espn_s2": "LONG_ESPN_S2_TOKEN_HERE"
  },
  "active": true,
  "notification_enabled": true,
  "created_at": "2025-09-30T11:00:00Z",
  "updated_at": "2025-09-30T11:00:00Z"
}
```

---

## Supporting Types

### RecommendationRequest

**Purpose**: API request for generating recommendations

```python
class RecommendationRequest(BaseModel):
    """Request for waiver or trade recommendations."""

    league_id: str = Field(..., description="League identifier")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    user_team_id: str = Field(..., description="User's team ID within league")

    # Optional filters
    position_filter: list[str] | None = Field(None, description="Filter by positions (e.g., ['QB', 'RB'])")
    max_results: int = Field(default=10, ge=1, le=50, description="Maximum recommendations to return")
    force_refresh: bool = Field(default=False, description="Bypass 1-hour cache")
```

---

## Data Relationships

### Database Schema (SQLite)

```sql
-- Waiver recommendations table
CREATE TABLE waiver_recommendations (
    id TEXT PRIMARY KEY,
    league_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ('sleeper', 'espn')),
    player_id TEXT NOT NULL,
    player_name TEXT NOT NULL,
    position TEXT NOT NULL CHECK (position IN ('QB', 'RB', 'WR', 'TE', 'K', 'DEF')),
    nfl_team TEXT NOT NULL,
    recommendation_score REAL NOT NULL CHECK (recommendation_score >= 0 AND recommendation_score <= 100),
    projected_points_4wk REAL NOT NULL CHECK (projected_points_4wk >= 0),
    positional_need_score REAL NOT NULL CHECK (positional_need_score >= 0 AND positional_need_score <= 1),
    schedule_strength_score REAL NOT NULL CHECK (schedule_strength_score >= 0 AND schedule_strength_score <= 1),
    injury_risk_score REAL NOT NULL CHECK (injury_risk_score >= 0 AND injury_risk_score <= 1),
    recent_trend_score REAL NOT NULL CHECK (recent_trend_score >= 0 AND recent_trend_score <= 1),
    rationale TEXT NOT NULL,
    available_on_waiver BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_league_user_date (league_id, user_id, created_at),
    INDEX idx_created_at (created_at)
);

-- Trade recommendations table
CREATE TABLE trade_recommendations (
    id TEXT PRIMARY KEY,
    league_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ('sleeper', 'espn')),
    user_team_id TEXT NOT NULL,
    partner_team_id TEXT NOT NULL,
    partner_team_name TEXT NOT NULL,
    players_out TEXT NOT NULL,  -- JSON array of TradePlayer objects
    players_in TEXT NOT NULL,   -- JSON array of TradePlayer objects
    fairness_score REAL NOT NULL CHECK (fairness_score >= 0.6 AND fairness_score <= 1),
    user_value_gain REAL NOT NULL,
    partner_value_gain REAL NOT NULL,
    positional_fit_score REAL NOT NULL CHECK (positional_fit_score >= 0 AND positional_fit_score <= 1),
    schedule_optimization_score REAL NOT NULL CHECK (schedule_optimization_score >= 0 AND schedule_optimization_score <= 1),
    user_benefit TEXT NOT NULL,
    partner_benefit TEXT NOT NULL,
    trade_type TEXT NOT NULL CHECK (trade_type IN ('win_now', 'sell_high', 'buy_low', 'balanced')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_league_user_date (league_id, user_id, created_at),
    INDEX idx_created_at (created_at)
);

-- User league configurations table
CREATE TABLE user_league_configs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ('sleeper', 'espn')),
    league_id TEXT NOT NULL,
    league_name TEXT,
    credentials TEXT NOT NULL,  -- Encrypted JSON: SleeperCredentials or ESPNCredentials
    active BOOLEAN DEFAULT TRUE,
    notification_enabled BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (user_id, platform, league_id),
    INDEX idx_user_active (user_id, active)
);
```

---

## Integration with Existing Models

### Feature 003: EnhancedPlayerStatistics

**Usage**: Source of player projections and performance data

```python
# Load player stats from Feature 003 Parquet files
def load_latest_player_stats(season: int, week: int) -> list[EnhancedPlayerStatistics]:
    """Load player stats from Feature 003 data."""
    parquet_path = f"data/historical/season={season}/week={week:02d}/stats.parquet"
    df = pd.read_parquet(parquet_path)

    # Convert to Pydantic models
    return [EnhancedPlayerStatistics(**row) for row in df.to_dict(orient="records")]
```

### Feature 004: LeagueSnapshot (Sleeper/ESPN)

**Usage**: Source of league rosters, available players, scoring settings

```python
# Fetch league data using Feature 004 clients
def fetch_league_snapshot(league_id: str, platform: str, credentials: dict) -> LeagueSnapshot:
    """Fetch current league state using Feature 004 infrastructure."""
    if platform == "sleeper":
        client = SleeperLeagueClient()
        adapter = SleeperLeagueAdapter(client)
    elif platform == "espn":
        client = ESPNLeagueClient(swid=credentials["swid"], espn_s2=credentials["espn_s2"])
        adapter = ESPNLeagueAdapter(client)
    else:
        raise ValueError(f"Unsupported platform: {platform}")

    return adapter.fetch_snapshot(league_id, week=get_current_week())
```

---

## Data Flow

```
1. User Request (Frontend)
   → GET /api/recommendations/waiver?league_id=X&user_team_id=Y

2. API Endpoint (FastAPI)
   → Check cache (SQLite waiver_recommendations, created_at < 1 hour)
   → If cached: Return cached recommendations
   → If expired/missing: Generate fresh recommendations

3. Recommendation Engine
   → Load EnhancedPlayerStatistics from Feature 003 (Parquet)
   → Fetch LeagueSnapshot from Feature 004 (Sleeper/ESPN API)
   → Analyze user roster vs available players
   → Calculate multi-factor scores (projected points, positional need, schedule, injury, trend)
   → Rank by recommendation_score

4. Storage (SQLite)
   → Insert WaiverRecommendation records
   → Set created_at = NOW()

5. Response (JSON)
   → Return list of WaiverRecommendation objects (top 10)

6. Cleanup (Dagster scheduled asset)
   → Daily: DELETE FROM waiver_recommendations WHERE created_at < NOW() - INTERVAL '7 days'
```

---

## Validation Rules Summary

| Entity | Key Validations |
|--------|----------------|
| WaiverRecommendation | recommendation_score 0-100, all sub-scores 0-1, rationale min 10 chars, valid position |
| TradeRecommendation | fairness_score >= 0.6, at least 1 player in/out, benefits min 10 chars |
| UserLeagueConfig | Valid league_id (len >= 3), credentials non-empty, platform in [sleeper, espn] |

---

## Next Steps

- ✅ Data models defined with Pydantic validation
- ⏭️ Generate API contracts (OpenAPI specs in contracts/)
- ⏭️ Create quickstart validation guide
- ⏭️ Write contract tests (TDD RED phase)
