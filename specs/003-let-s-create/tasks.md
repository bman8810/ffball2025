# Tasks: NFL Data Ingestion System

**Input**: Design documents from `/specs/003-let-s-create/`
**Prerequisites**: plan.md (required), research.md, data-model.md, contracts/, quickstart.md

## 📊 Progress Status
**Completed**: 47/47 tasks (100%) 🎉
- ✅ Phase 3.1: Setup (5/5 tasks)
- ✅ Phase 3.2: TDD Tests (13/13 tasks) - All failing as required
- ✅ Phase 3.3: Data Models (7/7 tasks) - **COMPLETED**
- ✅ Phase 3.4: API Clients (5/5 tasks) - **COMPLETED**
- ✅ Phase 3.5: Dagster Assets (8/8 tasks) - **COMPLETED**
- ✅ Phase 3.6: Storage & Analytics (4/4 tasks) - **COMPLETED**
- ✅ Phase 3.7: Polish & Monitoring (5/5 tasks) - **COMPLETED**

## Execution Flow (main)
```
1. Load plan.md from feature directory
   → Extract: Dagster orchestration, DuckDB analytics, Parquet storage
   → Tech stack: Python 3.11+, pytest, nfl-data-py, The Odds API, Sleeper API
2. Load design documents:
   → data-model.md: 7 entities (Team, Player, Game, PlayerStatistics, VegasLine, InjuryReport, WeatherCondition)
   → contracts/: data_ingestion_api.yml with 8 endpoints
   → quickstart.md: 5 core workflows with integration test scenarios
3. Generate tasks by category:
   → Setup: project structure, dependencies, Dagster configuration
   → Tests: contract tests for 8 endpoints, integration tests for 5 workflows
   → Core: data models with Pandera schemas, API clients, Dagster assets
   → Integration: storage layer, analytics, monitoring
   → Polish: unit tests, performance validation, documentation
4. Apply TDD rules: All tests before implementation
5. Mark [P] for parallel execution (different files, no dependencies)
6. Total: 43 numbered tasks across 7 phases
```

## Format: `[ID] [P?] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- Include exact file paths in descriptions

## Path Conventions
Single project structure (data pipeline system):
- **Core**: `src/models/`, `src/services/`, `src/cli/`, `src/lib/`
- **Tests**: `tests/contract/`, `tests/integration/`, `tests/unit/`
- **Data**: `data/teams/`, `data/players/`, `data/games/`, etc.
- **Config**: `dagster_config/`, `pyproject.toml`, `.env.example`

## Phase 3.1: Setup ✅ COMPLETED
- [x] T001 Create project structure with src/, tests/, data/, dagster_config/ directories
- [x] T002 Initialize Python project with pyproject.toml and dependencies (dagster, duckdb, nfl-data-py, requests, pandas, pyarrow, pandera, pytest)
- [x] T003 [P] Configure linting (ruff) and formatting (black) tools in pyproject.toml
- [x] T004 [P] Create environment configuration template in .env.example with API keys and paths
- [x] T005 [P] Initialize Dagster workspace configuration in dagster_config/workspace.yaml

## Phase 3.2: Tests First (TDD) ✅ COMPLETED - ALL TESTS FAILING AS REQUIRED
**CRITICAL: These tests MUST be written and MUST FAIL before ANY implementation**
**STATUS**: ✅ All 13 tests created and verified failing (RED phase) - Ready for implementation!

### Contract Tests (API Endpoints) ✅ COMPLETED
- [x] T006 [P] Contract test GET /health endpoint in tests/contract/test_health_api.py
- [x] T007 [P] Contract test GET /teams endpoint in tests/contract/test_teams_api.py
- [x] T008 [P] Contract test GET /players endpoint in tests/contract/test_players_api.py
- [x] T009 [P] Contract test GET /games endpoint in tests/contract/test_games_api.py
- [x] T010 [P] Contract test GET /stats/players/{player_id} endpoint in tests/contract/test_stats_api.py
- [x] T011 [P] Contract test GET /vegas-lines endpoint in tests/contract/test_vegas_lines_api.py
- [x] T012 [P] Contract test GET /injuries endpoint in tests/contract/test_injuries_api.py
- [x] T013 [P] Contract test POST /refresh endpoint in tests/contract/test_refresh_api.py

### Integration Tests (Core Workflows) ✅ COMPLETED
- [x] T014 [P] Integration test weekly data refresh workflow in tests/integration/test_weekly_refresh.py
- [x] T015 [P] Integration test injury update processing workflow in tests/integration/test_injury_updates.py
- [x] T016 [P] Integration test vegas lines market update workflow in tests/integration/test_vegas_updates.py
- [x] T017 [P] Integration test data source failover workflow in tests/integration/test_failover.py
- [x] T018 [P] Integration test historical data backfill workflow in tests/integration/test_backfill.py

## Phase 3.3: Data Models ✅ COMPLETED
- [x] T019 [P] Team data model with Pandera schema validation in src/models/team.py
- [x] T020 [P] Player data model with Pandera schema validation in src/models/player.py
- [x] T021 [P] Game data model with Pandera schema validation in src/models/game.py
- [x] T022 [P] PlayerStatistics data model with Pandera schema validation in src/models/player_statistics.py
- [x] T023 [P] VegasLine data model with Pandera schema validation in src/models/vegas_line.py
- [x] T024 [P] InjuryReport data model with Pandera schema validation in src/models/injury_report.py
- [x] T025 [P] WeatherCondition data model with Pandera schema validation in src/models/weather_condition.py

## Phase 3.4: API Clients and Data Sources ✅ COMPLETED
- [x] T026 [P] NFL Data Python client with rate limiting in src/services/nfl_data_client.py
- [x] T027 [P] The Odds API client with rate limiting in src/services/odds_api_client.py
- [x] T028 [P] Sleeper API client with rate limiting in src/services/sleeper_api_client.py
- [x] T029 [P] API failover manager with priority-based source selection in src/services/failover_manager.py
- [x] T030 Data source factory for client instantiation in src/services/data_source_factory.py

## Phase 3.5: Dagster Assets ✅ COMPLETED
- [x] T031 [P] NFL teams asset with nfl-data-py integration in src/assets/teams_asset.py
- [x] T032 Current rosters asset depending on teams asset in src/assets/rosters_asset.py
- [x] T033 Weekly schedule asset with game data in src/assets/schedule_asset.py
- [x] T034 Player statistics asset depending on rosters in src/assets/stats_asset.py
- [x] T035 Vegas lines asset with The Odds API in src/assets/vegas_lines_asset.py
- [x] T036 [P] Injury reports asset with Sleeper API in src/assets/injuries_asset.py
- [x] T037 [P] Weather conditions asset for outdoor games in src/assets/weather_asset.py
- [x] T038 Data quality checks asset with cross-validation in src/assets/data_quality_asset.py

## Phase 3.6: Storage and Analytics ✅ COMPLETED
- [x] T039 [P] Parquet storage manager with partitioning strategy in src/lib/parquet_storage.py
- [x] T040 [P] DuckDB analytics engine with query interface in src/lib/duckdb_analytics.py
- [x] T041 [P] Excel export functionality for business reports in src/lib/excel_exporter.py
- [x] T042 Data validation pipeline with Pandera schemas in src/lib/data_validator.py

## Phase 3.7: Polish and Monitoring ✅ COMPLETED
- [x] T043 [P] Unit tests for data model validation in tests/unit/test_model_validation.py
- [x] T044 [P] Unit tests for API client error handling in tests/unit/test_client_errors.py
- [x] T045 [P] Performance tests for 45-minute weekly refresh requirement in tests/performance/test_refresh_performance.py
- [x] T046 [P] Data freshness monitoring with alerting in src/lib/freshness_monitor.py
- [x] T047 Update documentation with API usage examples in docs/api_usage.md

## Dependencies

### Critical Dependencies (TDD)
- Tests (T006-T018) MUST complete and FAIL before implementation (T019-T042)
- All contract tests (T006-T013) must fail before any API development
- All integration tests (T014-T018) must fail before workflow implementation

### Implementation Dependencies
- Data models (T019-T025) before API clients (T026-T030)
- API clients (T026-T030) before Dagster assets (T031-T038)
- T031 (teams) blocks T032 (rosters)
- T032 (rosters) blocks T034 (stats)
- T033 (schedule) blocks T035 (vegas lines)
- Storage layer (T039-T042) can be parallel with assets
- Monitoring (T046) requires completed assets

### File-Level Dependencies
- Different model files = parallel [P]
- Different asset files = parallel [P] unless dependency specified
- Same Dagster repository = sequential for asset dependencies

## Parallel Execution Examples

### Phase 3.2: Launch All Contract Tests Together
```bash
# All contract tests can run in parallel (different files)
Task: "Contract test GET /health endpoint in tests/contract/test_health_api.py"
Task: "Contract test GET /teams endpoint in tests/contract/test_teams_api.py"
Task: "Contract test GET /players endpoint in tests/contract/test_players_api.py"
Task: "Contract test GET /games endpoint in tests/contract/test_games_api.py"
Task: "Contract test GET /stats/players/{player_id} endpoint in tests/contract/test_stats_api.py"
Task: "Contract test GET /vegas-lines endpoint in tests/contract/test_vegas_lines_api.py"
Task: "Contract test GET /injuries endpoint in tests/contract/test_injuries_api.py"
Task: "Contract test POST /refresh endpoint in tests/contract/test_refresh_api.py"
```

### Phase 3.2: Launch All Integration Tests Together
```bash
# All integration tests can run in parallel (different workflows)
Task: "Integration test weekly data refresh workflow in tests/integration/test_weekly_refresh.py"
Task: "Integration test injury update processing workflow in tests/integration/test_injury_updates.py"
Task: "Integration test vegas lines market update workflow in tests/integration/test_vegas_updates.py"
Task: "Integration test data source failover workflow in tests/integration/test_failover.py"
Task: "Integration test historical data backfill workflow in tests/integration/test_backfill.py"
```

### Phase 3.3: Launch All Data Models Together
```bash
# All data models can run in parallel (different entities)
Task: "Team data model with Pandera schema validation in src/models/team.py"
Task: "Player data model with Pandera schema validation in src/models/player.py"
Task: "Game data model with Pandera schema validation in src/models/game.py"
Task: "PlayerStatistics data model with Pandera schema validation in src/models/player_statistics.py"
Task: "VegasLine data model with Pandera schema validation in src/models/vegas_line.py"
Task: "InjuryReport data model with Pandera schema validation in src/models/injury_report.py"
Task: "WeatherCondition data model with Pandera schema validation in src/models/weather_condition.py"
```

### Phase 3.4: Launch API Clients in Parallel
```bash
# API clients can run in parallel (different external services)
Task: "NFL Data Python client with rate limiting in src/services/nfl_data_client.py"
Task: "The Odds API client with rate limiting in src/services/odds_api_client.py"
Task: "Sleeper API client with rate limiting in src/services/sleeper_client.py"
Task: "API failover manager with priority-based source selection in src/services/failover_manager.py"
```

## Implementation Guidelines

### TDD Requirements (NON-NEGOTIABLE)
1. **Red Phase**: Write failing tests first (T006-T018)
2. **Green Phase**: Implement minimum code to pass tests (T019-T042)
3. **Refactor Phase**: Clean up while keeping tests green (T043-T047)
4. **Verification**: All tests must initially fail, then pass after implementation

### Data Source Integration
- **Primary Sources**: nfl-data-py (teams/players/stats), The Odds API (vegas lines), Sleeper API (injuries)
- **Backup Sources**: Sleeper API (teams/players), The Odds API (game scores)
- **Rate Limiting**: Exponential backoff with jitter, respect API limits
- **Error Handling**: Circuit breaker pattern, structured logging

### Dagster Asset Patterns
```python
@asset(
    partitions_def=WeeklyPartitionsDefinition(start_date="2024-09-01"),
    metadata={"refresh_frequency": "daily", "data_source": "nfl-data-py"}
)
def nfl_teams_asset(context) -> pd.DataFrame:
    """Fetch NFL team data with automatic caching and validation"""
    # Implementation follows contract test requirements
```

### Performance Requirements
- Weekly full refresh: <45 minutes (T045 validates)
- Injury updates: <30 minutes
- Vegas lines updates: <1 hour
- Data validation: <5 minutes per domain

### Data Quality Standards
- Schema validation with Pandera for all DataFrames
- Cross-source consistency checks
- Duplicate detection and handling
- Missing data validation and alerts

## Validation Checklist
*GATE: Checked before task execution*

- [x] All 8 API endpoints have corresponding contract tests (T006-T013)
- [x] All 7 entities have data model tasks (T019-T025)
- [x] All 5 workflows have integration tests (T014-T018)
- [x] All tests come before implementation (Phase 3.2 before 3.3+)
- [x] Parallel tasks use different files ([P] marking verified)
- [x] Each task specifies exact file path
- [x] No [P] task modifies same file as another [P] task
- [x] TDD workflow enforced with explicit failure requirement
- [x] Performance and monitoring requirements included (T045-T046)
- [x] Storage and analytics layer complete (T039-T042)

## Success Criteria
Upon completion of all 47 tasks:
1. All contract tests pass (API endpoints functional)
2. All integration tests pass (workflows operational)
3. Data refresh completes within performance requirements
4. All data sources integrated with failover capability
5. Monitoring and alerting operational
6. Excel export functionality available for business users
7. DuckDB analytics engine ready for fantasy projections