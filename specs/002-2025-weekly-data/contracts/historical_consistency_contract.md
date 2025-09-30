# Contract: 2025 Historical Consistency

**Purpose**: Ensure 2025 weekly data integrates seamlessly with 2020-2024 historical data
**Scope**: Data format, query compatibility, analytics consistency
**Critical**: Backward compatibility for existing analytics and reporting

## Data Consistency Contract

**Schema Compatibility**:
- 2025 data MUST use identical column names as 2020-2024
- Data types MUST be compatible across all seasons
- Partitioning strategy MUST follow existing season/week pattern
- File formats MUST remain Parquet with same compression

**Query Compatibility**:
```sql
-- This query MUST work identically for 2025 and historical data
SELECT
    season, week, position,
    AVG(fantasy_points) as avg_points,
    COUNT(*) as player_count
FROM weekly_stats
WHERE season IN (2020, 2021, 2022, 2023, 2024, 2025)
GROUP BY season, week, position
ORDER BY season, week, position
```

**Analytics Consistency**:
- Fantasy point calculations MUST match historical methodology
- Statistical aggregations MUST produce comparable results
- Performance metrics MUST maintain same scale and meaning
- Data freshness indicators MUST follow same patterns

## Format Standardization Contract

**Column Order** (MUST match historical):
```python
STANDARD_COLUMN_ORDER = [
    'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
    'passing_yards', 'passing_tds', 'passing_interceptions',
    'passing_attempts', 'passing_completions',
    'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
    'receiving_yards', 'receiving_tds', 'receptions', 'targets',
    'fantasy_points', 'fantasy_points_ppr', 'games_played'
]
```

**Data Type Mapping** (MUST be identical):
```python
HISTORICAL_DTYPES = {
    'player_id': 'string',
    'player_name': 'string',
    'position': 'string',
    'team_id': 'string',
    'week': 'int64',
    'season': 'int64',
    'passing_yards': 'float64',
    'fantasy_points': 'float64',
    'fantasy_points_ppr': 'float64',
    'games_played': 'int64'
}
```

**Null Handling** (MUST match historical patterns):
- Missing stats → 0.0 (not NULL)
- Bye weeks → games_played = 0, stats = 0.0
- Injured players → partial stats allowed, games_played = 1 if any stats > 0

## Fantasy Points Contract

**Standard Fantasy Points Formula** (MUST be identical):
```python
def calculate_fantasy_points(stats):
    return (
        stats['passing_yards'] * 0.04 +
        stats['passing_tds'] * 4 +
        stats['passing_interceptions'] * -2 +
        stats['rushing_yards'] * 0.1 +
        stats['rushing_tds'] * 6 +
        stats['rushing_fumbles'] * -2 +
        stats['receiving_yards'] * 0.1 +
        stats['receiving_tds'] * 6
    )
```

**PPR Fantasy Points Formula** (MUST be identical):
```python
def calculate_ppr_fantasy_points(stats):
    return calculate_fantasy_points(stats) + stats['receptions'] * 1.0
```

**Validation Rules**:
- PPR points MUST always be >= standard points
- Points MUST be calculated to 1 decimal place precision
- Negative points allowed (due to interceptions/fumbles)

## Integration Contract

**File Path Structure** (MUST follow existing pattern):
```
data/weekly_stats/
├── season=2020/week=01/weekly_stats.parquet
├── season=2020/week=02/weekly_stats.parquet
├── ...
├── season=2024/week=18/weekly_stats.parquet
└── season=2025/week=01/weekly_stats.parquet  # NEW
```

**Metadata Consistency**:
- Parquet schema MUST be identical across seasons
- File compression MUST use same settings (snappy)
- Partition columns MUST be consistent (season, week)

**Performance Contract**:
- Query performance MUST not degrade with 2025 data addition
- File sizes MUST be comparable to historical weekly files
- Memory usage MUST remain within existing operational limits

## Testing Contract

**Cross-Season Validation Tests**:
```python
def test_schema_consistency_across_seasons():
    # Load 2024 and 2025 data
    df_2024 = load_weekly_stats(season=2024, week=1)
    df_2025 = load_weekly_stats(season=2025, week=1)

    # Schema must be identical
    assert df_2024.dtypes.equals(df_2025.dtypes)
    assert df_2024.columns.equals(df_2025.columns)

def test_fantasy_points_calculation_consistency():
    # Fantasy points calculation must be identical
    # across all seasons
    pass

def test_query_performance_consistency():
    # Multi-season queries must perform similarly
    # with and without 2025 data
    pass
```

**Regression Test Scenarios**:
1. **Multi-season Analytics**: Verify existing reports work with 2025 data
2. **Query Performance**: Ensure no degradation in multi-season queries
3. **Data Export**: Verify existing export scripts handle 2025 data
4. **Aggregation Logic**: Confirm season-over-season comparisons work
5. **Data Pipeline**: Verify existing Dagster assets continue working

## Error Handling Contract

**Backward Compatibility**:
- Existing code MUST continue working without modification
- Analytics queries MUST produce expected results
- Data exports MUST include 2025 data seamlessly
- Performance monitoring MUST track 2025 data quality

**Failure Modes**:
- Schema mismatch → Fail fast with clear error message
- Data type incompatibility → Log error, skip problematic records
- Fantasy points calculation error → Alert and use fallback calculation
- Query performance degradation → Log warning, continue operation