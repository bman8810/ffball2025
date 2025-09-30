# Quickstart Validation: Fantasy Football Recommendation Application

**Feature**: 005-find-an-application
**Purpose**: End-to-end validation of recommendation system
**Estimated Time**: 15-20 minutes

---

## Prerequisites

- [x] Feature 003 complete (Sleeper player stats available in `data/historical/`)
- [x] Feature 004 complete (Sleeper/ESPN league clients functional)
- [x] Backend running on `http://localhost:8000`
- [x] Frontend running on `http://localhost:3000`
- [x] Valid Sleeper user_id or ESPN credentials (SWID + ESPN_S2)

---

## Step 1: Verify Backend Health

**Test**: Backend API is running and healthy

```bash
# Check backend health endpoint
curl http://localhost:8000/health

# Expected response:
{
  "status": "healthy",
  "version": "0.1.0",
  "features": {
    "feature_003": "complete",
    "feature_004": "complete",
    "feature_005": "active"
  }
}
```

**Validation**:
- ✅ Status code 200
- ✅ status: "healthy"
- ✅ feature_005: "active"

---

## Step 2: Add Sleeper League Configuration

**Test**: Configure a Sleeper league with valid credentials

```bash
# Replace with your actual Sleeper user_id and league_id
curl -X POST http://localhost:8000/api/v1/leagues \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "sleeper",
    "league_id": "YOUR_SLEEPER_LEAGUE_ID",
    "credentials": {
      "user_id": "YOUR_SLEEPER_USER_ID"
    },
    "notification_enabled": false
  }'

# Expected response (201 Created):
{
  "id": "config_abc123",
  "user_id": "session_xyz",
  "platform": "sleeper",
  "league_id": "YOUR_SLEEPER_LEAGUE_ID",
  "league_name": "My Sleeper League",
  "active": true,
  "notification_enabled": false,
  "created_at": "2025-09-30T14:00:00Z",
  "updated_at": "2025-09-30T14:00:00Z"
}
```

**Validation**:
- ✅ Status code 201
- ✅ league_name populated (fetched from Sleeper API)
- ✅ active: true
- ✅ Config ID returned (save for later steps)

**How to Get Sleeper Credentials**:
1. Go to https://sleeper.com/leagues
2. Click your profile → "View Profile"
3. Your user_id is in the URL: `https://sleeper.com/users/YOUR_USER_ID`
4. League ID is in league URL: `https://sleeper.com/leagues/YOUR_LEAGUE_ID`

---

## Step 3: Add ESPN League Configuration (Optional)

**Test**: Configure an ESPN league with valid cookies

```bash
# Get ESPN credentials from browser:
# 1. Log into ESPN Fantasy Football
# 2. Open DevTools → Application → Cookies → https://fantasy.espn.com
# 3. Copy SWID and espn_s2 values

curl -X POST http://localhost:8000/api/v1/leagues \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "espn",
    "league_id": "YOUR_ESPN_LEAGUE_ID",
    "credentials": {
      "swid": "{YOUR-SWID-VALUE}",
      "espn_s2": "YOUR_ESPN_S2_TOKEN"
    },
    "notification_enabled": false
  }'

# Expected response (201 Created):
{
  "id": "config_xyz789",
  "user_id": "session_xyz",
  "platform": "espn",
  "league_id": "YOUR_ESPN_LEAGUE_ID",
  "league_name": "My ESPN League",
  "active": true,
  "notification_enabled": false,
  "created_at": "2025-09-30T14:05:00Z",
  "updated_at": "2025-09-30T14:05:00Z"
}
```

**Validation**:
- ✅ Status code 201
- ✅ league_name populated (fetched from ESPN API)
- ✅ Credentials encrypted in storage (not visible in response)

---

## Step 4: List Configured Leagues

**Test**: Verify leagues are stored correctly

```bash
curl http://localhost:8000/api/v1/leagues?active_only=true

# Expected response:
{
  "leagues": [
    {
      "id": "config_abc123",
      "platform": "sleeper",
      "league_id": "YOUR_SLEEPER_LEAGUE_ID",
      "league_name": "My Sleeper League",
      "active": true,
      "notification_enabled": false
    },
    {
      "id": "config_xyz789",
      "platform": "espn",
      "league_id": "YOUR_ESPN_LEAGUE_ID",
      "league_name": "My ESPN League",
      "active": true,
      "notification_enabled": false
    }
  ],
  "metadata": {
    "total_count": 2,
    "active_count": 2
  }
}
```

**Validation**:
- ✅ Both leagues returned
- ✅ Credentials NOT present in response (security check)
- ✅ active: true for both

---

## Step 5: Generate Waiver Recommendations (Sleeper)

**Test**: Get waiver wire recommendations for Sleeper league

```bash
# Replace with your actual league_id and team_id
# To find team_id: https://api.sleeper.app/v1/league/YOUR_LEAGUE_ID/rosters
curl "http://localhost:8000/api/v1/recommendations/waiver?league_id=YOUR_SLEEPER_LEAGUE_ID&platform=sleeper&user_team_id=YOUR_TEAM_ID&max_results=5"

# Expected response (200 OK):
{
  "recommendations": [
    {
      "id": "rec_waiver_abc123",
      "league_id": "YOUR_SLEEPER_LEAGUE_ID",
      "player_id": "8111",
      "player_name": "Josh Allen",
      "position": "QB",
      "nfl_team": "BUF",
      "recommendation_score": 87.5,
      "projected_points_4wk": 98.4,
      "positional_need_score": 0.85,
      "schedule_strength_score": 0.92,
      "injury_risk_score": 0.95,
      "recent_trend_score": 0.88,
      "rationale": "QB1 upside with favorable schedule. Your current QB depth weak.",
      "available_on_waiver": true,
      "created_at": "2025-09-30T14:10:00Z"
    }
  ],
  "metadata": {
    "total_count": 25,
    "returned_count": 5,
    "cache_hit": false,
    "generated_at": "2025-09-30T14:10:00Z"
  }
}
```

**Validation**:
- ✅ Status code 200
- ✅ 1-5 recommendations returned
- ✅ recommendation_score between 0-100
- ✅ All sub-scores between 0-1
- ✅ rationale is human-readable (>10 characters)
- ✅ cache_hit: false (first request)

---

## Step 6: Verify Recommendation Caching

**Test**: Second request should hit cache (faster response)

```bash
# Make same request again (within 1 hour)
curl "http://localhost:8000/api/v1/recommendations/waiver?league_id=YOUR_SLEEPER_LEAGUE_ID&platform=sleeper&user_team_id=YOUR_TEAM_ID&max_results=5"

# Expected response (200 OK):
{
  "recommendations": [ ... same as before ... ],
  "metadata": {
    "total_count": 25,
    "returned_count": 5,
    "cache_hit": true,  # <-- Should be true now
    "generated_at": "2025-09-30T14:10:00Z"  # <-- Same timestamp
  }
}
```

**Validation**:
- ✅ cache_hit: true
- ✅ generated_at timestamp same as Step 5
- ✅ Response time <100ms (vs ~1-2s for fresh generation)

---

## Step 7: Generate Trade Recommendations

**Test**: Get trade recommendations for Sleeper league

```bash
curl "http://localhost:8000/api/v1/recommendations/trades?league_id=YOUR_SLEEPER_LEAGUE_ID&platform=sleeper&user_team_id=YOUR_TEAM_ID&max_results=3"

# Expected response (200 OK):
{
  "recommendations": [
    {
      "id": "rec_trade_xyz789",
      "league_id": "YOUR_SLEEPER_LEAGUE_ID",
      "user_team_id": "YOUR_TEAM_ID",
      "partner_team_id": "roster_5",
      "partner_team_name": "Team Awesome",
      "players_out": [
        {
          "player_id": "4034",
          "player_name": "Derrick Henry",
          "position": "RB",
          "projected_points_ros": 156.8
        }
      ],
      "players_in": [
        {
          "player_id": "8111",
          "player_name": "Josh Allen",
          "position": "QB",
          "projected_points_ros": 285.2
        }
      ],
      "fairness_score": 0.88,
      "user_value_gain": 15.4,
      "partner_value_gain": 12.1,
      "positional_fit_score": 0.92,
      "schedule_optimization_score": 0.75,
      "user_benefit": "Upgrades QB significantly. You have RB depth to spare.",
      "partner_benefit": "Partner weak at RB. Has QB depth.",
      "trade_type": "buy_low",
      "created_at": "2025-09-30T14:15:00Z"
    }
  ],
  "metadata": {
    "total_count": 8,
    "returned_count": 3,
    "cache_hit": false,
    "generated_at": "2025-09-30T14:15:00Z"
  }
}
```

**Validation**:
- ✅ Status code 200
- ✅ 1-3 trade recommendations returned
- ✅ fairness_score >= 0.6 (no lopsided trades)
- ✅ Both user_benefit and partner_benefit populated
- ✅ players_out and players_in have at least 1 player each

---

## Step 8: Test Frontend Dashboard

**Test**: Web UI displays recommendations correctly

1. **Open browser** to `http://localhost:3000`

2. **Verify league selector**:
   - ✅ Dropdown shows "My Sleeper League" and "My ESPN League"
   - ✅ Select "My Sleeper League"

3. **Verify waiver recommendations tab**:
   - ✅ Shows 5-10 player cards
   - ✅ Each card displays: player name, position, team, recommendation score
   - ✅ Rationale visible (hover or expand)
   - ✅ Players sorted by recommendation_score (highest first)

4. **Verify trade recommendations tab**:
   - ✅ Shows 3-5 trade cards
   - ✅ Each card shows: players out → players in
   - ✅ Fairness score displayed
   - ✅ User benefit and partner benefit visible

5. **Test filtering**:
   - ✅ Filter by position (QB, RB, WR, TE)
   - ✅ Results update without page refresh
   - ✅ "No recommendations" message if filter too restrictive

6. **Test refresh button**:
   - ✅ Click "Refresh Recommendations"
   - ✅ Loading spinner appears
   - ✅ New recommendations loaded (1-2s delay)

---

## Step 9: Verify Recommendation History Storage

**Test**: Recommendations stored in SQLite database

```bash
# Query SQLite database directly
sqlite3 data/recommendations.db

# Check waiver recommendations
sqlite> SELECT COUNT(*) FROM waiver_recommendations;
# Expected: >= 5 (from Step 5)

# Check trade recommendations
sqlite> SELECT COUNT(*) FROM trade_recommendations;
# Expected: >= 3 (from Step 7)

# Verify 7-day retention policy
sqlite> SELECT created_at FROM waiver_recommendations ORDER BY created_at ASC LIMIT 1;
# Expected: Recent timestamp (within last 7 days)

sqlite> .exit
```

**Validation**:
- ✅ waiver_recommendations table exists
- ✅ trade_recommendations table exists
- ✅ Records inserted from Steps 5 and 7
- ✅ No records older than 7 days (cleanup asset working)

---

## Step 10: Test Dagster Cleanup Asset

**Test**: Scheduled cleanup removes old recommendations

```bash
# Manually materialize cleanup asset
dagster asset materialize -a recommendation_cleanup_asset

# Expected output:
[recommendation_cleanup_asset] - Deleted 0 waiver recommendations older than 7 days
[recommendation_cleanup_asset] - Deleted 0 trade recommendations older than 7 days
```

**Validation**:
- ✅ Asset materialization succeeds
- ✅ Metadata shows 0 deletions (all recommendations recent)

**To Test Deletion** (optional):
```bash
# Manually insert old record
sqlite3 data/recommendations.db
sqlite> INSERT INTO waiver_recommendations (id, league_id, user_id, platform, player_id, player_name, position, nfl_team, recommendation_score, projected_points_4wk, positional_need_score, schedule_strength_score, injury_risk_score, recent_trend_score, rationale, created_at)
VALUES ('old_rec', 'test_league', 'test_user', 'sleeper', 'test_player', 'Test Player', 'QB', 'BUF', 50.0, 100.0, 0.5, 0.5, 0.5, 0.5, 'Test rationale', datetime('now', '-8 days'));
sqlite> .exit

# Re-run cleanup asset
dagster asset materialize -a recommendation_cleanup_asset

# Expected output:
[recommendation_cleanup_asset] - Deleted 1 waiver recommendations older than 7 days

# Verify deletion
sqlite3 data/recommendations.db
sqlite> SELECT COUNT(*) FROM waiver_recommendations WHERE id = 'old_rec';
# Expected: 0
```

---

## Success Criteria

All steps must pass for feature validation:

- [x] Backend API healthy
- [x] Sleeper league configured successfully
- [x] ESPN league configured (optional but recommended)
- [x] Waiver recommendations generated (<2s latency)
- [x] Recommendations cached correctly (1 hour)
- [x] Trade recommendations generated
- [x] Frontend dashboard displays recommendations
- [x] Filtering and refresh work correctly
- [x] SQLite storage verified
- [x] Dagster cleanup asset functional

---

## Troubleshooting

### Issue: 400 "Invalid credentials"

**Cause**: Sleeper user_id or ESPN cookies invalid

**Fix**:
- Verify Sleeper user_id: `curl https://api.sleeper.app/v1/user/YOUR_USER_ID`
- Re-copy ESPN cookies from browser (they expire)

### Issue: 404 "League not found"

**Cause**: League not added via Step 2/3

**Fix**: Add league configuration via `POST /leagues`

### Issue: 500 "External API error"

**Cause**: Sleeper/ESPN API down or rate limited

**Fix**:
- Check API status: https://status.sleeper.app/
- Wait 1 minute and retry
- Check logs for rate limit messages

### Issue: Recommendations empty

**Cause**: All available players weak, or user roster stacked

**Fix**: This is expected behavior! System only recommends upgrades.

### Issue: Frontend not loading

**Cause**: Backend not running or port mismatch

**Fix**:
```bash
# Check backend running
curl http://localhost:8000/health

# Check frontend running
curl http://localhost:3000
```

---

## Performance Benchmarks

| Operation | Target | Actual | Status |
|-----------|--------|--------|--------|
| Waiver recommendation generation | <2s | ___ s | ✅/❌ |
| Trade recommendation generation | <3s | ___ s | ✅/❌ |
| Cached recommendation fetch | <100ms | ___ ms | ✅/❌ |
| Frontend dashboard load | <1s | ___ s | ✅/❌ |
| League configuration | <500ms | ___ ms | ✅/❌ |

**Fill in "Actual" column during validation**

---

## Next Steps After Validation

1. ✅ All acceptance scenarios from spec.md passed
2. ⏭️ Performance optimization (if any targets missed)
3. ⏭️ Additional test coverage (edge cases)
4. ⏭️ User feedback collection (MVP deployment)
5. ⏭️ Feature enhancements (notifications, mobile app, etc.)
