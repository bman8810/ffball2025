# Mock Data & Missing Dependencies

**Last Updated**: 2025-10-01
**Feature**: 006-waiver-wire-ui

## Summary

This document tracks mock data usage and missing dependencies for Feature 006.

## Mock Endpoints Status

✅ **No mock endpoints exist** - All mock endpoint code was removed per user request.

## Required Dependencies

### 1. Feature 003 Parquet Data (REQUIRED for recommendations)

**Status**: ❌ Not Loaded

**What it provides**:
- Player statistics from 2020-2025 seasons
- 255+ enhanced fields per player-week
- Snap percentages, target shares, opportunity metrics
- Historical data for trend analysis

**Location**: `data/historical/season=YYYY/week=WW/stats.parquet`

**How to load**:
```bash
# Start Dagster dev server
dagster dev -f src/dagster_repository.py

# Navigate to http://localhost:3000
# Materialize asset: weekly_2025_asset
# This will load current 2025 season data
```

**Impact if missing**:
- `/api/waiver/recommendations` returns empty results
- Waiver wire page shows "No recommendations found"
- Opportunity metrics, breakout detection, and schedule analysis unavailable

### 2. Cryptography Module (REQUIRED for leagues API)

**Status**: ✅ Installed

**What it provides**:
- League configuration encryption
- User credentials security
- `/api/v1/leagues` endpoints

**Installation**:
```bash
pip install cryptography
```

**Impact if missing**:
- `/api/v1/leagues` returns 404 errors
- League configuration page fails to load
- Cannot save Sleeper/ESPN credentials

## Position Filter Enhancement

**Status**: ✅ Complete

**Changes made**:
- Added FLEX position support
- Added K (Kicker) position support
- Added DEF (Defense/Special Teams) position support

**File**: `frontend/src/components/WaiverFilters.tsx`

**Positions now supported**: QB, RB, WR, TE, FLEX, K, DEF

## Data Loading Workflow

### Option 1: Load via Dagster (Recommended)

1. **Start Dagster**:
   ```bash
   source .venv/bin/activate
   dagster dev -f src/dagster_repository.py
   ```

2. **Access Dagster UI**: http://localhost:3000

3. **Materialize Assets**:
   - Navigate to Assets
   - Find `weekly_2025_asset`
   - Click "Materialize"
   - Wait for completion

4. **Verify Data**:
   ```bash
   ls -lh data/historical/season=2025/week=*/stats.parquet
   ```

### Option 2: Load Historical Data (Full Dataset)

1. **Run Historical Migrator**:
   ```python
   from src.services.historical_migrator import HistoricalMigrator

   migrator = HistoricalMigrator()
   migrator.migrate_all_seasons(start_season=2020, end_season=2024)
   ```

2. **Load 2025 Current Season**:
   ```bash
   dagster asset materialize -a weekly_2025_asset
   ```

## API Endpoint Dependencies

| Endpoint | Requires Feature 003 | Requires Leagues API | Status |
|----------|---------------------|---------------------|--------|
| `/api/waiver/recommendations` | ✅ Yes | ❌ No | Functional (empty without data) |
| `/api/waiver/scoring-config` | ❌ No | ❌ No | ✅ Working |
| `/api/config/scoring-weights/*` | ❌ No | ❌ No | ✅ Working |
| `/api/v1/leagues` | ❌ No | ✅ Yes | ✅ Working |
| `/api/v1/leagues` (POST) | ❌ No | ✅ Yes | ✅ Working |

## Frontend Behavior Without Data

### Waiver Wire Page (`/waiver-wire`)
- **Without Feature 003 data**: Shows empty state "No recommendations found"
- **Without leagues**: Leagues dropdown shows error (404)
- **Position filters**: Work correctly (FLEX, K, DEF supported)
- **Sorting**: Works but has no data to sort

### Leagues Page
- **Without cryptography**: 404 errors, page fails to load
- **With cryptography**: Works, shows empty leagues list

## Troubleshooting

### "No recommendations found"
**Cause**: Feature 003 data not loaded
**Fix**: Run Dagster and materialize `weekly_2025_asset`

### "Error loading leagues" (404)
**Cause**: cryptography module not installed OR leagues router disabled
**Fix**:
```bash
pip install cryptography
# Ensure leagues_router is uncommented in src/main.py
```

### "Breakout candidates not appearing"
**Cause**: Need at least 2 weeks of data for trend analysis
**Fix**: Materialize multiple weeks in Dagster

## Next Steps for Production

1. **Automated Data Loading**:
   - Schedule Dagster jobs for weekly updates
   - Run every Tuesday after games complete

2. **Data Persistence**:
   - Current: Parquet files (ephemeral)
   - Future: Add database for recommendations cache

3. **Mock Data Removal Complete**:
   - ✅ No mock endpoints in codebase
   - ✅ All endpoints use real data or return empty
   - ✅ Frontend handles empty states gracefully

## Related Documentation

- **Feature Spec**: `specs/006-waiver-wire-ui/spec.md`
- **Deployment**: `DEPLOYMENT.md`
- **Frontend README**: `frontend/README.md`
- **Feature 003 Docs**: `specs/003-use-sleeper-for/`

---

**Status Legend**:
- ✅ Complete/Working
- ❌ Missing/Not Working
- ⚠️ Partial/In Progress
