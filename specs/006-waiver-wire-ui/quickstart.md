# Quickstart: Enhanced Waiver Wire Recommendations

**Feature**: 006-waiver-wire-ui
**Date**: 2025-09-30
**Estimated Time**: 15-20 minutes

## Overview

This quickstart guide validates end-to-end functionality of the opportunity-based waiver wire recommendation system, from backend data fetching through frontend UI display.

---

## Prerequisites

**Backend**:
- Python 3.9+ installed
- Feature 003 data loaded (`data/historical/season=2025/` exists with player stats)
- Backend running on port 8000: `python -m src.main` or `uvicorn src.main:app --reload --port 8000`

**Frontend**:
- Node.js 16+ installed
- Frontend running on port 3001: `cd frontend && npm run dev`

**Test Data**:
- At least one league configured (Sleeper or ESPN)
- User has roster with players
- Available waiver wire players exist in league

---

## Validation Steps

### Step 1: Verify Backend Health

```bash
# Check backend is running
curl http://localhost:8000/health

# Expected output:
{
  "status": "healthy",
  "version": "0.1.0",
  "features": {
    "feature_003": "complete",
    "feature_004": "complete",
    "feature_005": "active",
    "feature_006": "active"
  }
}
```

**Result**: ✅ Backend healthy | ❌ Backend not responding

---

### Step 2: Fetch Waiver Recommendations (Default Scoring)

```bash
# Fetch recommendations with default scoring weights
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper&include_opportunity=true"

# Expected response structure:
{
  "recommendations": [
    {
      "id": "waiver_...",
      "player_name": "...",
      "position": "...",
      "opportunity_score": 75.0,      # Present
      "efficiency_score": 65.0,        # Present
      "schedule_strength_score": 80.0, # Present
      "trend_score": 70.0,             # Present
      "recommendation_score": 72.5,    # Calculated
      "priority_level": "High",        # Derived from opportunity_score
      "is_breakout_candidate": true,   # If meets thresholds
      "opportunity_metrics": { ... },  # Nested object
      "trend_indicators": [ ... ],     # Array of trends
      "schedule": { ... },             # Nested schedule
      "generated_at": "2025-09-30T...",
      "is_stale": false
    }
  ],
  "count": 10,
  "scoring_config": {
    "opportunity_weight_pct": 35.0,    # Default
    "efficiency_weight_pct": 25.0,     # Default
    "schedule_weight_pct": 20.0,       # Default
    "trend_weight_pct": 15.0,          # Default
    "positional_need_weight_pct": 5.0, # Default
    "is_custom": false
  }
}
```

**Validation Checklist**:
- [ ] Response returns 200 OK
- [ ] `recommendations` array has ≥1 item
- [ ] Each recommendation has `opportunity_score`, `efficiency_score`, `schedule_strength_score`, `trend_score`
- [ ] `priority_level` is "High" when `opportunity_score >= 75`, "Medium" when 50-74, "Low" when <50
- [ ] `scoring_config.is_custom` is `false` (default weights)
- [ ] `generated_at` timestamp is recent (within last few minutes)
- [ ] `is_stale` is `false`

**Result**: ✅ Recommendations fetched with opportunity metrics | ❌ API error or missing fields

---

### Step 3: Verify Opportunity Metrics Display

```bash
# Check first recommendation's opportunity metrics
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper" | jq '.recommendations[0].opportunity_metrics'

# Expected output (WR/TE example):
{
  "player_id": "6797",
  "season": 2025,
  "week": 4,
  "targets_per_game": 9.2,
  "snap_percentage": 0.85,
  "target_share": 0.28,
  "red_zone_targets": 3,
  "opportunity_score": 82.5,
  "data_quality_score": 1.0
}

# Expected output (RB example):
{
  "player_id": "1234",
  "season": 2025,
  "week": 4,
  "carries_per_game": 15.3,
  "snap_percentage": 0.72,
  "touch_share": 0.45,
  "red_zone_touches": 5,
  "opportunity_score": 88.0,
  "data_quality_score": 1.0
}
```

**Validation Checklist**:
- [ ] WR/TE players have `targets_per_game`, `target_share`, `red_zone_targets`
- [ ] RB players have `carries_per_game`, `touch_share`, `red_zone_touches`
- [ ] `snap_percentage` present for all positions
- [ ] `opportunity_score` calculated (0-100 range)
- [ ] `data_quality_score` present (1.0 = complete data)

**Result**: ✅ Opportunity metrics populated correctly | ❌ Missing position-specific fields

---

### Step 4: Verify Breakout Detection

```bash
# Check for breakout candidates
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper" | jq '.recommendations[] | select(.is_breakout_candidate == true)'

# Expected output:
{
  "player_name": "Tank Dell",
  "is_breakout_candidate": true,
  "trend_indicators": [
    {
      "metric_name": "snap_percentage",
      "previous_value": 0.48,
      "current_value": 0.78,
      "percent_change": 0.63,  # 63% increase (>25% threshold)
      "is_breakout": true
    }
  ],
  "rationale": "Snap %: 48% → 78% (emerging role). High target volume."
}
```

**Validation Checklist**:
- [ ] At least one player has `is_breakout_candidate: true` (if data supports it)
- [ ] `trend_indicators` array includes trend with `is_breakout: true`
- [ ] Snap-based breakout: `percent_change >= 0.25` (25%) AND `current_value >= 0.50`
- [ ] Target-based breakout (WR/TE): `absolute_change >= 0.20` (20pp) AND (`current_value > 7.0` OR `absolute_change > 3.5`)
- [ ] `rationale` explains breakout reason

**Result**: ✅ Breakout detection working | ⚠️ No breakouts detected (acceptable if no qualifying players) | ❌ Breakout logic incorrect

---

### Step 5: Verify Schedule Analysis

```bash
# Check schedule display for first recommendation
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper" | jq '.recommendations[0].schedule'

# Expected output:
{
  "player_team": "TEN",
  "position": "WR",
  "matchups": [
    {
      "week": 5,
      "opponent_team": "ARI",
      "is_bye_week": false,
      "defensive_ranking": 32,
      "matchup_label": "Favorable"
    },
    {
      "week": 6,
      "opponent_team": "JAX",
      "is_bye_week": false,
      "defensive_ranking": 29,
      "matchup_label": "Favorable"
    },
    {
      "week": 7,
      "opponent_team": "KC",
      "is_bye_week": false,
      "defensive_ranking": 3,
      "matchup_label": "Tough"
    },
    {
      "week": 8,
      "opponent_team": null,
      "is_bye_week": true,
      "defensive_ranking": null,
      "matchup_label": null
    }
  ],
  "schedule_strength_score": 78.0
}
```

**Validation Checklist**:
- [ ] `matchups` array has 4 entries (next 4 weeks)
- [ ] Each matchup has `week`, `opponent_team`, `defensive_ranking` (or null if bye)
- [ ] `matchup_label` is "Favorable" (rank 20-32), "Average" (10-19), or "Tough" (1-9)
- [ ] Bye weeks marked with `is_bye_week: true` and null opponent
- [ ] `schedule_strength_score` calculated (0-100, higher = easier schedule)

**Result**: ✅ Schedule analysis complete | ⚠️ Defensive rankings missing (acceptable if Feature 003 lacks opponent data) | ❌ Incorrect matchup labels

---

### Step 6: Retrieve Scoring Configuration

```bash
# Get user's current scoring configuration
curl "http://localhost:8000/api/configuration/scoring?user_id=YOUR_USER_ID&league_id=YOUR_LEAGUE_ID"

# Expected output (default config):
{
  "user_id": "YOUR_USER_ID",
  "league_id": "YOUR_LEAGUE_ID",
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": null
}
```

**Validation Checklist**:
- [ ] Response returns 200 OK
- [ ] Default weights: 35/25/20/15/5
- [ ] `is_custom` is `false` for first-time users
- [ ] Weights sum to 100%

**Result**: ✅ Configuration retrieved | ❌ API error or invalid weights

---

### Step 7: Update Scoring Configuration

```bash
# Update scoring weights to custom values
curl -X PUT http://localhost:8000/api/configuration/scoring \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "YOUR_USER_ID",
    "league_id": "YOUR_LEAGUE_ID",
    "opportunity_weight_pct": 40.0,
    "efficiency_weight_pct": 30.0,
    "schedule_weight_pct": 15.0,
    "trend_weight_pct": 10.0,
    "positional_need_weight_pct": 5.0
  }'

# Expected response:
{
  "user_id": "YOUR_USER_ID",
  "league_id": "YOUR_LEAGUE_ID",
  "opportunity_weight_pct": 40.0,
  "efficiency_weight_pct": 30.0,
  "schedule_weight_pct": 15.0,
  "trend_weight_pct": 10.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": true,
  "updated_at": "2025-09-30T14:45:00Z",
  "message": "Scoring configuration updated successfully"
}
```

**Validation Checklist**:
- [ ] Response returns 200 OK
- [ ] `is_custom` is now `true`
- [ ] `updated_at` timestamp is recent
- [ ] Weights match request values

---

### Step 7a: Verify Custom Weights Applied

```bash
# Fetch recommendations again to see custom weights reflected
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper"

# Expected response:
{
  "recommendations": [ ... ],
  "scoring_config": {
    "opportunity_weight_pct": 40.0,  # Custom
    "efficiency_weight_pct": 30.0,   # Custom
    "schedule_weight_pct": 15.0,     # Custom
    "trend_weight_pct": 10.0,        # Custom
    "positional_need_weight_pct": 5.0,
    "is_custom": true
  }
}
```

**Validation Checklist**:
- [ ] `scoring_config` reflects custom weights (40/30/15/10/5)
- [ ] `is_custom` is `true`
- [ ] Recommendation scores recalculated with new weights (compare to Step 2 scores)

**Result**: ✅ Custom weights applied and persisted | ❌ Weights not reflected in recommendations

---

### Step 8: Reset to Default Weights

```bash
# Reset scoring configuration to defaults
curl -X POST http://localhost:8000/api/configuration/scoring/reset \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "YOUR_USER_ID",
    "league_id": "YOUR_LEAGUE_ID"
  }'

# Expected response:
{
  "user_id": "YOUR_USER_ID",
  "league_id": "YOUR_LEAGUE_ID",
  "opportunity_weight_pct": 35.0,
  "efficiency_weight_pct": 25.0,
  "schedule_weight_pct": 20.0,
  "trend_weight_pct": 15.0,
  "positional_need_weight_pct": 5.0,
  "is_custom": false,
  "updated_at": "2025-09-30T14:50:00Z",
  "message": "Scoring configuration reset to defaults"
}
```

**Validation Checklist**:
- [ ] Weights reset to defaults (35/25/20/15/5)
- [ ] `is_custom` is now `false`
- [ ] `updated_at` timestamp updated

**Result**: ✅ Reset successful | ❌ Reset failed or weights incorrect

---

### Step 9: Test Data Staleness Warning

```bash
# Generate recommendations and check timestamp
curl "http://localhost:8000/api/recommendations/waiver?league_id=YOUR_LEAGUE_ID&user_id=YOUR_USER_ID&platform=sleeper" | jq '.recommendations[0] | {generated_at, is_stale}'

# Expected output (fresh data):
{
  "generated_at": "2025-09-30T15:00:00Z",
  "is_stale": false
}

# To test staleness (manual):
# 1. Manually modify SQLite recommendations.db `generated_at` to 3 days ago
# 2. Re-fetch recommendations
# 3. Verify `is_stale: true`
```

**Validation Checklist**:
- [ ] Fresh recommendations have `is_stale: false`
- [ ] Recommendations >48 hours old have `is_stale: true` (requires manual testing)

**Result**: ✅ Staleness detection working | ⚠️ Manual test required for >48h

---

### Step 10: Frontend UI Validation

**Navigate to**: `http://localhost:3001/waiver-wire`

**Validation Checklist**:
- [ ] Waiver wire page loads without errors
- [ ] Recommendation cards display player name, position, team
- [ ] Opportunity score (0-100) visible on each card
- [ ] Priority badge shows High/Medium/Low based on opportunity score
- [ ] Expanding card reveals:
  - [ ] Opportunity metrics (targets/carries, snap %, target/touch share)
  - [ ] Trend indicators (↑/→/↓ arrows)
  - [ ] "Breakout Alert" badge if applicable
  - [ ] Schedule (next 4 weeks with matchup labels)
  - [ ] Rationale text explaining recommendation

**Filters & Sorting**:
- [ ] Position filter (QB/RB/WR/TE) works
- [ ] Priority filter (High/Medium/Low) works
- [ ] Sort by: Recommendation Score, Opportunity Score, Projected Points, Trend Score, Player Name

**Scoring Configuration**:
**Navigate to**: `http://localhost:3001/waiver-wire/settings`
- [ ] Current weights displayed (default or custom)
- [ ] Sliders or input fields allow weight adjustment
- [ ] Weights always sum to 100% (validation error if not)
- [ ] "Save" button persists changes
- [ ] "Reset to Defaults" button restores 35/25/20/15/5
- [ ] "Custom" indicator appears when weights modified

**Data Freshness**:
- [ ] Timestamp shows when recommendations were generated
- [ ] "Refresh" button triggers new recommendation fetch
- [ ] Stale data warning appears if >48 hours old (requires manual test)

**Result**: ✅ Frontend UI complete and functional | ⚠️ Some features missing | ❌ Critical errors or crashes

---

## Validation Summary

### Backend Validation
- [ ] Step 1: Backend health check ✅
- [ ] Step 2: Fetch waiver recommendations ✅
- [ ] Step 3: Opportunity metrics display ✅
- [ ] Step 4: Breakout detection ✅
- [ ] Step 5: Schedule analysis ✅
- [ ] Step 6: Retrieve scoring configuration ✅
- [ ] Step 7: Update scoring configuration ✅
- [ ] Step 7a: Verify custom weights applied ✅
- [ ] Step 8: Reset to default weights ✅
- [ ] Step 9: Test data staleness ✅

### Frontend Validation
- [ ] Step 10: Frontend UI complete ✅

**Overall Result**: ✅ All steps passed | ⚠️ Minor issues | ❌ Critical failures

---

## Troubleshooting

### Issue: Opportunity metrics are null or missing
**Cause**: Feature 003 Parquet data doesn't include required fields (targets, carries, snap_count)
**Fix**: Verify Feature 003 data schema, ensure `EnhancedPlayerStatistics` model populates these fields

### Issue: Defensive rankings missing (all null)
**Cause**: Feature 003 data doesn't include opponent defense field
**Fix**: Implement schedule integration to cross-reference player team with NFL schedule to derive opponent defense

### Issue: No breakout candidates detected
**Cause**: Conservative thresholds (25% snap increase, 20% target share increase) may not match current player data
**Fix**: This is acceptable if no players meet thresholds. Review data to confirm no qualifying breakouts exist.

### Issue: Custom scoring weights not persisted across sessions
**Cause**: SQLite `scoring_configurations` table not created or write failed
**Fix**: Check SQLite database, ensure table schema created, verify PUT endpoint logs

### Issue: Frontend crashes on waiver wire page
**Cause**: API response format mismatch or missing required fields
**Fix**: Check browser console for errors, verify API response matches contract schema

---

**Status**: Quickstart Complete | **Next**: Task generation (/tasks command)
