# Quickstart Guide: Navigation & League Management UI

**Feature**: 008-navigation-in-ui
**Created**: 2025-10-01
**Purpose**: End-to-end validation guide for Feature 008 implementation

---

## Overview

This quickstart provides step-by-step instructions to validate Feature 008 implementation against all functional requirements. Execute these scenarios after implementation is complete to ensure correct behavior.

---

## Prerequisites

**Backend**:
- FastAPI server running on `http://localhost:8002`
- Database with `user_league_configs` table populated (or defensive handling for missing table)
- New endpoints registered: `PUT /api/leagues/{id}/activate`, `PUT /api/leagues/{id}/deactivate`
- Fixed endpoint: `GET /api/dashboard/leagues` (queries database, not hardcoded)

**Frontend**:
- Next.js dev server running on `http://localhost:3002`
- Navigation component added to `layout.tsx`
- Zustand store with localStorage persistence configured
- Test user with multiple leagues configured (1 active, 1 inactive)

**Test Data**:
```sql
-- Insert test leagues (if not using Feature 004 auto-configuration)
INSERT INTO user_league_configs (user_id, league_id, league_name, platform, user_team_id, is_active, created_at, updated_at)
VALUES
  ('test_user', '1257448634111250432', 'Active League', 'sleeper', '1', 1, datetime('now'), datetime('now')),
  ('test_user', '9876543210', 'Inactive League', 'espn', '5', 0, datetime('now'), datetime('now'));
```

---

## Scenario 1: Navigation Displays on All Pages

**Requirement**: FR-001, FR-002, FR-019

**Steps**:
1. Open browser to `http://localhost:3002/`
2. Verify navigation bar appears at top of page
3. See links: "Dashboard", "Waiver Wire", "Leagues", "Settings" (if league selected) OR only "Leagues", "Settings" (if no league)
4. Navigate to `/leagues` → Verify navigation still visible
5. Navigate to `/settings` → Verify navigation still visible
6. Navigate to `/team-dashboard` → Verify navigation still visible

**Expected Result**:
✅ Navigation appears on ALL pages in same position
✅ Navigation styling consistent across pages (FR-019)

**Validation**:
```bash
# E2E test
npx playwright test tests/e2e/navigation.spec.ts -g "navigation is visible on all pages"
```

---

## Scenario 2: Current Page Highlighted in Navigation

**Requirement**: FR-003, FR-020

**Steps**:
1. Navigate to `http://localhost:3002/leagues`
2. Observe "Leagues" link in navigation
3. Verify "Leagues" has distinct styling (e.g., blue background, bold text)
4. Verify other links (Settings, Dashboard) have default styling
5. Click "Settings" link
6. Observe "Settings" now highlighted, "Leagues" no longer highlighted

**Expected Result**:
✅ Current page link has distinct visual styling
✅ Only ONE link is highlighted at a time
✅ Styling changes immediately on navigation

**Validation**:
```bash
# Component test
npm run test -- Navigation.test.tsx -t "highlights active link"
```

---

## Scenario 3: League-Dependent Link Visibility

**Requirement**: FR-006, FR-007, FR-009

**Steps**:

### 3a: No League Selected
1. Clear localStorage: Open DevTools → Application → localStorage → Clear
2. Refresh page
3. Observe navigation bar

**Expected Result**:
✅ "Leagues" link visible
✅ "Settings" link visible
✅ "Dashboard" link **hidden**
✅ "Waiver Wire" link **hidden**

### 3b: League Selected
4. Navigate to `/leagues`
5. Click "Active League" to select it
6. Observe URL changes to `/team-dashboard?league_id=1257448634111250432&user_team_id=1`
7. Observe navigation bar

**Expected Result**:
✅ "Dashboard" link now visible
✅ "Waiver Wire" link now visible
✅ "Leagues" link still visible
✅ "Settings" link still visible

**Validation**:
```bash
# E2E test
npx playwright test tests/e2e/navigation.spec.ts -g "league-dependent links"
```

---

## Scenario 4: Mobile Responsive Navigation

**Requirement**: FR-021, FR-022, FR-023, FR-024, NFR-004

**Steps**:

### 4a: Desktop (>768px)
1. Set browser width to 1280px (or use desktop viewport)
2. Navigate to `http://localhost:3002/`
3. Observe navigation bar

**Expected Result**:
✅ Full horizontal navigation visible
✅ All links displayed in a row
✅ No hamburger icon visible

### 4b: Mobile (≤768px)
4. Resize browser to 375px width (iPhone SE size)
5. Observe navigation bar

**Expected Result**:
✅ Horizontal navigation hidden
✅ Hamburger icon (three horizontal lines) visible in top-left or top-right

### 4c: Open Mobile Drawer
6. Click hamburger icon
7. Time the animation (use browser DevTools Performance tab)

**Expected Result**:
✅ Drawer slides in from right side
✅ Animation completes in <300ms (NFR-004)
✅ Background overlay appears (semi-transparent black)
✅ All applicable navigation links visible in drawer
✅ Close button (X) visible at top of drawer

### 4d: Close Mobile Drawer
8. Click close button (X)

**Expected Result**:
✅ Drawer slides out
✅ Animation completes in <300ms
✅ Background overlay fades out

### 4e: Close Drawer via Outside Click
9. Re-open drawer (click hamburger)
10. Click on background overlay (outside drawer)

**Expected Result**:
✅ Drawer closes

### 4f: Close Drawer via Escape Key
11. Re-open drawer
12. Press Escape key

**Expected Result**:
✅ Drawer closes

**Validation**:
```bash
# E2E tests
npx playwright test tests/e2e/navigation.spec.ts -g "mobile"
npx playwright test tests/e2e/navigation.spec.ts -g "drawer animation"
```

---

## Scenario 5: League Activation/Deactivation

**Requirement**: FR-010, FR-011, FR-012, FR-013, FR-014, NFR-002

**Steps**:

### 5a: View Inactive League
1. Navigate to `/leagues`
2. Observe list of configured leagues
3. Locate "Inactive League" (with `is_active=false`)

**Expected Result**:
✅ Inactive league displayed in leagues list
✅ Visual indicator showing it's inactive (e.g., gray background, "Inactive" badge)
✅ "Activate" button visible next to inactive league

### 5b: Activate Inactive League
4. Click "Activate" button for "Inactive League"
5. Observe API request in DevTools Network tab: `PUT /api/leagues/9876543210/activate`
6. Wait for response (should be <500ms per NFR-002)

**Expected Result**:
✅ Request completes in <500ms
✅ Response status 200
✅ Response body: `{"league_id": "9876543210", "is_active": true, ...}`
✅ UI updates immediately (optimistic update)
✅ "Activate" button changes to "Deactivate"
✅ Visual indicator changes to "Active"

### 5c: Verify Persistence
7. Refresh page (`Ctrl+R` or `Cmd+R`)
8. Observe "Inactive League" is now shown as active

**Expected Result**:
✅ League remains active after refresh (FR-013)

### 5d: Deactivate Active League
9. Click "Deactivate" button for "Inactive League" (now active)
10. Observe API request: `PUT /api/leagues/9876543210/deactivate`

**Expected Result**:
✅ Request completes in <500ms
✅ Response status 200
✅ Response body: `{"league_id": "9876543210", "is_active": false, ...}`
✅ UI updates immediately
✅ League shown as inactive again

### 5e: Business Rule - Last Active League
11. Attempt to deactivate "Active League" (the only remaining active league)

**Expected Result**:
✅ Request returns 400 error
✅ Error message: "Cannot deactivate last active league. Activate another league first."
✅ UI shows error message to user

**Validation**:
```bash
# Contract tests
pytest tests/contract/test_league_activation_api.py -v

# E2E tests
npx playwright test tests/e2e/league-activation.spec.ts
```

---

## Scenario 6: Dashboard League Display Fix

**Requirement**: FR-015, FR-016, FR-017, FR-018

**Steps**:

### 6a: User with Configured Leagues
1. Ensure test user has at least 1 league configured in database
2. Navigate to `/team-dashboard` (without URL params)
3. Observe league selector component

**Expected Result**:
✅ League selector displays list of configured leagues (FR-015)
✅ Both active and inactive leagues shown (FR-015)
✅ **NO** "no leagues configured" message (FR-017)

### 6b: User with No Configured Leagues
4. Clear all leagues for test user from database (or use different user_id)
```sql
DELETE FROM user_league_configs WHERE user_id = 'test_user_no_leagues';
```
5. Navigate to `/team-dashboard` as this user

**Expected Result**:
✅ "No leagues configured" message displayed (FR-016)
✅ Message only shown when database has 0 leagues (FR-016)

### 6c: API Returns Real Data
6. Open DevTools → Network tab
7. Navigate to `/team-dashboard`
8. Find `GET /api/dashboard/leagues` request
9. Inspect response body

**Expected Result**:
✅ Response contains actual leagues from database (FR-018)
✅ **NOT** hardcoded example league (FR-018)
✅ Response includes `total_count` and `active_count` fields

**Validation**:
```bash
# Contract tests
pytest tests/contract/test_dashboard_leagues_api.py -v

# Integration test
curl http://localhost:8002/api/dashboard/leagues?user_id=test_user | jq
```

---

## Scenario 7: Keyboard Navigation

**Requirement**: FR-004

**Steps**:
1. Navigate to `http://localhost:3002/`
2. Press Tab key repeatedly
3. Observe focus moving between navigation links
4. Verify each link has visible focus ring (e.g., blue outline)
5. When focus is on "Leagues" link, press Enter
6. Verify navigation to `/leagues` occurs

**Expected Result**:
✅ All navigation links are keyboard accessible
✅ Focus ring visible on focused link
✅ Enter key activates link (same as click)

**Validation**:
```bash
# Manual accessibility test
# OR use automated tool:
npx playwright test tests/e2e/navigation.spec.ts -g "keyboard"
```

---

## Scenario 8: League Selection State Persistence

**Requirement**: FR-013 (related to league selection, not just activation)

**Steps**:
1. Clear localStorage
2. Navigate to `/leagues`
3. Select "Active League"
4. Verify URL changes to `/team-dashboard?league_id=1257448634111250432&user_team_id=1`
5. Open DevTools → Application → localStorage
6. Verify `league-selection` key exists with value:
```json
{
  "state": {
    "selectedLeagueId": "1257448634111250432",
    "selectedUserTeamId": "1"
  }
}
```
7. Navigate to `/settings` (league-independent page)
8. Refresh page (`Ctrl+R`)
9. Navigate back to `/team-dashboard`

**Expected Result**:
✅ League selection persists across page navigation
✅ League selection persists across browser refresh
✅ Dashboard loads with previously selected league (no need to re-select)

**Validation**:
```javascript
// Check localStorage in DevTools console
JSON.parse(localStorage.getItem('league-selection'))
// Should show selected league
```

---

## Scenario 9: Page Access Guard (League-Dependent Pages)

**Requirement**: FR-008

**Steps**:
1. Clear localStorage (no league selected)
2. Directly navigate to `/team-dashboard?league_id=1257448634111250432&user_team_id=1`
3. Observe redirect behavior

**Expected Result** (Option A - Recommended):
✅ Page shows message: "Please select a league to continue."
✅ After 2 seconds, redirects to `/leagues?message=select_league`

**Expected Result** (Option B - Immediate redirect):
✅ Page immediately redirects to `/leagues`
✅ `/leagues` page shows message: "Please select a league to access the dashboard."

**Validation**:
```bash
# E2E test
npx playwright test tests/e2e/navigation.spec.ts -g "page access guard"
```

---

## Scenario 10: Performance Validation

**Requirements**: NFR-001, NFR-002, NFR-004

**Steps**:

### 10a: Link Click Response Time
1. Open DevTools → Performance tab
2. Start recording
3. Click a navigation link (e.g., "Leagues")
4. Stop recording when page loads
5. Measure time from click to navigation start

**Expected Result**:
✅ Link responds to click within 100ms (NFR-001)

### 10b: League Activation Response Time
6. Navigate to `/leagues`
7. Start Performance recording
8. Click "Activate" button
9. Stop recording when UI updates
10. Measure time from click to UI update

**Expected Result**:
✅ Activation completes within 500ms (NFR-002)
✅ Optimistic UI update happens immediately (<50ms)

### 10c: Mobile Drawer Animation Time
11. Resize browser to 375px width
12. Start Performance recording
13. Click hamburger icon
14. Stop recording when drawer is fully open
15. Measure animation duration

**Expected Result**:
✅ Drawer opens within 300ms (NFR-004)

**Validation**:
```bash
# Playwright performance test
npx playwright test tests/e2e/navigation.spec.ts -g "performance"
```

---

## Troubleshooting

### Issue 1: Navigation Not Visible
**Symptom**: No navigation bar appears on any page

**Check**:
1. `layout.tsx` includes `<Navigation />` component
2. Navigation component exported correctly
3. Browser console for React errors

**Fix**: Verify layout.tsx imports Navigation component

---

### Issue 2: League-Dependent Links Always Visible/Hidden
**Symptom**: Links don't change visibility based on league selection

**Check**:
1. Zustand store configured correctly (`leagueSelectionStore.ts`)
2. Navigation component subscribes to store (`useLeagueSelectionStore()`)
3. localStorage has correct data (check DevTools)

**Fix**: Verify store setup and subscription

---

### Issue 3: Activation API Returns 404
**Symptom**: `PUT /api/leagues/{id}/activate` returns 404 Not Found

**Check**:
1. New `leagues.py` router registered in `main.py`
2. Endpoint path correct: `/api/leagues/{league_id}/activate`
3. FastAPI server restarted after code changes

**Fix**: Register router: `app.include_router(leagues.router)`

---

### Issue 4: Dashboard Still Shows "No Leagues Configured"
**Symptom**: Despite having leagues in database, dashboard shows error message

**Check**:
1. `GET /api/dashboard/leagues` no longer returns hardcoded data
2. `user_league_configs` table exists and has data
3. Database connection successful (check logs)

**Fix**: Verify database query in `dashboard.py` endpoint

---

### Issue 5: Mobile Drawer Doesn't Open
**Symptom**: Clicking hamburger icon has no effect

**Check**:
1. `useState` hook managing drawer state
2. Click handler attached to hamburger button: `onClick={() => setIsDrawerOpen(true)}`
3. Conditional rendering: `{isDrawerOpen && <MobileNavDrawer />}`
4. Browser console for JavaScript errors

**Fix**: Verify state management and event handlers

---

## Success Criteria Checklist

After completing all scenarios, verify:

- [ ] Navigation displays on all pages (FR-001)
- [ ] Navigation includes all current pages (FR-002)
- [ ] Active page visually indicated (FR-003)
- [ ] Keyboard navigation works (FR-004)
- [ ] Links are clickable and navigate (FR-005)
- [ ] League-dependent links hidden when no selection (FR-006)
- [ ] League-dependent links visible when league selected (FR-007)
- [ ] Page access guard redirects without league (FR-008)
- [ ] League-independent links always visible (FR-009)
- [ ] Inactive leagues displayed in leagues list (FR-010)
- [ ] Users can activate inactive leagues (FR-011)
- [ ] Users can deactivate active leagues (FR-012)
- [ ] Activation status persists across sessions (FR-013)
- [ ] UI updates immediately after activation (FR-014)
- [ ] Dashboard displays all configured leagues (FR-015)
- [ ] "No leagues" message only when 0 leagues exist (FR-016)
- [ ] "No leagues" NOT shown when leagues exist (FR-017)
- [ ] Dashboard fetches from database, not hardcoded (FR-018)
- [ ] Navigation position consistent (FR-019)
- [ ] Active state styling distinct (FR-020)
- [ ] Hamburger menu on mobile ≤768px (FR-021)
- [ ] Drawer opens on hamburger click (FR-022)
- [ ] Full horizontal menu on desktop >768px (FR-023)
- [ ] Responsive breakpoints supported (FR-024)
- [ ] Link response <100ms (NFR-001)
- [ ] Activation <500ms (NFR-002)
- [ ] Responsive 320px-2560px (NFR-003)
- [ ] Drawer animation <300ms (NFR-004)

---

## Final Validation Commands

```bash
# Run all tests
npm run test                        # Component tests
pytest tests/contract/              # Contract tests (backend)
pytest tests/integration/           # Integration tests (backend)
npx playwright test                 # E2E tests (frontend)

# Check coverage
npm run test -- --coverage
pytest --cov=src tests/

# Lint and format
npm run lint
black src/
ruff check src/

# Build (verify no errors)
npm run build
```

---

**Quickstart Status**: ✅ Complete

Execute these scenarios to validate Feature 008 against all functional and non-functional requirements. All tests should pass before marking feature as implementation-complete.
