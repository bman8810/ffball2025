# Technical Research: Navigation & League Management UI

**Feature Branch**: `008-navigation-in-ui`
**Created**: 2025-10-01
**Status**: Phase 0 Complete

---

## Research Objectives

This document captures technical decisions made during planning for Feature 008. Each decision includes research findings, alternatives considered, and rationale for the chosen approach.

---

## Decision 1: Navigation Component Architecture

### Question
Should navigation use Next.js App Router layout component or a separate reusable component?

### Research Findings

**Existing Architecture**:
- App uses Next.js 14 App Router
- Current `layout.tsx` (frontend/src/app/layout.tsx:10-22) is minimal:
  - Wraps children with `QueryProvider` (React Query)
  - No navigation component currently exists
  - Sets metadata (title, description)

**App Router Layout Pattern**:
- Shared layouts wrap all child pages automatically
- Persist across navigation (no re-render)
- Ideal for global UI elements (nav, header, footer)
- Can include client components with `'use client'` directive

**Separate Component Pattern**:
- Navigation imported per-page
- More flexible but requires manual inclusion
- Re-renders on navigation

**Project Pages**:
- `/` - Home page
- `/team-dashboard` - League-dependent (requires league_id, user_team_id)
- `/waiver-wire` - League-dependent
- `/leagues` - League-independent
- `/settings` - League-independent
- `/dashboard` - Legacy page (exists in glob results)

### Alternatives Considered

1. **App Router Layout (Recommended)**
   - ✅ Automatic on all pages
   - ✅ No re-render on navigation
   - ✅ Global state accessible
   - ✅ Consistent position across pages
   - ❌ More complex to conditionally hide

2. **Separate Component**
   - ✅ Flexible per-page control
   - ✅ Easy to conditionally render
   - ❌ Requires manual import on every page
   - ❌ Re-renders on navigation
   - ❌ Inconsistent if forgotten

3. **Higher-Order Component (HOC)**
   - ✅ Reusable wrapping logic
   - ❌ More abstraction complexity
   - ❌ Not idiomatic for App Router

### Decision: App Router Layout with Client Component

**Chosen Approach**: Modify `layout.tsx` to include `<Navigation />` client component

**Rationale**:
1. **Consistency**: Navigation appears on ALL pages automatically (FR-001)
2. **Performance**: No re-render on page transitions (NFR-001: <100ms)
3. **Extensibility**: Future pages automatically get navigation (FR-002)
4. **Best Practice**: Aligns with Next.js App Router patterns
5. **State Access**: Client component can access Zustand/localStorage for league selection

**Implementation**:
```tsx
// frontend/src/app/layout.tsx
import { Navigation } from '../components/Navigation';

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <QueryProvider>
          <Navigation />
          {children}
        </QueryProvider>
      </body>
    </html>
  );
}
```

---

## Decision 2: League Selection State Management

### Question
Should league selection use localStorage, sessionStorage, React Context, or Zustand?

### Research Findings

**Existing State Management**:
- Project uses Zustand 4.x (confirmed in frontend/src/stores/)
- `configStore.ts` - Scoring configuration with Zustand
- `waiverStore.ts` - Waiver recommendations with Zustand
- No existing league selection state

**Current League Selection**:
- `team-dashboard/page.tsx` reads from URL query params: `league_id`, `user_team_id`
- No persistence between sessions
- No global state management

**State Management Options**:

1. **localStorage**
   - ✅ Persists across sessions
   - ✅ Simple API (getItem/setItem)
   - ✅ Already used implicitly (could be)
   - ❌ No reactivity (requires manual updates)
   - ❌ Synchronous (blocks main thread)

2. **sessionStorage**
   - ✅ Cleared on tab close (privacy benefit)
   - ✅ Simple API
   - ❌ Lost on browser close (poor UX)
   - ❌ No reactivity

3. **React Context**
   - ✅ Reactive state
   - ✅ Global access
   - ❌ Lost on refresh (no persistence)
   - ❌ Requires provider wrapper

4. **Zustand**
   - ✅ Reactive state (re-renders on change)
   - ✅ Global access without providers
   - ✅ Consistent with existing stores
   - ✅ Can persist to localStorage via middleware
   - ✅ DevTools support
   - ❌ Slightly more boilerplate

### Alternatives Considered

1. **Zustand with localStorage persistence (Recommended)**
   - ✅ Best of both worlds: reactive + persistent
   - ✅ Consistent with existing project patterns
   - ✅ Supports NFR-002 (<500ms activation via optimistic updates)
   - ❌ Requires persist middleware setup

2. **localStorage + Context**
   - ✅ Persistent and reactive
   - ❌ More boilerplate than Zustand
   - ❌ Inconsistent with existing stores

3. **URL query params only (Current approach)**
   - ✅ Shareable URLs
   - ❌ Lost on navigation to league-independent pages
   - ❌ No global state for conditional rendering

### Decision: Zustand Store with localStorage Persistence

**Chosen Approach**: Create `leagueSelectionStore.ts` using Zustand with `persist` middleware

**Rationale**:
1. **Consistency**: Matches existing `configStore.ts` and `waiverStore.ts` patterns
2. **Reactivity**: Navigation can subscribe to league selection changes (FR-006, FR-007)
3. **Persistence**: User's league selection survives page refresh (FR-013)
4. **Performance**: Optimistic UI updates for league activation (NFR-002)
5. **DX**: Zustand is already a project dependency (no new deps)

**Implementation**:
```tsx
// frontend/src/stores/leagueSelectionStore.ts
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface LeagueSelectionStore {
  selectedLeagueId: string | null;
  selectedUserTeamId: string | null;
  setLeagueSelection: (leagueId: string, userTeamId: string) => void;
  clearLeagueSelection: () => void;
}

export const useLeagueSelectionStore = create<LeagueSelectionStore>()(
  persist(
    (set) => ({
      selectedLeagueId: null,
      selectedUserTeamId: null,
      setLeagueSelection: (leagueId, userTeamId) =>
        set({ selectedLeagueId: leagueId, selectedUserTeamId: userTeamId }),
      clearLeagueSelection: () =>
        set({ selectedLeagueId: null, selectedUserTeamId: null }),
    }),
    {
      name: 'league-selection', // localStorage key
    }
  )
);
```

**Trade-offs**:
- Adds localStorage dependency (acceptable for web apps)
- Requires hydration check for SSR compatibility (standard Zustand pattern)

---

## Decision 3: Responsive Navigation Pattern

### Question
Should responsive navigation use CSS-only (media queries) or React state-managed (useState for drawer open/close)?

### Research Findings

**Requirements**:
- FR-021: Collapse to hamburger menu ≤768px (Tailwind `md` breakpoint)
- FR-022: Drawer opens on click
- FR-023: Full horizontal menu >768px
- NFR-004: Drawer animation <300ms

**Existing Responsive Patterns**:
- Project uses TailwindCSS 3.3+ with utility classes
- No existing mobile navigation examples in codebase
- No CSS modules or styled-components detected

**CSS-Only Approach**:
- Uses `hidden md:flex` utilities for desktop nav
- Uses `flex md:hidden` for mobile hamburger icon
- Drawer state managed via `:checked` pseudo-class on hidden checkbox
- No JavaScript required

**React State Approach**:
- Uses `useState` for `isDrawerOpen` boolean
- Conditional rendering: `{isDrawerOpen && <Drawer />}`
- CSS handles animations via Tailwind transition utilities
- JavaScript controls open/close logic

### Alternatives Considered

1. **React State with Tailwind Transitions (Recommended)**
   - ✅ Full control over drawer behavior
   - ✅ Can add close-on-escape, close-on-outside-click
   - ✅ Supports animation requirements (NFR-004: <300ms)
   - ✅ Easier to test (E2E can check state)
   - ❌ Slightly more code

2. **CSS-Only with Checkbox Hack**
   - ✅ No JavaScript required
   - ✅ Progressive enhancement
   - ❌ Limited interaction control
   - ❌ Harder to add keyboard navigation
   - ❌ Difficult to test

3. **Headless UI (Radix/HeadlessUI)**
   - ✅ Accessibility built-in
   - ✅ Keyboard navigation
   - ❌ New dependency (not currently in project)
   - ❌ Overkill for simple drawer

### Decision: React State with Tailwind Transitions

**Chosen Approach**: Use `useState` for drawer state + Tailwind utility classes for responsive layout

**Rationale**:
1. **Flexibility**: Full control over open/close behavior (FR-022)
2. **Accessibility**: Can add keyboard listeners (Escape to close, FR-004)
3. **Performance**: Tailwind transitions meet <300ms requirement (NFR-004)
4. **Testability**: E2E tests can verify drawer opens/closes (Scenario 6)
5. **No New Dependencies**: Uses existing React + Tailwind

**Implementation**:
```tsx
// Desktop nav (always visible on >768px)
<nav className="hidden md:flex items-center space-x-4">
  <NavLink href="/team-dashboard">Dashboard</NavLink>
  <NavLink href="/waiver-wire">Waiver Wire</NavLink>
  <NavLink href="/leagues">Leagues</NavLink>
  <NavLink href="/settings">Settings</NavLink>
</nav>

// Mobile hamburger (visible ≤768px)
<button
  onClick={() => setIsDrawerOpen(true)}
  className="flex md:hidden"
  aria-label="Open navigation menu"
>
  <HamburgerIcon />
</button>

// Mobile drawer (overlay)
{isDrawerOpen && (
  <div className="fixed inset-0 bg-black bg-opacity-50 z-50 md:hidden">
    <div className="fixed right-0 top-0 h-full w-64 bg-white shadow-xl transform transition-transform duration-300">
      {/* Nav links */}
    </div>
  </div>
)}
```

**Trade-offs**:
- Requires state management (acceptable complexity)
- Drawer is unmounted when closed (acceptable for simple nav)

---

## Decision 4: League Activation API Design

### Question
Should league activation use PUT `/leagues/{id}` with body field, or separate POST `/leagues/{id}/activate` and `/leagues/{id}/deactivate` endpoints?

### Research Findings

**Existing API Patterns**:
- Backend: FastAPI 0.104+ (src/api/)
- `dashboard.py` defines `/api/dashboard` router
- `GET /api/dashboard/leagues` endpoint exists (dashboard.py:502-537)
  - **Currently returns hardcoded example league** (dashboard.py:527-535)
  - TODO comment: "Read from Feature 004 user_league_configs table"
- Uses Pydantic v2 models for request/response validation

**Current League Model** (dashboard.py:528-534):
```python
LeagueOptionResponse(
    league_id="1064592949949526016",
    league_name="Example League",
    platform="sleeper",
    user_team_id="1",
    is_active=True  # Field exists but not persisted
)
```

**RESTful Design Principles**:

1. **PUT with body field**:
   - `PUT /api/leagues/{league_id}` with `{"is_active": true/false}`
   - Idempotent (multiple calls = same result)
   - Updates single resource field
   - RESTful for partial updates

2. **Separate action endpoints**:
   - `PUT /api/leagues/{league_id}/activate` (no body)
   - `PUT /api/leagues/{league_id}/deactivate` (no body)
   - Action-oriented (RPC-style)
   - More explicit intent
   - Easier to add activation-specific logic (e.g., validation)

3. **PATCH with body**:
   - `PATCH /api/leagues/{league_id}` with `{"is_active": true/false}`
   - RESTful for partial updates
   - Requires PATCH method support

### Alternatives Considered

1. **Separate Action Endpoints (Recommended)**
   - ✅ Clear intent (activate vs. deactivate)
   - ✅ No ambiguity (boolean field can have 3 states: true/false/missing)
   - ✅ Easier to add validation (e.g., "can't deactivate last active league")
   - ✅ Frontend calls are explicit: `activateLeague(id)` vs `updateLeague(id, {is_active})`
   - ❌ Two endpoints instead of one

2. **PUT with Body Field**
   - ✅ Single endpoint
   - ✅ RESTful resource update
   - ❌ Less explicit intent
   - ❌ Requires request body parsing

3. **PATCH with Body**
   - ✅ RESTful partial update
   - ❌ PATCH less common than PUT in project
   - ❌ Still requires body parsing

### Decision: Separate Action Endpoints (PUT)

**Chosen Approach**: Create two endpoints:
- `PUT /api/leagues/{league_id}/activate`
- `PUT /api/leagues/{league_id}/deactivate`

**Rationale**:
1. **Clarity**: Intent is explicit in URL (FR-011, FR-012)
2. **Validation**: Easy to add activation-specific business rules
3. **Frontend UX**: Simple function calls without body construction
4. **Idempotency**: PUT ensures multiple calls are safe
5. **Error Messages**: Can return specific errors (e.g., "Cannot deactivate last active league")

**Implementation**:
```python
# src/api/leagues.py (NEW FILE)
@router.put("/leagues/{league_id}/activate")
async def activate_league(league_id: str):
    # Update database: SET is_active = true WHERE league_id = ?
    # Return updated LeagueOptionResponse

@router.put("/leagues/{league_id}/deactivate")
async def deactivate_league(league_id: str):
    # Validate: Ensure not last active league
    # Update database: SET is_active = false WHERE league_id = ?
    # Return updated LeagueOptionResponse
```

**Trade-offs**:
- Two endpoints instead of one (acceptable for clarity)
- More explicit error handling (benefit for UX)

---

## Decision 5: League-Dependent Page Guard

### Question
Should league selection enforcement use server-side redirect, client-side redirect, or component-level guard (HOC)?

### Research Findings

**Requirements**:
- FR-006: Hide league-dependent links when no league selected
- FR-008: Redirect to league selector when accessing league-dependent pages without selection
- FR-009: League-independent links always visible

**League-Dependent Pages**:
- `/team-dashboard` - Requires `league_id`, `user_team_id`
- `/waiver-wire` - Requires league context

**League-Independent Pages**:
- `/` - Home
- `/leagues` - League management
- `/settings` - User settings

**Current Implementation**:
- `team-dashboard/page.tsx` checks URL params (lines 21-22)
- Shows `LeagueSelector` if missing (lines 73-86)
- No redirect, just conditional rendering

**Guard Patterns**:

1. **Server-Side (Middleware)**:
   - Next.js middleware.ts checks request
   - Redirects before page renders
   - SSR-friendly

2. **Client-Side (useEffect)**:
   - Page component checks state on mount
   - Calls `router.push('/leagues')` if no league selected
   - CSR-only

3. **Component-Level (HOC/Guard Component)**:
   - `<LeagueGuard>` wraps page content
   - Renders league selector if no selection
   - Composable pattern

### Alternatives Considered

1. **Component-Level Guard with Redirect (Recommended)**
   - ✅ Reusable across pages
   - ✅ Can show message before redirect (FR-008: "with a message")
   - ✅ No middleware configuration
   - ✅ Client-side state access (Zustand store)
   - ❌ Slight flash before redirect (acceptable with loading state)

2. **Server-Side Middleware**
   - ✅ No flash, instant redirect
   - ✅ Works without JavaScript
   - ❌ Can't access client-side state (localStorage/Zustand)
   - ❌ Requires middleware configuration
   - ❌ Less flexible messaging

3. **Per-Page useEffect**
   - ✅ Simple per-page logic
   - ❌ Not reusable (duplicate code)
   - ❌ Violates DRY

### Decision: Component-Level Guard with Client Redirect

**Chosen Approach**: Create `<LeagueGuard>` component that wraps league-dependent pages

**Rationale**:
1. **Reusability**: Single component wraps multiple pages (DRY)
2. **User Messaging**: Can show informative message before redirect (FR-008)
3. **State Access**: Reads from Zustand store (no URL parsing needed)
4. **Flexibility**: Can add loading states, retry logic
5. **Testability**: E2E tests can verify redirect behavior (Scenario 5)

**Implementation**:
```tsx
// frontend/src/components/LeagueGuard.tsx
'use client';

import { useLeagueSelectionStore } from '../stores/leagueSelectionStore';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

export function LeagueGuard({ children }: { children: React.ReactNode }) {
  const { selectedLeagueId } = useLeagueSelectionStore();
  const router = useRouter();

  useEffect(() => {
    if (!selectedLeagueId) {
      // Show message for 2 seconds, then redirect
      setTimeout(() => {
        router.push('/leagues?message=select_league');
      }, 2000);
    }
  }, [selectedLeagueId, router]);

  if (!selectedLeagueId) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <p className="text-lg text-gray-700">
            Please select a league to continue.
          </p>
          <p className="text-sm text-gray-500 mt-2">
            Redirecting to league selector...
          </p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
```

**Usage**:
```tsx
// frontend/src/app/team-dashboard/page.tsx
export default function TeamDashboard() {
  return (
    <LeagueGuard>
      {/* Existing dashboard content */}
    </LeagueGuard>
  );
}
```

**Trade-offs**:
- Slight delay before redirect (2s to show message) - acceptable per FR-008
- Client-side only (requires JavaScript) - acceptable for modern web apps

---

## Decision 6: Dashboard League Fetching Bug Root Cause

### Question
Why does the dashboard show "no leagues configured" when leagues exist in the database?

### Research Findings

**Current Implementation** (dashboard.py:502-537):

```python
@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(
    response: Response,
    user_id: Optional[str] = Query(None)
) -> LeaguesResponse:
    # Add rate limiting headers
    _add_rate_limit_headers(response)

    # TODO: Read from Feature 004 user_league_configs table
    # For demonstration, return example league configuration
    # In production, this would query a database table with user's league configs

    example_leagues = [
        LeagueOptionResponse(
            league_id="1064592949949526016",  # Example Sleeper league ID
            league_name="Example League",
            platform="sleeper",
            user_team_id="1",
            is_active=True
        )
    ]

    return LeaguesResponse(leagues=example_leagues)
```

**Root Cause Identified**:
- **Endpoint returns hardcoded example data** (line 527)
- **Does not query database** (line 523: "TODO" comment)
- **Ignores `user_id` parameter** (line 505)

**Frontend Implementation** (dashboardAPI.ts:316-352):
```typescript
export async function fetchLeagues(userId?: string): Promise<LeagueOption[]> {
  const params = new URLSearchParams();
  if (userId) {
    params.append('user_id', userId);
  }

  const response = await fetch(`${API_BASE_URL}/api/dashboard/leagues?${params}`);
  const data = await response.json();

  return data.leagues.map((league: any) => ({
    leagueId: league.league_id,
    leagueName: league.league_name,
    platform: league.platform,
    userTeamId: league.user_team_id,
    isActive: league.is_active,
  }));
}
```

**Frontend Usage** (team-dashboard/page.tsx:25-28):
```typescript
const { data: leagues, isLoading: leaguesLoading } = useAutoRefresh({
  queryKey: ['leagues'],
  queryFn: () => fetchLeagues(),  // No user_id passed
});
```

**Database Schema** (Expected from Feature 004):
- Table: `user_league_configs`
- Columns: `user_id`, `league_id`, `league_name`, `platform`, `user_team_id`, `is_active`
- **Issue**: Feature 004 not yet implemented, table may not exist

### Root Cause Analysis

**Primary Issue**: Hardcoded example data in backend
- Backend always returns 1 example league (dashboard.py:527-535)
- No database query executed
- User's actual configured leagues are never fetched

**Secondary Issue**: Missing database table
- TODO comment indicates Feature 004 incomplete (line 523)
- `user_league_configs` table may not exist yet

**Tertiary Issue**: No user_id passed from frontend
- Frontend calls `fetchLeagues()` without user_id (team-dashboard/page.tsx:27)
- Backend parameter is optional (dashboard.py:505)

### Solution

**Immediate Fix (Feature 008 scope)**:
1. Query database for user's configured leagues
2. Return actual data instead of hardcoded example
3. Handle case when no leagues exist (return empty array)

**Implementation**:
```python
@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(
    response: Response,
    user_id: Optional[str] = Query(None)
) -> LeaguesResponse:
    _add_rate_limit_headers(response)

    # Query database (Feature 004 table)
    # If table doesn't exist, return empty leagues
    try:
        from src.services.league_config_service import get_user_leagues
        leagues = get_user_leagues(user_id) if user_id else []
    except (ImportError, Exception):
        # Feature 004 not implemented, return empty
        leagues = []

    return LeaguesResponse(leagues=leagues)
```

**Long-Term Fix (Feature 004)**:
- Implement `user_league_configs` table
- Create `league_config_service.py` with CRUD operations
- Add user authentication to get user_id automatically

**Decision**: Fix in Feature 008 by querying database (if exists) or returning empty array

**Rationale**:
1. **Addresses FR-016**: Show "no leagues configured" ONLY when none exist
2. **Fixes FR-017**: Don't show message when leagues exist but none selected
3. **Defensive**: Handles missing Feature 004 table gracefully
4. **Testable**: E2E tests can verify correct behavior (Scenario 4)

---

## Summary of Decisions

| # | Decision | Chosen Approach | Key Rationale |
|---|----------|----------------|---------------|
| 1 | Navigation Architecture | App Router Layout | Automatic on all pages, no re-render |
| 2 | League Selection State | Zustand + localStorage | Reactive, persistent, consistent with project |
| 3 | Responsive Navigation | React State + Tailwind | Full control, accessible, testable |
| 4 | League Activation API | Separate PUT endpoints | Clear intent, explicit validation |
| 5 | Page Guard | Component-Level Guard | Reusable, flexible, state-aware |
| 6 | Dashboard Bug | Query DB or empty array | Fix hardcoded data, handle missing table |

---

## Implementation Dependencies

1. **Zustand persist middleware**: Already available (zustand v4 includes persist)
2. **Tailwind transitions**: Already configured (tailwind.config.js)
3. **Database table**: `user_league_configs` (Feature 004 - may not exist yet)
4. **FastAPI router**: New `leagues.py` file needed

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Feature 004 table missing | High | Medium | Defensive coding: try/catch with empty fallback |
| localStorage hydration issues | Medium | Low | Use Zustand persist's built-in hydration check |
| Mobile drawer animation lag | Low | Low | Use transform (GPU-accelerated) vs. width |
| Navigation flicker on load | Low | Medium | Use CSS to hide until hydrated |

---

## Next Steps

1. ✅ Research complete (Phase 0)
2. ⏭️ Phase 1: Generate design artifacts (data-model.md, contracts/, quickstart.md)
3. ⏭️ Phase 2: Generate tasks.md with ordered implementation tasks

---

**Phase 0 Status**: ✅ COMPLETE

All 6 technical decisions documented with research findings, alternatives, and rationale. Ready for Phase 1 (design artifacts).
