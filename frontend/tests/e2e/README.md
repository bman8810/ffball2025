# E2E Tests with Playwright

## System Requirements

Playwright requires system dependencies to run Chromium browser in WSL2/Linux environments.

### Installation

**You need to install system dependencies manually:**

```bash
# Option 1: Use Playwright installer (recommended)
sudo npx playwright install-deps

# Option 2: Install specific packages with apt
sudo apt-get install libnspr4 libnss3 libasound2t64
```

**Note**: These commands require sudo privileges. Run them in your terminal with your password.

## Running Tests

Once dependencies are installed:

```bash
cd frontend

# Run all E2E tests (headless)
npm run test:e2e

# Run with visible browser (requires X11/GUI)
npm run test:e2e:headed

# Interactive UI mode
npm run test:e2e:ui

# Debug mode with inspector
npm run test:e2e:debug
```

## Prerequisites

Before running E2E tests, ensure:

1. **Backend is running**: `http://localhost:8002`
   ```bash
   cd /home/barricreed/dev/ffball2025
   source .venv/bin/activate
   python -m src.main
   ```

2. **Frontend dev server**: Will auto-start on `http://localhost:3002`
   - Playwright config handles this automatically

3. **Test data available**: Test league ID `1257448634111250432` must have data

## Test Coverage

### dashboard.spec.ts (7 tests)
- Team Roster heading display
- Starters section visibility
- Bench section visibility
- IR section conditional rendering
- Player names in roster
- Position labels for starters
- Loading state verification

### waiver-wire.spec.ts (7 tests)
- Waiver Wire section display
- Player list display
- Player stats (fantasy points)
- Top 10 player limit
- Player positions
- Roster exclusion logic
- Empty state handling

### league-switching.spec.ts (9 tests)
- League selector display
- Available leagues listing
- URL updates on selection
- Dashboard data loading
- Team name display
- Last updated timestamp
- Browser back navigation
- Invalid league error handling
- Transition performance (<5s)

## Total: 23 E2E Tests

## Known Issues

### Test Timeouts
**Status**: E2E tests are currently experiencing timeout issues (>3 minutes to complete)
**Cause**: Tests are waiting for page elements that may not be appearing due to:
- Frontend dev server taking time to start
- API calls taking longer than expected
- Page load/render timing issues

**Potential Fixes**:
1. Increase timeout values in `playwright.config.ts` and test files
2. Add explicit waits for API responses before checking UI elements
3. Run tests individually with `npx playwright test dashboard.spec.ts`
4. Use `--headed` mode to visually debug: `npm run test:e2e:headed`

**Workaround**: The backend integration tests (27 tests) provide comprehensive coverage. E2E tests are supplementary.

## Troubleshooting

### "Missing dependencies to run browsers"
**Cause**: System libraries not installed
**Fix**: Run `sudo npx playwright install-deps` (requires password)
**Status**: ✅ FIXED - Dependencies installed

### "Error: connect ECONNREFUSED 127.0.0.1:3002"
**Cause**: Frontend dev server not running
**Fix**: Ensure `npm run dev` starts successfully, check port 3002 is available

### "Error: connect ECONNREFUSED 127.0.0.1:8002"
**Cause**: Backend API not running
**Fix**: Start backend with `python -m src.main` from project root

### Tests timing out
**Cause**: Slow data fetching or backend not responding
**Fix**: Check backend logs, ensure test league data exists

## CI/CD Considerations

For automated testing in CI/CD pipelines:

```yaml
# GitHub Actions example
- name: Install Playwright dependencies
  run: npx playwright install --with-deps

- name: Run E2E tests
  run: npm run test:e2e
```

## WSL2 Specifics

If running in WSL2 without a display:
- Tests will run in headless mode by default
- `test:e2e:headed` will fail without X11 server
- Use `test:e2e` for CI/CD or headless environments
