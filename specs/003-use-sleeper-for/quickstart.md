# Quickstart: Sleeper API Data Standardization

## Overview
This guide validates the enhanced NFL statistics data model with all 151+ Sleeper API fields, replacing the mixed-source approach with a unified Sleeper-based system.

## Prerequisites
- Python 3.9+ environment
- Access to Sleeper API (no auth required)
- Existing nfl_data_py data for comparison (optional)
- Dagster development environment

## Quick Validation Steps

### 1. Verify Enhanced Data Model
```bash
# Test enhanced player statistics model
python -c "
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics
from src.lib.field_mapper import get_all_sleeper_fields

# Verify all 151+ fields are available
fields = get_all_sleeper_fields()
print(f'✅ Enhanced model supports {len(fields)} fields')

# Test model validation
sample_data = {
    'player_id': '4984',
    'player_name': 'Josh Allen',
    'position': 'QB',
    'team_id': 'BUF',
    'week': 3,
    'season': 2025,
    'games_played': 1,
    'passing_yards': 213.0,
    'passing_tds': 3,
    'pass_rtg': 134.1,
    'off_snp': 61,
    'fga': 0,
    'idp_tkl': 0
}

player_stats = EnhancedPlayerStatistics(**sample_data)
print(f'✅ Model validation successful: {player_stats.player_name}')
"
```

### 2. Test Sleeper API Enhanced Client
```bash
# Test enhanced API client with full field support
python -c "
from src.services.sleeper_enhanced_client import SleeperEnhancedClient
import json

client = SleeperEnhancedClient()

# Test current week data fetch
stats = client.get_enhanced_weekly_stats(season=2025, week=3)
print(f'✅ Fetched {len(stats)} players with enhanced fields')

# Verify field availability
if len(stats) > 0:
    sample_player = stats.iloc[0]
    enhanced_fields = [col for col in stats.columns if col not in [
        'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
        'passing_yards', 'rushing_yards', 'receiving_yards', 'fantasy_points'
    ]]
    print(f'✅ Available enhanced fields: {len(enhanced_fields)}')
    print(f'   Examples: {enhanced_fields[:5]}')
"
```

### 3. Test Historical Data Access
```bash
# Verify historical data availability through Sleeper
python -c "
from src.services.sleeper_enhanced_client import SleeperEnhancedClient

client = SleeperEnhancedClient()

# Test historical seasons
for season in [2020, 2021, 2022, 2023, 2024]:
    try:
        stats = client.get_enhanced_weekly_stats(season=season, week=1)
        print(f'✅ Season {season}: {len(stats)} players available')
    except Exception as e:
        print(f'❌ Season {season}: {str(e)}')
"
```

### 4. Validate Data Consistency
```bash
# Compare traditional vs enhanced field access
python -c "
from src.services.data_consistency_validator import DataConsistencyValidator

validator = DataConsistencyValidator()

# Test field mapping consistency
result = validator.validate_field_mapping(
    season=2024,
    week=1,
    traditional_fields=['passing_yards', 'rushing_yards', 'receiving_yards'],
    enhanced_fields=['pass_yd', 'rush_yd', 'rec_yd']
)

print(f'✅ Field mapping validation score: {result.consistency_score:.3f}')
print(f'✅ Correlation coefficients: {result.correlations}')

if result.consistency_score > 0.95:
    print('✅ Data consistency validation PASSED')
else:
    print('❌ Data consistency validation FAILED')
"
```

### 5. Test Migration Capability
```bash
# Test single week migration
python -c "
from src.services.historical_migrator import HistoricalMigrator
from src.models.migration_record import MigrationRecord

migrator = HistoricalMigrator()

# Test migration for recent week
migration_result = migrator.migrate_week(
    season=2024,
    week=1,
    source_type='nfl_data_py',
    destination_format='sleeper_enhanced',
    validation_level='standard'
)

print(f'✅ Migration completed: {migration_result.records_migrated} records')
print(f'✅ Validation score: {migration_result.validation_score:.3f}')
print(f'✅ Processing time: {migration_result.processing_time_seconds:.1f}s')

if migration_result.validation_score > 0.90:
    print('✅ Migration validation PASSED')
else:
    print('❌ Migration validation FAILED')
"
```

### 6. Test Enhanced Analytics Capabilities
```bash
# Demonstrate new analytics capabilities
python -c "
from src.services.sleeper_enhanced_client import SleeperEnhancedClient
import pandas as pd

client = SleeperEnhancedClient()
stats = client.get_enhanced_weekly_stats(season=2025, week=3)

if len(stats) > 0:
    # Kicking efficiency analysis
    kickers = stats[stats['position'] == 'K']
    if len(kickers) > 0:
        avg_fg_pct = kickers['fgm_pct'].mean()
        print(f'✅ Kicking analytics: Avg FG% = {avg_fg_pct:.1f}%')

    # Snap count analysis
    skill_players = stats[stats['position'].isin(['QB', 'RB', 'WR', 'TE'])]
    avg_snaps = skill_players['off_snp'].mean()
    print(f'✅ Usage analytics: Avg offensive snaps = {avg_snaps:.1f}')

    # Air yards analysis
    receivers = stats[stats['position'].isin(['WR', 'TE'])]
    if len(receivers) > 0:
        avg_air_yards = receivers['rec_air_yd'].mean()
        print(f'✅ Advanced metrics: Avg air yards = {avg_air_yards:.1f}')

    print('✅ Enhanced analytics capabilities validated')
"
```

### 7. Test Dagster Asset Integration
```bash
# Test enhanced weekly asset materialization
python -c "
from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset
from dagster import build_asset_context

# Test asset materialization
context = build_asset_context(partition_key='2025_W03')
result = enhanced_weekly_2025_asset(context)

print(f'✅ Enhanced asset materialized: {len(result)} records')
print(f'✅ Field count: {len(result.columns)} total fields')

# Verify enhanced fields are present
enhanced_field_count = len([col for col in result.columns if col not in [
    'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
    'passing_yards', 'rushing_yards', 'receiving_yards', 'fantasy_points'
]])
print(f'✅ Enhanced fields available: {enhanced_field_count}')

if enhanced_field_count > 100:
    print('✅ Enhanced Dagster asset integration PASSED')
else:
    print('❌ Enhanced Dagster asset integration FAILED')
"
```

## Expected Results

### ✅ Success Criteria
- Enhanced model supports 151+ fields
- Sleeper API client fetches historical data (2020-2024)
- Field mapping consistency score > 0.95
- Migration validation score > 0.90
- Enhanced analytics demonstrate new capabilities
- Dagster assets materialize with 100+ enhanced fields

### 📊 Performance Benchmarks
- API response time: < 30 seconds per week
- Migration rate: > 100 records/second
- Memory usage: < 500MB during migration
- Data consistency: > 95% correlation for overlapping fields

### 🔍 Validation Checkpoints
1. **Data Model**: All enhanced fields validate correctly
2. **API Client**: Historical data accessible for all seasons
3. **Field Mapping**: Traditional fields map consistently to enhanced
4. **Migration**: Single week migration completes successfully
5. **Analytics**: New field categories enable advanced analysis
6. **Integration**: Dagster assets work with enhanced data model

## Common Issues & Solutions

### Issue: API Rate Limiting
```bash
# Solution: Implement exponential backoff
from src.lib.rate_limiter import RateLimiter
limiter = RateLimiter(max_requests=900, per_minutes=1)
# API calls automatically throttled
```

### Issue: Memory Usage During Migration
```bash
# Solution: Use batch processing
migrator.migrate_season(
    season=2024,
    batch_size=50,  # Reduce from default 100
    use_checkpoints=True
)
```

### Issue: Data Validation Failures
```bash
# Solution: Check field mapping configuration
from src.models.field_mapping_schema import FieldMappingSchema
mapping = FieldMappingSchema.get_version("2.0.0")
mapping.validate_field_compatibility()
```

## Next Steps

1. **Run Full Migration**: Execute complete historical migration for all seasons
2. **Update Analytics**: Modify existing queries to use enhanced fields
3. **Create Dashboards**: Build new analytics dashboards with enhanced metrics
4. **Monitor Performance**: Set up monitoring for API usage and data quality
5. **Document Fields**: Create comprehensive field documentation for analysts

## Troubleshooting

If any validation step fails:
1. Check API connectivity: `curl https://api.sleeper.app/v1/players/nfl`
2. Verify Python dependencies: `pip install -r requirements.txt`
3. Check Dagster environment: `dagster dev --help`
4. Review logs: `tail -f logs/migration.log`

For additional help, see:
- [Data Model Documentation](data-model.md)
- [API Contracts](contracts/)
- [Migration Guide](../migration-guide.md)