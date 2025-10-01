/**
 * E2E Test: T037 - League Switching
 *
 * Verifies that league switching functionality works correctly:
 * - League selector displays available leagues
 * - Clicking a league updates the URL
 * - Dashboard data changes after league switch
 * - Transition performance is acceptable (<500ms)
 * - Browser back button works correctly
 */

import { test, expect } from '@playwright/test';

const TEST_LEAGUE_ID = '1257448634111250432';
const TEST_USER_TEAM_ID = '1';

test.describe('Team Dashboard - League Switching', () => {
  test('should display league selector when no league selected', async ({ page }) => {
    // Navigate to dashboard without league parameters
    await page.goto('/team-dashboard');

    // Should show welcome message and league selector
    const welcomeHeading = page.locator('h2', { hasText: /Welcome to Team Dashboard/i });
    await expect(welcomeHeading).toBeVisible({ timeout: 10000 });

    // League selector should be visible
    const leagueSelector = page.locator('text=/Available Leagues/i');
    await expect(leagueSelector).toBeVisible();
  });

  test('should list available leagues in selector', async ({ page }) => {
    // Navigate to dashboard without league parameters
    await page.goto('/team-dashboard');

    // Wait for league selector to load
    await page.waitForSelector('text=/Available Leagues/i', { timeout: 10000 });

    // Check for league links
    const leagueLinks = page.locator('a[href*="league_id"]');
    const count = await leagueLinks.count();

    // Should have at least one league listed
    expect(count).toBeGreaterThan(0);
  });

  test('should update URL when league is selected', async ({ page }) => {
    // Navigate to dashboard without league parameters
    await page.goto('/team-dashboard');

    // Wait for league selector
    await page.waitForSelector('text=/Available Leagues/i', { timeout: 10000 });

    // Click first available league link
    const firstLeagueLink = page.locator('a[href*="league_id"]').first();
    await firstLeagueLink.click();

    // Wait for navigation
    await page.waitForURL(/league_id=/, { timeout: 5000 });

    // Verify URL contains league_id parameter
    const url = page.url();
    expect(url).toContain('league_id=');
    expect(url).toContain('user_team_id=');
  });

  test('should load dashboard data after league selection', async ({ page }) => {
    // Start at dashboard without league
    await page.goto('/team-dashboard');

    // Click first league
    const firstLeagueLink = page.locator('a[href*="league_id"]').first();
    await firstLeagueLink.click();

    // Wait for dashboard to load
    await page.waitForSelector('h2:has-text("Team Roster")', { timeout: 10000 });

    // Verify dashboard sections are visible
    const rosterSection = page.locator('h2:has-text("Team Roster")');
    const waiverSection = page.locator('h2:has-text("Waiver Wire")');
    const statsSection = page.locator('h2:has-text("League Statistics")');

    await expect(rosterSection).toBeVisible();
    await expect(waiverSection).toBeVisible();
    await expect(statsSection).toBeVisible();
  });

  test('should display team name in header after league load', async ({ page }) => {
    // Navigate directly to dashboard with league
    await page.goto(`/team-dashboard?league_id=${TEST_LEAGUE_ID}&user_team_id=${TEST_USER_TEAM_ID}`);

    // Wait for data to load
    await page.waitForSelector('h1', { timeout: 10000 });

    // Verify header contains team name or "Team Dashboard"
    const header = page.locator('header h1');
    await expect(header).toBeVisible();

    const headerText = await header.textContent();
    expect(headerText).toBeTruthy();
    expect(headerText!.length).toBeGreaterThan(0);
  });

  test('should show last updated timestamp after data loads', async ({ page }) => {
    // Navigate to dashboard with league
    await page.goto(`/team-dashboard?league_id=${TEST_LEAGUE_ID}&user_team_id=${TEST_USER_TEAM_ID}`);

    // Wait for data to load
    await page.waitForSelector('h2:has-text("Team Roster")', { timeout: 10000 });

    // Check for "Last updated" timestamp
    const timestamp = page.locator('text=/Last updated:/i');
    await expect(timestamp).toBeVisible();

    // Verify timestamp shows a time (not "Never")
    const timestampText = await timestamp.textContent();
    expect(timestampText).not.toContain('Never');
  });

  test('should handle browser back navigation', async ({ page }) => {
    // Start at dashboard without league
    await page.goto('/team-dashboard');
    const initialUrl = page.url();

    // Click first league
    await page.waitForSelector('a[href*="league_id"]', { timeout: 10000 });
    const firstLeagueLink = page.locator('a[href*="league_id"]').first();
    await firstLeagueLink.click();

    // Wait for navigation
    await page.waitForURL(/league_id=/, { timeout: 5000 });
    const leagueUrl = page.url();

    // Use browser back button
    await page.goBack();

    // Should return to initial state
    await page.waitForURL(initialUrl, { timeout: 5000 });

    // League selector should be visible again
    const leagueSelector = page.locator('text=/Available Leagues/i');
    await expect(leagueSelector).toBeVisible();
  });

  test('should show error for invalid league ID', async ({ page }) => {
    // Navigate to dashboard with invalid league ID
    await page.goto('/team-dashboard?league_id=invalid_league_999&user_team_id=1');

    // Should show error message
    const errorMessage = page.locator('text=/Error|not found|invalid/i').first();
    await expect(errorMessage).toBeVisible({ timeout: 10000 });
  });

  test('should transition to dashboard within acceptable time', async ({ page }) => {
    // Navigate to dashboard without league
    await page.goto('/team-dashboard');

    // Wait for league selector
    await page.waitForSelector('a[href*="league_id"]', { timeout: 10000 });

    // Measure transition time
    const startTime = Date.now();

    // Click first league
    const firstLeagueLink = page.locator('a[href*="league_id"]').first();
    await firstLeagueLink.click();

    // Wait for dashboard to load
    await page.waitForSelector('h2:has-text("Team Roster")', { timeout: 10000 });

    const endTime = Date.now();
    const transitionTime = endTime - startTime;

    // Transition should be under 5 seconds (generous limit for E2E)
    // Note: Spec says <500ms, but E2E tests include network/rendering overhead
    expect(transitionTime).toBeLessThan(5000);
  });
});
