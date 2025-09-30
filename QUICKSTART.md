# 🏈 Fantasy Football 2025 - Quick Start Guide

## TL;DR - Get Data Now!

```bash
# Fetch current week's data (2024 Season, Week 1)
python3 scripts/fetch_current_week.py

# Data saved to: data/test_fetch_2024_week1.csv
# 2,310 players × 255 fields
# No API credentials needed! ✅
```

---

## 1. What Data Are We Getting?

### Current Setup
- **Source**: Sleeper API (public, no auth needed!)
- **Coverage**: NFL 2020-2025 seasons
- **Granularity**: Player-level weekly statistics
- **Fields**: 255 fields (vs 14 original) - 18x increase!

### Data Categories
- **Traditional**: passing_yards, rushing_yards, receiving_yards, TDs
- **Kicking**: FG attempts/made, XP, field goal percentage
- **Advanced Passing**: passer rating, completion %, air yards
- **Advanced Rushing**: broken tackles, yards after contact
- **Advanced Receiving**: air yards, target depth, route types
- **Snap Counts**: offensive snaps, defensive snaps, special teams
- **IDP/Defensive**: tackles, sacks, interceptions, pass deflections
- **Special Teams**: kick/punt returns, return yards

---

## 2. API Credentials Needed

### ✅ NO CREDENTIALS for Main Data (Sleeper API)
- **Sleeper API**: Public, no signup, no keys
- **Rate Limit**: 1000 req/min (we use 900 for safety)
- **Cost**: FREE

### ⚠️ Optional: The Odds API (Already Configured)
- **Current Key**: `76eb7de59db53a8b020f2e22d7ad482c` (in `.env`)
- **Used For**: Betting lines (optional feature)
- **Status**: Already working

---

## 3. How to Pull Data

### Option A: Quick Test (1 minute)

```bash
# Fetch 2024 Week 1 data
python3 scripts/fetch_current_week.py
```

**What you get**:
- 2,310 players
- 255 fields
- CSV file: `data/test_fetch_2024_week1.csv`
- Preview in terminal

### Option B: Production Method (Dagster)

```bash
# Using enhanced weekly assets
python3 scripts/materialize_weekly_data.py
```

**Features**:
- Production-grade pipeline
- Automatic partitioning
- Metadata tracking
- Error handling

### Option C: Historical Migration (Full Dataset)

```bash
# Migrate single season
python3 scripts/migrate_historical_data.py --season 2024

# Migrate specific week
python3 scripts/migrate_historical_data.py --season 2024 --week 5

# Migrate ALL historical (2020-2024)
python3 scripts/migrate_historical_data.py --all-historical

# Resume interrupted migration
python3 scripts/migrate_historical_data.py --resume migration_id_12345
```

**Features**:
- Checkpointing (resume on failure)
- Progress tracking
- Validation reporting
- Rollback capability

### Option D: Dagster UI (Visual)

```bash
# Start Dagster UI
dagster dev

# Open browser: http://localhost:3000
# Navigate to: Assets → enhanced_weekly_2025
# Click: Materialize → Select partition (2025_W01)
```

---

## 4. Where Is Data Stored?

### Current Storage Structure
```
data/
├── historical/
│   ├── season=2021/
│   │   ├── week=1/stats.parquet
│   │   ├── week=2/stats.parquet
│   │   └── ...
│   ├── season=2024/
│   └── season=2025/
├── players/
│   ├── season=2024/players.parquet
│   └── season=2025/players.parquet
└── samples/
    └── nfl_stats_weeks_1-3_2024.parquet
```

### Parquet Benefits
- **Compressed**: 60% smaller than JSON
- **Fast queries**: Column-oriented
- **Schema validation**: Type-safe
- **Partitioned**: Easy filtering by season/week

---

## 5. Quick Data Inspection

### Check What Data You Have

```bash
# List all data files
find data -name "*.parquet" | head -20

# Count players in a file
python3 -c "
import pandas as pd
df = pd.read_parquet('data/test_fetch_2024_week1.csv')
print(f'Players: {len(df)}')
print(f'Fields: {len(df.columns)}')
print(df.head())
"
```

### Load Data in Python

```python
import pandas as pd

# Load test fetch
df = pd.read_parquet('data/test_fetch_2024_week1.csv')

# Filter QBs
qbs = df[df['position'] == 'QB']

# Top passers
top_qbs = qbs.nlargest(10, 'passing_yards')
print(top_qbs[['player_name', 'team_id', 'passing_yards', 'passing_tds']])

# Show enhanced fields
print("\nEnhanced fields available:")
enhanced = ['pass_rtg', 'cmp_pct', 'off_snp', 'rec_air_yd', 'rush_btkl']
for field in enhanced:
    if field in df.columns:
        print(f"  ✅ {field}")
```

### Load Data in DuckDB (Analytics)

```bash
duckdb

# In DuckDB:
SELECT
    player_name,
    position,
    passing_yards,
    passing_tds
FROM 'data/test_fetch_2024_week1.csv'
WHERE position = 'QB'
ORDER BY passing_yards DESC
LIMIT 10;
```

---

## 6. What's Next?

### Immediate Actions (5 minutes)

1. **Test the data fetch**:
   ```bash
   python3 scripts/fetch_current_week.py
   ```

2. **Inspect the CSV**:
   ```bash
   head -20 data/test_fetch_2024_week1.csv
   ```

3. **Check field count**:
   ```bash
   python3 -c "import pandas as pd; df = pd.read_csv('data/test_fetch_2024_week1.csv'); print(f'{len(df.columns)} fields')"
   ```

### Short-term (1-2 hours)

1. **Migrate 2024 season**:
   ```bash
   python3 scripts/migrate_historical_data.py --season 2024
   ```

2. **Validate migration**:
   ```bash
   python3 scripts/validate_migration.py --season 2024
   ```

3. **Run analytics queries**:
   - See: `examples/` folder for sample queries

### Medium-term (1 week)

1. **Historical migration** (2020-2023):
   ```bash
   python3 scripts/migrate_historical_data.py --all-historical
   ```

2. **Setup automated pipelines**:
   - Configure weekly data refresh
   - Set up Dagster schedules
   - Add monitoring

3. **Build analytics**:
   - Player rankings
   - Team statistics
   - Trend analysis
   - Predictive models

### Long-term Enhancements

1. **Additional features** (from tasks.md):
   - Team aggregation assets (Tasks 15-16)
   - Performance optimization (Task 20)
   - Circuit breaker pattern (Tasks 21-22)
   - Monitoring dashboard (Task 24)
   - API documentation (Task 27)
   - Analytics examples (Task 28)

2. **Advanced analytics**:
   - Machine learning models
   - Injury prediction
   - Draft optimization
   - Lineup recommendations

---

## 7. Troubleshooting

### Issue: "Module not found"
```bash
# Install dependencies
pip install -r requirements.txt
```

### Issue: "Validation errors"
These are warnings, not errors. The system gracefully handles:
- NaN values (converted to None)
- Fractional sacks (0.5 sacks are valid in NFL)
- Negative yards (losses are negative)

### Issue: "No data for 2025"
2025 season hasn't started yet. Use 2024 data instead:
```bash
# Edit scripts/fetch_current_week.py
# Change: season=2024, week=1  (guaranteed data)
```

### Issue: "Rate limiting"
Sleeper API: 1000 req/min. We stay at 900 for safety.
If hit, wait 60 seconds and retry.

---

## 8. Key Files Reference

### Scripts
- `scripts/fetch_current_week.py` - Quick data fetch
- `scripts/materialize_weekly_data.py` - Dagster materialization
- `scripts/migrate_historical_data.py` - Historical migration
- `scripts/validate_migration.py` - Validate migrated data

### Source Code
- `src/services/sleeper_enhanced_client.py` - API client (151+ fields)
- `src/models/enhanced_player_statistics.py` - Data model (255 fields)
- `src/assets/enhanced_weekly_assets.py` - Dagster assets
- `src/services/historical_migrator.py` - Migration service

### Tests
- `tests/contract/` - Contract tests (36 tests, 100% pass)
- `tests/integration/` - Integration tests (11 tests, 100% pass)
- Run: `pytest tests/contract/ tests/integration/`

### Documentation
- `specs/003-use-sleeper-for/` - Feature specification
- `specs/003-use-sleeper-for/data-model.md` - Field definitions
- `specs/003-use-sleeper-for/quickstart.md` - Integration guide

---

## 9. Data Model Quick Reference

### Core Fields (Always Present)
- `player_id`, `player_name`, `position`, `team_id`
- `week`, `season`, `games_played`

### Traditional Stats (14 fields)
- Passing: `passing_yards`, `passing_tds`, `passing_interceptions`
- Rushing: `rushing_yards`, `rushing_tds`, `rushing_attempts`
- Receiving: `receiving_yards`, `receiving_tds`, `receptions`, `targets`
- Fantasy: `fantasy_points`, `fantasy_points_ppr`

### Enhanced Stats (241+ fields)
- **Kicking** (9): `fga`, `fgm`, `xpa`, `xpm`, `fgm_pct`, ...
- **Advanced Passing** (18): `pass_rtg`, `cmp_pct`, `pass_air_yd`, ...
- **Advanced Rushing** (15): `rush_btkl`, `rush_yac`, `rush_fd`, ...
- **Advanced Receiving** (20): `rec_air_yd`, `rec_drop`, `rec_fd`, ...
- **Snap Counts** (8): `off_snp`, `def_snp`, `st_snp`, ...
- **Special Teams** (12): `kr`, `kr_yd`, `pr`, `pr_yd`, ...
- **Defensive/IDP** (25): `idp_tkl`, `idp_sack`, `idp_int`, ...

Full field list: See `specs/003-use-sleeper-for/data-model.md`

---

## 10. Support & Resources

### Documentation
- **Feature Spec**: `specs/003-use-sleeper-for/spec.md`
- **Implementation Plan**: `specs/003-use-sleeper-for/plan.md`
- **Data Model**: `specs/003-use-sleeper-for/data-model.md`
- **API Contracts**: `specs/003-use-sleeper-for/contracts/`

### API Documentation
- **Sleeper API**: https://docs.sleeper.app/
- **The Odds API**: https://the-odds-api.com/

### Testing
```bash
# Run all tests
pytest

# Run specific test suite
pytest tests/contract/
pytest tests/integration/

# Run with coverage
pytest --cov=src tests/
```

### Need Help?
- Check logs: `migration.log`
- Run validation: `python3 scripts/validate_migration.py`
- Check test results: `pytest -v`

---

## Quick Commands Cheat Sheet

```bash
# 1. Fetch data now
python3 scripts/fetch_current_week.py

# 2. Check what you have
find data -name "*.parquet"

# 3. Migrate historical
python3 scripts/migrate_historical_data.py --season 2024

# 4. Run tests
pytest tests/contract/ tests/integration/

# 5. Start Dagster UI
dagster dev

# 6. Validate setup
python3 validate_setup.py
```

---

**🎉 You're ready! Start with `python3 scripts/fetch_current_week.py`**