# Research Document: Enhanced Waiver Wire Recommendations

**Feature**: 006-waiver-wire-ui
**Date**: 2025-09-30
**Phase**: 0 (Research & Technical Decisions)

## Overview

This document captures technical research and decisions for implementing opportunity-based waiver wire recommendations with configurable scoring, breakout detection, and schedule analysis.

---

## Research Areas

### 1. Opportunity Metrics Calculation

**Decision**: Calculate opportunity scores using weighted position-specific metrics from Feature 003 Parquet data

**Rationale**:
- Feature 003 already provides 255+ enhanced fields including targets, carries, snap counts, target share, and red zone usage
- Position-specific weighting allows customization (e.g., targets matter for WR/TE, carries for RB)
- Percentile-based scoring (0-100) provides consistent scale across positions

**Alternatives Considered**:
- **Raw volume metrics**: Rejected because absolute values don't account for league context (8 targets in PPR is different from 8 targets in standard)
- **Z-score normalization**: Rejected for complexity and difficulty explaining to users
- **Linear scaling**: Rejected because doesn't capture distribution skew (e.g., elite WRs get 12+ targets, average get 5-7)

**Implementation Approach**:
```python
# Opportunity score formula (position-specific)
opportunity_score = (
    0.40 * percentile(targets_per_game) +        # WR/TE only
    0.40 * percentile(carries_per_game) +         # RB only
    0.30 * percentile(snap_percentage) +
    0.20 * percentile(target_share) +             # WR/TE only
    0.10 * percentile(red_zone_usage)
) * 100

# Calculate percentiles from Feature 003 historical data
# Use rolling 3-week window for recency
```

**Data Source**: `data/historical/season=2025/week=*/stats.parquet` (Feature 003)

---

### 2. Breakout Detection Thresholds

**Decision**: Use conservative thresholds (25% snap increase, 20% target share + volume conditions) to minimize false positives

**Rationale**:
- User clarification (Session 2025-09-30) specified conservative approach
- False positives erode user trust ("breakout alert" for players who don't break out)
- Volume conditions (targets/game >7 OR increase >3.5) prevent alerting on fluky single-week spikes

**Alternatives Considered**:
- **Lower thresholds (15-20%)**: Rejected due to high false positive rate in testing scenarios
- **Single-metric triggers**: Rejected because snap increase alone doesn't guarantee production (could be blocking/decoy role)
- **Machine learning classification**: Deferred to future enhancement (requires labeled training data)

**Implementation Approach**:
```python
# Snap-based breakout (all offensive positions)
snap_breakout = (
    (snap_pct_week_n - snap_pct_week_n2) / snap_pct_week_n2 >= 0.25 and
    snap_pct_week_n >= 0.50  # Minimum 50% snap threshold
)

# Target-based breakout (WR/TE only)
target_breakout = (
    (target_share_week_n - target_share_week_n2) >= 0.20 and  # 20pp increase
    (targets_per_game > 7.0 or targets_increase > 3.5)
)
```

**Data Source**: Week-over-week comparison from Feature 003 Parquet (last 2-3 weeks)

---

### 3. Defensive Rankings Calculation

**Decision**: Calculate position-specific defensive rankings using rolling 4-week fantasy points allowed

**Rationale**:
- 4-week window balances recency (captures recent defensive performance) and stability (reduces single-game variance)
- Position-specific rankings critical (defense may be strong vs RB but weak vs WR)
- Fantasy points allowed is more relevant than yards/TDs allowed for fantasy purposes

**Alternatives Considered**:
- **Season-long rankings**: Rejected because defenses improve/worsen over season (injuries, scheme changes)
- **Vegas-adjusted rankings**: Deferred to future enhancement (requires The Odds API integration)
- **Advanced metrics (DVOA, EPA)**: Rejected for complexity and lack of user familiarity

**Implementation Approach**:
```python
# Aggregate fantasy points allowed by defense and position
# From Feature 003 game logs (player_team vs defense)
for each defense_team:
    for each position in [QB, RB, WR, TE]:
        points_allowed = AVG(
            fantasy_points_ppr
            WHERE opponent_defense = defense_team
            AND player_position = position
            AND week >= current_week - 4
        )

# Rank defenses (1 = toughest, 32 = easiest)
rank_defenses_by_position()
```

**Data Source**: Feature 003 player stats (opponent team can be derived from game schedule)

**Note**: May require cross-referencing Feature 003 `team` field with NFL team schedules to identify opponent defense.

---

### 4. Configurable Scoring Weights

**Decision**: Store user scoring preferences in SQLite with validation ensuring weights sum to 100%

**Rationale**:
- SQLite already used in Feature 005 for recommendations caching
- Pydantic validation prevents invalid configurations (weights <0 or sum ≠ 100%)
- Default weights (35% opportunity, 25% efficiency, 20% schedule, 15% trend, 5% need) based on user clarification

**Alternatives Considered**:
- **JSON file storage**: Rejected because requires file I/O management and lacks transactional integrity
- **Parquet storage**: Rejected because overkill for small configuration data
- **Redis/Memcached**: Rejected because adds infrastructure dependency for simple key-value storage

**Implementation Approach**:
```python
# Pydantic model with validation
class ScoringConfiguration(BaseModel):
    user_id: str
    opportunity_weight_pct: float = Field(ge=0, le=100)
    efficiency_weight_pct: float = Field(ge=0, le=100)
    schedule_weight_pct: float = Field(ge=0, le=100)
    trend_weight_pct: float = Field(ge=0, le=100)
    positional_need_weight_pct: float = Field(ge=0, le=100)
    is_custom: bool = Field(default=False)

    @model_validator(mode='after')
    def validate_weights_sum(self):
        total = sum([
            self.opportunity_weight_pct,
            self.efficiency_weight_pct,
            self.schedule_weight_pct,
            self.trend_weight_pct,
            self.positional_need_weight_pct
        ])
        if abs(total - 100.0) > 0.01:  # Float comparison tolerance
            raise ValueError(f"Weights must sum to 100%, got {total}%")
        return self
```

**Storage**: SQLite table `scoring_configurations` with `user_id` as primary key

---

### 5. Schedule Strength Calculation

**Decision**: Use position-specific defensive rankings for next 4 weeks, excluding bye weeks

**Rationale**:
- 4-week horizon balances short-term planning (waivers) and long-term value (ROS projection)
- Defensive rankings provide objective matchup difficulty
- Bye week exclusion prevents misleading "tough schedule" signals

**Alternatives Considered**:
- **Vegas over/under**: Deferred to future enhancement (requires The Odds API integration, added complexity)
- **Home/away splits**: Deferred because defensive rankings already capture some home-field advantage
- **Weather conditions**: Out of scope (minimal fantasy impact for most positions)

**Implementation Approach**:
```python
# For each player, get next 4 weeks of opponents
schedule = get_player_schedule(player_team, current_week, weeks=4)

# Score each matchup
matchup_scores = []
for week in schedule:
    if week.is_bye:
        continue  # Exclude bye weeks from calculation

    defense_rank = get_defense_rank(week.opponent, player_position)
    # Convert rank to favorability score (1=toughest → 0.0, 32=easiest → 1.0)
    matchup_score = (32 - defense_rank) / 31.0
    matchup_scores.append(matchup_score)

# Average matchup favorability
schedule_strength_score = mean(matchup_scores) * 100  # Scale to 0-100
```

**Data Source**: NFL schedule (existing in Feature 003 or available via Sleeper API)

---

### 6. Frontend State Management

**Decision**: Use React Context API + localStorage for scoring configuration, native React state for UI interactions

**Rationale**:
- Context API avoids prop drilling for scoring weights (used across multiple components)
- localStorage provides client-side persistence without backend calls on every page load
- Native state sufficient for component-level UI (expanded cards, filters, sort order)

**Alternatives Considered**:
- **Redux/Zustand**: Rejected for added complexity (state is simple and not deeply nested)
- **React Query**: Considered for server state management, may adopt if cache invalidation becomes complex
- **URL state (query params)**: Rejected because scoring weights are user preferences, not shareable filters

**Implementation Approach**:
```typescript
// Context for scoring configuration
interface ScoringConfig {
  opportunityWeight: number;
  efficiencyWeight: number;
  scheduleWeight: number;
  trendWeight: number;
  positionalNeedWeight: number;
  isCustom: boolean;
}

const ScoringConfigContext = createContext<{
  config: ScoringConfig;
  updateConfig: (newConfig: ScoringConfig) => Promise<void>;
  resetToDefaults: () => Promise<void>;
}>(null);

// localStorage sync on config changes
useEffect(() => {
  localStorage.setItem('scoring_config', JSON.stringify(config));
  // Also POST to backend for server-side persistence
}, [config]);
```

**Note**: Backend API call required to persist configuration across devices/browsers

---

### 7. Data Freshness & Cache Invalidation

**Decision**: Implement 48-hour staleness threshold with visible timestamp and manual refresh button

**Rationale**:
- User clarification (Session 2025-09-30) specified 48-hour threshold
- Relaxed threshold reduces unnecessary API calls (player stats don't change minute-to-minute)
- Manual refresh button gives users control when they need latest data

**Alternatives Considered**:
- **Auto-refresh on page load**: Rejected due to unnecessary load on backend (recommendations don't need to be real-time)
- **Polling/WebSocket updates**: Rejected as overkill (waiver waivers process weekly, not minute-by-minute)
- **Hourly background refresh**: Deferred to future enhancement (would require job scheduler)

**Implementation Approach**:
```python
# Backend: Store generation timestamp in recommendations cache
recommendation.generated_at = datetime.utcnow()
recommendation.is_stale = (datetime.utcnow() - recommendation.generated_at) > timedelta(hours=48)

# Frontend: Display staleness indicator
{recommendation.isStale && (
  <Warning>
    ⚠️ Recommendations generated {formatTimestamp(recommendation.generatedAt)}.
    <Button onClick={handleRefresh}>Refresh Now</Button>
  </Warning>
)}
```

**Cache Strategy**: SQLite cache with `generated_at` timestamp column, filtered on read

---

### 8. Performance Optimization

**Decision**: Pre-calculate percentiles and defensive rankings as part of Feature 003 data pipeline, cache recommendations per league/user

**Rationale**:
- Percentile calculations expensive for large datasets (212,000+ player-week records)
- Defensive rankings change slowly (weekly), don't need real-time calculation
- Recommendation generation <500ms goal requires caching

**Alternatives Considered**:
- **On-demand calculation**: Rejected due to latency (would exceed 500ms goal)
- **In-memory caching (Redis)**: Deferred to future enhancement (SQLite sufficient for MVP)
- **Pre-aggregated materialized views**: Considered but deferred (DuckDB analytics could support this)

**Implementation Approach**:
```python
# Option 1: Extend Feature 003 Dagster assets to include percentiles
@asset
def enhanced_weekly_with_percentiles(context, enhanced_weekly_2025):
    df = enhanced_weekly_2025

    # Calculate percentiles by position and week
    df['targets_percentile'] = df.groupby(['position', 'week'])['targets_per_game'].rank(pct=True)
    df['carries_percentile'] = df.groupby(['position', 'week'])['carries_per_game'].rank(pct=True)
    # ... etc

    return df

# Option 2: Calculate percentiles on-demand but cache results
# (More flexible but slower first calculation)
```

**Recommendation**: Start with Option 2 (on-demand + cache), migrate to Option 1 if performance becomes issue

---

## Integration Points

### Feature 003: Sleeper API Data Standardization
- **Input**: Parquet files at `data/historical/season=2025/week=*/stats.parquet`
- **Fields Used**: `targets`, `carries`, `snap_count`, `snap_percentage`, `target_share`, `red_zone_touches`, `fantasy_points_ppr`
- **Integration Approach**: Read Parquet files using pandas/pyarrow, filter to current season, calculate rolling metrics

### Feature 005: Recommendation Application
- **Extension**: Modify `WaiverAnalyzer` class to integrate opportunity scoring
- **New Endpoints**:
  - `GET /api/recommendations/waiver?include_opportunity=true`
  - `GET /api/configuration/scoring` (read user weights)
  - `PUT /api/configuration/scoring` (update user weights)
  - `POST /api/configuration/scoring/reset` (reset to defaults)
- **Database**: Extend `recommendations.db` schema with `scoring_configurations` table

### Frontend Integration
- **Existing Pages**: Modify `frontend/src/app/waiver-wire/page.tsx` to display opportunity metrics
- **New Pages**: Create `frontend/src/app/waiver-wire/settings/page.tsx` for scoring configuration
- **Services**: Extend `recommendationService.ts` with new API endpoints

---

## Technology Decisions

### Backend Dependencies
- **Existing**: FastAPI, Pydantic v2, pandas, pyarrow (Feature 003 dependencies)
- **New**: None required (all functionality achievable with existing stack)

### Frontend Dependencies
- **Existing**: Next.js 14, React 18, TypeScript
- **New (Optional)**:
  - `recharts` or `victory` for trend visualization (deferred to future enhancement)
  - `react-slider` for scoring weight input (or native HTML range inputs)

### Testing Tools
- **Backend**: pytest (contract, integration, unit tests) - existing
- **Frontend**: Playwright (E2E tests) - available via MCP server in this environment

---

## Risk Analysis

### Technical Risks

1. **Percentile Calculation Performance**
   - **Risk**: Calculating percentiles on 212K+ records may exceed 500ms goal
   - **Mitigation**: Cache percentiles in memory, or pre-calculate as Dagster asset
   - **Likelihood**: Medium | **Impact**: High

2. **Defensive Ranking Data Availability**
   - **Risk**: Feature 003 may not have opponent defense field, requiring manual schedule integration
   - **Mitigation**: Cross-reference Feature 003 `team` field with NFL schedule data
   - **Likelihood**: Medium | **Impact**: Medium

3. **Breakout Detection False Positives**
   - **Risk**: Conservative thresholds may still generate false alerts
   - **Mitigation**: Require multiple conditions (snap + volume) and monitor user feedback
   - **Likelihood**: Medium | **Impact**: Low

4. **Frontend State Synchronization**
   - **Risk**: Scoring configuration could get out of sync between localStorage and backend
   - **Mitigation**: Always fetch from backend on page load, use localStorage as optimistic cache
   - **Likelihood**: Low | **Impact**: Low

### Data Quality Risks

1. **Missing Opportunity Metrics**
   - **Risk**: Not all players have snap count or target share data (e.g., rookie debut, special teams players)
   - **Mitigation**: Graceful handling with "Insufficient data" indicator, exclude from recommendations
   - **Likelihood**: High | **Impact**: Low

2. **Stale Data After Player Trades**
   - **Risk**: Player's team changes mid-season, schedule calculations use old team
   - **Mitigation**: Feature 003 should update team field, ensure schedule uses latest team value
   - **Likelihood**: Low | **Impact**: Medium

---

## Open Questions (For Implementation Phase)

1. **Defensive Rankings Data Source**: Confirm Feature 003 Parquet includes opponent team field, or if schedule integration required
2. **Percentile Caching Strategy**: Decide between pre-calculation (Dagster asset) vs on-demand (SQLite cache)
3. **Frontend Visualization**: Determine if opportunity metrics need charts/graphs or if text display sufficient for MVP
4. **Mobile Responsiveness**: Confirm responsive design requirements for opportunity metrics cards (not specified in spec)

---

**Status**: Phase 0 Complete | **Next Phase**: Phase 1 (Design & Contracts)
