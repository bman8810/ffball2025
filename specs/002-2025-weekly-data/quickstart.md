# Quickstart: 2025 Weekly Data Pipeline Integration

**Feature**: Add current 2025 NFL weekly statistics to existing pipeline
**Timeline**: Implementation ready after Phase 2 task completion
**User Impact**: Current season data available alongside historical (2020-2024)

## What This Feature Provides

**For Fantasy Analysts**:
- Current 2025 weekly statistics for all active NFL players
- Same data format and metrics as historical seasons (2020-2024)
- Daily automatic updates via Dagster pipeline
- Seamless integration with existing analytics and reports

**For Data Pipeline Operators**:
- New Dagster assets for 2025 data collection and validation
- Automated daily processing using Sleeper API
- Health monitoring and error tracking for current season data
- Consistent data quality validation using existing standards

## Quick Verification (After Implementation)

**1. Check Data Availability**:
```bash
# Verify 2025 players are loaded
python3 -c "
import pandas as pd
df = pd.read_parquet('data/players/season=2025/players.parquet')
print(f'2025 Players: {len(df)} active fantasy players')
print(df['position'].value_counts())
"

# Check weekly stats (Week 3 example)
python3 -c "
import pandas as pd
from pathlib import Path
week3_file = Path('data/weekly_stats/season=2025/week=03/weekly_stats.parquet')
if week3_file.exists():
    df = pd.read_parquet(week3_file)
    print(f'Week 3 Stats: {len(df)} player records')
    print(f'Top scorers: {df.nlargest(5, \"fantasy_points_ppr\")[[\"player_name\", \"position\", \"fantasy_points_ppr\"]].to_string()}')
else:
    print('Week 3 data not yet available')
"
```

**2. Verify Pipeline Integration**:
```bash
# Check Dagster assets
dagster asset list | grep 2025

# Verify asset materialization
dagster asset materialize --select weekly_2025_asset
```

**3. Test Multi-Season Queries**:
```bash
# Verify historical consistency
python3 -c "
import pandas as pd
import duckdb

# Test multi-season query
conn = duckdb.connect()
result = conn.execute('''
    SELECT season, COUNT(*) as player_count, AVG(fantasy_points) as avg_points
    FROM read_parquet(\"data/weekly_stats/season=*/week=03/weekly_stats.parquet\")
    GROUP BY season ORDER BY season
''').fetchdf()
print('Multi-season Week 3 comparison:')
print(result.to_string())
"
```

## Expected Results (After Implementation)

**Data Volume**:
- ~800-900 active 2025 fantasy players
- ~300-400 weekly stat records per week (accounting for bye weeks)
- Data updates daily with <24 hour latency

**Performance Targets**:
- Asset materialization: <30 minutes per week
- Analytics queries: <2 seconds for single-week data
- Multi-season comparisons: <5 seconds for up to 5 seasons

**Data Quality**:
- 100% schema compliance with historical format
- Fantasy points calculations within 0.1 point accuracy
- Zero data loss during daily updates

## Integration Points

**Existing Analytics** (Should work without modification):
- Season comparison reports
- Player performance trending
- Position-based analytics
- Fantasy point projections

**New Capabilities** (Enabled by 2025 data):
- Current season player rankings
- Week-over-week 2025 performance tracking
- Real-time roster recommendations
- Current vs historical performance comparisons

## Monitoring and Alerts

**Data Freshness** (Automated monitoring):
- Alert if 2025 data is >24 hours stale
- Warning if weekly update fails
- Success confirmation for completed updates

**Data Quality** (Automated validation):
- Schema validation for all new weekly data
- Fantasy points calculation verification
- Cross-season consistency checks

## Support and Troubleshooting

**Common Issues**:
- *"No 2025 data showing"* → Check Sleeper API connectivity and FailoverManager status
- *"Fantasy points don't match"* → Verify calculation logic matches historical methodology
- *"Query performance slow"* → Check if indexes need rebuilding after data addition

**Debug Commands**:
```bash
# Check API connectivity
python3 -c "from src.services.sleeper_api_client import SleeperAPIClient; client = SleeperAPIClient(); print(client.check_health())"

# Verify asset status
dagster asset list --asset-selection weekly_2025_asset

# Check validation logs
grep "2025" logs/dagster.log | tail -20
```

**Emergency Procedures**:
- If 2025 data corrupts: Restore from previous day's backup
- If API fails: FailoverManager automatically handles fallback
- If validation fails: Alert is sent, pipeline continues with cached data

## Next Steps (User Actions)

**After Implementation**:
1. **Verify**: Run quick verification commands above
2. **Monitor**: Check daily update success for first week
3. **Validate**: Compare 2025 fantasy points with external sources
4. **Integrate**: Update any custom analytics to include 2025 data
5. **Schedule**: Confirm daily Dagster schedule is running correctly

**Ongoing Usage**:
- Monitor data freshness alerts
- Review weekly data quality reports
- Update roster analysis to include current season trends
- Leverage real-time data for competitive advantages

## Timeline Expectations

**Daily Operations**:
- Data updates: Automated, typically complete by 8 AM EST
- Validation: Runs immediately after data collection
- Alerts: Sent within 15 minutes of any issues

**Weekly Operations**:
- Manual verification recommended for first month
- Performance monitoring and optimization as needed
- User feedback collection and feature refinement