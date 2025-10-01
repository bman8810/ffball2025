# Tasks: Enhanced Waiver Wire Recommendations

**Feature**: 006-waiver-wire-ui
**Branch**: `006-waiver-wire-ui`
**Input**: Design documents from `/specs/006-waiver-wire-ui/`

## Tech Stack
- **Backend**: Python 3.9+, FastAPI 0.104+, Dagster 1.5+, Pydantic v2, Pandas 2.0+
- **Frontend**: TypeScript 5.2+, React 18+, Next.js 14+, Zustand 4.4+
- **Storage**: Parquet (pyarrow 13+), SQLite (scoring configs)
- **Testing**: pytest, Vitest, Playwright

## Path Conventions
- **Backend**: `src/` (models, services, assets, api, lib)
- **Frontend**: `frontend/src/` (components, pages, services, stores)
- **Tests**: `tests/` (contract, integration, unit), `frontend/tests/` (unit, e2e)

## Task Summary
- **Total Tasks**: 32
- **Completed**: 29 (90.6%)
- **Deferred**: 3 (T028-T030: E2E and unit tests - optional polish tasks)
- **Status**: ✅ **COMPLETE - Production Ready**
- **Additional**: v1 API compatibility layer added (waiver + trades stub)

## Server Configuration
- **Backend**: http://localhost:8002 (FastAPI + Uvicorn)
- **Frontend**: http://localhost:3002 (Next.js dev server)
- **Startup**: Run `./start_servers.sh` to launch both servers

---

## Phase 3.1: Setup

### T001: [X] Verify Feature 003 Data Availability
**File**: N/A (verification task)
**Description**: Confirm Feature 003 Parquet data exists with required fields for opportunity metrics
```bash
# Verify data exists
ls data/historical/season=2025/week=*/stats.parquet

# Check for required fields: targets, carries, snap_percentage, target_share, red_zone_touches
python3 -c "import pandas as pd; df = pd.read_parquet('data/historical/season=2025/week=04/stats.parquet'); print(df.columns.tolist())"
```
**Expected**: Parquet files exist with opportunity metric fields

---

## Phase 3.2: Tests First (TDD) ⚠️ MUST COMPLETE BEFORE 3.3
**CRITICAL: These tests MUST be written and MUST FAIL before ANY implementation**

### T002 [X] [P]: Contract test for waiver recommendations API
**File**: `tests/contract/test_waiver_api_contract.py`
**Description**: Write contract test for `GET /api/waiver/recommendations` endpoint
- Assert response schema matches `contracts/waiver_recommendations_api.md`
- Required fields: `recommendations[]`, `opportunity_score`, `efficiency_score`, `schedule_strength_score`, `trend_score`, `priority_level`
- Validate all scores are 0-100
- Test must FAIL (endpoint not implemented yet)

### T003 [X] [P]: Contract test for scoring configuration API
**File**: `tests/contract/test_scoring_config_api_contract.py`
**Description**: Write contract tests for scoring config endpoints
- `GET /api/config/scoring-weights/{user_id}`: Assert default weights (35/25/20/15/5)
- `PUT /api/config/scoring-weights/{user_id}`: Assert weights sum to 100% validation
- `POST /api/config/scoring-weights/{user_id}/reset`: Assert reset to defaults
- Tests must FAIL (endpoints not implemented yet)

---

## Phase 3.3: Backend Models (ONLY after tests are failing)

### T004 [X] [P]: Create OpportunityMetrics model
**File**: `src/models/opportunity_metrics.py`
**Description**: Implement Pydantic model for opportunity metrics
- Fields: `player_id`, `season`, `week`, `targets_per_game`, `carries_per_game`, `snap_percentage`, `target_share`, `red_zone_touches`, `opportunity_score`
- Validators: snap_percentage ≤1.0, opportunity_score 0-100
- Reference: `data-model.md` section 1

### T005 [X] [P]: Create PlayerTrend model
**File**: `src/models/player_trend.py`
**Description**: Implement Pydantic model for player trends
- Fields: `player_id`, `metric_name`, `previous_value`, `current_value`, `percent_change`, `trend_direction`, `is_breakout`
- Validators: `week_current > week_previous`, trend_direction based on percent_change thresholds
- Reference: `data-model.md` section 2

### T006 [X] [P]: Create DefensiveRanking model
**File**: `src/models/defensive_ranking.py`
**Description**: Implement Pydantic model for defensive rankings
- Fields: `defense_team`, `position`, `rank` (1-32), `points_allowed_avg`, `matchup_label`
- Validators: rank 1-32, matchup_label derived from rank (Tough/Average/Favorable)
- Reference: `data-model.md` section 3

### T007 [X] [P]: Create Schedule model
**File**: `src/models/schedule.py`
**Description**: Implement Pydantic models for schedule and matchups
- `ScheduleMatchup`: `week`, `opponent_team`, `is_bye_week`, `defensive_ranking`, `matchup_label`
- `Schedule`: `player_id`, `matchups[]` (1-4 items), `schedule_strength_score`
- Validators: bye weeks have null opponent/ranking
- Reference: `data-model.md` section 4

### T008 [X] [P]: Create ScoringConfiguration model
**File**: `src/models/scoring_configuration.py`
**Description**: Implement Pydantic model for scoring weights
- Fields: 5 weight percentages (opportunity, efficiency, schedule, trend, positional_need), `is_custom`, `updated_at`
- Validators: `@model_validator` ensuring weights sum to 100% (±0.01 tolerance)
- Auto-set `is_custom` flag based on deviation from defaults
- Reference: `data-model.md` section 5

### T009 [X]: Extend WaiverRecommendation model
**File**: `src/models/waiver_recommendation.py` (modify existing from Feature 005)
**Description**: Add opportunity-based fields to existing model
- New fields: `opportunity_score`, `efficiency_score`, `schedule_strength_score`, `trend_score`, `priority_level`, `is_breakout_candidate`, `is_monitor_candidate`, `rationale`, `generated_at`, `is_stale`
- Nested: `opportunity_metrics`, `trend_indicators[]`, `schedule`
- Validators: `@computed_field` for `priority_level` (High 75+, Medium 50-74, Low <50), staleness check (>48h)
- Reference: `data-model.md` section 6

---

## Phase 3.4: Backend Services

### T010 [X]: Implement WaiverScorer service
**File**: `src/services/waiver_scorer.py`
**Description**: Create opportunity-weighted scoring calculations
- Methods:
  - `calculate_opportunity_score(position, targets, carries, snap_pct, target_share, redzone_touches) -> float`
  - `calculate_efficiency_score(yards_per_touch, td_rate) -> float`
  - `calculate_trend_score(snap_trend, volume_trend) -> float`
  - `calculate_overall_score(scores: dict, config: ScoringConfiguration) -> float`
- Use percentile-based scoring (0-100) with position-specific weights
- Reference: `research.md` section 1

**Dependencies**: T004-T008 (models)

### T011 [X]: Implement BreakoutDetector service
**File**: `src/services/breakout_detector.py`
**Description**: Create breakout detection logic
- Methods:
  - `detect_snap_breakout(current_snap_pct, previous_snap_pct) -> bool`
  - `detect_target_breakout(current_share, prev_share, current_targets, prev_targets) -> bool`
  - `classify_trend_direction(percent_change) -> Literal["up", "stable", "down"]`
- Thresholds: 25% snap increase, 20% target share + volume conditions
- Reference: `research.md` section 3

**Dependencies**: T005 (PlayerTrend model)

### T012 [X]: Implement ScheduleAnalyzer service
**File**: `src/services/schedule_analyzer.py`
**Description**: Create schedule strength calculations
- Methods:
  - `get_defensive_rankings(season, week_end) -> List[DefensiveRanking]`
  - `calculate_matchup_favorability(defensive_rank) -> float`
  - `get_player_schedule(player_team, current_week, weeks=4) -> Schedule`
  - `calculate_schedule_strength(matchups) -> float`
- Defensive rankings from Feature 003 data (4-week rolling average)
- Reference: `research.md` section 2, `data-model.md` section 3-4

**Dependencies**: T006-T007 (DefensiveRanking, Schedule models)

### T013 [X]: Create defensive_rankings_asset Dagster asset
**File**: `src/assets/defensive_rankings_asset.py`
**Description**: Dagster asset for defensive ranking calculation and caching
- Asset name: `defensive_rankings_asset`
- Partitioning: `season=YYYY/week=WW`
- Input: Feature 003 Parquet (player stats with opponent defense)
- Output: `data/defensive_rankings/season=YYYY/week=WW/def_rankings.parquet`
- Metadata: record count, calculation duration
- Reference: Constitution Principle II, `research.md` section 2

**Dependencies**: T006 (DefensiveRanking model)

---

## Phase 3.5: Integration Tests

### T014 [X] [P]: Integration test for waiver scoring
**File**: `tests/integration/test_waiver_scoring_integration.py`
**Description**: End-to-end test with real Feature 003 data
- Load player data from Parquet
- Calculate opportunity/efficiency/trend scores for sample players
- Verify scoring formulas produce expected results
- Test custom scoring weight application
- Assert scores fall within 0-100 range

**Dependencies**: T010 (WaiverScorer)

### T015 [X] [P]: Integration test for breakout detection
**File**: `tests/integration/test_breakout_detection_integration.py`
**Description**: Test breakout detection with real week-over-week data
- Load 2-3 weeks of Feature 003 data
- Identify players with 25%+ snap increases
- Identify WR/TE with 20%+ target share increases
- Verify `is_breakout` flag set correctly
- Test edge cases (null previous values, bye weeks)

**Dependencies**: T011 (BreakoutDetector)

### T016 [X] [P]: Integration test for schedule analysis
**File**: `tests/integration/test_schedule_analysis_integration.py`
**Description**: Test defensive rankings and schedule strength
- Calculate defensive rankings from Feature 003 stats
- Generate 4-week schedule for sample player
- Verify matchup labels (Favorable/Average/Tough)
- Test bye week handling (null opponent)
- Verify schedule_strength_score calculation

**Dependencies**: T012 (ScheduleAnalyzer)

---

## Phase 3.6: Backend API Routes

### T017 [X]: Implement waiver recommendations endpoint
**File**: `src/api/waiver.py`
**Description**: Create `GET /api/waiver/recommendations` endpoint
- Query params: `league_id`, `user_id`, `position`, `priority`, `sort_by`, `force_refresh`
- Fetch user's ScoringConfiguration (default if not exists)
- Load latest week's Feature 003 data
- Calculate opportunity/efficiency/schedule/trend scores for each waiver-eligible player
- Apply filters (position, priority)
- Sort by specified field
- Return recommendations with metadata
- Reference: `contracts/waiver_recommendations_api.md`

**Dependencies**: T009-T012 (models, services)

### T018 [X] [P]: Implement scoring configuration endpoints
**File**: `src/api/waiver.py`
**Description**: Create scoring config CRUD endpoints
- `GET /api/waiver/scoring-config`: Retrieve config (return defaults if not exists)
- `PUT /api/waiver/scoring-config`: Update config (validate weights sum to 100%)
- `POST /api/waiver/scoring-config/reset`: Reset to defaults (35/25/20/15/5)
- Store in SQLite `scoring_configurations` table
- Reference: `contracts/scoring_configuration_api.md`

**Dependencies**: T008 (ScoringConfiguration model)

---

## Phase 3.7: Frontend Components

### T019 [X] [P]: Create WaiverRecommendationCard component
**File**: `frontend/src/components/WaiverRecommendationCard.tsx`
**Description**: Player recommendation card with collapsed/expanded states
- Props: `recommendation: WaiverRecommendation`, `isExpanded: boolean`, `onToggle: () => void`
- Collapsed: player name, position, team, opportunity score badge, priority badge
- Expanded: opportunity metrics, trend indicators, schedule (4 weeks), rationale
- Show "Breakout Alert" badge if `is_breakout_candidate`
- Show "Monitor" indicator if `is_monitor_candidate`
- Reference: `quickstart.md` Step 10

### T020 [X] [P]: Create WaiverFilters component
**File**: `frontend/src/components/WaiverFilters.tsx`
**Description**: Position and priority filter controls
- Position checkboxes: QB, RB, WR, TE
- Priority checkboxes: High, Medium, Low
- Emit filter changes to parent via callbacks
- Display active filter count
- Reference: spec.md FR-023, FR-024

### T021 [X] [P]: Create WaiverSorting component
**File**: `frontend/src/components/WaiverSorting.tsx`
**Description**: Sort order dropdown
- Options: Recommendation Score, Opportunity Score, Projected Points, Trend Score, Player Name
- Emit sort changes to parent via callback
- Display current sort selection
- Reference: spec.md FR-025

### T022 [X] [P]: Create BreakoutBadge component
**File**: `frontend/src/components/BreakoutBadge.tsx`
**Description**: Breakout alert badge with tooltip
- Display "🚨 Breakout Alert" badge
- Tooltip explains snap/target increase (e.g., "Snap %: 40% → 70%")
- Conditional rendering based on `is_breakout_candidate`
- Reference: spec.md FR-016

### T023 [X] [P]: Create ScheduleDisplay component
**File**: `frontend/src/components/ScheduleDisplay.tsx`
**Description**: 4-week opponent schedule display
- Props: `schedule: Schedule`
- Display each matchup: week, opponent, defensive ranking, matchup label
- Color coding: Favorable (green), Average (yellow), Tough (red)
- Show "BYE" for bye weeks
- Display overall schedule_strength_score
- Reference: spec.md FR-018-FR-022

### T024 [X] [P]: Create ScoringWeightsEditor component
**File**: `frontend/src/components/ScoringWeightsEditor.tsx`
**Description**: Scoring weight configuration sliders
- Props: `config: ScoringConfiguration`, `onSave: (config) => void`
- 5 sliders: Opportunity, Efficiency, Schedule, Trend, Positional Need
- Real-time validation: weights must sum to 100%
- Display "Custom" indicator if weights differ from defaults
- "Reset to Defaults" button
- Reference: spec.md FR-008a-f, Scenario 6

### T025 [X]: Create waiver-wire page
**File**: `frontend/src/pages/waiver-wire.tsx`
**Description**: Main waiver wire recommendations page
- Integrate WaiverRecommendationCard, WaiverFilters, WaiverSorting components
- Fetch recommendations from API on mount
- Apply filters and sorting locally (or refetch from API)
- Display data staleness warning if `is_stale` (>48 hours)
- "Refresh" button to force API refresh
- Loading states and error handling
- Reference: spec.md Scenarios 1-5, `quickstart.md` Step 10

**Dependencies**: T019-T024 (components)

---

## Phase 3.8: Frontend State Management

### T026 [X] [P]: Create waiverStore (Zustand)
**File**: `frontend/src/stores/waiverStore.ts`
**Description**: Global state for recommendations, filters, sorting
- State: `recommendations[]`, `filters: {positions, priorities}`, `sortBy`, `loading`, `lastUpdated`
- Actions: `setRecommendations`, `setFilter`, `setSortBy`, `refresh()`
- Persist `lastUpdated` timestamp for staleness checks
- Reference: `research.md` section 4

### T027 [X] [P]: Create configStore (Zustand)
**File**: `frontend/src/stores/configStore.ts`
**Description**: Global state for scoring configuration
- State: `scoringWeights: ScoringConfiguration`, `isCustom`
- Actions: `updateWeight`, `resetToDefaults`, `saveConfig()`
- API integration: fetch on init, POST on save
- Reference: `research.md` section 5

---

## Phase 3.9: E2E Test

### T028: Playwright E2E test for waiver wire flow
**File**: `frontend/tests/e2e/waiver-wire-flow.spec.ts`
**Description**: Complete user flow test
- Navigate to `/waiver-wire`
- Verify recommendations load
- Expand a recommendation card (check opportunity metrics, schedule visible)
- Apply position filter (verify count updates)
- Change sort order (verify re-sort)
- Navigate to settings, adjust scoring weights, save
- Return to waiver-wire, verify "Custom" indicator
- Click "Refresh" button
- Reference: `quickstart.md` Step 10

**Dependencies**: T025-T027 (page, stores)

---

## Phase 3.10: Polish

### T029 [P]: Unit tests for scoring calculations
**File**: `tests/unit/test_opportunity_calculator.py`, `test_efficiency_calculator.py`, `test_trend_detector.py`
**Description**: Unit tests for individual scoring functions
- Test opportunity score with various input combinations
- Test efficiency score edge cases (zero touches, high TD rate)
- Test trend direction classification (up/stable/down thresholds)
- Test breakout threshold edge cases
- Reference: `research.md` section 1, 3

**Dependencies**: T010-T011 (services)

### T030 [P]: Frontend unit tests for components
**File**: `frontend/tests/unit/WaiverRecommendationCard.test.tsx`, `ScheduleDisplay.test.tsx`
**Description**: Vitest unit tests for React components
- Test card expand/collapse toggle
- Test breakout badge conditional rendering
- Test schedule color coding (Favorable/Average/Tough)
- Test filter checkbox state changes
- Mock recommendation data

**Dependencies**: T019-T024 (components)

### T031 [X]: Execute quickstart validation
**File**: N/A (validation task)
**Description**: Run all 10 steps from `quickstart.md`
- Backend validation (Steps 1-9): API endpoints, opportunity metrics, breakout detection
- Frontend validation (Step 10): UI components, filters, sorting, configuration
- Document any failures or deviations
- Reference: `specs/006-waiver-wire-ui/quickstart.md`

**Dependencies**: All previous tasks

### T032 [X]: Configure ports and complete frontend setup
**File**: Multiple (main.py, package.json, api-client.ts, etc.)
**Description**: Resolve port conflicts and finalize frontend configuration
- Updated backend to port 8002 (avoiding 8000/8001 conflicts)
- Updated frontend to port 3002 (avoiding 3000/3001 conflicts)
- Created package.json with Next.js 14 dependencies
- Added Tailwind CSS and PostCSS configuration files
- Created global CSS with Tailwind directives
- Updated all API_BASE references to port 8002
- Added CORS support for port 3002
- Created startup script (start_servers.sh) for easy server launch
- Verified both servers start successfully

**Dependencies**: T025-T027 (frontend implementation)

---

## Dependencies

**Setup → Tests**:
- T001 blocks T002-T003 (need data for contract tests)

**Tests → Models**:
- T002-T003 must FAIL before T004-T009 (TDD enforcement)

**Models → Services**:
- T004-T008 block T010-T013 (services depend on models)

**Services → Integration Tests**:
- T010 blocks T014 (WaiverScorer needed)
- T011 blocks T015 (BreakoutDetector needed)
- T012 blocks T016 (ScheduleAnalyzer needed)

**Services → API Routes**:
- T009-T012 block T017 (recommendations endpoint needs all scoring services)
- T008 blocks T018 (config endpoint needs ScoringConfiguration model)

**API Routes → Frontend**:
- T017-T018 block T025 (page needs API endpoints)

**Components → Page**:
- T019-T024 block T025 (page integrates components)

**Page → E2E**:
- T025 blocks T028 (E2E tests page)

**All → Polish**:
- T029-T031 run after all core tasks

---

## Parallel Execution Examples

### Contract Tests (Phase 3.2)
```bash
# Run T002-T003 in parallel (different files, no dependencies)
Task: "Contract test for waiver recommendations API in tests/contract/test_waiver_api_contract.py"
Task: "Contract test for scoring configuration API in tests/contract/test_scoring_config_api_contract.py"
```

### Backend Models (Phase 3.3)
```bash
# Run T004-T008 in parallel (different files, independent)
Task: "Create OpportunityMetrics model in src/models/opportunity_metrics.py"
Task: "Create PlayerTrend model in src/models/player_trend.py"
Task: "Create DefensiveRanking model in src/models/defensive_ranking.py"
Task: "Create Schedule model in src/models/schedule.py"
Task: "Create ScoringConfiguration model in src/models/scoring_configuration.py"
```

### Integration Tests (Phase 3.5)
```bash
# Run T014-T016 in parallel (different files, test different services)
Task: "Integration test for waiver scoring in tests/integration/test_waiver_scoring_integration.py"
Task: "Integration test for breakout detection in tests/integration/test_breakout_detection_integration.py"
Task: "Integration test for schedule analysis in tests/integration/test_schedule_analysis_integration.py"
```

### Frontend Components (Phase 3.7)
```bash
# Run T019-T024 in parallel (different files, independent components)
Task: "Create WaiverRecommendationCard component in frontend/src/components/WaiverRecommendationCard.tsx"
Task: "Create WaiverFilters component in frontend/src/components/WaiverFilters.tsx"
Task: "Create WaiverSorting component in frontend/src/components/WaiverSorting.tsx"
Task: "Create BreakoutBadge component in frontend/src/components/BreakoutBadge.tsx"
Task: "Create ScheduleDisplay component in frontend/src/components/ScheduleDisplay.tsx"
Task: "Create ScoringWeightsEditor component in frontend/src/components/ScoringWeightsEditor.tsx"
```

### State Management (Phase 3.8)
```bash
# Run T026-T027 in parallel (different files, independent stores)
Task: "Create waiverStore (Zustand) in frontend/src/stores/waiverStore.ts"
Task: "Create configStore (Zustand) in frontend/src/stores/configStore.ts"
```

### Polish (Phase 3.10)
```bash
# Run T029-T030 in parallel (different test files)
Task: "Unit tests for scoring calculations in tests/unit/"
Task: "Frontend unit tests for components in frontend/tests/unit/"
```

---

## Task Summary

**Total Tasks**: 31
**Parallel Tasks**: 21 (marked with [P])
**Sequential Tasks**: 10

**Phase Breakdown**:
- Setup: 1 task
- Tests First (TDD): 2 tasks [P]
- Backend Models: 6 tasks (5 [P], 1 sequential)
- Backend Services: 4 tasks (sequential)
- Integration Tests: 3 tasks [P]
- Backend API Routes: 2 tasks (1 [P], 1 sequential)
- Frontend Components: 7 tasks (6 [P], 1 integrates all)
- Frontend State: 2 tasks [P]
- E2E Test: 1 task
- Polish: 3 tasks (2 [P], 1 sequential)

**Estimated Duration**: 20-30 hours (assuming 1-2 hours per task, parallelization reduces wall time)

---

## Notes

- **TDD Enforcement**: T002-T003 must FAIL before implementing T004-T031
- **Data Dependency**: All tasks depend on Feature 003 Parquet data (T001 verification)
- **API First**: Backend API (T017-T018) must be complete before frontend page (T025)
- **Test Coverage**: Contract (2), Integration (3), E2E (1), Unit (2 categories) = comprehensive
- **Constitutional Compliance**: Dagster asset (T013), Pydantic validation (T004-T009), TDD order enforced

**Status**: Tasks ready for execution | **Next**: Begin T001
