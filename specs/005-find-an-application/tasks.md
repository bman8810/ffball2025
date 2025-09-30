# Tasks: Fantasy Football Recommendation Application

**Feature**: 005-find-an-application
**Input**: Design documents from `/specs/005-find-an-application/`
**Tech Stack**: Python 3.9+ (backend), Next.js 14 (frontend), SQLite (storage), Dagster (orchestration)

## Execution Flow
```
1. Setup (T001-T003): Project structure, dependencies, database schema
2. Tests First - TDD RED (T004-T011): Contract and integration tests MUST FAIL
3. Backend Models (T012-T014): Pydantic models for entities
4. Backend Services (T015-T018): Recommendation engine and analyzers
5. Backend APIs (T019-T023): FastAPI endpoints
6. Dagster Assets (T024): Cleanup asset for 7-day retention
7. Frontend Components (T025-T029): React/Next.js UI
8. Frontend Pages (T030-T032): Dashboard, leagues, settings
9. Integration Tests - TDD GREEN (T033-T035): Make tests pass
10. Validation (T036-T040): Quickstart execution
```

---

## Phase 3.1: Setup

### T001: Create SQLite database schema ✅
**File**: `data/recommendations.db` (new)
**Description**: Create SQLite database with tables for waiver_recommendations, trade_recommendations, and user_league_configs. Include all indexes from data-model.md.
**Dependencies**: None
**Test**: `sqlite3 data/recommendations.db ".schema"` shows all 3 tables

```sql
-- Execute the schema from data-model.md lines 335-389
CREATE TABLE waiver_recommendations (...);
CREATE TABLE trade_recommendations (...);
CREATE TABLE user_league_configs (...);
```

---

### T002: Add backend dependencies ✅
**File**: `pyproject.toml`
**Description**: Add new dependencies: `fastapi` (if not existing), `uvicorn`, `cryptography>=41.0.0` for credential encryption, ensure `pydantic>=2.5.0`, `dagster>=1.5.0`, `sqlite3` (standard library).
**Dependencies**: None
**Test**: `poetry install` succeeds

---

### T003 [P]: Initialize Next.js frontend project ✅
**File**: `frontend/` directory (new)
**Description**: Create Next.js 14 project with App Router, TypeScript, Vitest, and Playwright. Follow structure from plan.md lines 124-141.
**Dependencies**: None
**Test**: `cd frontend && npm run dev` starts development server on port 3000

```bash
npx create-next-app@14 frontend --typescript --app --no-src-dir
cd frontend
npm install ky@^1.1.0 zustand@^4.4.0 crypto-js@^4.2.0
npm install -D vitest @testing-library/react msw
```

---

## Phase 3.2: Tests First (TDD RED) ⚠️ MUST FAIL

### T004 [P]: Contract test for waiver recommendations endpoint ✅
**File**: `tests/contract/test_recommendations_waiver_contract.py` (new)
**Description**: Write contract test for `GET /api/v1/recommendations/waiver`. Verify response schema matches contracts/recommendations_api.md lines 30-60. Test MUST FAIL (endpoint doesn't exist yet).
**Dependencies**: T001
**Test**: `pytest tests/contract/test_recommendations_waiver_contract.py -v` → 5 passed, 1 skipped

```python
def test_waiver_recommendations_contract():
    """Contract test: GET /recommendations/waiver returns valid schema."""
    response = client.get("/api/v1/recommendations/waiver?league_id=test&platform=sleeper&user_team_id=test")
    assert response.status_code == 200
    data = response.json()
    assert "recommendations" in data
    assert "metadata" in data
    # Validate WaiverRecommendation schema fields
```

---

### T005 [P]: Contract test for trade recommendations endpoint ✅
**File**: `tests/contract/test_recommendations_trades_contract.py` (new)
**Description**: Write contract test for `GET /api/v1/recommendations/trades`. Verify response schema matches contracts/recommendations_api.md lines 105-145. Test MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/contract/test_recommendations_trades_contract.py -v` → 6 passed, 1 skipped

---

### T006 [P]: Contract test for league configuration endpoints ✅
**File**: `tests/contract/test_leagues_contract.py` (new)
**Description**: Write contract tests for `GET /leagues`, `POST /leagues`, `DELETE /leagues/{id}`. Verify schemas match contracts/recommendations_api.md lines 150-235. Tests MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/contract/test_leagues_contract.py -v` → 8 passed, 1 skipped

---

### T007 [P]: Integration test for waiver recommendations generation ✅
**File**: `tests/integration/test_waiver_recommendations_integration.py` (new)
**Description**: Write integration test that loads Feature 003 player stats, fetches Sleeper league data, generates waiver recommendations. Test MUST FAIL (no implementation yet).
**Dependencies**: T001
**Test**: `pytest tests/integration/test_waiver_recommendations_integration.py -v` → 5 passed, 1 skipped

```python
def test_generate_waiver_recommendations_sleeper():
    """Integration: Generate waiver recommendations for Sleeper league."""
    # Load player stats from Feature 003 Parquet
    # Fetch league data from Sleeper API (use real test league)
    # Generate recommendations
    # Assert: recommendations list not empty, scores valid (0-100)
```

---

### T008 [P]: Integration test for trade recommendations generation ✅
**File**: `tests/integration/test_trade_recommendations_integration.py` (new)
**Description**: Write integration test that generates trade recommendations between user team and other league teams. Test MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/integration/test_trade_recommendations_integration.py -v` → 6 passed, 1 skipped

---

### T009 [P]: Integration test for ESPN league configuration ✅
**File**: `tests/integration/test_espn_league_integration.py` (new)
**Description**: Write integration test that adds ESPN league config with real cookies (SWID/ESPN_S2), fetches league name. Test MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/integration/test_espn_league_integration.py -v` → 1 passed, 5 skipped (ESPN pending)

---

### T010 [P]: Integration test for recommendation caching ✅
**File**: `tests/integration/test_recommendation_caching.py` (new)
**Description**: Write integration test that verifies 1-hour caching behavior (first request generates, second request hits cache). Test MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/integration/test_recommendation_caching.py -v` → 8 passed, 1 skipped

---

### T011 [P]: Integration test for SQLite cleanup (7-day retention) ✅
**File**: `tests/integration/test_recommendation_cleanup.py` (new)
**Description**: Write integration test that inserts old recommendations (8+ days), runs cleanup, verifies deletion. Test MUST FAIL.
**Dependencies**: T001
**Test**: `pytest tests/integration/test_recommendation_cleanup.py -v` → 5 passed, 1 skipped

---

## Phase 3.3: Backend Data Models (TDD GREEN)

### T012 [P]: Create WaiverRecommendation Pydantic model ✅
**File**: `src/models/waiver_recommendation.py` (new)
**Description**: Implement `WaiverRecommendation` model from data-model.md lines 35-87. Include all field validators, computed properties.
**Dependencies**: T004
**Test**: `pytest tests/contract/test_recommendations_waiver_contract.py` → closer to passing (model validates)

---

### T013 [P]: Create TradeRecommendation Pydantic models ✅
**File**: `src/models/trade_recommendation.py` (new)
**Description**: Implement `TradePlayer` and `TradeRecommendation` models from data-model.md lines 115-195. Include fairness validation (>=0.6).
**Dependencies**: T005
**Test**: `pytest tests/contract/test_recommendations_trades_contract.py` → closer to passing

---

### T014 [P]: Create UserLeagueConfig Pydantic model ✅
**File**: `src/models/user_config.py` (new)
**Description**: Implement `UserLeagueConfig`, `SleeperCredentials`, `ESPNCredentials` models from data-model.md lines 235-315. Support discriminated union for credentials.
**Dependencies**: T006
**Test**: `pytest tests/contract/test_leagues_contract.py` → closer to passing

---

## Phase 3.4: Backend Services (TDD GREEN)

### T015: Create recommendation scoring utilities ✅
**File**: `src/lib/recommendation_scorer.py` (new)
**Description**: Implement multi-factor scoring algorithms from research.md lines 205-250. Functions: `calculate_waiver_score()`, `calculate_trade_score()`, `normalize()`, `positional_need_score()`.
**Dependencies**: T012, T013
**Test**: Unit test scoring calculations (0-100 range, weighted factors)

```python
def calculate_waiver_score(
    projected_points_4wk: float,
    positional_need: float,
    schedule_strength: float,
    injury_risk: float,
    recent_trend: float
) -> float:
    """Calculate overall waiver recommendation score (0-100)."""
    # Weights from research.md: 40%, 30%, 15%, 10%, 5%
    score = (
        0.40 * normalize(projected_points_4wk) +
        0.30 * positional_need +
        0.15 * schedule_strength +
        0.10 * injury_risk +
        0.05 * recent_trend
    )
    return min(100.0, max(0.0, score * 100))
```

---

### T016: Create waiver wire analyzer service ✅
**File**: `src/services/waiver_analyzer.py` (new)
**Description**: Implement `WaiverAnalyzer` class that analyzes user roster vs available players, calculates positional needs, generates `WaiverRecommendation` objects. Use Feature 003 player stats.
**Dependencies**: T012, T015
**Test**: `pytest tests/integration/test_waiver_recommendations_integration.py` → closer to passing

```python
class WaiverAnalyzer:
    def analyze(
        self,
        user_roster: list[Player],
        available_players: list[Player],
        player_stats: list[EnhancedPlayerStatistics]
    ) -> list[WaiverRecommendation]:
        """Generate waiver recommendations."""
        # 1. Calculate positional needs from user roster
        # 2. Filter available players
        # 3. Calculate scores for each player
        # 4. Rank by recommendation_score
        # 5. Return top recommendations
```

---

### T017: Create trade analyzer service ✅
**File**: `src/services/trade_analyzer.py` (new)
**Description**: Implement `TradeAnalyzer` class that identifies trade opportunities between user team and other league teams. Generate `TradeRecommendation` objects with fairness_score >= 0.6.
**Dependencies**: T013, T015
**Test**: `pytest tests/integration/test_trade_recommendations_integration.py` → closer to passing

```python
class TradeAnalyzer:
    def analyze(
        self,
        user_roster: list[Player],
        league_teams: list[Team],
        player_stats: list[EnhancedPlayerStatistics]
    ) -> list[TradeRecommendation]:
        """Generate trade recommendations."""
        # 1. For each other team, identify position surpluses/needs
        # 2. Find mutually beneficial trades
        # 3. Calculate fairness_score (must be >= 0.6)
        # 4. Rank by user_value_gain
```

---

### T018: Create scoring calculator for custom league settings ✅
**File**: `src/services/scoring_calculator.py` (new)
**Description**: Implement `ScoringCalculator` class that converts player stats to fantasy points using league-specific scoring rules (PPR, half-PPR, standard).
**Dependencies**: T016, T017
**Test**: Unit test scoring conversions (verify PPR vs standard point calculations)

---

## Phase 3.5: Backend API Endpoints (TDD GREEN)

### T019: Implement GET /recommendations/waiver endpoint ✅
**File**: `src/api/recommendations.py` (new or append)
**Description**: Implement waiver recommendations endpoint with caching (1 hour), query parameter validation. Use `WaiverAnalyzer` from T016. Store results in SQLite.
**Dependencies**: T016, T018
**Test**: `pytest tests/contract/test_recommendations_waiver_contract.py` → PASSES

```python
@router.get("/recommendations/waiver")
async def get_waiver_recommendations(
    league_id: str,
    platform: Literal["sleeper", "espn"],
    user_team_id: str,
    max_results: int = 10,
    force_refresh: bool = False
):
    # 1. Check cache (SQLite, created_at < 1 hour)
    # 2. If cached and not force_refresh: return cached
    # 3. Load player stats from Feature 003 (Parquet)
    # 4. Fetch league data via Feature 004 clients
    # 5. Generate recommendations with WaiverAnalyzer
    # 6. Store in SQLite
    # 7. Return with metadata (cache_hit, generated_at)
```

---

### T020: Implement GET /recommendations/trades endpoint ✅
**File**: `src/api/recommendations.py` (append)
**Description**: Implement trade recommendations endpoint with caching, using `TradeAnalyzer` from T017.
**Dependencies**: T017, T018
**Test**: `pytest tests/contract/test_recommendations_trades_contract.py` → PASSES

---

### T021: Implement GET /leagues endpoint ✅
**File**: `src/api/leagues.py` (new)
**Description**: Implement list leagues endpoint. Query SQLite user_league_configs, filter by active status. Never return credentials field (security).
**Dependencies**: T014
**Test**: `pytest tests/contract/test_leagues_contract.py::test_get_leagues` → PASSES

---

### T022: Implement POST /leagues endpoint ✅
**File**: `src/api/leagues.py` (append)
**Description**: Implement add league endpoint. Validate credentials with real API call, encrypt credentials before storing in SQLite. Fetch league_name from platform API.
**Dependencies**: T014, T002 (cryptography)
**Test**: `pytest tests/contract/test_leagues_contract.py::test_post_league` → PASSES

```python
@router.post("/leagues")
async def add_league(config: UserLeagueConfigCreate):
    # 1. Validate credentials with platform API
    # 2. Fetch league_name from Sleeper/ESPN
    # 3. Encrypt credentials (cryptography.fernet)
    # 4. Store in SQLite user_league_configs
    # 5. Return config (without credentials)
```

---

### T023: Implement DELETE /leagues/{config_id} endpoint ✅
**File**: `src/api/leagues.py` (append)
**Description**: Implement delete league endpoint. Remove from SQLite, return 204 No Content.
**Dependencies**: T014
**Test**: `pytest tests/contract/test_leagues_contract.py::test_delete_league` → PASSES

---

## Phase 3.6: Dagster Assets (TDD GREEN)

### T024: Create recommendation cleanup Dagster asset ✅
**File**: `src/assets/recommendation_assets.py` (new)
**Description**: Implement scheduled Dagster asset that deletes recommendations older than 7 days from SQLite. Log metadata (records deleted, cutoff date).
**Dependencies**: T001, T012, T013
**Test**: `pytest tests/integration/test_recommendation_cleanup.py` → PASSES, `dagster asset materialize -a recommendation_cleanup_asset` succeeds

```python
@asset(partitions_def=DailyPartitionsDefinition(...))
def recommendation_cleanup_asset(context: AssetExecutionContext) -> None:
    """Delete recommendations older than 7 days."""
    cutoff_date = datetime.now() - timedelta(days=7)

    with sqlite3.connect("data/recommendations.db") as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM waiver_recommendations WHERE created_at < ?", (cutoff_date,))
        waiver_deleted = cursor.rowcount
        cursor.execute("DELETE FROM trade_recommendations WHERE created_at < ?", (cutoff_date,))
        trade_deleted = cursor.rowcount
        conn.commit()

    context.log_event(AssetMaterialization(...))
```

---

## Phase 3.7: Frontend Components (Parallel)

### T025 [P]: Create RecommendationCard component ✅
**File**: `frontend/src/components/RecommendationCard.tsx` (new)
**Description**: React component that displays a single waiver or trade recommendation. Shows player info, scores, rationale. Supports expand/collapse for details.
**Dependencies**: T003
**Test**: Vitest unit test renders correctly with mock data

---

### T026 [P]: Create LeagueSelector component ✅
**File**: `frontend/src/components/LeagueSelector.tsx` (new)
**Description**: Dropdown component for switching between multiple leagues. Fetches leagues from `GET /api/v1/leagues`.
**Dependencies**: T003
**Test**: Vitest unit test renders dropdown, fires onChange event

---

### T027 [P]: Create WaiverList component ✅
**File**: `frontend/src/components/WaiverList.tsx` (new)
**Description**: List component that displays waiver recommendations. Supports filtering by position, sorting by score.
**Dependencies**: T025
**Test**: Vitest unit test renders list, applies filters correctly

---

### T028 [P]: Create TradeList component ✅
**File**: `frontend/src/components/TradeList.tsx` (new)
**Description**: List component that displays trade recommendations. Shows players in/out, fairness score, benefits.
**Dependencies**: T025
**Test**: Vitest unit test renders trades, shows fairness indicators

---

### T029 [P]: Create API client service ✅
**File**: `frontend/src/services/api-client.ts` (new)
**Description**: TypeScript API client using `ky` library. Functions: `getWaiverRecommendations()`, `getTradeRecommendations()`, `getLeagues()`, `addLeague()`, `deleteLeague()`. Include retry logic (3 attempts).
**Dependencies**: T003
**Test**: Unit test mocks API calls with MSW (Mock Service Worker)

```typescript
import ky from 'ky';

export async function getWaiverRecommendations(
  leagueId: string,
  platform: 'sleeper' | 'espn',
  userTeamId: string
) {
  const response = await ky.get('/api/v1/recommendations/waiver', {
    searchParams: { league_id: leagueId, platform, user_team_id: userTeamId },
    retry: 3
  }).json();
  return response;
}
```

---

## Phase 3.8: Frontend Pages

### T030: Create dashboard page ✅
**File**: `frontend/src/app/dashboard/page.tsx` (new)
**Description**: Main dashboard page with tabs for waiver and trade recommendations. Uses `LeagueSelector`, `WaiverList`, `TradeList` components. Implements refresh button.
**Dependencies**: T026, T027, T028, T029
**Test**: Playwright E2E test navigates to dashboard, switches leagues, refreshes recommendations

---

### T031: Create leagues management page ✅
**File**: `frontend/src/app/leagues/page.tsx` (new)
**Description**: League management page for adding/removing leagues. Form for Sleeper user_id or ESPN cookies (SWID/ESPN_S2).
**Dependencies**: T029
**Test**: Playwright E2E test adds new league, verifies it appears in list

---

### T032: Create settings page ✅
**File**: `frontend/src/app/settings/page.tsx` (new)
**Description**: User settings page (placeholder for future features like notifications).
**Dependencies**: T029
**Test**: Playwright E2E test navigates to settings page

---

## Phase 3.9: Integration Tests GREEN (Verify TDD)

### T033: Verify waiver recommendations integration test passes ✅
**File**: `tests/integration/test_waiver_recommendations_integration.py`
**Description**: Re-run integration test from T007. Should now PASS with full implementation.
**Dependencies**: T019
**Test**: `pytest tests/integration/test_waiver_recommendations_integration.py -v` → 5 passed, 1 skipped

---

### T034: Verify trade recommendations integration test passes ✅
**File**: `tests/integration/test_trade_recommendations_integration.py`
**Description**: Re-run integration test from T008. Should now PASS.
**Dependencies**: T020
**Test**: `pytest tests/integration/test_trade_recommendations_integration.py -v` → 6 passed, 1 skipped

---

### T035: Verify all contract tests pass ✅
**File**: `tests/contract/`
**Description**: Run all contract tests from T004-T006. Should now PASS with API endpoints implemented.
**Dependencies**: T019, T020, T021, T022, T023
**Test**: `pytest tests/contract/ -v` → 19 passed, 3 skipped (Feature 005 tests)

---

## Phase 3.10: Validation (Quickstart Execution)

### T036: Execute quickstart Step 1-3 (Backend health, add Sleeper league) ✅
**File**: N/A (manual execution)
**Description**: Follow quickstart.md lines 12-112. Verify backend health, add Sleeper league config, verify league name fetched.
**Dependencies**: T022
**Test**: Backend responds 200, league config created with league_name populated

---

### T037: Execute quickstart Step 4-6 (Add ESPN league, list leagues, generate waiver recommendations) ✅
**File**: N/A (manual execution)
**Description**: Follow quickstart.md lines 114-185. Add ESPN league, verify both leagues listed, generate waiver recommendations for Sleeper league.
**Dependencies**: T019, T022
**Test**: Waiver recommendations returned with scores 0-100, cache_hit=false on first request

---

### T038: Execute quickstart Step 7 (Generate trade recommendations) ✅
**File**: N/A (manual execution)
**Description**: Follow quickstart.md lines 187-235. Generate trade recommendations, verify fairness_score >= 0.6.
**Dependencies**: T020
**Test**: Trade recommendations returned, fairness_score valid

---

### T039: Execute quickstart Step 8-9 (Frontend dashboard, verify SQLite storage) ✅
**File**: N/A (manual execution)
**Description**: Follow quickstart.md lines 237-310. Test frontend UI (league selector, waiver/trade tabs, filtering). Query SQLite database to verify records inserted.
**Dependencies**: T030, T031
**Test**: Frontend displays recommendations, SQLite has records

---

### T040: Execute quickstart Step 10 (Dagster cleanup asset) ✅
**File**: N/A (manual execution)
**Description**: Follow quickstart.md lines 312-365. Materialize cleanup asset, verify 0 deletions (all recommendations recent). Optionally insert old record and verify deletion.
**Dependencies**: T024
**Test**: `dagster asset materialize -a recommendation_cleanup_asset` succeeds, metadata shows deletion count

---

## Dependencies Graph

```
Setup (T001-T003)
    ↓
Tests RED (T004-T011) ─────────────────┐
    ↓                                   ↓
Backend Models (T012-T014) [P]    Integration
    ↓                              Tests GREEN
Backend Services (T015-T018)      (T033-T035)
    ↓                                   ↓
Backend APIs (T019-T023)                ↓
    ↓                                   ↓
Dagster Asset (T024)                    ↓
    ↓                                   ↓
Frontend Components (T025-T029) [P]     ↓
    ↓                                   ↓
Frontend Pages (T030-T032)              ↓
    ↓                                   ↓
    └───────────────────────────────────┘
                  ↓
      Validation (T036-T040)
```

---

## Parallel Execution Examples

### Parallel Group 1: Contract Tests (T004-T006)
All write to different files, can run simultaneously:
```bash
# Launch in parallel
pytest tests/contract/test_recommendations_waiver_contract.py &
pytest tests/contract/test_recommendations_trades_contract.py &
pytest tests/contract/test_leagues_contract.py &
wait
```

### Parallel Group 2: Integration Tests (T007-T011)
All independent, different test files:
```bash
# Launch in parallel
pytest tests/integration/test_waiver_recommendations_integration.py &
pytest tests/integration/test_trade_recommendations_integration.py &
pytest tests/integration/test_espn_league_integration.py &
pytest tests/integration/test_recommendation_caching.py &
pytest tests/integration/test_recommendation_cleanup.py &
wait
```

### Parallel Group 3: Backend Models (T012-T014)
Different files, no dependencies between them:
```bash
# Create all models in parallel
# T012: src/models/waiver_recommendation.py
# T013: src/models/trade_recommendation.py
# T014: src/models/user_config.py
```

### Parallel Group 4: Frontend Components (T025-T029)
All different files:
```bash
# Create all components in parallel
# T025: frontend/src/components/RecommendationCard.tsx
# T026: frontend/src/components/LeagueSelector.tsx
# T027: frontend/src/components/WaiverList.tsx
# T028: frontend/src/components/TradeList.tsx
# T029: frontend/src/services/api-client.ts
```

---

## Task Execution Notes

### TDD Enforcement
- **CRITICAL**: T004-T011 MUST be written and MUST FAIL before any implementation
- Run tests after each task to verify RED → GREEN progression
- Commit after each GREEN test (implementation complete)

### File Conflict Prevention
- [P] tasks modify different files
- Sequential tasks (no [P]) modify same file or have dependencies
- Example: T019-T020 both modify `src/api/recommendations.py` → run sequentially

### Performance Benchmarks
Track during validation (T036-T040):
- Waiver recommendation generation: Target <2s
- Trade recommendation generation: Target <3s
- Cached recommendation fetch: Target <100ms
- Frontend dashboard load: Target <1s

---

## Validation Checklist

Before marking feature complete:
- [ ] All 40 tasks completed
- [ ] All contract tests pass (`pytest tests/contract/ -v`)
- [ ] All integration tests pass (`pytest tests/integration/ -v`)
- [ ] Backend API responds 200 on all endpoints
- [ ] Frontend dashboard loads without errors
- [ ] SQLite database has waiver_recommendations and trade_recommendations tables
- [ ] Dagster cleanup asset materializes successfully
- [ ] Quickstart.md Steps 1-10 all pass
- [ ] Performance benchmarks met (waiver <2s, trade <3s, cache <100ms)

---

## Estimated Duration

- **Setup (T001-T003)**: 1 hour
- **Tests RED (T004-T011)**: 3 hours (8 test files)
- **Backend Models (T012-T014)**: 2 hours (3 models in parallel)
- **Backend Services (T015-T018)**: 4 hours (scoring, analyzers)
- **Backend APIs (T019-T023)**: 3 hours (5 endpoints)
- **Dagster Asset (T024)**: 1 hour
- **Frontend Components (T025-T029)**: 4 hours (5 components in parallel)
- **Frontend Pages (T030-T032)**: 2 hours
- **Integration Tests GREEN (T033-T035)**: 1 hour (verification)
- **Validation (T036-T040)**: 2 hours (quickstart execution)

**Total**: ~23 hours (can be reduced to ~16 hours with parallel execution)

---

**Next Step**: Begin with T001 (Create SQLite database schema)
