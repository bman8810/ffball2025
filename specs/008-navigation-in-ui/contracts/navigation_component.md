# Component Contract: Navigation

**Feature**: 008-navigation-in-ui
**Component**: `Navigation.tsx`
**Type**: Frontend React Component
**Created**: 2025-10-01
**Status**: Contract Definition (TDD RED Phase)

---

## Overview

This contract defines the behavior of the `Navigation` component, which provides global application navigation with responsive mobile support and league-dependent link visibility.

---

## Component Specification

### Props

**Type**: None (no props required)

The Navigation component is self-contained and manages its own state through Zustand stores.

### Rendering Behavior

**Desktop (> 768px)**:
- Displays full horizontal navigation bar
- All applicable links visible in a row
- Active page link highlighted
- No hamburger icon

**Mobile (≤ 768px)**:
- Displays hamburger icon in header
- Navigation links hidden until drawer opened
- Drawer opens as overlay on click
- Close button visible in drawer

**League-Dependent Links**:
- **Hidden** when `selectedLeagueId === null`
- **Visible** when `selectedLeagueId !== null`

**League-Independent Links**:
- Always visible regardless of league selection

---

## State Management

### Internal State (useState)

```typescript
const [isDrawerOpen, setIsDrawerOpen] = useState<boolean>(false);
```

### External State (Zustand)

```typescript
const { selectedLeagueId } = useLeagueSelectionStore();
```

### Computed Values

```typescript
const visibleLinks = NAVIGATION_LINKS.filter(link =>
  !link.isLeagueDependent || selectedLeagueId !== null
);
```

---

## User Interactions

### Desktop Navigation

**Click Link**:
```
GIVEN user is on desktop viewport (>768px)
WHEN user clicks a navigation link
THEN browser navigates to link href
AND clicked link becomes active (highlighted)
AND page content updates
```

**Keyboard Navigation**:
```
GIVEN user is on desktop viewport
WHEN user presses Tab key
THEN focus moves to next navigation link
AND focused link has visible focus ring
AND pressing Enter activates the link
```

### Mobile Navigation

**Open Drawer**:
```
GIVEN user is on mobile viewport (≤768px)
AND drawer is closed
WHEN user clicks hamburger icon
THEN drawer opens from right side
AND drawer animates in within 300ms (NFR-004)
AND background overlay appears (semi-transparent black)
AND page scrolling is disabled
```

**Close Drawer (Close Button)**:
```
GIVEN drawer is open
WHEN user clicks close button (X icon)
THEN drawer animates out within 300ms
AND background overlay fades out
AND page scrolling is re-enabled
```

**Close Drawer (Outside Click)**:
```
GIVEN drawer is open
WHEN user clicks background overlay
THEN drawer closes (same as close button)
```

**Close Drawer (Escape Key)**:
```
GIVEN drawer is open
WHEN user presses Escape key
THEN drawer closes
```

**Navigate via Drawer Link**:
```
GIVEN drawer is open
WHEN user clicks a navigation link in drawer
THEN browser navigates to link href
AND drawer closes automatically
```

### League Selection Changes

**League Selected**:
```
GIVEN no league is currently selected
AND league-dependent links are hidden
WHEN user selects a league (updates Zustand store)
THEN navigation re-renders
AND league-dependent links become visible
```

**League Cleared**:
```
GIVEN a league is currently selected
AND league-dependent links are visible
WHEN user clears league selection
THEN navigation re-renders
AND league-dependent links become hidden
```

---

## Component Contract Tests (React Testing Library)

**Test File**: `frontend/tests/unit/Navigation.test.tsx`

### Test Cases

#### Test 1: Renders Desktop Navigation
```typescript
test('renders desktop navigation on large viewport', () => {
  // Mock viewport width >768px
  mockViewport(1024);

  render(<Navigation />);

  // Desktop nav should be visible
  expect(screen.getByRole('navigation')).toBeInTheDocument();

  // Hamburger icon should not be visible
  expect(screen.queryByLabelText('Open navigation menu')).not.toBeInTheDocument();

  // All links should be visible (assuming league selected)
  expect(screen.getByText('Dashboard')).toBeVisible();
  expect(screen.getByText('Waiver Wire')).toBeVisible();
  expect(screen.getByText('Leagues')).toBeVisible();
  expect(screen.getByText('Settings')).toBeVisible();
});
```

#### Test 2: Renders Mobile Hamburger
```typescript
test('renders hamburger icon on mobile viewport', () => {
  mockViewport(375); // Mobile width

  render(<Navigation />);

  // Hamburger icon should be visible
  expect(screen.getByLabelText('Open navigation menu')).toBeInTheDocument();

  // Desktop nav should be hidden (CSS class hidden md:flex)
  const desktopNav = screen.getByRole('navigation');
  expect(desktopNav).toHaveClass('hidden', 'md:flex');
});
```

#### Test 3: Opens Mobile Drawer on Click
```typescript
test('opens drawer when hamburger icon is clicked', () => {
  mockViewport(375);

  render(<Navigation />);

  const hamburger = screen.getByLabelText('Open navigation menu');

  // Drawer should not be visible initially
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

  // Click hamburger
  fireEvent.click(hamburger);

  // Drawer should appear
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  expect(screen.getByText('Dashboard')).toBeVisible();
});
```

#### Test 4: Closes Drawer on Close Button Click
```typescript
test('closes drawer when close button is clicked', () => {
  mockViewport(375);

  render(<Navigation />);

  // Open drawer
  fireEvent.click(screen.getByLabelText('Open navigation menu'));

  // Drawer is open
  expect(screen.getByRole('dialog')).toBeInTheDocument();

  // Click close button
  const closeButton = screen.getByLabelText('Close navigation menu');
  fireEvent.click(closeButton);

  // Drawer should close
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
```

#### Test 5: Closes Drawer on Escape Key
```typescript
test('closes drawer when Escape key is pressed', () => {
  mockViewport(375);

  render(<Navigation />);

  // Open drawer
  fireEvent.click(screen.getByLabelText('Open navigation menu'));
  expect(screen.getByRole('dialog')).toBeInTheDocument();

  // Press Escape
  fireEvent.keyDown(window, { key: 'Escape', code: 'Escape' });

  // Drawer should close
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
```

#### Test 6: Hides League-Dependent Links When No League Selected
```typescript
test('hides league-dependent links when no league is selected', () => {
  // Mock Zustand store with no league selected
  mockLeagueSelection(null);

  render(<Navigation />);

  // League-independent links should be visible
  expect(screen.getByText('Leagues')).toBeInTheDocument();
  expect(screen.getByText('Settings')).toBeInTheDocument();

  // League-dependent links should NOT be visible
  expect(screen.queryByText('Dashboard')).not.toBeInTheDocument();
  expect(screen.queryByText('Waiver Wire')).not.toBeInTheDocument();
});
```

#### Test 7: Shows League-Dependent Links When League Selected
```typescript
test('shows league-dependent links when league is selected', () => {
  // Mock Zustand store with league selected
  mockLeagueSelection('1257448634111250432');

  render(<Navigation />);

  // All links should be visible
  expect(screen.getByText('Dashboard')).toBeInTheDocument();
  expect(screen.getByText('Waiver Wire')).toBeInTheDocument();
  expect(screen.getByText('Leagues')).toBeInTheDocument();
  expect(screen.getByText('Settings')).toBeInTheDocument();
});
```

#### Test 8: Highlights Active Link
```typescript
test('highlights active link based on current pathname', () => {
  // Mock usePathname to return '/team-dashboard'
  mockPathname('/team-dashboard');

  render(<Navigation />);

  // Dashboard link should have active styling
  const dashboardLink = screen.getByText('Dashboard').closest('a');
  expect(dashboardLink).toHaveClass('active'); // or bg-blue-700, depending on implementation
});
```

#### Test 9: Navigates on Link Click
```typescript
test('navigates to correct page when link is clicked', () => {
  const mockPush = jest.fn();
  jest.spyOn(require('next/navigation'), 'useRouter').mockReturnValue({ push: mockPush });

  render(<Navigation />);

  // Click Leagues link
  const leaguesLink = screen.getByText('Leagues');
  fireEvent.click(leaguesLink);

  // Should navigate to /leagues (or use Link component, no mock needed)
  expect(mockPush).toHaveBeenCalledWith('/leagues');
  // OR if using Link: verify href attribute
});
```

#### Test 10: Closes Drawer After Link Click
```typescript
test('closes drawer after clicking a link', () => {
  mockViewport(375);

  render(<Navigation />);

  // Open drawer
  fireEvent.click(screen.getByLabelText('Open navigation menu'));
  expect(screen.getByRole('dialog')).toBeInTheDocument();

  // Click a link
  fireEvent.click(screen.getByText('Leagues'));

  // Drawer should close
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});
```

---

## E2E Contract Tests (Playwright)

**Test File**: `frontend/tests/e2e/navigation.spec.ts`

### Test Cases

#### Test 1: Desktop Navigation Visible on All Pages
```typescript
test('navigation is visible on all pages (desktop)', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });

  // Visit multiple pages
  const pages = ['/', '/team-dashboard', '/leagues', '/settings'];

  for (const path of pages) {
    await page.goto(path);
    await expect(page.locator('nav')).toBeVisible();
    await expect(page.locator('a:has-text("Leagues")')).toBeVisible();
  }
});
```

#### Test 2: Mobile Hamburger Opens Drawer
```typescript
test('hamburger icon opens navigation drawer (mobile)', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });

  await page.goto('/');

  // Drawer should not be visible initially
  await expect(page.locator('[role="dialog"]')).not.toBeVisible();

  // Click hamburger
  await page.click('[aria-label="Open navigation menu"]');

  // Drawer should appear
  await expect(page.locator('[role="dialog"]')).toBeVisible();
});
```

#### Test 3: Navigation Links Work
```typescript
test('clicking navigation link navigates to correct page', async ({ page }) => {
  await page.goto('/');

  // Click Leagues link
  await page.click('a:has-text("Leagues")');

  // Should navigate to /leagues
  await expect(page).toHaveURL(/\\/leagues/);
});
```

#### Test 4: League-Dependent Links Hidden Without Selection
```typescript
test('league-dependent links are hidden when no league selected', async ({ page }) => {
  // Clear localStorage to ensure no league selected
  await page.goto('/');
  await page.evaluate(() => localStorage.clear());
  await page.reload();

  // League-independent links visible
  await expect(page.locator('a:has-text("Leagues")')).toBeVisible();
  await expect(page.locator('a:has-text("Settings")')).toBeVisible();

  // League-dependent links hidden
  await expect(page.locator('a:has-text("Dashboard")')).not.toBeVisible();
  await expect(page.locator('a:has-text("Waiver Wire")')).not.toBeVisible();
});
```

#### Test 5: League-Dependent Links Appear After Selection
```typescript
test('league-dependent links appear after selecting league', async ({ page }) => {
  await page.goto('/');

  // Initially hidden
  await expect(page.locator('a:has-text("Dashboard")')).not.toBeVisible();

  // Select league (mock via localStorage)
  await page.evaluate(() => {
    localStorage.setItem('league-selection', JSON.stringify({
      state: {
        selectedLeagueId: '1257448634111250432',
        selectedUserTeamId: '1'
      }
    }));
  });
  await page.reload();

  // Now visible
  await expect(page.locator('a:has-text("Dashboard")')).toBeVisible();
  await expect(page.locator('a:has-text("Waiver Wire")')).toBeVisible();
});
```

#### Test 6: Drawer Animation Performance
```typescript
test('drawer opens within 300ms (NFR-004)', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto('/');

  const startTime = Date.now();

  // Click hamburger
  await page.click('[aria-label="Open navigation menu"]');

  // Wait for drawer to be visible
  await page.locator('[role="dialog"]').waitFor({ state: 'visible' });

  const endTime = Date.now();
  const duration = endTime - startTime;

  // Should open in < 300ms
  expect(duration).toBeLessThan(300);
});
```

---

## Accessibility Requirements

**ARIA Labels**:
- Hamburger icon: `aria-label="Open navigation menu"`
- Close button: `aria-label="Close navigation menu"`
- Drawer: `role="dialog"` and `aria-modal="true"`

**Keyboard Navigation**:
- All links focusable via Tab key (FR-004)
- Active link has `:focus-visible` ring
- Escape key closes drawer

**Screen Reader Support**:
- Navigation wrapped in `<nav>` landmark
- Link text is descriptive (no "click here")
- Active link indicated with `aria-current="page"`

---

## Styling Requirements

**Tailwind Classes**:
- Desktop nav: `hidden md:flex`
- Mobile hamburger: `flex md:hidden`
- Drawer overlay: `fixed inset-0 bg-black bg-opacity-50 z-50`
- Drawer container: `fixed right-0 top-0 h-full w-64 bg-white shadow-xl transform transition-transform duration-300`
- Active link: `bg-blue-700 text-white` (example)

**Responsive Breakpoints** (FR-024):
- `sm`: 640px
- `md`: 768px (hamburger cutoff)
- `lg`: 1024px
- `xl`: 1280px
- `2xl`: 1536px

---

## Performance Requirements

| Metric | Target | Requirement |
|--------|--------|-------------|
| Link Click Response | < 100ms | NFR-001 |
| Drawer Open Animation | < 300ms | NFR-004 |
| Component Re-render | < 50ms | League selection change |

---

## Component Structure (Pseudocode)

```tsx
export function Navigation() {
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const { selectedLeagueId } = useLeagueSelectionStore();
  const pathname = usePathname();

  const visibleLinks = NAVIGATION_LINKS.filter(
    link => !link.isLeagueDependent || selectedLeagueId !== null
  );

  const handleLinkClick = () => {
    if (isDrawerOpen) setIsDrawerOpen(false);
  };

  return (
    <>
      {/* Desktop Navigation */}
      <nav className="hidden md:flex items-center space-x-4">
        {visibleLinks.map(link => (
          <NavLink
            key={link.href}
            href={link.href}
            isActive={pathname === link.href}
          >
            {link.label}
          </NavLink>
        ))}
      </nav>

      {/* Mobile Hamburger */}
      <button
        className="flex md:hidden"
        onClick={() => setIsDrawerOpen(true)}
        aria-label="Open navigation menu"
      >
        <HamburgerIcon />
      </button>

      {/* Mobile Drawer */}
      {isDrawerOpen && (
        <MobileNavDrawer
          links={visibleLinks}
          onClose={() => setIsDrawerOpen(false)}
          onLinkClick={handleLinkClick}
        />
      )}
    </>
  );
}
```

---

## Related Requirements

- **FR-001**: System MUST display a navigation component on all application pages
- **FR-002**: Navigation MUST show links to all current pages and automatically include any future pages
- **FR-003**: Navigation MUST visually indicate the current active page
- **FR-004**: Navigation MUST be accessible via keyboard (tab navigation)
- **FR-005**: Navigation links MUST be clickable and navigate to the corresponding page
- **FR-006**: Navigation MUST hide league-dependent links when no league is selected
- **FR-007**: Navigation MUST show league-dependent links when a league is selected
- **FR-021**: Navigation MUST collapse to a hamburger menu on viewports ≤768px
- **FR-022**: Hamburger menu MUST open navigation as an overlay/drawer when activated
- **FR-023**: Navigation MUST display full horizontal menu on viewports >768px
- **NFR-001**: Navigation links MUST respond to clicks within 100ms
- **NFR-004**: Mobile navigation drawer MUST open/close with animation completing within 300ms

---

**Contract Status**: ✅ Defined, ⏳ Awaiting Implementation (TDD RED Phase)
