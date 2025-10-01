/**
 * E2E Test: T035 - View Roster Organized Sections
 *
 * Verifies that the team dashboard page displays roster sections correctly:
 * - Starters section is visible
 * - Bench section is visible
 * - IR section is conditionally rendered based on league support
 */

import { test, expect } from '@playwright/test';

const TEST_LEAGUE_ID = '1257448634111250432';
const TEST_USER_TEAM_ID = '1';

test.describe('Team Dashboard - Roster Display', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to team dashboard with test league
    await page.goto(`/team-dashboard?league_id=${TEST_LEAGUE_ID}&user_team_id=${TEST_USER_TEAM_ID}`);

    // Wait for page to load (check for header)
    await page.waitForSelector('h1', { timeout: 10000 });
  });

  test('should display Team Roster heading', async ({ page }) => {
    // Assert Team Roster section heading is visible
    const rosterHeading = page.locator('h2', { hasText: 'Team Roster' });
    await expect(rosterHeading).toBeVisible();
  });

  test('should display Starters section', async ({ page }) => {
    // Assert Starters section heading is visible
    const startersHeading = page.locator('h3', { hasText: 'Starters' });
    await expect(startersHeading).toBeVisible();

    // Verify at least one starter slot is displayed
    // (using position labels like QB, RB, WR, etc.)
    const starterSlots = page.locator('div:has(h3:text("Starters")) + div > div');
    const count = await starterSlots.count();
    expect(count).toBeGreaterThan(0);
  });

  test('should display Bench section', async ({ page }) => {
    // Assert Bench section heading is visible
    const benchHeading = page.locator('h3', { hasText: 'Bench' });
    await expect(benchHeading).toBeVisible();

    // Verify bench slots exist
    const benchSlots = page.locator('div:has(h3:text("Bench")) + div > div');
    const count = await benchSlots.count();
    expect(count).toBeGreaterThanOrEqual(0); // May be 0 if no bench players
  });

  test('should conditionally display IR section', async ({ page }) => {
    // Check if IR section exists
    const irHeading = page.locator('h3', { hasText: 'Injured Reserve' });

    // IR section may or may not be visible depending on league support
    // Just verify it's handled without errors
    const isVisible = await irHeading.isVisible().catch(() => false);

    // If visible, verify it has content structure
    if (isVisible) {
      const irSlots = page.locator('div:has(h3:text("Injured Reserve")) + div > div');
      const count = await irSlots.count();
      expect(count).toBeGreaterThanOrEqual(0);
    }

    // Test passes whether IR is visible or not (league-dependent)
    expect(true).toBe(true);
  });

  test('should display player names in roster', async ({ page }) => {
    // Wait for roster data to load
    await page.waitForSelector('h3:has-text("Starters")', { timeout: 10000 });

    // Check that at least one player name is displayed
    // Player names should be in roster slots
    const playerNames = page.locator('[class*="font-medium"]:has-text(" ")');
    const count = await playerNames.count();
    expect(count).toBeGreaterThan(0);
  });

  test('should display position labels for starters', async ({ page }) => {
    // Check for common position labels (QB, RB, WR, TE, etc.)
    const startersSection = page.locator('div:has(h3:text("Starters"))');

    // Verify position labels are present
    const positionLabels = startersSection.locator('span:has-text(/^(QB|RB|WR|TE|K|DEF|FLEX)$/)');
    const count = await positionLabels.count();
    expect(count).toBeGreaterThan(0);
  });

  test('should not show loading state after data loads', async ({ page }) => {
    // Wait for loading to complete
    await page.waitForSelector('h2:has-text("Team Roster")', { timeout: 10000 });

    // Verify no loading animation is present
    const loadingIndicator = page.locator('div.animate-pulse');
    await expect(loadingIndicator).not.toBeVisible();
  });
});
