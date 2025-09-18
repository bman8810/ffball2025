# NFL Fantasy Football Data Pipeline Development Guidelines

Auto-generated from feature plan 003-let-s-create. Last updated: 2025-09-17

## Active Technologies

**Language/Version**: Python 3.9+ (venv: .venv)
**Primary Dependencies**: Dagster (orchestration), DuckDB (analytics), nfl-data-py, requests (API clients), pandera (schema validation), sqlalchemy (ORM)
**Storage**: Parquet files (primary), SQLite/DuckDB (analytics/queries), Excel files (export)
**Testing**: pytest with dagster testing utilities, coverage reporting, contract tests
**Target Platform**: Linux/macOS server, containerized deployment
**Environment**: Virtual environment (.venv) with all dependencies installed

## Project Structure
```
src/
├── api/            # REST API endpoints (partially implemented)
├── assets/         # Dagster assets for data pipeline
├── cli/            # Command-line interfaces
├── ffball2025/     # Core business logic modules
├── lib/            # Reusable libraries (DuckDB analytics, etc.)
├── models/         # Pydantic data models and schemas
├── orchestration/  # Dagster orchestration configuration
└── services/       # API clients and business logic

tests/
├── contract/       # API contract tests (TDD - many failing)
├── integration/    # Cross-system integration tests
├── performance/    # Performance and load tests
└── unit/          # Unit tests

data/              # Parquet file storage (populated with real data)
├── teams/season=2024/
├── players/season=2024/week=1/
├── games/season=2024/week=1/
├── stats/season=2024/week=1/position=QB/
├── vegas_lines/date=2024-09-16/sportsbook=DraftKings/
├── injuries/date=2024-09-16/
└── weather/season=2024/week=1/

.venv/             # Virtual environment with all dependencies
dagster_config/    # Dagster configuration files
logs/              # Application logs
```

## Data Sources and API Integration

### Data Coverage Matrix
| Domain      | nfl-data-py | The Odds API | Sleeper API |
|-------------|-------------|--------------|-------------|
| Teams       | ✅ Primary   | ❌            | ✅ Backup    |
| Players     | ✅ Primary   | ❌            | ✅ Backup    |
| Schedule    | ✅ Primary   | ✅ Games only | ❌           |
| Stats       | ✅ Primary   | ❌            | ✅ Backup    |
| Results     | ✅ Primary   | ✅ Scores     | ❌           |
| Vegas Lines | ❌           | ✅ Primary    | ❌           |
| Injuries    | ⚠️ Limited  | ❌            | ✅ Primary   |
| Weather     | ⚠️ Basic    | ❌            | ❌           |

### API Usage Guidelines
- **nfl-data-py**: Primary for comprehensive NFL data, use built-in caching
- **The Odds API**: Primary for betting lines, respect 500 requests/month limit
- **Sleeper API**: Primary for injuries, backup for player data
- Implement exponential backoff for all API calls
- Use priority-based failover: Primary → Backup → Manual intervention

## Commands

### Dagster Operations
```bash
# Start Dagster daemon for scheduled jobs
dagster-daemon run

# Materialize specific assets
dagster asset materialize --asset nfl_teams_asset
dagster asset materialize --asset current_rosters_asset
dagster asset materialize --asset vegas_lines_asset

# View asset lineage in web UI
dagster-webserver

# Run data quality validation
dagster asset materialize --asset data_quality_checks
```

### Data Export
```bash
# Export to Excel for analysis
python -m nfl_analytics.export --format excel --output reports/weekly_analysis.xlsx

# Query with DuckDB
duckdb data/nfl_analytics.db "SELECT * FROM player_projections WHERE week = 1"
```

### Testing
```bash
# Activate virtual environment first
source .venv/bin/activate

# Run contract tests (TDD - must fail first)
python -m pytest tests/contract/ -v

# Run integration tests with real APIs
python -m pytest tests/integration/ -v --api-live

# Run unit tests only
python -m pytest tests/unit/ -v

# Run full test suite with coverage
python -m pytest tests/ -v --cov=src/

# Run specific test categories
python -m pytest -m unit tests/
python -m pytest -m integration tests/
```

## Code Style

### Python Standards
- Use type hints for all function signatures
- Follow PEP 8 with line length 100 characters
- Use Pydantic for data validation models
- Use Pandera for DataFrame schema validation
- Structure Dagster assets with clear dependencies

### Dagster Patterns
```python
@asset(
    partitions_def=WeeklyPartitionsDefinition(start_date="2024-09-01"),
    metadata={"refresh_frequency": "daily"}
)
def player_stats_asset(context, current_rosters: pd.DataFrame) -> pd.DataFrame:
    """Fetch player statistics with automatic dependency resolution"""
    week = context.partition_key
    # Implementation here
```

### Error Handling
- Use structured logging for all operations
- Implement circuit breaker pattern for API calls
- Log data quality metrics for monitoring
- Raise specific exceptions for different failure modes

## Testing Requirements

### TDD Workflow (NON-NEGOTIABLE)
1. Write failing contract test first
2. Write failing integration test
3. Write failing unit test
4. Implement minimum code to pass tests
5. Refactor while keeping tests green

### Test Categories
- **Contract Tests**: API response schemas, Dagster asset contracts
- **Integration Tests**: Real API calls, cross-source data consistency
- **Unit Tests**: Individual function logic, data transformations
- Use real dependencies (actual DuckDB, real API endpoints in test environment)

## Implementation Status

### Current State (2025-09-17)
- ✅ **Virtual Environment**: Set up with all dependencies installed (.venv)
- ✅ **Data Models**: Pydantic models for teams, players, games, stats, vegas lines, injuries
- ✅ **Dagster Assets**: Implemented for data pipeline orchestration
- ✅ **API Clients**: Data source factory with multiple API integrations
- ✅ **Data Storage**: Parquet files with real NFL data populated
- ⚠️ **API Endpoints**: Partially implemented, many contract tests failing
- ⚠️ **Test Suite**: 295 tests collected, 14 import errors preventing execution
- ⚠️ **Missing Modules**: Several API modules and weather models not implemented

### Known Issues
- Import errors in contract tests due to missing API implementations
- Missing weather models and API integrations
- Some integration tests failing due to unimplemented modules
- Need to complete API endpoint implementations to pass contract tests

## Recent Changes

### 003-let-s-create (2025-09-16)
- Added NFL data ingestion system architecture
- Defined data models for teams, players, games, stats, vegas lines, injuries
- Established API contracts for data access
- Created Dagster-based orchestration framework
- Implemented multi-source data strategy with failover

### Environment Setup (2025-09-17)
- Configured .venv virtual environment with all dependencies
- Updated testing commands to use virtual environment
- Identified test import errors and missing implementations
- Updated project structure documentation

<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->