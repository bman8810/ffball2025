# Implementation Plan: 2025 Weekly Data Pipeline Integration

**Branch**: `002-2025-weekly-data` | **Date**: September 20, 2025 | **Spec**: [/spec/specs/002-2025-weekly-data/spec.md]
**Input**: Feature specification from `/spec/specs/002-2025-weekly-data/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path
   ✓ Loaded successfully - 2025 weekly data pipeline integration
2. Fill Technical Context (scan for NEEDS CLARIFICATION)
   → Project Type: Single project (Dagster-based data pipeline)
   → Structure Decision: Option 1 (DEFAULT)
3. Evaluate Constitution Check section below
   → Constitution compliance evaluated - minimal violations
   → Update Progress Tracking: Initial Constitution Check
4. Execute Phase 0 → research.md
   → Remaining clarification: query parameters (resolved as same as historical)
5. Execute Phase 1 → contracts, data-model.md, quickstart.md, CLAUDE.md
6. Re-evaluate Constitution Check section
   → Post-design constitution check completed
   → Update Progress Tracking: Post-Design Constitution Check
7. Plan Phase 2 → Task generation approach described
8. STOP - Ready for /tasks command
```

**IMPORTANT**: The /plan command STOPS at step 7. Phases 2-4 are executed by other commands:
- Phase 2: /tasks command creates tasks.md
- Phase 3-4: Implementation execution (manual or via tools)

## Summary
Integrate current 2025 NFL season weekly statistics into the existing data pipeline to provide real-time fantasy football analytics alongside historical data (2020-2024). The feature will leverage Sleeper API for current season data and maintain consistency with existing historical data formats using Dagster orchestration with daily updates.

## Technical Context
**Language/Version**: Python 3.11
**Primary Dependencies**: Dagster, Pandas, Sleeper API, nfl_data_py, Pydantic, Pandera
**Storage**: Parquet files with DuckDB analytics, season/week partitioning
**Testing**: pytest with contract/integration/unit test layers
**Target Platform**: Linux server with Dagster orchestration
**Project Type**: single - data pipeline extension
**Performance Goals**: 30-minute asset materialization, 2-second analytics queries
**Constraints**: API rate limits (Sleeper respectful polling), daily update frequency
**Scale/Scope**: 837 active 2025 players, ~300 weekly stat records per week

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Simplicity**:
- Projects: 1 (extending existing Dagster pipeline)
- Using framework directly? Yes (Dagster assets, no wrappers)
- Single data model? Yes (extending existing weekly stats model)
- Avoiding patterns? Yes (no additional patterns beyond existing FailoverManager)

**Architecture**:
- EVERY feature as library? Yes (extending existing src/assets/ libraries)
- Libraries listed: data loading (current), validation (existing), orchestration (Dagster)
- CLI per library: python3 load_2025_current_data.py (already exists)
- Library docs: llms.txt format planned for new assets

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? Yes (contract→integration→unit→implementation)
- Git commits show tests before implementation? Will enforce
- Order: Contract→Integration→E2E→Unit strictly followed? Yes
- Real dependencies used? Yes (actual DuckDB, live Sleeper API in test env)
- Integration tests for: new 2025 data assets, schema validation, data consistency
- FORBIDDEN: Implementation before test, skipping RED phase

**Observability**:
- Structured logging included? Yes (existing Dagster logging)
- Frontend logs → backend? N/A (data pipeline)
- Error context sufficient? Yes (circuit breaker, health monitoring)

**Versioning**:
- Version number assigned? Will increment BUILD for data schema changes
- BUILD increments on every change? Yes
- Breaking changes handled? Backward compatibility maintained

## Project Structure

### Documentation (this feature)
```
specs/002-2025-weekly-data/
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (/plan command)
├── data-model.md        # Phase 1 output (/plan command)
├── quickstart.md        # Phase 1 output (/plan command)
├── contracts/           # Phase 1 output (/plan command)
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)
```
# Option 1: Single project (DEFAULT) - extending existing structure
src/
├── models/              # Extend existing models for 2025 data
├── services/            # Extend Sleeper API client
├── assets/              # NEW: 2025 weekly data assets
│   ├── weekly_2025_asset.py
│   └── weekly_validation_2025_asset.py
└── lib/                 # Existing validation/quality libraries

tests/
├── contract/            # NEW: 2025 data contract tests
├── integration/         # NEW: 2025 pipeline integration tests
└── unit/                # NEW: 2025 asset unit tests
```

**Structure Decision**: Option 1 (DEFAULT) - extending existing single project Dagster pipeline

## Phase 0: Outline & Research

### Research Tasks Completed
1. **Query parameters clarification**: Resolved to use same parameters as historical data (season, week, player_id, team_id, position)
2. **Sleeper API integration**: Already validated - working with 837 current players
3. **Data format consistency**: Confirmed - match historical 24-column format
4. **Dagster asset patterns**: Existing assets provide template for weekly partitioning
5. **Validation approach**: Use existing Pydantic/Pandera validation with same criteria

### Research Findings
- **Decision**: Use Sleeper API as primary source for 2025 current data
- **Rationale**: nfl_data_py doesn't have 2025 data yet, Sleeper API proven working
- **Alternatives considered**: Wait for nfl_data_py 2025 support (rejected - timing)

- **Decision**: Extend existing asset structure with 2025-specific assets
- **Rationale**: Maintains Dagster-first principle, allows independent materialization
- **Alternatives considered**: Modify existing assets (rejected - breaks historical stability)

- **Decision**: Daily update frequency with flexible latency
- **Rationale**: Staff preference for daily updates, timing not critical for fantasy analysis
- **Alternatives considered**: Real-time updates (rejected - unnecessary complexity)

**Output**: All NEEDS CLARIFICATION resolved through research

## Phase 1: Design & Contracts

### Data Model (data-model.md)
**Weekly2025Stats Entity**:
- player_id: str (primary key)
- player_name: str
- position: str
- team_id: str
- week: int (1-22)
- season: int (2025)
- passing_yards: float
- passing_tds: int
- rushing_yards: float
- rushing_tds: int
- receiving_yards: float
- receiving_tds: int
- receptions: int
- targets: int
- fantasy_points: float
- fantasy_points_ppr: float
- [matches historical 24-column format]

### API Contracts (/contracts/)
**Sleeper Weekly Stats Contract**:
- GET /v1/players/nfl → player roster data
- Process weekly performance data via existing FailoverManager
- Validate against existing Pydantic models
- Transform to match historical data schema

### Contract Tests (failing initially)
- test_sleeper_2025_player_data_contract.py
- test_weekly_2025_stats_schema_validation.py
- test_2025_historical_consistency_contract.py

### Integration Test Scenarios
1. **User requests 2025 Week 3 data**: Asset materialization returns complete stats
2. **Daily pipeline update**: New data integrated automatically via Dagster schedule
3. **Historical comparison query**: 2025 and 2020-2024 data returned with consistent format

### Agent File Update (CLAUDE.md)
Updated with 2025 weekly data context, Sleeper API patterns, and current season data handling approaches.

**Output**: data-model.md, /contracts/*, failing tests, quickstart.md, CLAUDE.md

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
- Load `.specify/templates/tasks-template.md` as base
- Generate from Phase 1 design: 2025 weekly stats asset, validation asset, integration tests
- Each contract test → contract test task [P]
- Weekly stats data model → model extension task [P]
- Sleeper API integration → service enhancement task
- Dagster asset creation → orchestration task
- Data consistency validation → quality assurance task

**Ordering Strategy**:
- TDD order: Contract tests → Integration tests → Asset implementation
- Dependency order: Data models → API services → Dagster assets → validation
- Mark [P] for parallel execution: contract tests, model validation, schema tests

**Estimated Output**: 15-20 numbered, ordered tasks focusing on asset creation and data integration

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)
**Phase 4**: Implementation (Dagster assets, Sleeper API integration, validation)
**Phase 5**: Validation (asset materialization tests, data quality validation, performance validation)

## Complexity Tracking
*No constitutional violations requiring justification*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| None | N/A | N/A |

## Progress Tracking
*This checklist is updated during execution flow*

**Phase Status**:
- [x] Phase 0: Research complete (/plan command)
- [x] Phase 1: Design complete (/plan command)
- [x] Phase 2: Task planning complete (/plan command - describe approach only)
- [ ] Phase 3: Tasks generated (/tasks command)
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS
- [x] Post-Design Constitution Check: PASS
- [x] All NEEDS CLARIFICATION resolved
- [x] Complexity deviations documented (none)

---
*Based on Constitution v1.0.0 - See `.specify/memory/constitution.md`*