# Implementation Plan: Team Roster & League Stats Dashboard

**Branch**: `007-ui-ux-to` | **Date**: 2025-10-01 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/home/barricreed/dev/ffball2025/specs/007-ui-ux-to/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path ✓
   → Feature: Team Roster & League Stats Dashboard UI
2. Fill Technical Context (scan for NEEDS CLARIFICATION) ✓
   → Project Type: Web application (React/Next.js frontend + FastAPI backend)
   → Structure Decision: Option 2 (frontend + backend)
3. Fill Constitution Check section ✓
4. Evaluate Constitution Check section
   → In progress...
5. Execute Phase 0 → research.md
   → Pending
6. Execute Phase 1 → contracts, data-model.md, quickstart.md, CLAUDE.md update
   → Pending
7. Re-evaluate Constitution Check section
   → Pending
8. Plan Phase 2 → Describe task generation approach (DO NOT create tasks.md)
   → Pending
9. STOP - Ready for /tasks command
```

**IMPORTANT**: The /plan command STOPS at step 7. Phases 2-4 are executed by other commands:
- Phase 2: /tasks command creates tasks.md
- Phase 3-4: Implementation execution (manual or via tools)

## Summary

This feature implements a comprehensive fantasy football team management dashboard with three major UI sections:

1. **Team Roster Display**: Shows user's current roster organized by starters, bench, and IR slots (conditionally displayed based on league settings)
2. **Waiver Wire View**: Displays available players with comprehensive search/filter capabilities (position, team, availability, name search, multi-column sorting)
3. **League Statistics**: Comprehensive stats including standings, weekly leaders, season leaders, playoff picture, and head-to-head records

The dashboard supports multiple leagues via a dropdown selector and auto-refreshes data every 5 minutes. Built on existing Features 003 (player statistics) and 004 (league/roster data).

## Technical Context

**Language/Version**: TypeScript 5.x (frontend), Python 3.9+ (backend)
**Primary Dependencies**:
- Frontend: React 18+, Next.js 14+, TailwindCSS, React Query for data fetching
- Backend: FastAPI (already in place), Pydantic v2

**Storage**:
- Player stats: Parquet files (Feature 003: `data/historical/season=YYYY/week=WW/`)
- League data: Parquet snapshots (Feature 004: `data/leagues/{platform}/{league_id}/`)
- User preferences: SQLite (`data/recommendations.db`)

**Testing**:
- Frontend: Jest + React Testing Library
- Backend: pytest (existing TDD framework)
- E2E: Playwright (for critical user flows)

**Target Platform**: Web browsers (desktop + mobile responsive)

**Project Type**: Web application (frontend + backend)

**Performance Goals**:
- Initial page load: <2s
- Data refresh: <500ms
- Filter/sort operations: <100ms
- Support 50+ concurrent users

**Constraints**:
- Must work with existing Feature 003/004 data structures
- Auto-refresh must not cause UI flicker or interrupt user interactions
- Large rosters (15+ players) and waiver wire (hundreds of players) must perform smoothly

**Scale/Scope**:
- 3-5 active leagues per user typical
- Rosters: 12-18 players per team
- Waiver wire: 200-500 available players per league
- League size: 8-14 teams typical

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### I. Test-Driven Development (TDD Mandatory)
- ✅ **COMPLIANT**: Contract tests for new API endpoints will be written first (failing)
- ✅ **COMPLIANT**: Integration tests for user flows will validate with real data sources
- ✅ **COMPLIANT**: Component tests for React components will follow RED-GREEN-REFACTOR

### II. Dagster-First Architecture
- ✅ **COMPLIANT**: No new Dagster assets required - leverages existing Feature 003/004 assets
- ⚠️ **PARTIAL**: UI data fetching bypasses Dagster (reads directly from Parquet/API) - justified for real-time UX

### III. Data Quality Assurance
- ✅ **COMPLIANT**: Frontend validates data with TypeScript types
- ✅ **COMPLIANT**: Backend uses existing Pydantic models from Features 003/004
- ✅ **COMPLIANT**: Data quality metrics already tracked in Feature 003 assets

### IV. Multi-Source Resilience
- ✅ **COMPLIANT**: UI gracefully handles API failures with error states
- ✅ **COMPLIANT**: Backend already implements retry logic and circuit breakers (Features 003/004)
- ✅ **COMPLIANT**: League data fetching handles Sleeper/ESPN platform differences independently

### V. Partitioned Storage Strategy
- ✅ **COMPLIANT**: Reads from existing partitioned Parquet storage (Feature 003/004)
- ✅ **COMPLIANT**: No new storage patterns introduced

**Gate Status**: ✅ PASS (with 1 justified deviation documented in Complexity Tracking)

## Project Structure

### Documentation (this feature)
```
specs/007-ui-ux-to/
├── spec.md              # Feature specification (complete)
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (/plan command) - pending
├── data-model.md        # Phase 1 output (/plan command) - pending
├── quickstart.md        # Phase 1 output (/plan command) - pending
├── contracts/           # Phase 1 output (/plan command) - pending
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)
```
backend/
├── src/
│   ├── models/          # Pydantic models (leverage existing from Features 003/004)
│   ├── services/        # Business logic (new: dashboard data aggregation)
│   └── api/             # FastAPI endpoints (new: /api/dashboard/*)
└── tests/
    ├── contract/        # API contract tests (new)
    ├── integration/     # End-to-end tests (new)
    └── unit/            # Component tests (new)

frontend/
├── src/
│   ├── components/      # React components (new: RosterDisplay, WaiverWire, LeagueStats, LeagueSelector)
│   ├── pages/           # Next.js pages (new: /team-dashboard)
│   ├── hooks/           # Custom React hooks (new: useAutoRefresh, useLeagueData)
│   ├── services/        # API client functions (new: dashboardAPI)
│   └── types/           # TypeScript types (new: roster, stats, league types)
└── tests/
    ├── components/      # Component tests (new)
    └── e2e/             # Playwright tests (new)
```

**Structure Decision**: Web application structure (Option 2) selected based on existing `frontend/` and `backend/` directories in repository. This feature adds new pages/components to frontend and new API endpoints to backend, building on existing Features 003/004 infrastructure.

## Phase 0: Outline & Research

### Research Tasks

1. **Frontend State Management**: Determine optimal approach for managing dashboard state
   - Research: React Query vs Redux vs Zustand for multi-league switching
   - Decision criteria: Auto-refresh compatibility, minimal re-renders, URL sync
   - Output: Recommendation with rationale

2. **Auto-Refresh Implementation**: Research best practices for 5-minute auto-refresh
   - Research: setInterval vs React Query polling vs WebSocket
   - Decision criteria: Battery efficiency, tab visibility handling, network optimization
   - Output: Implementation strategy

3. **Large Dataset Virtualization**: Handle large rosters and waiver wire lists
   - Research: react-window vs react-virtual vs native CSS solutions
   - Decision criteria: Performance with 500+ items, search/filter integration
   - Output: Library choice and integration pattern

4. **Multi-Column Sorting UI**: Waiver wire requires sortable table
   - Research: TanStack Table vs Material-UI DataGrid vs custom solution
   - Decision criteria: TypeScript support, filter integration, mobile responsiveness
   - Output: Component library decision

5. **Feature 003/004 Data Access**: Determine how frontend fetches Parquet data
   - Research: Direct Parquet reading (pyarrow) vs backend API wrapper
   - Decision criteria: Security, caching, query flexibility
   - Output: API endpoint design

**Output**: `research.md` with all decisions documented

## Phase 1: Design & Contracts

### Data Model (`data-model.md`)

**Note**: This feature primarily **consumes** existing data models from Features 003/004. New models are minimal:

1. **DashboardView** (Frontend TypeScript):
   - `selectedLeagueId`: string
   - `roster`: RosterData (from Feature 004)
   - `waiverWirePlayers`: PlayerData[] (from Feature 003)
   - `leagueStats`: LeagueStatistics (from Feature 004)
   - `lastRefreshTime`: Date

2. **FilterState** (Frontend TypeScript):
   - `positionFilter`: string[]
   - `teamFilter`: string[]
   - `availabilityFilter`: 'all' | 'waiver' | 'free_agent'
   - `searchQuery`: string
   - `sortColumn`: string
   - `sortDirection`: 'asc' | 'desc'

3. **LeagueSelector** (UI component state):
   - `availableLeagues`: LeagueConfig[] (from Feature 004)
   - `currentLeagueId`: string

**Backend Data Models** (Already exist in Features 003/004):
- `EnhancedPlayerStatistics` (Feature 003)
- `League`, `Team`, `Roster`, `LeagueSnapshot` (Feature 004)

### API Contracts (`contracts/`)

**New Backend Endpoints**:

1. **GET `/api/dashboard/roster`**
   - Query params: `league_id`, `user_team_id`
   - Response: RosterData with starters/bench/IR separation
   - Status codes: 200 (success), 404 (league not found), 500 (error)

2. **GET `/api/dashboard/waiver-wire`**
   - Query params: `league_id`, `position_filter`, `team_filter`, `search`, `sort_by`, `sort_dir`, `limit`, `offset`
   - Response: Paginated list of available players
   - Status codes: 200, 400 (invalid filter), 500

3. **GET `/api/dashboard/league-stats`**
   - Query params: `league_id`
   - Response: Comprehensive stats (standings, weekly leaders, season leaders, playoff, H2H)
   - Status codes: 200, 404, 500

4. **GET `/api/dashboard/leagues`**
   - Response: List of user's configured leagues
   - Status codes: 200, 500

**Contract Test Files**:
- `tests/contract/test_dashboard_roster_api.py` - Must fail initially
- `tests/contract/test_dashboard_waiver_wire_api.py` - Must fail initially
- `tests/contract/test_dashboard_league_stats_api.py` - Must fail initially
- `tests/contract/test_dashboard_leagues_api.py` - Must fail initially

### Frontend Integration Tests

**User Story Tests** (from spec acceptance scenarios):

1. **test_view_roster_organized_sections.spec.ts**
   - Given: User has fantasy team
   - When: Navigate to dashboard
   - Then: See starters, bench, IR sections

2. **test_view_player_statistics.spec.ts**
   - Given: Viewing roster
   - When: Page loads
   - Then: See player names, positions, teams, stats

3. **test_view_waiver_wire.spec.ts**
   - Given: Viewing dashboard
   - When: Look at waiver wire section
   - Then: See available players with stats

4. **test_view_comprehensive_league_stats.spec.ts**
   - Given: Viewing dashboard
   - When: Look at league stats
   - Then: See standings, leaders, playoff picture, H2H

5. **test_switch_between_leagues.spec.ts**
   - Given: Multiple leagues
   - When: Use dropdown selector
   - Then: Entire view updates to selected league

6. **test_ir_slot_conditional_display.spec.ts**
   - Given: League with/without IR
   - When: View roster
   - Then: IR section shown/hidden accordingly

### Quickstart Validation (`quickstart.md`)

**8-Step Validation Flow**:
1. Start backend server
2. Start frontend dev server
3. Configure test league (Sleeper or ESPN)
4. Navigate to team dashboard
5. Verify roster display (starters, bench, IR)
6. Test waiver wire filtering and sorting
7. Check league stats comprehensiveness
8. Test league switching and auto-refresh

### CLAUDE.md Update

Will run `.specify/scripts/bash/update-agent-context.sh claude` to add:
- New frontend pages: `/team-dashboard`
- New API endpoints: `/api/dashboard/*`
- React Query data fetching patterns
- TanStack Table or chosen table library

**Output**: `data-model.md`, `/contracts/*.md`, failing contract tests, frontend test stubs, `quickstart.md`, updated `CLAUDE.md`

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
1. Load `.specify/templates/tasks-template.md` as base
2. Generate tasks from Phase 1 design docs

**Task Categories**:

**Backend Tasks** (TDD order):
- T001-T004: Write 4 contract tests (one per API endpoint) [P]
- T005-T008: Implement 4 API endpoints to pass contract tests
- T009-T012: Write integration tests for dashboard data aggregation [P]
- T013: Implement dashboard service layer

**Frontend Tasks** (Component-driven):
- T014-T017: Write component tests for RosterDisplay, WaiverWire, LeagueStats, LeagueSelector [P]
- T018-T021: Implement 4 React components [P]
- T022: Create `/team-dashboard` page integrating all components
- T023-T024: Implement useAutoRefresh and useLeagueData hooks
- T025-T026: Write E2E tests for user stories [P]

**Integration Tasks**:
- T027: Implement waiver wire filtering and sorting
- T028: Implement IR slot conditional rendering
- T029: Implement auto-refresh mechanism
- T030: Integration testing (frontend + backend)

**Validation Tasks**:
- T031: Execute `quickstart.md` validation
- T032: Performance testing (large datasets)

**Ordering Strategy**:
- Backend API tests and implementation first (T001-T013)
- Frontend components in parallel after APIs exist (T014-T021)
- Integration and hooks (T022-T029)
- Validation last (T030-T032)

**Estimated Output**: 32 numbered, ordered tasks in tasks.md with [P] markers for parallelizable tasks

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)
**Phase 4**: Implementation (execute tasks.md following constitutional principles)
**Phase 5**: Validation (run tests, execute quickstart.md, performance validation)

## Complexity Tracking
*Fill ONLY if Constitution Check has violations that must be justified*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Direct Parquet/API access bypasses Dagster | Real-time UI requires immediate data fetching on user interaction (5-min auto-refresh) | Dagster asset materialization is batch-oriented (scheduled runs); UI needs on-demand queries with sub-second latency. Dagster still owns data pipeline; UI is read-only consumer. |

## Progress Tracking
*This checklist is updated during execution flow*

**Phase Status**:
- [x] Phase 0: Research complete (/plan command) ✅
- [x] Phase 1: Design complete (/plan command) ✅
- [x] Phase 2: Task planning complete (/plan command - describe approach only) ✅
- [ ] Phase 3: Tasks generated (/tasks command) - Ready for `/tasks`
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS (with 1 justified deviation) ✅
- [x] Post-Design Constitution Check: PASS ✅
- [x] All NEEDS CLARIFICATION resolved (✓ 5/5 from Session 2025-10-01) ✅
- [x] Complexity deviations documented (✓ 1 deviation justified) ✅

**Artifacts Generated**:
- [x] `research.md` - Technical decisions (5 research questions resolved)
- [x] `data-model.md` - 6 frontend + 3 backend models
- [x] `contracts/dashboard_api.md` - 4 API endpoint contracts
- [x] `quickstart.md` - 8-step validation guide
- [ ] `tasks.md` - Awaiting `/tasks` command

---
*Based on Constitution v1.0.0 - See CLAUDE.md lines 107-142*
