# Quickstart: Team Roster & League Stats Dashboard

**Feature**: 007-ui-ux-to
**Date**: 2025-10-01
**Estimated Time**: 15 minutes

## Prerequisites

- Backend server running (FastAPI on port 8002)
- Frontend dev server running (Next.js on port 3002)
- At least one configured league (Sleeper or ESPN) via Feature 004
- Feature 003 data loaded (player statistics in Parquet files)

---

## Step 1: Start Backend Server

```bash
cd /home/barricreed/dev/ffball2025
source .venv/bin/activate
python -m src.main
```

**Expected Output**:
```
INFO:     Uvicorn running on http://0.0.0.0:8002 (Press CTRL+C to quit)
```

**Verification**:
```bash
curl http://localhost:8002/health
# Should return: {"status": "healthy"}
```

---

## Step 2: Start Frontend Dev Server

```bash
cd /home/barricreed/dev/ffball2025/frontend
npm run dev
```

**Expected Output**:
```
  ▲ Next.js 14.x.x
  - Local:        http://localhost:3002
  - Ready in 2.5s
```

---

## Step 3: Configure Test League

### Option A: Use Existing League (if available)

Check if you have leagues configured:
```bash
curl http://localhost:8002/api/v1/leagues?user_id=test_user
```

If leagues exist, note the `league_id` and `user_team_id`.

### Option B: Add New League (Sleeper)

```bash
curl -X POST http://localhost:8002/api/v1/leagues \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test_user",
    "platform": "sleeper",
    "league_id": "YOUR_SLEEPER_LEAGUE_ID",
    "credentials": {
      "user_id": "YOUR_SLEEPER_USER_ID"
    }
  }'
```

**Find Your Sleeper League ID**:
1. Go to https://sleeper.com/leagues/nfl
2. Click your league
3. URL will be: `https://sleeper.com/leagues/nfl/{LEAGUE_ID}`

---

## Step 4: Navigate to Team Dashboard

Open browser and go to:
```
http://localhost:3002/team-dashboard
```

**Expected Behavior**:
- Page loads within 2 seconds
- League selector dropdown appears at top
- Loading states shown while fetching data

---

## Step 5: Verify Roster Display

### Check Roster Sections

**Starters Section**:
- [ ] Displays position-labeled slots (QB, RB, WR, TE, FLEX, K, DEF)
- [ ] Shows player names, teams, positions
- [ ] Displays fantasy points and projected points
- [ ] Shows current season stats (passing/rushing/receiving yards, TDs)

**Bench Section**:
- [ ] Displays all bench players
- [ ] Shows "BN" position label
- [ ] Player cards have same info as starters

**IR Section** (if league supports):
- [ ] IR section visible for leagues with IR slots
- [ ] IR section hidden for leagues without IR slots
- [ ] Shows "IR" position label
- [ ] Displays injured players with injury status badge

**Manual Test**:
1. Select a league with IR slots → IR section appears
2. Select a league without IR slots → IR section disappears

---

## Step 6: Test Waiver Wire Filtering and Sorting

### Filter by Position
1. Click "Position" filter dropdown
2. Select "QB" only
3. **Expected**: Waiver wire shows only quarterbacks

### Filter by Team
1. Click "Team" filter dropdown
2. Select "BUF" (Buffalo Bills)
3. **Expected**: Waiver wire shows only Bills players

### Search by Name
1. Type "Allen" in search box
2. **Expected**: Results filter to players with "Allen" in name
3. Clear search
4. **Expected**: All players return

### Multi-Column Sort
1. Click "Fantasy Points" column header
2. **Expected**: Players sorted by points (descending)
3. Shift+click "Projected Points" column header
4. **Expected**: Secondary sort applied (multi-column)

### Pagination
1. Scroll to bottom of waiver wire
2. **Expected**: Virtual scrolling loads more players smoothly
3. No janky rendering or layout shifts

**Performance Check**:
- Filter/sort operations complete in < 100ms (no noticeable lag)
- Scrolling through 500 players is smooth (60fps)

---

## Step 7: Check League Stats Comprehensiveness

### Standings
- [ ] Table shows all teams ranked by record
- [ ] Columns: Rank, Team Name, W-L-T, Points For, Points Against
- [ ] Sorted by wins (then points for as tiebreaker)

### Weekly Leaders
- [ ] Top scoring team this week (name + points)
- [ ] Top scoring player this week (name + position + points)
- [ ] Most transactions this week (team name + count)

### Season Leaders
- [ ] Highest total points (team + total)
- [ ] Most wins (team + wins)
- [ ] Most transactions (team + count)

### Playoff Picture
- [ ] Teams currently in playoff spots highlighted
- [ ] Wins needed for playoff spot shown
- [ ] Clinched teams marked (if applicable)
- [ ] Eliminated teams marked (if applicable)

### Head-to-Head Records
- [ ] Matrix or list of all team matchups
- [ ] Shows W-L-T record for each pairing

**Manual Test**:
1. Compare standings to actual league on Sleeper/ESPN
2. Verify numbers match

---

## Step 8: Test League Switching and Auto-Refresh

### League Switching
1. Open league selector dropdown (top of page)
2. Select a different league
3. **Expected**:
   - Entire page updates (roster, waiver wire, stats)
   - URL updates with new `league_id` query param
   - Loading states shown during fetch
   - Transition completes in < 500ms

4. Use browser back button
5. **Expected**: Returns to previous league (URL sync works)

### Auto-Refresh
1. Note the "Last updated" timestamp (bottom of page)
2. Wait 5 minutes
3. **Expected**:
   - "Last updated" timestamp changes
   - Data refreshes automatically
   - No UI flicker or scroll position change

**Manual Test (accelerated)**:
1. Modify auto-refresh interval to 10 seconds (for testing)
2. Add a player to your team via Sleeper/ESPN app
3. Wait 10 seconds
4. **Expected**: New player appears in roster automatically

### Tab Visibility Handling
1. Switch to different browser tab
2. Wait 5 minutes
3. Switch back to dashboard tab
4. **Expected**:
   - Data refetches immediately (window focus refetch)
   - Fresh data loaded
   - No stale information shown

---

## Acceptance Criteria Validation

**From Feature Spec**:

1. ✅ **Roster Organization**: Starters, bench, IR clearly separated
2. ✅ **Player Information**: Names, positions, teams, stats displayed
3. ✅ **Waiver Wire**: Available players with key stats shown
4. ✅ **Comprehensive Stats**: Standings, leaders, playoff, H2H all present
5. ✅ **Multi-League Support**: Dropdown selector switches views
6. ✅ **IR Conditional**: IR section shown/hidden based on league settings
7. ✅ **Auto-Refresh**: Data updates every 5 minutes

---

## Troubleshooting

### Issue: Roster shows "No data found"
**Fix**: Ensure Feature 004 has league snapshots for your league
```bash
# Check for league snapshots
ls data/leagues/sleeper/YOUR_LEAGUE_ID/
# Should see files like: 2025-10-01.parquet
```

### Issue: Waiver wire is empty
**Fix**: Ensure Feature 003 has player stats for current week
```bash
# Check for player stats
ls data/historical/season=2025/week=04/
# Should see: stats.parquet
```

### Issue: League stats show zeros
**Fix**: Check that league has played games
```bash
# Verify league has matchup data
python -c "
from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter
adapter = SleeperLeagueAdapter()
snapshot = adapter.fetch_snapshot('YOUR_LEAGUE_ID', week=4)
print(f'Teams: {len(snapshot.teams)}, Matchups: {len(snapshot.matchups)}')
"
```

### Issue: Auto-refresh not working
**Fix**: Check React Query devtools (browser extension)
- Open devtools → React Query tab
- Verify `refetchInterval` is set to 300000ms (5 minutes)
- Check query status (should be "success" not "paused")

---

## Performance Validation

Run these checks to ensure feature meets performance targets:

### Page Load Speed
```bash
# Using Lighthouse CLI
npm install -g lighthouse
lighthouse http://localhost:3002/team-dashboard --view
```

**Target**: Performance score > 90, LCP < 2s

### Data Refresh Speed
```bash
# Using curl to measure backend response time
time curl "http://localhost:8002/api/dashboard/roster?league_id=XXX&user_team_id=YYY"
```

**Target**: < 500ms

### Filter/Sort Speed
1. Open browser devtools → Performance tab
2. Click "Record"
3. Apply position filter
4. Stop recording
5. **Target**: Filter operation < 100ms

---

## Cleanup

When done testing:
1. Stop frontend dev server (Ctrl+C)
2. Stop backend server (Ctrl+C)

---

## Next Steps

After quickstart validation:
1. Run full test suite: `pytest tests/contract/ tests/integration/`
2. Run E2E tests: `npx playwright test`
3. Review performance metrics
4. Address any failures or performance issues

---

**Quickstart Complete** ✅

Estimated completion time: ~15 minutes for manual validation
