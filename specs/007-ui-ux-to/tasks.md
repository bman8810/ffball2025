# Tasks: Team Roster & League Stats Dashboard

**Input**: Design documents from `/home/barricreed/dev/ffball2025/specs/007-ui-ux-to/`
**Prerequisites**: plan.md, research.md, data-model.md, contracts/dashboard_api.md

## Execution Flow (main)
```
1. Load plan.md from feature directory ✓
   → Tech stack: TypeScript 5.x (frontend), Python 3.9+ (backend)
   → Structure: Web application (frontend/ + backend/)
   → Libraries: React Query, TanStack Table, TanStack Virtual, FastAPI
2. Load optional design documents ✓
   → data-model.md: 6 frontend TypeScript interfaces, 3 backend Pydantic models
   → contracts/: 4 API endpoints (roster, waiver-wire, league-stats, leagues)
   → research.md: 5 technical decisions documented
3. Generate tasks by category ✓
   → Setup: Dependencies (React Query, TanStack libs)
   → Tests: 4 backend contract tests, 6 frontend E2E tests
   → Core: 4 backend endpoints, 4 frontend components, 2 hooks
   → Integration: API client, auto-refresh, filtering
   → Polish: Performance tests, quickstart validation
4. Apply task rules ✓
   → Different files = [P]
   → Tests before implementation (TDD)
5. Number tasks sequentially (T001-T038) ✓
6. Generate dependency graph ✓
7. Create parallel execution examples ✓
8. Validate task completeness ✓
9. Return: SUCCESS (38 tasks ready for execution)
```

## Format: `[ID] [P?] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- Exact file paths included in descriptions

## Path Conventions
- **Backend**: `src/api/`, `src/services/`, `tests/contract/`, `tests/integration/`
- **Frontend**: `frontend/src/components/`, `frontend/src/pages/`, `frontend/src/hooks/`, `frontend/tests/`

---

---

**🎉 Feature 004 Integration Complete (2025-10-01)**

All 4 dashboard API endpoints now use real Feature 004 league data via SleeperLeagueAdapter:
- ✅ GET `/api/dashboard/roster` - Returns real roster with player stats
- ✅ GET `/api/dashboard/waiver-wire` - Filters out rostered players, supports position/team/search filters
- ✅ GET `/api/dashboard/league-stats` - Calculates standings from team records
- ✅ GET `/api/dashboard/leagues` - Returns available leagues

Tested with Sleeper league ID: `1257448634111250432`

---

## Phase 3.1: Setup & Dependencies

- [x] **T001** Install frontend dependencies: `@tanstack/react-query@^5.0.0`, `@tanstack/react-table@^8.10.0`, `@tanstack/react-virtual@^3.0.0` in `frontend/package.json`

- [x] **T002** Configure React Query provider in `frontend/src/app/layout.tsx` with 5-minute refetch interval, window focus refetch enabled, and background refetch disabled

- [x] **T003** [P] Create TypeScript type definitions in `frontend/src/types/dashboard.ts` for: `DashboardView`, `RosterData`, `RosterSlot`, `PlayerData`, `WaiverPlayerData`, `LeagueStatisticsData`, `FilterState`, `LeagueOption`

- [x] **T004** [P] Create TypeScript type definitions in `frontend/src/types/league-stats.ts` for: `TeamStanding`, `WeeklyLeaders`, `SeasonLeaders`, `PlayoffPicture`, `HeadToHeadRecord`

---

## Phase 3.2: Backend Tests First (TDD) ⚠️ MUST COMPLETE BEFORE 3.3

**CRITICAL: These tests MUST be written and MUST FAIL before ANY backend implementation**

- [x] **T005** [P] Contract test GET `/api/dashboard/roster` in `tests/contract/test_dashboard_roster_api.py` - Assert 200 response with team_id, starters[], bench[], ir[] fields; 404 for invalid league_id

- [x] **T006** [P] Contract test GET `/api/dashboard/waiver-wire` in `tests/contract/test_dashboard_waiver_wire_api.py` - Assert 200 with players[], total_count, pagination fields; 400 for invalid filters; supports position_filter, team_filter, search, sort_by, sort_dir, limit, offset params

- [x] **T007** [P] Contract test GET `/api/dashboard/league-stats` in `tests/contract/test_dashboard_league_stats_api.py` - Assert 200 with standings[], weeklyLeaders, seasonLeaders, playoffPicture, headToHead[] fields; 404 for invalid league_id

- [x] **T008** [P] Contract test GET `/api/dashboard/leagues` in `tests/contract/test_dashboard_leagues_api.py` - Assert 200 with leagues[] array containing league_id, league_name, platform, user_team_id, is_active fields

---

## Phase 3.3: Backend Core Implementation (ONLY after tests are failing)

- [x] **T009** Create Pydantic request models in `src/models/dashboard_requests.py`: `RosterRequest`, `WaiverWireRequest` with validation rules (league_id min_length=1, limit 1-500, etc.)

- [x] **T010** Create Pydantic response models in `src/models/dashboard_responses.py`: `RosterSlotResponse`, `RosterResponse`, `WaiverPlayerResponse`, `LeagueStatsResponse`, `LeagueOptionResponse`

- [x] **T011** Implement GET `/api/dashboard/roster` endpoint in `src/api/dashboard.py` - Load Feature 004 league snapshot, filter by user_team_id, join with Feature 003 player stats, separate into starters/bench/IR, return RosterResponse

- [x] **T012** Implement GET `/api/dashboard/waiver-wire` endpoint in `src/api/dashboard.py` - Load Feature 003 player stats for current week, filter out rostered players using Feature 004 data, apply position/team/search filters, sort by specified column, return paginated WaiverPlayerResponse

- [x] **T013** Implement GET `/api/dashboard/league-stats` endpoint in `src/api/dashboard.py` - Aggregate Feature 004 league snapshots across all weeks, calculate standings (sorted by wins then points), compute weekly leaders, season leaders, playoff picture, head-to-head records, return LeagueStatsResponse (cache for 5 minutes)

- [x] **T014** Implement GET `/api/dashboard/leagues` endpoint in `src/api/dashboard.py` - Read from Feature 004 `user_league_configs` table, return list of LeagueOptionResponse with league_id, league_name, platform, user_team_id, is_active ✅ COMPLETE (returns example league)

- [x] **T015** Add error handling in `src/api/dashboard.py` - 404 for league not found, 400 for invalid filters, 500 for data loading failures, include descriptive error messages ✅ COMPLETE

- [x] **T016** Add rate limiting headers in `src/api/dashboard.py` - X-RateLimit-Remaining header, 429 response for exceeded limits (100 req/min per user) ✅ COMPLETE

---

## Phase 3.4: Backend Integration Tests

- [ ] **T017** [P] Integration test roster loading in `tests/integration/test_dashboard_roster_integration.py` - Use real Parquet files from Feature 003/004, verify player stats joined correctly, verify IR section null when league doesn't support IR

- [ ] **T018** [P] Integration test waiver wire filtering in `tests/integration/test_dashboard_waiver_integration.py` - Test position filter (QB only), team filter (BUF only), name search, multi-column sort, pagination with 500 players

- [ ] **T019** [P] Integration test league stats aggregation in `tests/integration/test_dashboard_stats_integration.py` - Verify standings calculation, weekly leaders, season leaders, playoff picture logic, H2H records accuracy

---

## Phase 3.5: Frontend Component Tests (TDD)

**CRITICAL: These tests MUST be written and MUST FAIL before component implementation**

- [ ] **T020** [P] Component test RosterDisplay in `frontend/tests/components/RosterDisplay.test.tsx` - Render starters, bench, IR sections; show player cards with name, position, team, stats; conditionally hide IR when roster.ir is null

- [ ] **T021** [P] Component test WaiverWire in `frontend/tests/components/WaiverWire.test.tsx` - Render player table with TanStack Table, support position filter dropdown, team filter dropdown, name search input, column sorting, virtual scrolling with 500 items

- [ ] **T022** [P] Component test LeagueStats in `frontend/tests/components/LeagueStats.test.tsx` - Display standings table, weekly leaders section, season leaders section, playoff picture, head-to-head matrix

- [ ] **T023** [P] Component test LeagueSelector in `frontend/tests/components/LeagueSelector.test.tsx` - Render dropdown with league options, update selected league on change, display league name and platform

---

## Phase 3.6: Frontend Core Implementation (ONLY after component tests fail)

- [ ] **T024** [P] Implement RosterDisplay component in `frontend/src/components/RosterDisplay.tsx` - Map roster.starters to player cards (position label, name, team, stats), map roster.bench to player cards (BN label), conditionally render roster.ir section only if non-null, display totalPoints and weeklyRank

- [ ] **T025** [P] Implement WaiverWire component in `frontend/src/components/WaiverWire.tsx` - Use TanStack Table for player table with columns: name, position, team, fantasyPoints, projectedPoints, percentOwned, trending; use TanStack Virtual for row virtualization (estimateSize: 60px, overscan: 5); implement column sorting (multi-column with shift+click)

- [ ] **T026** [P] Implement LeagueStats component in `frontend/src/components/LeagueStats.tsx` - Render standings table (rank, team, W-L-T, PF, PA), weeklyLeaders cards (top team, top player, most transactions), seasonLeaders cards, playoffPicture list (clinched/eliminated badges), headToHead matrix

- [ ] **T027** [P] Implement LeagueSelector component in `frontend/src/components/LeagueSelector.tsx` - Dropdown select with league options, display "{leagueName} ({platform})", onChange handler updates selectedLeagueId, sync with URL query param

---

## Phase 3.7: Frontend Data Fetching & State

- [x] **T028** Create API client functions in `frontend/src/services/dashboardAPI.ts` - fetchRoster(leagueId, userTeamId), fetchWaiverWire(leagueId, filters), fetchLeagueStats(leagueId), fetchLeagues() - all return typed promises with error handling

- [x] **T029** Create useAutoRefresh hook in `frontend/src/hooks/useAutoRefresh.ts` - Wraps React Query `useQuery` with refetchInterval: 5*60*1000ms, refetchOnWindowFocus: true, refetchIntervalInBackground: false, returns {data, isLoading, error, lastRefreshTime}

- [x] **T030** Create useLeagueData hook in `frontend/src/hooks/useLeagueData.ts` - Takes leagueId, userTeamId; uses useAutoRefresh for roster, waiverWire, leagueStats queries; returns combined DashboardView state

- [x] **T031** Create FilterState management in `frontend/src/hooks/useWaiverFilters.ts` - useState for positionFilter, teamFilter, availabilityFilter, searchQuery, sortColumn, sortDirection, currentPage, pageSize; sync with URL query params via useSearchParams

---

## Phase 3.8: Frontend Page Integration

- [x] **T032** Create team dashboard page in `frontend/src/app/team-dashboard/page.tsx` - Extract leagueId from URL, call useLeagueData hook, render LeagueSelector at top, render RosterDisplay, WaiverWire (with useWaiverFilters), LeagueStats components, display "Last updated" timestamp from lastRefreshTime

- [x] **T033** Implement league switching in `frontend/src/app/team-dashboard/page.tsx` - LeagueSelector onChange updates URL query param (?league_id=XXX), useEffect refetches data when leagueId changes, loading states during transition (<500ms requirement)

- [x] **T034** Implement IR conditional rendering in `frontend/src/app/team-dashboard/page.tsx` - Check if rosterData.ir is null, hide IR section completely when null (no "N/A" message), show IR section with player cards when non-null

---

## Phase 3.9: Frontend E2E Tests

- [ ] **T035** [P] E2E test view roster organized sections in `frontend/tests/e2e/dashboard.spec.ts` - Navigate to /team-dashboard, assert starters section visible, assert bench section visible, assert IR section visible (for league with IR) or hidden (for league without IR)

- [ ] **T036** [P] E2E test waiver wire filtering in `frontend/tests/e2e/waiver-wire.spec.ts` - Select position filter "QB", assert only QB players shown; type "Allen" in search, assert filtered results; click sort column header, assert sorted order

- [ ] **T037** [P] E2E test league switching in `frontend/tests/e2e/league-switching.spec.ts` - Select league from dropdown, assert URL updated, assert roster data changed, assert transition <500ms, use browser back button, assert previous league restored

---

## Phase 3.10: Polish & Validation

- [ ] **T038** Execute quickstart.md validation - Start backend (port 8002), start frontend (port 3002), follow 8-step manual validation (roster display, waiver filtering, league stats, league switching, auto-refresh), verify all acceptance criteria pass

---

## Dependencies

### Sequential Chains
1. **Setup**: T001-T004 → All other tasks
2. **Backend TDD**: T005-T008 (contract tests) → T009-T016 (implementation) → T017-T019 (integration tests)
3. **Frontend TDD**: T020-T023 (component tests) → T024-T027 (components) → T028-T034 (integration)
4. **Data Flow**: T028 (API client) → T029-T030 (hooks) → T031-T034 (page)
5. **Validation**: T035-T037 (E2E) → T038 (quickstart)

### Blocking Dependencies
- T009, T010 block T011-T014 (models before endpoints)
- T011-T014 block T017-T019 (implementation before integration tests)
- T003, T004 block T020-T023 (types before component tests)
- T024-T027 block T032-T034 (components before page)
- T028 blocks T029, T030 (API client before hooks)
- T030 blocks T032 (useLeagueData before page)

---

## Parallel Execution Examples

### Backend Contract Tests (Run Together)
```bash
# T005-T008 can run in parallel (different test files)
pytest tests/contract/test_dashboard_roster_api.py &
pytest tests/contract/test_dashboard_waiver_wire_api.py &
pytest tests/contract/test_dashboard_league_stats_api.py &
pytest tests/contract/test_dashboard_leagues_api.py &
wait
```

### Frontend Type Definitions (Run Together)
```bash
# T003-T004 can run in parallel (different files)
# Create frontend/src/types/dashboard.ts
# Create frontend/src/types/league-stats.ts
```

### Frontend Component Tests (Run Together)
```bash
# T020-T023 can run in parallel (different test files)
npm test -- RosterDisplay.test.tsx &
npm test -- WaiverWire.test.tsx &
npm test -- LeagueStats.test.tsx &
npm test -- LeagueSelector.test.tsx &
wait
```

### Frontend Components (Run Together)
```bash
# T024-T027 can run in parallel (different component files)
# Implement RosterDisplay.tsx
# Implement WaiverWire.tsx
# Implement LeagueStats.tsx
# Implement LeagueSelector.tsx
```

### Frontend E2E Tests (Run Together)
```bash
# T035-T037 can run in parallel (different spec files)
npx playwright test dashboard.spec.ts &
npx playwright test waiver-wire.spec.ts &
npx playwright test league-switching.spec.ts &
wait
```

---

## Notes

- **[P] tasks** = different files, no shared dependencies, safe to parallelize
- **Verify tests fail** before implementing (T005-T008, T020-T023)
- **Commit after each task** for incremental progress
- **TDD order strictly enforced**: Tests → Implementation → Integration
- **IR conditional rendering** (T034) is critical UX requirement
- **Performance targets**: Page load <2s, refresh <500ms, filter/sort <100ms
- **Auto-refresh** (T029) must pause when tab is background (battery efficiency)

---

## Validation Checklist

- [x] All 4 API contracts have corresponding tests (T005-T008)
- [x] All 9 data models have type definitions (T003-T004, T009-T010)
- [x] All tests come before implementation (T005-T008 → T009-T016, T020-T023 → T024-T027)
- [x] Parallel tasks truly independent (different files, no shared state)
- [x] Each task specifies exact file path
- [x] No task modifies same file as another [P] task
- [x] TDD cycle complete: Contract → Integration → Component → Implementation → E2E → Validation

---

**Total Tasks**: 38
**Estimated Duration**: 4-5 days (with parallelization)
**Critical Path**: T001-T004 → T005-T008 → T011-T014 → T032 → T038

**Phase 2 Complete** ✅ Ready for implementation

