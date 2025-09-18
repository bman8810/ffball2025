# Research: NFL Data Ingestion System

## API Research

### NFL Data Python (nfl-data-py)
**Decision**: Primary source for teams, players, schedule, stats, results
**Rationale**:
- Comprehensive NFL data coverage with historical depth
- Active community maintenance and regular updates
- Clean pandas DataFrame output format
- Built-in caching and rate limiting
- Covers team info, roster data, play-by-play stats, weekly stats

**Alternatives considered**:
- ESPN API (unofficial, rate limits)
- NFL.com scraping (fragile, legal concerns)
- Pro Football Reference scraping (rate limits, structure changes)

### The Odds API
**Decision**: Primary source for Vegas lines and betting data
**Rationale**:
- Real-time sportsbook odds aggregation
- Covers point spreads, totals, moneylines
- Historical odds data available
- RESTful API with clear documentation
- Rate limiting: 500 requests/month free tier

**Alternatives considered**:
- Individual sportsbook APIs (limited access)
- Screen scraping sportsbooks (unreliable, TOS violations)
- Free betting data sources (incomplete, delayed)

### Sleeper API
**Decision**: Primary for injuries, backup for teams/players
**Rationale**:
- Best injury reporting with practice participation
- Real-time player status updates
- Good player trending data
- Free tier with reasonable limits
- RESTful with JSON responses

**Alternatives considered**:
- NFL injury reports (delayed, less detail)
- RotoBaller APIs (limited free tier)
- DraftKings player props (indirect injury info)

## Data Storage Architecture

### Parquet Files
**Decision**: Primary storage format for historical and bulk data
**Rationale**:
- Columnar format optimized for analytics
- Excellent compression (80-90% reduction vs CSV)
- Schema evolution support for adding fields
- Fast filtering and aggregation
- Cross-language compatibility (Python, R, SQL)

**Structure**:
```
data/
├── teams/season=2024/teams.parquet
├── players/season=2024/week=1/players.parquet
├── games/season=2024/week=1/games.parquet
├── stats/season=2024/week=1/player_stats.parquet
├── vegas_lines/date=2024-09-16/lines.parquet
└── injuries/date=2024-09-16/injuries.parquet
```

### DuckDB Analytics Engine
**Decision**: In-process analytics database for queries and transformations
**Rationale**:
- Native Parquet reading without import overhead
- SQL interface for complex analytics
- Lightweight (no server setup required)
- Excellent aggregation performance
- Python integration via pandas

**Use cases**:
- Fantasy projection calculations
- Historical trend analysis
- Data quality validation
- Cross-domain joins (players + stats + injuries)

### Excel Export
**Decision**: Export format for manual analysis and sharing
**Rationale**:
- Business user accessibility
- Formatted reports with charts
- Ad-hoc analysis capability
- Integration with existing workflows

## Orchestration Framework

### Dagster
**Decision**: Primary orchestration and workflow engine
**Rationale**:
- Asset-based architecture matches data domains well
- Built-in data lineage and observability
- Incremental materialization for efficiency
- Strong testing framework
- Automatic dependency resolution
- Web UI for monitoring and debugging

**Asset Structure**:
```
@asset
def nfl_teams() -> pd.DataFrame:
    # Fetch team data from nfl-data-py

@asset
def current_rosters(nfl_teams) -> pd.DataFrame:
    # Fetch current player rosters

@asset
def vegas_lines() -> pd.DataFrame:
    # Fetch betting lines from The Odds API

@asset
def injury_reports() -> pd.DataFrame:
    # Fetch injury data from Sleeper API

@asset
def player_projections(current_rosters, vegas_lines, injury_reports) -> pd.DataFrame:
    # Generate fantasy projections
```

**Alternatives considered**:
- Apache Airflow (heavier weight, more complex setup)
- Prefect (less mature data asset management)
- Custom cron jobs (no dependency management, poor observability)

## Data Quality and Validation

### Schema Validation
**Decision**: Pandera for DataFrame schema validation
**Rationale**:
- Pandas integration
- Statistical validation (ranges, distributions)
- Detailed error reporting
- Easy to define and maintain schemas

### Data Freshness Monitoring
**Decision**: Dagster asset freshness policies
**Rationale**:
- Built-in freshness tracking
- Automatic alerts for stale data
- Configurable per data domain
- Integration with notification systems

### Cross-Source Consistency
**Decision**: Custom validation assets comparing data across sources
**Rationale**:
- Player names and IDs must match across APIs
- Game scores should be consistent
- Injury status reconciliation between sources
- Custom business logic validation

## Error Handling and Resilience

### API Rate Limiting
**Decision**: Exponential backoff with jitter
**Rationale**:
- Respectful API usage
- Automatic retry for transient failures
- Jitter prevents thundering herd
- Configurable per API endpoint

### Failover Strategy
**Decision**: Priority-based source selection per data domain
**Rationale**:
- Primary sources defined in data coverage matrix
- Automatic fallback to backup sources
- Data quality scoring to prefer better sources
- Manual override capabilities

### Data Versioning
**Decision**: Partition-based versioning with date/season/week
**Rationale**:
- Historical data preservation
- Easy rollback capabilities
- Incremental updates without full reprocessing
- Clear data lineage tracking

## Performance Optimization

### Incremental Processing
**Decision**: Dagster incremental materialization for large datasets
**Rationale**:
- Only process new/changed data
- Maintains historical snapshots
- Faster refresh cycles
- Reduced API calls and processing time

### Parallel Processing
**Decision**: Multi-threaded API calls with async/await
**Rationale**:
- Multiple API endpoints can be called simultaneously
- Reduces total refresh time
- Configurable concurrency limits
- Better resource utilization

### Caching Strategy
**Decision**: Multi-level caching (in-memory, disk, database)
**Rationale**:
- In-memory for current session data
- Disk cache for daily data
- Database for historical trends
- Reduces redundant API calls

## Security and Compliance

### API Key Management
**Decision**: Environment variables with optional secrets management
**Rationale**:
- No secrets in code repository
- Easy deployment configuration
- Support for cloud secret managers
- Local development friendly

### Data Privacy
**Decision**: No PII collection, only public NFL data
**Rationale**:
- Public sports statistics only
- No personal information beyond player names
- Compliance with data usage terms
- Minimal privacy risk

## Testing Strategy

### Unit Testing
**Decision**: pytest with dagster testing utilities
**Rationale**:
- Test individual asset functions
- Mock API responses for reliability
- Schema validation testing
- Data transformation logic testing

### Integration Testing
**Decision**: Real API calls with test data validation
**Rationale**:
- Verify API contract compliance
- Test error handling with real failures
- Validate data consistency across sources
- Performance testing under load

### Contract Testing
**Decision**: API response schema validation
**Rationale**:
- Detect breaking changes early
- Ensure data quality standards
- Document expected data formats
- Support automated monitoring