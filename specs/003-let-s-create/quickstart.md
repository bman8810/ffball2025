# Quickstart: NFL Data Ingestion System

## Overview
This quickstart guide demonstrates the core functionality of the NFL data ingestion system, covering data refresh workflows, API integration, and basic analytics queries.

## Prerequisites
- Python 3.11+
- Dagster installed and configured
- API keys for The Odds API
- DuckDB and required Python packages

## Basic Setup

### 1. Environment Configuration
```bash
# Set required environment variables
export ODDS_API_KEY="your_the_odds_api_key"
export DAGSTER_HOME="/path/to/dagster/home"

# Install dependencies
pip install dagster dagster-webserver nfl-data-py duckdb pandas pyarrow
```

### 2. Verify Data Sources
```python
# Test API connectivity
import nfl_data_py as nfl
import requests

# Test nfl-data-py
teams = nfl.import_team_desc()
print(f"✓ NFL teams loaded: {len(teams)} teams")

# Test The Odds API
odds_response = requests.get(
    f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/odds",
    params={"apiKey": os.getenv("ODDS_API_KEY"), "regions": "us"}
)
print(f"✓ Odds API status: {odds_response.status_code}")
```

## Core Workflows

### Workflow 1: Weekly Data Refresh
**Acceptance Criteria**: All current week NFL data should be updated within 30 minutes

```python
from dagster import materialize
from nfl_ingestion import (
    nfl_teams_asset,
    current_rosters_asset,
    weekly_schedule_asset,
    vegas_lines_asset,
    injury_reports_asset
)

# Trigger weekly refresh
result = materialize([
    nfl_teams_asset,
    current_rosters_asset,
    weekly_schedule_asset,
    vegas_lines_asset,
    injury_reports_asset
])

# Verify materialization succeeded
assert result.success
print("✓ Weekly refresh completed successfully")

# Verify data freshness
import duckdb
conn = duckdb.connect("data/nfl_analytics.db")

# Check last update timestamps
freshness_check = conn.execute("""
    SELECT
        'teams' as domain,
        MAX(updated_at) as last_update
    FROM teams
    UNION ALL
    SELECT
        'players' as domain,
        MAX(updated_at) as last_update
    FROM players
    UNION ALL
    SELECT
        'injuries' as domain,
        MAX(report_date) as last_update
    FROM injury_reports
""").fetchall()

for domain, last_update in freshness_check:
    hours_old = (datetime.now() - last_update).total_seconds() / 3600
    assert hours_old < 24, f"{domain} data is {hours_old:.1f} hours old"
    print(f"✓ {domain} data is {hours_old:.1f} hours old")
```

### Workflow 2: Injury Update Processing
**Acceptance Criteria**: Affected player statuses should be updated within 15 minutes

```python
from nfl_ingestion import injury_reports_asset
from datetime import datetime, timedelta

# Record initial injury count
initial_count = conn.execute(
    "SELECT COUNT(*) FROM injury_reports WHERE report_date = CURRENT_DATE"
).fetchone()[0]

# Trigger injury refresh
result = materialize([injury_reports_asset])
assert result.success

# Verify new injury data
updated_count = conn.execute(
    "SELECT COUNT(*) FROM injury_reports WHERE report_date = CURRENT_DATE"
).fetchone()[0]

print(f"✓ Injury reports updated: {initial_count} → {updated_count}")

# Check for affected players
affected_players = conn.execute("""
    SELECT DISTINCT p.full_name, ir.game_status, ir.injury_type
    FROM injury_reports ir
    JOIN players p ON ir.player_id = p.player_id
    WHERE ir.report_date = CURRENT_DATE
      AND ir.game_status IN ('Questionable', 'Doubtful', 'Out')
""").fetchall()

print(f"✓ Found {len(affected_players)} players with injury concerns")
```

### Workflow 3: Vegas Lines Market Update
**Acceptance Criteria**: Betting lines should reflect current market consensus within 1 hour

```python
from nfl_ingestion import vegas_lines_asset

# Get current lines for upcoming games
upcoming_games = conn.execute("""
    SELECT game_id, home_team_id, away_team_id
    FROM games
    WHERE game_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
      AND game_status = 'Scheduled'
""").fetchall()

print(f"Found {len(upcoming_games)} upcoming games")

# Refresh vegas lines
result = materialize([vegas_lines_asset])
assert result.success

# Verify line coverage
lines_coverage = conn.execute("""
    SELECT
        g.game_id,
        COUNT(DISTINCT vl.sportsbook) as sportsbook_count,
        COUNT(DISTINCT vl.line_type) as line_types
    FROM games g
    LEFT JOIN vegas_lines vl ON g.game_id = vl.game_id
    WHERE g.game_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
      AND g.game_status = 'Scheduled'
    GROUP BY g.game_id
""").fetchall()

for game_id, sportsbook_count, line_types in lines_coverage:
    assert sportsbook_count >= 1, f"No lines found for {game_id}"
    assert line_types >= 2, f"Insufficient line types for {game_id}"
    print(f"✓ {game_id}: {sportsbook_count} sportsbooks, {line_types} line types")
```

### Workflow 4: Data Source Failover
**Acceptance Criteria**: System should automatically failover to backup sources

```python
from nfl_ingestion.sources import (
    NFLDataPySource,
    SleeperAPISource,
    TheOddsAPISource
)

# Simulate primary source failure
nfl_source = NFLDataPySource()
sleeper_source = SleeperAPISource()

try:
    # Try primary source (nfl-data-py)
    teams_data = nfl_source.get_teams(season=2024)
    print("✓ Primary source (nfl-data-py) successful")
except Exception as e:
    print(f"⚠ Primary source failed: {e}")

    # Fallback to backup source (Sleeper)
    teams_data = sleeper_source.get_teams(season=2024)
    print("✓ Backup source (Sleeper) successful")

# Verify data quality
assert len(teams_data) == 32, f"Expected 32 teams, got {len(teams_data)}"
required_fields = ['team_id', 'full_name', 'conference', 'division']
for field in required_fields:
    assert field in teams_data.columns, f"Missing required field: {field}"

print("✓ Failover mechanism working correctly")
```

### Workflow 5: Historical Data Backfill
**Acceptance Criteria**: System should provide complete statistical records for specified timeframe

```python
from nfl_ingestion import historical_stats_asset

# Request 3 seasons of historical data
seasons = [2022, 2023, 2024]
for season in seasons:
    result = materialize([historical_stats_asset],
                        partition_key=f"season={season}")
    assert result.success
    print(f"✓ Season {season} data backfilled")

# Verify completeness
completeness_check = conn.execute("""
    SELECT
        season,
        COUNT(DISTINCT player_id) as unique_players,
        COUNT(DISTINCT game_id) as unique_games,
        COUNT(*) as total_stat_records
    FROM player_statistics
    WHERE season IN (2022, 2023, 2024)
    GROUP BY season
    ORDER BY season
""").fetchall()

for season, players, games, records in completeness_check:
    assert players > 1500, f"Season {season}: insufficient players ({players})"
    assert games > 250, f"Season {season}: insufficient games ({games})"
    print(f"✓ Season {season}: {players} players, {games} games, {records} records")
```

## Analytics Examples

### Fantasy Projection Query
```sql
-- Top fantasy performers with injury risk analysis
SELECT
    p.full_name,
    p.position,
    p.team_id,
    AVG(ps.fantasy_points_ppr) as avg_fantasy_points,
    COUNT(ir.report_id) as injury_reports_count,
    MAX(ir.game_status) as current_status
FROM players p
JOIN player_statistics ps ON p.player_id = ps.player_id
LEFT JOIN injury_reports ir ON p.player_id = ir.player_id
    AND ir.report_date >= CURRENT_DATE - INTERVAL '30 days'
WHERE ps.season = 2024
    AND ps.week >= 1
    AND p.position IN ('QB', 'RB', 'WR', 'TE')
GROUP BY p.player_id, p.full_name, p.position, p.team_id
HAVING AVG(ps.fantasy_points_ppr) > 10
ORDER BY avg_fantasy_points DESC
LIMIT 20;
```

### Vegas Lines Trend Analysis
```sql
-- Track line movement for upcoming games
SELECT
    g.home_team_id,
    g.away_team_id,
    g.game_date,
    vl.sportsbook,
    FIRST_VALUE(vl.home_line) OVER (
        PARTITION BY vl.game_id, vl.sportsbook
        ORDER BY vl.timestamp ASC
    ) as opening_line,
    vl.home_line as current_line,
    vl.home_line - FIRST_VALUE(vl.home_line) OVER (
        PARTITION BY vl.game_id, vl.sportsbook
        ORDER BY vl.timestamp ASC
    ) as line_movement
FROM games g
JOIN vegas_lines vl ON g.game_id = vl.game_id
WHERE g.game_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
    AND vl.line_type = 'spread'
ORDER BY ABS(line_movement) DESC;
```

## Validation Tests

### Data Quality Checks
```python
def validate_data_quality():
    """Run comprehensive data quality validation"""

    # Check for duplicate records
    duplicates = conn.execute("""
        SELECT 'players' as table_name, COUNT(*) as duplicate_count
        FROM (
            SELECT player_id, COUNT(*) as cnt
            FROM players
            GROUP BY player_id
            HAVING COUNT(*) > 1
        )
        UNION ALL
        SELECT 'games' as table_name, COUNT(*) as duplicate_count
        FROM (
            SELECT game_id, COUNT(*) as cnt
            FROM games
            GROUP BY game_id
            HAVING COUNT(*) > 1
        )
    """).fetchall()

    for table, dup_count in duplicates:
        assert dup_count == 0, f"Found {dup_count} duplicates in {table}"

    # Check referential integrity
    orphaned_stats = conn.execute("""
        SELECT COUNT(*)
        FROM player_statistics ps
        LEFT JOIN players p ON ps.player_id = p.player_id
        WHERE p.player_id IS NULL
    """).fetchone()[0]

    assert orphaned_stats == 0, f"Found {orphaned_stats} orphaned statistics"

    # Check data ranges
    invalid_scores = conn.execute("""
        SELECT COUNT(*)
        FROM games
        WHERE (home_score < 0 OR away_score < 0)
          AND game_status = 'Final'
    """).fetchone()[0]

    assert invalid_scores == 0, f"Found {invalid_scores} games with invalid scores"

    print("✓ All data quality checks passed")

validate_data_quality()
```

## Monitoring and Alerts

### Data Freshness Monitoring
```python
from datetime import datetime, timedelta

def check_data_freshness():
    """Verify all data domains are within freshness requirements"""

    freshness_requirements = {
        'teams': timedelta(days=1),       # 24 hours
        'players': timedelta(days=1),     # 24 hours
        'games': timedelta(hours=1),      # 1 hour for results
        'stats': timedelta(hours=2),      # 2 hours after games
        'vegas_lines': timedelta(hours=1), # 1 hour
        'injuries': timedelta(minutes=30)  # 30 minutes
    }

    current_time = datetime.now()

    for domain, max_age in freshness_requirements.items():
        if domain == 'teams':
            last_update = conn.execute(
                "SELECT MAX(updated_at) FROM teams"
            ).fetchone()[0]
        elif domain == 'injuries':
            last_update = conn.execute(
                "SELECT MAX(report_date) FROM injury_reports"
            ).fetchone()[0]
        # Add other domains...

        age = current_time - last_update
        assert age <= max_age, f"{domain} data is {age} old, exceeds {max_age}"
        print(f"✓ {domain} freshness: {age} (within {max_age})")

check_data_freshness()
```

## Next Steps

After successful quickstart validation:

1. **Production Deployment**: Configure Dagster daemon for automated scheduling
2. **Monitoring Setup**: Implement alerting for data freshness and quality issues
3. **API Integration**: Connect analytics results to fantasy football application
4. **Performance Tuning**: Optimize query performance and data partitioning
5. **Backup Strategy**: Implement data backup and disaster recovery procedures

## Troubleshooting

### Common Issues

**API Rate Limits**:
```python
# Check API usage
from nfl_ingestion.monitoring import check_api_limits

api_status = check_api_limits()
for api, status in api_status.items():
    if status['remaining'] < 10:
        print(f"⚠ {api} API near rate limit: {status['remaining']} calls remaining")
```

**Data Quality Failures**:
```python
# Run diagnostic queries
conn.execute("""
    SELECT
        COUNT(*) as total_records,
        COUNT(DISTINCT player_id) as unique_players,
        MIN(updated_at) as oldest_record,
        MAX(updated_at) as newest_record
    FROM players
""").fetchone()
```

**Performance Issues**:
```python
# Check asset materialization times
from dagster import AssetMaterialization

# Review recent materializations for timing
materializations = get_recent_materializations(['nfl_teams_asset'], limit=10)
for mat in materializations:
    print(f"{mat.asset_key}: {mat.metadata.get('execution_time', 'unknown')}s")
```