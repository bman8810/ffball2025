# Quickstart: Live Team Data Integration

**Feature**: 004-live-teams-we
**Purpose**: Validate Feature 004 implementation end-to-end
**Duration**: ~15 minutes

## Prerequisites

✅ Feature 003 complete (shared player statistics model)
✅ Python 3.9+ installed
✅ All dependencies installed (`pip install -r requirements.txt`)
✅ Dagster dev server running (`dagster dev`)

---

## Step 1: Configure Credentials

### Sleeper Configuration

**Required**:
- Sleeper user_id (your account identifier)
- League IDs (optional, for explicit league access)

**How to find your Sleeper user_id**:
1. Go to https://sleeper.app
2. Click on your profile
3. URL will be: `https://sleeper.app/user/{user_id}`
4. Copy `{user_id}` value

**Configure**:
```bash
# config/leagues.yaml
sleeper:
  user_id: "123456789"  # Your Sleeper user_id
  league_ids:  # Optional: explicit leagues
    - "987654321"
    - "876543210"
```

**Test**:
```bash
python3 -c "
from src.services.sleeper_league_client import SleeperLeagueClient
client = SleeperLeagueClient()
leagues = client.get_user_leagues('123456789', season=2025)
print(f'Found {len(leagues)} leagues')
"
```

**Expected**: `Found N leagues` (where N ≥ 0)

---

### ESPN Configuration

**Required**:
- ESPN league ID (numeric)
- SWID cookie
- ESPN_S2 cookie

**How to get ESPN cookies**:
1. Open browser, go to https://fantasy.espn.com
2. Log into your account
3. Open Developer Tools (F12)
4. Go to Application/Storage → Cookies → espn.com
5. Find `SWID` and `espn_s2` cookies
6. Copy values (SWID format: `{XXXX-XXXX-XXXX}`, ESPN_S2: long string)

**Configure**:
```bash
# .env (encrypted at rest)
ESPN_SWID="{03JFJHW-FWFWF-044G}"
ESPN_S2="AEC1qxZNZRDHSiduW%2F%2BVZenH....very_long_value"
```

**Important**: Keep cookies secure! Add `.env` to `.gitignore`

**Test**:
```bash
python3 -c "
import os
from espn_api.football import League
from dotenv import load_dotenv

load_dotenv()
league = League(
    league_id=123456,  # Your ESPN league ID
    year=2025,
    espn_s2=os.getenv('ESPN_S2'),
    swid=os.getenv('ESPN_SWID')
)
print(f'League: {league.settings.name}')
print(f'Teams: {len(league.teams)}')
"
```

**Expected**: League name and team count printed

---

## Step 2: Fetch Sample Data

### Manual Fetch (Sleeper)

```bash
python3 -c "
from src.services.sleeper_league_client import SleeperLeagueClient
from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter

# Initialize
adapter = SleeperLeagueAdapter()

# Fetch snapshot
league_id = '987654321'  # Your Sleeper league
week = 4
snapshot = adapter.fetch_snapshot(league_id, week)

print(f'Snapshot: {snapshot.league_id}')
print(f'Teams: {snapshot.team_count}')
print(f'Players: {snapshot.total_players}')
print(f'Week: {snapshot.week}')
"
```

**Expected Output**:
```
Snapshot: 987654321
Teams: 12
Players: 198
Week: 4
```

---

### Manual Fetch (ESPN)

```bash
python3 -c "
import os
from dotenv import load_dotenv
from src.adapters.espn_league_adapter import ESPNLeagueAdapter

load_dotenv()

# Initialize
adapter = ESPNLeagueAdapter()

# Fetch snapshot
league_id = 123456  # Your ESPN league
year = 2025
week = 4
snapshot = adapter.fetch_snapshot(
    league_id=league_id,
    year=year,
    week=week,
    espn_s2=os.getenv('ESPN_S2'),
    swid=os.getenv('ESPN_SWID')
)

print(f'Snapshot: {snapshot.league_id}')
print(f'Teams: {snapshot.team_count}')
print(f'Players: {snapshot.total_players}')
"
```

**Expected Output**:
```
Snapshot: 123456
Teams: 10
Players: 165
```

---

## Step 3: Materialize Dagster Assets

### Sleeper League Asset

**Open Dagster UI**: http://localhost:3000

**Navigate to**: Assets → `sleeper_league_data_asset`

**Materialize**:
1. Click "Materialize" button
2. Select partition: `sleeper_987654321` (your league_id)
3. Click "Launch Run"

**Monitor**:
- Run status: Should show "SUCCESS" (green)
- Logs: Check for any warnings/errors
- Metadata: View `team_count`, `player_count`, `fetch_duration_ms`

**Verify Storage**:
```bash
ls -lh data/leagues/sleeper/987654321/$(date +%Y-%m-%d)/
```

**Expected**: `snapshot.parquet` file (~50-200 KB)

---

### ESPN League Asset

**Navigate to**: Assets → `espn_league_data_asset`

**Materialize**:
1. Click "Materialize" button
2. Select partition: `espn_123456` (your league_id)
3. Click "Launch Run"

**Monitor**: Same as Sleeper asset

**Verify Storage**:
```bash
ls -lh data/leagues/espn/123456/$(date +%Y-%m-%d)/
```

**Expected**: `snapshot.parquet` file (~50-200 KB)

---

## Step 4: Query Snapshot Data

### Load Snapshot (Python)

```python
from pathlib import Path
from src.models.league_snapshot import LeagueSnapshot

# Load today's snapshot
snapshot_path = Path('data/leagues/sleeper/987654321') / f"{datetime.now().strftime('%Y-%m-%d')}" / 'snapshot.parquet'
snapshot = LeagueSnapshot.from_parquet(snapshot_path)

print(f"League: {snapshot.league_id}")
print(f"Platform: {snapshot.platform}")
print(f"Week: {snapshot.week}")
print(f"Teams: {snapshot.team_count}")

# Access team data
for team in snapshot.teams:
    print(f"  {team.name} ({team.owner_name}): {team.record.wins}-{team.record.losses}")

# Access roster data
first_roster = snapshot.rosters[0]
print(f"\nRoster for {first_roster.team_id}:")
print(f"  Starters: {len(first_roster.starters)}")
print(f"  Bench: {len(first_roster.bench)}")
print(f"  IR: {len(first_roster.ir)}")
```

**Expected Output**:
```
League: 987654321
Platform: sleeper
Week: 4
Teams: 12
  Team A (John Doe): 3-1
  Team B (Jane Smith): 2-2
  ...

Roster for 1:
  Starters: 9
  Bench: 7
  IR: 1
```

---

### Query with DuckDB (SQL)

```bash
duckdb

# In DuckDB:
SELECT
    league_id,
    platform,
    week,
    team_count,
    total_players,
    data_quality_score
FROM read_parquet('data/leagues/sleeper/987654321/*/snapshot.parquet')
ORDER BY snapshot_timestamp DESC
LIMIT 5;
```

**Expected**: Last 5 snapshots with metadata

---

## Step 5: Validate Player ID Mapping

### Check ESPN → Sleeper Mapping

```python
from src.lib.player_id_mapper import PlayerIDMapper

mapper = PlayerIDMapper()

# Test known player (Patrick Mahomes)
espn_id = 3139477
sleeper_id = mapper.espn_to_sleeper(espn_id)
print(f"ESPN {espn_id} → Sleeper {sleeper_id}")  # Should print: 4881

# Test reverse
espn_id_back = mapper.sleeper_to_espn('4881')
print(f"Sleeper 4881 → ESPN {espn_id_back}")  # Should print: 3139477

# Load ESPN snapshot and check mappings
snapshot_path = Path('data/leagues/espn/123456') / f"{datetime.now().strftime('%Y-%m-%d')}" / 'snapshot.parquet'
snapshot = LeagueSnapshot.from_parquet(snapshot_path)

total_players = sum(len(r.all_players) for r in snapshot.rosters)
print(f"Total players in ESPN snapshot: {total_players}")
print(f"All player IDs are Sleeper canonical: {all(isinstance(p, str) for r in snapshot.rosters for p in r.all_players)}")
```

**Expected**: All player IDs should be Sleeper canonical IDs (strings like '4881', '7547')

---

## Step 6: Test Cross-League Analytics

### Query Player Across Multiple Leagues

```python
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics
from pathlib import Path
import pandas as pd

# Load player stats (Feature 003)
player_stats_path = Path('data/historical/season=2025/week=04/stats.parquet')
player_stats_df = pd.read_parquet(player_stats_path)

# Load league snapshots
sleeper_snapshot = LeagueSnapshot.from_parquet(
    Path('data/leagues/sleeper/987654321/2025-09-29/snapshot.parquet')
)
espn_snapshot = LeagueSnapshot.from_parquet(
    Path('data/leagues/espn/123456/2025-09-29/snapshot.parquet')
)

# Find player across leagues (e.g., player_id='4881' = Patrick Mahomes)
player_id = '4881'

# Check Sleeper league
in_sleeper = any(player_id in r.all_players for r in sleeper_snapshot.rosters)
print(f"Player {player_id} in Sleeper league: {in_sleeper}")

# Check ESPN league
in_espn = any(player_id in r.all_players for r in espn_snapshot.rosters)
print(f"Player {player_id} in ESPN league: {in_espn}")

# Get player stats
player_row = player_stats_df[player_stats_df['player_id'] == player_id].iloc[0]
print(f"\nPlayer: {player_row['player_name']}")
print(f"Passing yards: {player_row['passing_yards']}")
print(f"Fantasy points (PPR): {player_row['fantasy_points_ppr']}")
```

**Expected**: Player found across leagues with consistent stats

---

## Step 7: Test 7-Day Retention

### Simulate Snapshot Aging

```bash
# Create old snapshot (8 days ago)
OLD_DATE=$(date -v-8d +%Y-%m-%d)  # macOS
# OLD_DATE=$(date -d '8 days ago' +%Y-%m-%d)  # Linux

mkdir -p "data/leagues/sleeper/987654321/$OLD_DATE"
cp "data/leagues/sleeper/987654321/$(date +%Y-%m-%d)/snapshot.parquet" \
   "data/leagues/sleeper/987654321/$OLD_DATE/snapshot.parquet"

echo "Created old snapshot at: data/leagues/sleeper/987654321/$OLD_DATE/"
```

### Trigger Cleanup Asset

**Via Dagster UI**:
1. Navigate to Assets → `league_snapshot_cleanup`
2. Click "Materialize"
3. Check logs for deletion messages

**Via CLI**:
```bash
python3 -c "
from src.assets.league_snapshot_assets import league_snapshot_cleanup_asset
from dagster import build_asset_context

context = build_asset_context()
league_snapshot_cleanup_asset(context)
"
```

**Verify Cleanup**:
```bash
# Old snapshot should be deleted
ls data/leagues/sleeper/987654321/
```

**Expected**: Only snapshots from last 7 days remain

---

## Step 8: Validate On-Demand Fetch

### Manual Trigger (CLI)

```bash
python3 scripts/fetch_league_data.py \
    --platform sleeper \
    --league-id 987654321 \
    --week 4
```

**Expected Output**:
```
✓ Fetching Sleeper league 987654321, week 4
✓ League: Sunday Funday League
✓ Teams: 12
✓ Players: 198
✓ Snapshot saved: data/leagues/sleeper/987654321/2025-09-29/snapshot.parquet
✓ Duration: 1.23s
```

### Dagster Sensor (Automated)

**Configure sensor** (for daily updates):
```python
# Already configured in src/assets/league_data_assets.py
@sensor(job=league_data_materialization_job)
def daily_league_update_sensor(context):
    """Trigger league data fetch daily at 2am"""
    # Runs automatically when Dagster server is running
```

**Verify sensor**:
1. Dagster UI → Sensors → `daily_league_update_sensor`
2. Check "Enabled" toggle is ON
3. View "Last Run" timestamp

---

## Troubleshooting

### Issue: "ESPN authentication failed"

**Cause**: Expired or invalid ESPN cookies

**Fix**:
1. Get fresh cookies from browser (see Step 1)
2. Update `.env` file
3. Retry fetch

**Test**:
```bash
python3 -c "
import os
from espn_api.football import League
from dotenv import load_dotenv

load_dotenv()
try:
    league = League(123456, 2025, os.getenv('ESPN_S2'), os.getenv('ESPN_SWID'))
    print('✓ Authentication successful')
except Exception as e:
    print(f'✗ Authentication failed: {e}')
"
```

---

### Issue: "Player ID mapping failed"

**Cause**: New/unlisted player not in mapping table

**Behavior**: Non-blocking (warning logged, roster may be incomplete)

**Check logs**:
```bash
grep "Could not map" logs/league_data.log
```

**Fix**: Add manual mapping to `config/player_id_overrides.yaml`

---

### Issue: "Snapshot not created"

**Cause**: League type not supported (dynasty/keeper)

**Check**:
```python
from src.services.sleeper_league_client import SleeperLeagueClient

client = SleeperLeagueClient()
league_meta = client.get_league_metadata('987654321')
league_type = league_meta.get('settings', {}).get('type')
print(f"League type: {league_type}")  # Should be 0 (redraft)
```

**Fix**: Only regular leagues supported (dynasty/keeper skipped per spec)

---

### Issue: "Data quality score low"

**Cause**: Incomplete data (missing scores, standings, etc.)

**Check**:
```python
snapshot = LeagueSnapshot.from_parquet(snapshot_path)
print(f"Data quality: {snapshot.data_quality_score:.2%}")

# Check what's missing
print(f"Teams have standings: {all(t.standing is not None for t in snapshot.teams)}")
print(f"Rosters have starters: {all(len(r.starters) > 0 for r in snapshot.rosters)}")
print(f"Scores available: {len(snapshot.weekly_scores) > 0}")
```

**Fix**: Usually timing issue (fetch before week starts). Retry after week begins.

---

## Success Criteria

✅ Sleeper league data fetched and stored
✅ ESPN league data fetched and stored
✅ Player IDs mapped correctly (ESPN → Sleeper)
✅ Snapshots created in correct Parquet structure
✅ Cross-league analytics working (shared player data)
✅ 7-day retention enforced (old snapshots deleted)
✅ On-demand fetch working (manual trigger)
✅ Daily scheduled updates configured (sensor enabled)

**If all criteria met**: Feature 004 validated ✅

---

## Next Steps

1. **Monitor daily updates**: Check Dagster UI sensor runs
2. **Build analytics**: Use snapshots for insights (roster trends, player popularity, etc.)
3. **Extend coverage**: Add more leagues as needed
4. **Performance tuning**: Optimize parallel fetching if >10 leagues

**Feature complete!** 🎉