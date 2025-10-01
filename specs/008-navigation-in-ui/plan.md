# Implementation Plan: Navigation & League Management UI

**Branch**: `008-navigation-in-ui` | **Date**: 2025-10-01 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/home/barricreed/dev/ffball2025/specs/008-navigation-in-ui/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path ✓
   → Spec loaded and analyzed
2. Fill Technical Context (scan for NEEDS CLARIFICATION) ✓
   → Project Type: web (Next.js frontend + FastAPI backend)
   → All clarifications resolved in Session 2025-10-01
3. Fill Constitution Check section ✓
   → Placeholder constitution template detected (no project-specific constitution yet)
   → Following general best practices: TDD, separation of concerns
4. Evaluate Constitution Check section ✓
   → No violations detected
   → Update Progress Tracking: Initial Constitution Check PASS
5. Execute Phase 0 → research.md
   → IN PROGRESS
6. Execute Phase 1 → contracts, data-model.md, quickstart.md, CLAUDE.md
   → PENDING
7. Re-evaluate Constitution Check section
   → PENDING
8. Plan Phase 2 → Describe task generation approach
   → PENDING
9. STOP - Ready for /tasks command
   → PENDING
```

## Summary

Create a global navigation system for the fantasy football application with responsive behavior (hamburger menu on mobile, full nav on desktop), implement league-dependent link visibility based on league selection state, fix dashboard league display bug, and enable league activation/deactivation toggle functionality.

**Primary Requirements**:
- Global navigation component visible on all pages with current page indicator
- Responsive navigation: hamburger menu ≤768px, full horizontal nav >768px
- League-dependent navigation: hide Dashboard/Waiver Wire links when no league selected
- League activation management: toggle inactive ↔ active with persistence
- Dashboard bug fix: correctly fetch and display all configured leagues

**Technical Approach**:
- Frontend: Next.js App Router layout wrapper for global navigation component
- Backend: Update GET `/api/dashboard/leagues` to fetch real data, add PUT `/api/leagues/{id}/activate` endpoint
- State management: League selection in localStorage/session, React Query for data fetching
- Responsive: Tailwind CSS breakpoints (sm/md/lg/xl/2xl), CSS transitions for drawer animations
- Testing: Component tests for navigation visibility logic, E2E tests for mobile behavior

## Technical Context

**Language/Version**: Python 3.9+ (backend), TypeScript 5.x (frontend)
**Primary Dependencies**:
- Backend: FastAPI 0.104+, Pydantic v2, SQLite/PostgreSQL (league configs)
- Frontend: Next.js 14, React 18, TailwindCSS 3.3+, React Query 5.x, Zustand 4.x (state)
**Storage**: Database for `user_league_configs` table (league_id, is_active, etc.), localStorage for league selection state
**Testing**: pytest (backend), Playwright (E2E), React Testing Library (component)
**Target Platform**: Web browsers (Chrome/Firefox/Safari), responsive 320px-2560px viewports
**Project Type**: **web** (frontend/ + backend/ directories)
**Performance Goals**:
- Navigation link response <100ms
- Mobile drawer animation <300ms
- League activation toggle <500ms (optimistic UI)
**Constraints**:
- Must work without JavaScript (progressive enhancement for accessibility)
- Keyboard navigation required (tab, enter, escape for drawer)
- No layout shift when navigation loads
**Scale/Scope**:
- 4-6 navigation links initially (extensible for future pages)
- Supports 1-20 leagues per user
- Single user session (no multi-user complexity)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Note**: Project constitution file (`.specify/memory/constitution.md`) contains template placeholders. Following general software engineering best practices:

### Principle 1: Test-Driven Development (Assumed)
- **Requirement**: Write tests before implementation
- **Status**: ✅ PASS - Plan includes contract tests, component tests, E2E tests before implementation
- **Application**: Contract tests for API endpoints, component tests for navigation visibility logic, E2E tests for mobile behavior

### Principle 2: Separation of Concerns (Assumed)
- **Requirement**: Clear boundaries between layers (UI, API, data)
- **Status**: ✅ PASS - Navigation component separated from pages, API endpoints separated from business logic
- **Application**: Navigation component, API routes, database layer remain independent

### Principle 3: Accessibility & Progressive Enhancement (Assumed)
- **Requirement**: Keyboard navigation, semantic HTML
- **Status**: ✅ PASS - FR-004 requires keyboard accessibility, navigation uses semantic `<nav>` element
- **Application**: Tab navigation, ARIA labels, semantic HTML

### Principle 4: Performance & Responsiveness (From NFRs)
- **Requirement**: <100ms navigation response, <300ms mobile animations
- **Status**: ✅ PASS - NFR-001, NFR-004 specify performance targets
- **Application**: CSS transitions, optimistic UI updates, React Query caching

### Principle 5: Data Integrity (From FRs)
- **Requirement**: Persist league activation state, validate inputs
- **Status**: ✅ PASS - FR-013 requires persistence, API uses Pydantic validation
- **Application**: Database transactions, Pydantic models, error handling

**Initial Constitution Check**: ✅ PASS (no violations detected)

## Project Structure

### Documentation (this feature)
```
specs/008-navigation-in-ui/
├── spec.md              # Feature specification (complete)
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (in progress)
├── data-model.md        # Phase 1 output (pending)
├── quickstart.md        # Phase 1 output (pending)
├── contracts/           # Phase 1 output (pending)
│   ├── navigation_component.md
│   ├── league_activation_api.md
│   └── dashboard_fix_api.md
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)

**Web Application Structure** (frontend/ + backend/):

```
backend/
├── src/
│   ├── api/
│   │   ├── leagues.py          # MODIFY: Add PUT /activate endpoint, fix GET to use real data
│   │   └── dashboard.py        # MODIFY: Fix league fetching logic (FR-015 to FR-018)
│   ├── models/
│   │   └── league_config.py    # MODIFY/VERIFY: Ensure is_active field exists
│   └── lib/
│       └── database_init.py    # VERIFY: user_league_configs table schema
└── tests/
    ├── contract/
    │   ├── test_league_activation_api.py      # NEW: Contract test for PUT /leagues/{id}/activate
    │   └── test_dashboard_leagues_fix_api.py  # NEW: Contract test for GET /dashboard/leagues fix
    └── integration/
        └── test_league_activation_flow.py     # NEW: Integration test for activation persistence

frontend/
├── src/
│   ├── app/
│   │   ├── layout.tsx                    # MODIFY: Add <Navigation /> component globally
│   │   ├── leagues/page.tsx              # MODIFY: Add league activation toggle UI
│   │   ├── settings/page.tsx             # CREATE: Settings page (league-independent)
│   │   └── team-dashboard/page.tsx       # MODIFY: Fix league selector data fetching
│   ├── components/
│   │   ├── Navigation.tsx                # CREATE: Main navigation component
│   │   ├── MobileNavDrawer.tsx           # CREATE: Hamburger menu drawer
│   │   ├── NavLink.tsx                   # CREATE: Navigation link with active state
│   │   └── LeagueGuard.tsx               # CREATE: HOC/wrapper for league-dependent pages
│   ├── hooks/
│   │   ├── useLeagueSelection.ts         # CREATE: Hook for league selection state (localStorage)
│   │   └── useNavigationVisibility.ts    # CREATE: Hook for league-dependent link visibility
│   ├── services/
│   │   └── api-client.ts                 # MODIFY: Add activateLeague(), deactivateLeague()
│   └── types/
│       └── navigation.ts                 # CREATE: Navigation link types, config
└── tests/
    ├── components/
    │   ├── Navigation.test.tsx           # NEW: Component tests for navigation visibility
    │   └── MobileNavDrawer.test.tsx      # NEW: Component tests for mobile drawer
    └── e2e/
        ├── navigation-mobile.spec.ts     # NEW: E2E test for mobile responsive behavior
        └── league-dependent-nav.spec.ts  # NEW: E2E test for league selection enforcement
```

**Structure Decision**: Web application structure selected based on presence of `frontend/` and `src/` (backend) directories. Navigation is frontend-focused with backend API support for league activation and data fetching fixes.

## Phase 0: Outline & Research

**Objective**: Resolve remaining technical decisions and establish implementation patterns.

### Research Tasks

1. **Navigation Component Architecture**
   - **Question**: Should navigation use Next.js App Router layout or separate component?
   - **Research needed**: App Router layout patterns, client vs. server components
   - **Decision criteria**: SEO requirements, hydration performance, global state access

2. **League Selection State Management**
   - **Question**: localStorage vs. sessionStorage vs. React Context vs. Zustand?
   - **Research needed**: Persistence requirements, SSR compatibility, hydration issues
   - **Decision criteria**: Persistence across tabs, server component compatibility

3. **Responsive Navigation Pattern**
   - **Question**: Pure CSS hamburger menu vs. React state-managed drawer?
   - **Research needed**: Accessibility with CSS-only vs. ARIA-managed, animation libraries
   - **Decision criteria**: Keyboard navigation, screen reader support, animation performance

4. **League Activation API Design**
   - **Question**: PUT `/leagues/{id}` with `{"is_active": true}` vs. separate POST `/leagues/{id}/activate`?
   - **Research needed**: RESTful conventions, idempotency requirements
   - **Decision criteria**: API clarity, error handling, client simplicity

5. **League-Dependent Page Guard**
   - **Question**: Server-side redirect vs. client-side route guard vs. component-level guard?
   - **Research needed**: Next.js 14 middleware patterns, App Router redirects
   - **Decision criteria**: SEO impact, user experience, loading states

6. **Dashboard League Fetching Bug Root Cause**
   - **Question**: Is GET `/api/dashboard/leagues` returning hardcoded data or real data?
   - **Research needed**: Review current implementation in `src/api/dashboard.py`
   - **Decision criteria**: Actual vs. expected behavior, database query correctness

**Output**: `research.md` with documented decisions and rationale

## Phase 1: Design & Contracts

*Prerequisites: research.md complete*

### 1. Data Model (`data-model.md`)

**Entities to Document**:

- **NavigationLink**
  - Fields: `id`, `label`, `href`, `icon` (optional), `requiresLeague` (boolean)
  - Relationships: Configuration array in navigation config
  - Validation: Valid href format, unique id

- **LeagueConfig** (existing, verify/extend)
  - Fields: `league_id`, `league_name`, `platform`, `user_team_id`, `is_active` (boolean)
  - Relationships: One user → many leagues
  - State transitions: `is_active: false ↔ true` (bidirectional toggle)
  - Validation: Ensure `is_active` column exists in database schema

- **LeagueSelectionState** (frontend only)
  - Fields: `selectedLeagueId` (string | null)
  - Storage: localStorage key `ffball_selected_league`
  - Validation: Must match an existing configured league_id

### 2. API Contracts (`/contracts/`)

**Contract 1: League Activation API** (`league_activation_api.md`)

```
PUT /api/leagues/{league_id}/activate
Request: {}
Response: 200 OK
{
  "league_id": "1064592949949526016",
  "league_name": "Example League",
  "is_active": true,
  "updated_at": "2025-10-01T12:00:00Z"
}

PUT /api/leagues/{league_id}/deactivate
Request: {}
Response: 200 OK
{
  "league_id": "1064592949949526016",
  "league_name": "Example League",
  "is_active": false,
  "updated_at": "2025-10-01T12:00:00Z"
}

Error responses:
- 404: League not found
- 400: Invalid league_id format
```

**Contract 2: Dashboard Leagues Fix** (`dashboard_leagues_fix.md`)

```
GET /api/dashboard/leagues
Query params: ?active_only=false (default: true)
Response: 200 OK
{
  "leagues": [
    {
      "league_id": "...",
      "league_name": "...",
      "platform": "sleeper",
      "user_team_id": "...",
      "is_active": true
    }
  ]
}

Must NOT return hardcoded example data.
Must query actual user_league_configs table.
```

**Contract 3: Navigation Component** (`navigation_component.md`)

```
Component: <Navigation />
Props: { currentPath: string }
State:
  - selectedLeague: LeagueConfig | null (from useLeagueSelection hook)
  - isMobileMenuOpen: boolean

Behavior:
  - Renders all navigation links
  - Hides Dashboard/Waiver Wire if selectedLeague === null
  - Shows Leagues/Settings always
  - Highlights active link matching currentPath
  - On ≤768px viewport: shows hamburger icon, drawer overlay
  - On >768px viewport: shows full horizontal nav

Events:
  - onClick: Navigate to link.href
  - onKeyDown (Escape): Close mobile drawer
  - onKeyDown (Tab): Trap focus in drawer when open
```

### 3. Contract Tests

Generate failing contract tests for:
- `tests/contract/test_league_activation_api.py` - Assert PUT endpoints return correct schema
- `tests/contract/test_dashboard_leagues_fix_api.py` - Assert GET returns non-hardcoded data
- `frontend/tests/components/Navigation.test.tsx` - Assert navigation renders correct links based on league state

### 4. Quickstart (`quickstart.md`)

**Test Scenarios** (maps to user stories):

1. **Navigate between pages** (Scenario 1)
   - Open application → Verify navigation visible with all links
   - Click "Leagues" → Verify navigation to `/leagues`
   - Verify "Leagues" link highlighted

2. **League-dependent navigation** (Scenario 5)
   - Clear localStorage → Reload page
   - Verify Dashboard/Waiver Wire links hidden
   - Attempt `/team-dashboard` URL → Verify redirect to `/leagues`

3. **League activation** (Scenario 3)
   - Navigate to `/leagues`
   - Find inactive league → Click "Activate"
   - Verify league marked active, appears in selectors

4. **Mobile navigation** (Scenario 6)
   - Resize viewport to 768px or less
   - Verify hamburger icon visible
   - Click hamburger → Verify drawer opens
   - Press Escape → Verify drawer closes

5. **Dashboard league display** (Scenario 4)
   - Configure ≥1 league in database
   - Navigate to `/team-dashboard`
   - Verify league selector shows configured leagues
   - Verify NO "no leagues configured" message

### 5. Update Agent Context File

Execute update script to add navigation feature context:

```bash
.specify/scripts/bash/update-agent-context.sh claude
```

This will update `CLAUDE.md` (or appropriate agent file) with:
- New navigation component locations
- API endpoint changes
- Recent feature additions (keep last 3)

**Output**: data-model.md, /contracts/*, contract tests (failing), quickstart.md, CLAUDE.md updated

## Phase 2: Task Planning Approach

*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:

1. **Load Design Artifacts**:
   - Parse `data-model.md` for entities (NavigationLink, LeagueConfig, LeagueSelectionState)
   - Parse `/contracts/` for API contracts (3 contracts)
   - Parse `quickstart.md` for test scenarios (5 scenarios)

2. **Generate Task Categories**:
   - **Backend Contract Tests** (2-3 tasks, [P] parallel):
     - T001: Contract test PUT `/leagues/{id}/activate`
     - T002: Contract test PUT `/leagues/{id}/deactivate`
     - T003: Contract test GET `/dashboard/leagues` fix

   - **Frontend Component Tests** (3-4 tasks, [P] parallel):
     - T004: Component test `<Navigation />` visibility logic
     - T005: Component test `<MobileNavDrawer />` behavior
     - T006: Component test `<LeagueGuard />` redirect logic

   - **Backend Implementation** (3-4 tasks, sequential):
     - T007: Verify/add `is_active` column to `user_league_configs` table
     - T008: Implement PUT `/leagues/{id}/activate` endpoint
     - T009: Implement PUT `/leagues/{id}/deactivate` endpoint
     - T010: Fix GET `/dashboard/leagues` to query real data (not hardcoded)

   - **Frontend Components** (5-6 tasks, some [P]):
     - T011: Create `useLeagueSelection` hook (localStorage state)
     - T012: Create `useNavigationVisibility` hook (league-dependent logic)
     - T013 [P]: Create `<NavLink />` component (active state styling)
     - T014 [P]: Create `<MobileNavDrawer />` component (hamburger + drawer)
     - T015: Create `<Navigation />` component (compose NavLink + MobileNavDrawer)
     - T016: Create `<LeagueGuard />` HOC (redirect if no league)

   - **Integration Tasks** (3-4 tasks, sequential):
     - T017: Add `<Navigation />` to `app/layout.tsx` (global)
     - T018: Add league activation toggle UI to `app/leagues/page.tsx`
     - T019: Add `<LeagueGuard />` to `app/team-dashboard/page.tsx`
     - T020: Fix league selector data fetching in `app/team-dashboard/page.tsx`

   - **E2E Tests** (2-3 tasks, [P] parallel):
     - T021 [P]: E2E test mobile navigation behavior (hamburger, drawer, viewport transitions)
     - T022 [P]: E2E test league-dependent navigation (hide/show links, redirect)
     - T023 [P]: E2E test league activation flow (activate, deactivate, persistence)

   - **Polish & Validation** (1-2 tasks, sequential):
     - T024: Execute `quickstart.md` validation (all 5 scenarios)
     - T025: Performance testing (navigation <100ms, drawer <300ms, activation <500ms)

3. **Task Ordering Logic**:
   - TDD order: Contract tests (T001-T006) → Implementation (T007-T020) → E2E tests (T021-T023)
   - Dependency order: Backend first (T007-T010) to support frontend (T011-T020)
   - Parallel markers `[P]`: Tasks modifying different files (contract tests, component tests, components)
   - Sequential: Layout integration (T017) after Navigation component (T015)

4. **Estimated Task Breakdown**:
   - Contract tests: 6 tasks
   - Implementation: 14 tasks
   - E2E tests: 3 tasks
   - Validation: 2 tasks
   - **Total: ~25 tasks**

5. **Dependencies**:
   - T008, T009 depend on T007 (database schema)
   - T015 depends on T013, T014 (Navigation composes NavLink + MobileNavDrawer)
   - T017-T020 depend on T015 (Navigation component must exist)
   - T021-T023 depend on T017 (global navigation integrated)
   - T024 depends on T001-T023 (all implementation complete)

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan. The /tasks command will generate `tasks.md` with numbered, ordered, and parallelized tasks following the strategy above.

## Complexity Tracking

*No constitution violations detected. Table remains empty.*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| - | - | - |

## Progress Tracking

*This checklist is updated during execution flow*

**Phase Status**:
- [x] Phase 0: Research complete - research.md generated ✅
- [x] Phase 1: Design complete - data-model.md, contracts/, quickstart.md generated ✅
- [x] Phase 2: Task planning complete - strategy documented above ✅
- [ ] Phase 3: Tasks generated - awaiting `/tasks` command
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS
- [x] Post-Design Constitution Check: PASS
- [x] All NEEDS CLARIFICATION resolved (Session 2025-10-01)
- [x] Complexity deviations documented (none required)

**Artifacts Generated**:
- [x] research.md (6 technical decisions documented)
- [x] data-model.md (3 entities: NavigationLink, LeagueSelectionState, LeagueConfig)
- [x] contracts/league_activation_api.md (2 endpoints with 7 contract tests)
- [x] contracts/dashboard_leagues_api.md (bug fix with 6 contract tests)
- [x] contracts/navigation_component.md (component contract with 10 component tests + 6 E2E tests)
- [x] quickstart.md (10 validation scenarios)

---

*Ready for `/tasks` command: Generate tasks.md with 25 ordered implementation tasks*
