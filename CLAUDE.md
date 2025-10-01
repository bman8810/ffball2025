# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Fantasy Football 2025** is an NFL fantasy football data pipeline with comprehensive statistics collection, validation, and analytics using Dagster orchestration. The system provides 255+ enhanced player fields, multi-source data resilience, and constitutional compliance enforcement for all development.

**Current State**:
- Feature 003 (Sleeper API Data Standardization): ✅ **COMPLETE** - 212,000+ player-week records loaded (2020-2025)
- Feature 004 (Live Team Data Integration): 🚧 **READY FOR IMPLEMENTATION** - 31 tasks defined, awaiting execution

## Technical Stack

**Language**: Python 3.9+ (type hints required)
**Orchestration**: Dagster 1.5+ (asset-based architecture)
**Validation**: Pydantic v2 (models), Pandera (DataFrames)
**Storage**: Parquet (columnar), DuckDB (analytics)
**APIs**:
- Sleeper API (primary, 1000 req/min limit)
- espn-api library v0.37+ (Feature 004, pending)
- nfl_data_py (legacy, being phased out)
- The Odds API (vegas lines)

**Testing**: pytest (TDD framework), pytest-mock (unit tests)

## Project Structure

```
ffball2025/
├── src/
│   ├── models/                           # Pydantic data models
│   │   ├── enhanced_player_statistics.py  # 255+ field player model (Feature 003)
│   │   ├── weekly_2025_stats.py          # Current season stats
│   │   ├── migration_record.py           # Historical migration tracking
│   │   ├── player.py, team.py, game.py   # Core entities
│   │   └── [pending] league.py, roster.py # Feature 004 models
│   │
│   ├── services/                         # API clients with error handling
│   │   ├── sleeper_enhanced_client.py    # 255+ field Sleeper client (Feature 003)
│   │   ├── sleeper_api_client.py         # Basic Sleeper client
│   │   ├── historical_migrator.py        # 2020-2024 data migration
│   │   ├── data_consistency_validator.py # Cross-source validation
│   │   ├── nfl_data_client.py            # Legacy client
│   │   ├── odds_api_client.py            # Vegas lines
│   │   └── [pending] espn_league_client.py # Feature 004 ESPN integration
│   │
│   ├── assets/                           # Dagster data pipeline assets
│   │   ├── weekly_2025_asset.py          # Current season fetching
│   │   ├── weekly_validation_2025_asset.py # Data quality checks
│   │   ├── enhanced_weekly_assets.py     # Historical enhanced data
│   │   ├── stats_asset.py                # Player statistics
│   │   ├── teams_asset.py, rosters_asset.py, schedule_asset.py
│   │   ├── vegas_lines_asset.py, injuries_asset.py, weather_asset.py
│   │   └── [pending] league_data_assets.py # Feature 004 league snapshots
│   │
│   ├── lib/                              # Utilities and helpers
│   │   ├── parquet_storage.py            # Partitioned Parquet operations
│   │   ├── duckdb_analytics.py           # SQL analytics queries
│   │   ├── data_validator.py             # Validation utilities
│   │   ├── field_mapper.py               # Sleeper field mapping
│   │   ├── fantasy_points.py             # Scoring calculations
│   │   ├── error_handling/               # Retry, circuit breaker, token bucket
│   │   └── [pending] player_id_mapper.py # Feature 004 ESPN→Sleeper mapping
│   │
│   ├── api/                              # FastAPI endpoints (optional)
│   │   ├── players.py, teams.py, games.py, stats.py
│   │   └── health.py, errors.py
│   │
│   └── dagster_repository.py             # Dagster repository definition
│
├── tests/
│   ├── contract/                         # API contract validation (TDD RED phase)
│   ├── integration/                      # End-to-end with real APIs (TDD GREEN)
│   └── unit/                             # Component tests (TDD GREEN)
│
├── data/                                 # Parquet storage (gitignored)
│   ├── historical/                       # Player stats (season/week partitions)
│   │   └── season=YYYY/week=WW/stats.parquet
│   └── [pending] leagues/                # Feature 004 league snapshots
│       └── {platform}/{league_id}/{date}/snapshot.parquet
│
├── specs/                                # Feature specifications
│   ├── 003-use-sleeper-for/              # Feature 003 (complete)
│   │   ├── spec.md, plan.md, research.md, data-model.md
│   │   ├── contracts/, quickstart.md
│   │   └── tasks.md
│   └── 004-live-teams-we/                # Feature 004 (ready for implementation)
│       ├── spec.md (9 clarifications resolved)
│       ├── plan.md (Phase 0-3 complete)
│       ├── research.md (ESPN/Sleeper integration)
│       ├── data-model.md (League, Team, Roster, LeagueSnapshot)
│       ├── contracts/ (sleeper_league_api.md, espn_league_api.md)
│       ├── quickstart.md (8-step validation)
│       └── tasks.md (31 tasks: T001-T031)
│
├── .specify/                             # Project governance
│   ├── memory/constitution.md            # v1.0.0 (5 core principles)
│   ├── templates/                        # Workflow templates
│   └── scripts/bash/                     # Workflow automation
│
├── pyproject.toml                        # Project configuration
├── README.md                             # Project documentation
└── CLAUDE.md                             # This file
```

## Constitutional Requirements (v1.0.0)

**Location**: `.specify/memory/constitution.md`

All development MUST follow these 5 core principles:

### I. Test-Driven Development (TDD Mandatory)
- **RED-GREEN-REFACTOR** cycle enforced
- Contract tests written and failing BEFORE implementation
- Integration tests validate with real dependencies (no mocks)
- Unit tests cover edge cases
- Tests execute in order: Contract → Integration → Unit → Implementation

### II. Dagster-First Architecture
- All data operations as Dagster assets with partitioning
- Asset materialization (scheduled or on-demand)
- Metadata tracking: record counts, duration, data quality scores
- Partitioning by natural dimensions (season, week, platform, league)

### III. Data Quality Assurance
- Pydantic models for all entities with field-level validators
- Pandera schemas for DataFrame validation (optional)
- Data quality scoring (0.0-1.0 completeness metrics)
- Validation at ingestion prevents bad data propagation

### IV. Multi-Source Resilience
- Independent platform handling (one failure doesn't block others)
- Retry logic with exponential backoff (3 attempts, 2^n delays)
- Circuit breaker pattern for persistent failures
- Clear error messages identifying failed source/entity

### V. Partitioned Storage Strategy
- Parquet files (Snappy compression) for all datasets
- Hive-style partitioning: `season=YYYY/week=WW/`
- Directory structure reflects query patterns
- Retention policies enforced via Dagster cleanup assets

## Feature Development Workflow

**Commands**: `/specify` → `/clarify` → `/plan` → `/tasks` → manual implementation

### 1. Specification (`/specify`)
```bash
/specify [feature description]
```
- Captures user requirements in `specs/###-feature-name/spec.md`
- Identifies ambiguities (marked with `[NEEDS CLARIFICATION]`)
- Defines functional requirements (FR-NNN) and acceptance scenarios

### 2. Clarification (`/clarify`)
```bash
/clarify
```
- Resolves ambiguities through structured Q&A
- Updates spec with clarifications (Session YYYY-MM-DD)
- Documents decisions and rationale

### 3. Planning (`/plan`)
```bash
/plan
```
- **Phase 0**: Research (technical decisions → `research.md`)
- **Phase 1**: Design (data models → `data-model.md`, API contracts → `contracts/`, quickstart → `quickstart.md`)
- **Phase 2**: Task planning approach (NOT task generation - that's `/tasks`)
- Verifies constitutional compliance at each phase
- Updates plan.md incrementally

### 4. Task Generation (`/tasks`)
```bash
/tasks
```
- Generates ordered tasks following TDD cycle
- Creates `tasks.md` with numbered tasks (T001-T031)
- Marks parallel tasks with `[P]` (different files, no dependencies)
- Estimates duration and creates dependency graph

### 5. Implementation (Manual)
- Execute tasks in order (contract tests → models → integration → implementation)
- Commit after each task completion
- Run tests continuously (TDD enforcement)
- Mark tasks complete in tasks.md

### 6. Validation (Manual)
- Execute `quickstart.md` steps end-to-end
- Verify acceptance criteria from spec
- Performance validation (if NFRs specified)

## Development Commands

### Dagster Operations
```bash
# Start Dagster dev server
dagster dev

# Materialize specific asset
dagster asset materialize -a enhanced_weekly_2025_asset

# Materialize with partition
dagster asset materialize -a weekly_2025_asset --partition "2025_W04"

# View lineage
open http://localhost:3000
```

### Testing
```bash
# Run all tests with coverage
pytest --cov=src --cov-report=term-missing

# Run specific test types
pytest -m contract           # Contract tests only
pytest -m integration        # Integration tests only
pytest -m "not slow"         # Skip slow tests

# Run specific test file
pytest tests/contract/test_sleeper_2025_player_data_contract.py -v

# Run with verbose output
pytest -v --tb=short
```

### Data Exploration
```bash
# Load current week data (Feature 003)
python3 -c "
from pathlib import Path
import pandas as pd

# Load latest week
week_path = Path('data/historical/season=2025/week=04/stats.parquet')
df = pd.read_parquet(week_path)
print(f'Records: {len(df)}')
print(f'Fields: {len(df.columns)}')
print(df.head())
"

# DuckDB analytics
duckdb
> SELECT position, COUNT(*) as player_count, AVG(fantasy_points_ppr) as avg_points
  FROM read_parquet('data/historical/season=2025/week=*/stats.parquet')
  GROUP BY position
  ORDER BY avg_points DESC;

# Check data availability
python3 -c "
from src.assets.weekly_2025_asset import weekly_2025_asset
from dagster import build_asset_context
context = build_asset_context()
weekly_2025_asset(context)
"
```

### Code Quality
```bash
# Format code
black src/ tests/

# Lint
ruff check src/ tests/

# Type checking
mypy src/
```

## Current Feature State

### Feature 003: Sleeper API Data Standardization ✅ COMPLETE

**Status**: Production-ready with 212,000+ player-week records loaded

**What Was Built**:
- `EnhancedPlayerStatistics` model (255+ fields)
- `SleeperEnhancedClient` with rate limiting
- `HistoricalMigrator` for 2020-2024 data
- `DataConsistencyValidator` for cross-source validation
- Enhanced Dagster assets with validation

**Data Loaded**:
- Seasons: 2020-2025 (Week 3)
- Records: ~212,000 player-week records
- Size: 18.98 MB compressed Parquet
- Location: `data/historical/season=YYYY/week=WW/stats.parquet`

**Key Files**:
- `src/models/enhanced_player_statistics.py` - 255+ field model
- `src/services/sleeper_enhanced_client.py` - API client
- `src/assets/weekly_2025_asset.py` - Current season asset
- `specs/003-use-sleeper-for/` - Complete specification

### Feature 004: Live Team Data Integration 🚧 READY FOR IMPLEMENTATION

**Status**: Planning complete, 31 tasks ready for execution

**What Will Be Built**:
- League/Team/Roster/LeagueSnapshot models (Pydantic)
- SleeperLeagueClient + ESPNLeagueClient (espn-api library)
- Platform adapters with player ID mapping (ESPN → Sleeper canonical)
- Dagster assets for scheduled/on-demand league fetching
- 7-day snapshot retention with Parquet storage

**Implementation Plan**:
- **Tasks**: 31 ordered tasks (T001-T031) in `specs/004-live-teams-we/tasks.md`
- **Phases**: Setup (2) → Contract Tests (10) → Models (5) → Clients (3) → Adapters (2) → Integration (4) → Assets (4) → Validation (1)
- **TDD Order**: Contract tests (RED) → Models (GREEN) → Integration (GREEN) → Implementation (GREEN)
- **Parallel Execution**: 15 tasks marked with `[P]` for parallel execution

**Key Files (Pending Creation)**:
- `src/models/league.py, team.py, roster.py, league_snapshot.py`
- `src/services/sleeper_league_client.py, espn_league_client.py`
- `src/adapters/sleeper_league_adapter.py, espn_league_adapter.py`
- `src/assets/league_data_assets.py`
- `src/lib/player_id_mapper.py`

**Quickstart Validation**: 8-step guide in `specs/004-live-teams-we/quickstart.md`:
1. Configure Sleeper credentials (user_id)
2. Configure ESPN credentials (SWID, ESPN_S2 cookies)
3. Manual Sleeper fetch
4. Manual ESPN fetch
5. Dagster asset materialization (both platforms)
6. Query snapshot data (Python + DuckDB)
7. Validate player ID mapping
8. Test 7-day retention cleanup

**Next Step**: Begin Task T001 (Install espn-api library)

## API Integration Reference

### Sleeper API (Primary)
**Rate Limit**: 1000 req/min (use 900 for safety)
**Base URL**: `https://api.sleeper.app/v1/`
**Authentication**: None (public API)

**Key Endpoints**:
- `GET /stats/nfl/regular/{season}/{week}` - Player statistics (Feature 003)
- `GET /league/{league_id}` - League metadata (Feature 004)
- `GET /league/{league_id}/rosters` - Team rosters (Feature 004)
- `GET /league/{league_id}/matchups/{week}` - Weekly matchups (Feature 004)
- `GET /user/{user_id}/leagues/nfl/{season}` - User's leagues (Feature 004)

**Client**: `src/services/sleeper_enhanced_client.py` (Feature 003), `sleeper_league_client.py` (Feature 004, pending)

### ESPN Fantasy API (Feature 004, Pending)
**Library**: `espn-api` v0.37+ (Python wrapper)
**Authentication**: SWID + ESPN_S2 cookies (from browser)
**Rate Limit**: Informal (library handles backoff)

**Client**: `src/services/espn_league_client.py` (pending)

### The Odds API (Vegas Lines)
**Rate Limit**: 500 req/month (free tier)
**Client**: `src/services/odds_api_client.py`

## Common Tasks

### Adding a New Dagster Asset
```python
# src/assets/my_new_asset.py
from dagster import asset, AssetExecutionContext
import pandas as pd

@asset(
    partitions_def=...,  # Define partitioning strategy
    metadata={
        "description": "Asset purpose",
        "partition_expr": "season/week",
    }
)
def my_new_asset(context: AssetExecutionContext) -> None:
    """Asset docstring."""
    # Fetch data
    data = fetch_data()

    # Validate with Pydantic
    validated = [MyModel(**record) for record in data]

    # Store as Parquet
    df = pd.DataFrame([v.model_dump() for v in validated])
    output_path = Path(f"data/{partition_key}/data.parquet")
    df.to_parquet(output_path, compression="snappy")

    # Log metadata
    context.log_event(
        AssetMaterialization(
            asset_key=context.asset_key,
            metadata={
                "record_count": len(df),
                "data_quality_score": calculate_quality(df),
            }
        )
    )
```

### Adding a New Pydantic Model
```python
# src/models/my_model.py
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from datetime import datetime

class MyModel(BaseModel):
    """Model docstring."""

    # Required fields with validation
    id: str = Field(..., description="Unique identifier")
    value: float = Field(..., ge=0.0, description="Non-negative value")
    status: Literal["active", "inactive"] = Field(...)

    # Optional fields
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Field validator
    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not v.startswith("ID_"):
            raise ValueError("ID must start with 'ID_'")
        return v

    # Computed property
    @property
    def is_active(self) -> bool:
        return self.status == "active"
```

### Writing Contract Tests (TDD RED Phase)
```python
# tests/contract/test_my_api_contract.py
import pytest
from src.services.my_client import MyClient

def test_my_api_endpoint_contract():
    """Verify API response schema."""
    client = MyClient()
    response = client.fetch_data()

    # Assert response structure
    assert "data" in response
    assert isinstance(response["data"], list)
    assert len(response["data"]) > 0

    # Assert field types
    first_item = response["data"][0]
    assert "id" in first_item
    assert "value" in first_item
    assert isinstance(first_item["id"], str)
    assert isinstance(first_item["value"], (int, float))

# Expected initial result: ❌ FAIL (MyClient not implemented yet)
```

## Troubleshooting

### Issue: Dagster asset materialization fails
**Check**:
1. Dagster dev server running (`dagster dev`)
2. Credentials configured (`.env` file for API keys)
3. Asset dependencies materialized (check lineage in UI)
4. Logs for error details (`logs/dagster.log`)

### Issue: Contract tests failing after implementation
**Expected**: Contract tests should PASS after implementation (TDD GREEN phase)
**If FAIL**: Implementation doesn't match contract specification
**Fix**: Review contract expectations and adjust implementation

### Issue: Data quality score low
**Check**:
1. `data_quality_score` metadata in Dagster UI
2. Validation errors in logs (warnings about missing/invalid fields)
3. Source API data completeness
**Fix**: Adjust validation rules or improve data source quality

### Issue: Rate limit exceeded (Sleeper API)
**Symptom**: `429 Too Many Requests` errors
**Fix**: Check `token_bucket` state, reduce request frequency, add delays
**Prevention**: Use 900 req/min limit (10% safety buffer below 1000 limit)

## Additional Resources

**Specifications**: `/specs/` - Complete feature specifications with design artifacts
**Constitution**: `.specify/memory/constitution.md` - Governance and core principles
**Templates**: `.specify/templates/` - Workflow templates for spec, plan, tasks
**README**: `README.md` - Project overview and quick start

**External Documentation**:
- Dagster: https://docs.dagster.io/
- Pydantic v2: https://docs.pydantic.dev/latest/
- Sleeper API: https://docs.sleeper.com/
- espn-api library: https://github.com/cwendt94/espn-api/wiki

---

**Last Updated**: 2025-09-29
**Project Version**: 0.1.0
**Constitution Version**: 1.0.0
**Active Branch**: `003-use-sleeper-for` (Feature 003 complete)
**Next Feature**: `004-live-teams-we` (31 tasks ready, awaiting T001 start)
