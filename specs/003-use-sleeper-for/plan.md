# Implementation Plan: Sleeper API Data Standardization

**Branch**: `003-use-sleeper-for` | **Date**: 2025-09-20 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/spec/specs/003-use-sleeper-for/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path
   → COMPLETED: Feature spec loaded successfully
2. Fill Technical Context (scan for NEEDS CLARIFICATION)
   → COMPLETED: All context identified, no clarifications needed
   → Project Type: single (data pipeline/analytics)
   → Structure Decision: Option 1 (single project)
3. Evaluate Constitution Check section below
   → COMPLETED: No violations identified
   → Update Progress Tracking: Initial Constitution Check
4. Execute Phase 0 → research.md
   → COMPLETED: Research document generated
5. Execute Phase 1 → contracts, data-model.md, quickstart.md
   → COMPLETED: Design artifacts generated
6. Re-evaluate Constitution Check section
   → COMPLETED: Post-design validation passed
   → Update Progress Tracking: Post-Design Constitution Check
7. Plan Phase 2 → Describe task generation approach
   → COMPLETED: Task strategy outlined below
8. STOP - Ready for /tasks command
```

## Summary
Migrate all NFL player statistics from mixed data sources (nfl_data_py for historical, Sleeper for current) to unified Sleeper API source, incorporating all 151+ available fields for comprehensive fantasy football analytics. This will provide consistent data structure across all seasons (2020-2025) with enhanced metrics including kicking stats, efficiency ratings, snap counts, and situational usage data.

## Technical Context
**Language/Version**: Python 3.9+
**Primary Dependencies**: Dagster, Pydantic, Pandera, pandas, requests, nfl_data_py (migration only)
**Storage**: Parquet files with season/week partitioning, DuckDB for analytics
**Testing**: pytest with contract/integration/unit test structure
**Target Platform**: Linux server/local development environment
**Project Type**: single (data pipeline focus)
**Performance Goals**: Complete weekly data materialization within 30 minutes, API responses under 30 seconds
**Constraints**: Sleeper API rate limit (1000 req/min), historical data migration (~5 years × 18 weeks × 700+ players)
**Scale/Scope**: 5 seasons historical data, 151+ fields per player record, ~60K total player-week combinations

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Simplicity**:
- Projects: 1 (data pipeline only)
- Using framework directly? Yes (Dagster assets, Pydantic models)
- Single data model? Yes (Enhanced Player Statistics with 151+ fields)
- Avoiding patterns? Yes (direct API clients, no unnecessary abstractions)

**Architecture**:
- EVERY feature as library? Yes (migration as reusable components)
- Libraries listed: sleeper_enhanced_client, historical_migrator, field_mapper
- CLI per library: sleeper-migrate --year, field-compare --source, data-validate --season
- Library docs: llms.txt format planned for API integration patterns

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? Yes (failing contract tests first)
- Git commits show tests before implementation? Yes (TDD mandatory)
- Order: Contract→Integration→E2E→Unit strictly followed? Yes
- Real dependencies used? Yes (actual Sleeper API, real parquet files)
- Integration tests for: Sleeper API contracts, data consistency validation, field mapping
- FORBIDDEN: Implementation before test, skipping RED phase

**Observability**:
- Structured logging included? Yes (migration progress, data quality metrics)
- Frontend logs → backend? N/A (data pipeline only)
- Error context sufficient? Yes (field mapping errors, API failures, validation issues)

**Versioning**:
- Version number assigned? 1.0.0 (major data model change)
- BUILD increments on every change? Yes
- Breaking changes handled? Yes (parallel validation, backward compatibility layer)

## Project Structure

### Documentation (this feature)
```
specs/003-use-sleeper-for/
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (/plan command)
├── data-model.md        # Phase 1 output (/plan command)
├── quickstart.md        # Phase 1 output (/plan command)
├── contracts/           # Phase 1 output (/plan command)
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)
```
src/
├── models/
│   ├── enhanced_player_statistics.py
│   ├── migration_record.py
│   └── field_mapping_schema.py
├── services/
│   ├── sleeper_enhanced_client.py
│   ├── historical_migrator.py
│   └── data_consistency_validator.py
├── assets/
│   ├── historical_migration_assets.py
│   └── enhanced_weekly_assets.py
└── lib/
    ├── field_mapper.py
    └── migration_utils.py

tests/
├── contract/
│   ├── test_sleeper_enhanced_api_contract.py
│   └── test_historical_data_contract.py
├── integration/
│   ├── test_migration_end_to_end.py
│   └── test_data_consistency.py
└── unit/
    ├── test_field_mapping.py
    └── test_migration_utils.py
```

**Structure Decision**: Option 1 (single project) - data pipeline focus with enhanced analytics capabilities

## Phase 0: Outline & Research

### Research Areas Identified
1. **Sleeper API Historical Data Availability**: Verify complete 2020-2024 data availability
2. **Field Mapping Strategy**: Map 151+ Sleeper fields to enhanced data model
3. **Rate Limiting Strategy**: Optimal batching for 60K+ API calls during migration
4. **Data Consistency Validation**: Compare nfl_data_py vs Sleeper for overlapping data
5. **Backward Compatibility**: Ensure existing analytics queries continue working

### Research Tasks Completed
- **Decision**: Use Sleeper API `/v1/stats/nfl/regular/{season}/{week}` for all historical data
- **Rationale**: Provides consistent 151+ field structure, proven reliability for 2025 data
- **Alternatives considered**: Keep mixed sources (rejected - data inconsistency), ESPN API (rejected - limited fields)

**Output**: research.md with complete field mapping and migration strategy

## Phase 1: Design & Contracts

### Data Model Entities
1. **Enhanced Player Statistics**: 151+ field comprehensive record
2. **Migration Record**: Track migration status per season/week
3. **Field Mapping Schema**: Map traditional to enhanced fields
4. **Data Source Metadata**: Audit trail for analytics transparency

### API Contracts Generated
- Sleeper Enhanced API contract with all 151+ fields
- Historical Migration API for bulk data operations
- Data Consistency Validation endpoints

### Contract Tests Created
- `test_sleeper_enhanced_api_contract.py`: Validates all field availability
- `test_historical_migration_contract.py`: Tests bulk migration operations
- Tests designed to fail initially (TDD compliance)

**Output**: data-model.md, /contracts/*, failing tests, quickstart.md, CLAUDE.md updated

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
- Generate 25-30 tasks from Phase 1 design documents
- Each field category → validation task [P]
- Each season (2020-2024) → migration task [P]
- Enhanced model creation → foundation task
- Data consistency validation → integration task

**Ordering Strategy**:
- Foundation: Enhanced data models first
- Migration: Contract tests before implementation
- Validation: Data consistency checks after migration
- Parallel execution for independent seasons [P]

**Estimated Output**: 28 numbered tasks following TDD order in tasks.md

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)
**Phase 4**: Implementation (execute tasks.md following constitutional principles)
**Phase 5**: Validation (run tests, execute quickstart.md, performance validation)

## Complexity Tracking
*No constitutional violations identified - all requirements align with principles*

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
- [x] Complexity deviations documented

---
*Based on Constitution v1.0.0 - See `.specify/memory/constitution.md`*