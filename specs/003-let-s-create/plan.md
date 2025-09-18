
# Implementation Plan: NFL Data Ingestion System

**Branch**: `003-let-s-create` | **Date**: 2025-09-16 | **Spec**: [spec.md](/Users/reedbarric/dev/ffball2025/spec/specs/003-let-s-create/spec.md)
**Input**: Feature specification from `/spec/specs/003-let-s-create/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path
   → If not found: ERROR "No feature spec at {path}"
2. Fill Technical Context (scan for NEEDS CLARIFICATION)
   → Detect Project Type from context (web=frontend+backend, mobile=app+api)
   → Set Structure Decision based on project type
3. Evaluate Constitution Check section below
   → If violations exist: Document in Complexity Tracking
   → If no justification possible: ERROR "Simplify approach first"
   → Update Progress Tracking: Initial Constitution Check
4. Execute Phase 0 → research.md
   → If NEEDS CLARIFICATION remain: ERROR "Resolve unknowns"
5. Execute Phase 1 → contracts, data-model.md, quickstart.md, agent-specific template file (e.g., `CLAUDE.md` for Claude Code, `.github/copilot-instructions.md` for GitHub Copilot, or `GEMINI.md` for Gemini CLI).
6. Re-evaluate Constitution Check section
   → If new violations: Refactor design, return to Phase 1
   → Update Progress Tracking: Post-Design Constitution Check
7. Plan Phase 2 → Describe task generation approach (DO NOT create tasks.md)
8. STOP - Ready for /tasks command
```

**IMPORTANT**: The /plan command STOPS at step 7. Phases 2-4 are executed by other commands:
- Phase 2: /tasks command creates tasks.md
- Phase 3-4: Implementation execution (manual or via tools)

## Summary
Implement automated NFL data ingestion system that pulls from multiple APIs (nfl-data-py, The Odds API, Sleeper API) to maintain current team rosters, player statistics, game schedules, betting lines, injury reports, and weather conditions. System will use Dagster for orchestration, DuckDB for analytics, and Parquet/Excel files for data storage to support fantasy football projections.

## Technical Context
**Language/Version**: Python 3.11+
**Primary Dependencies**: Dagster (orchestration), DuckDB (analytics), nfl-data-py, requests (API clients)
**Storage**: Parquet files (primary), Excel files (export), DuckDB (analytics/queries)
**Testing**: pytest with dagster testing utilities
**Target Platform**: Linux/macOS server, containerized deployment
**Project Type**: single (data pipeline system)
**Performance Goals**: Weekly full refresh in <45 minutes, injury updates in <30 minutes, betting lines in <1 hour
**Constraints**: Handle API rate limits, graceful failover between data sources, maintain 3 seasons historical data
**Scale/Scope**: ~32 teams, ~2000 players, 17-week season + playoffs, multiple data domains (8 total)

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Simplicity**:
- Projects: 1 (data pipeline only)
- Using framework directly? Yes (Dagster assets/jobs directly)
- Single data model? Yes (entities from spec, no DTOs)
- Avoiding patterns? Yes (direct API calls, no Repository pattern)

**Architecture**:
- EVERY feature as library? Yes (ingestion, storage, analytics as separate libs)
- Libraries listed: nfl_ingestion (API clients), data_storage (parquet/duckdb), analytics (queries)
- CLI per library: dagster-daemon, dagster asset materialize, custom data export tools
- Library docs: llms.txt format planned for each lib

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? Yes (tests written first)
- Git commits show tests before implementation? Yes (TDD enforced)
- Order: Contract→Integration→E2E→Unit strictly followed? Yes
- Real dependencies used? Yes (actual API endpoints, real DuckDB)
- Integration tests for: API contract changes, schema changes, cross-source data consistency
- FORBIDDEN: Implementation before test, skipping RED phase

**Observability**:
- Structured logging included? Yes (Dagster logging + custom structured logs)
- Frontend logs → backend? N/A (data pipeline system)
- Error context sufficient? Yes (API failures, data quality alerts)

**Versioning**:
- Version number assigned? 1.0.0 (new system)
- BUILD increments on every change? Yes
- Breaking changes handled? Yes (schema migration plan, backward compatibility)

## Project Structure

### Documentation (this feature)
```
specs/[###-feature]/
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (/plan command)
├── data-model.md        # Phase 1 output (/plan command)
├── quickstart.md        # Phase 1 output (/plan command)
├── contracts/           # Phase 1 output (/plan command)
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)
```
# Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure]
```

**Structure Decision**: Option 1 (single project) - data pipeline system with library-based architecture

## Phase 0: Outline & Research
1. **Extract unknowns from Technical Context** above:
   - For each NEEDS CLARIFICATION → research task
   - For each dependency → best practices task
   - For each integration → patterns task

2. **Generate and dispatch research agents**:
   ```
   For each unknown in Technical Context:
     Task: "Research {unknown} for {feature context}"
   For each technology choice:
     Task: "Find best practices for {tech} in {domain}"
   ```

3. **Consolidate findings** in `research.md` using format:
   - Decision: [what was chosen]
   - Rationale: [why chosen]
   - Alternatives considered: [what else evaluated]

**Output**: research.md with all NEEDS CLARIFICATION resolved

## Phase 1: Design & Contracts
*Prerequisites: research.md complete*

1. **Extract entities from feature spec** → `data-model.md`:
   - Entity name, fields, relationships
   - Validation rules from requirements
   - State transitions if applicable

2. **Generate API contracts** from functional requirements:
   - For each user action → endpoint
   - Use standard REST/GraphQL patterns
   - Output OpenAPI/GraphQL schema to `/contracts/`

3. **Generate contract tests** from contracts:
   - One test file per endpoint
   - Assert request/response schemas
   - Tests must fail (no implementation yet)

4. **Extract test scenarios** from user stories:
   - Each story → integration test scenario
   - Quickstart test = story validation steps

5. **Update agent file incrementally** (O(1) operation):
   - Run `.specify/scripts/bash/update-agent-context.sh claude` for your AI assistant
   - If exists: Add only NEW tech from current plan
   - Preserve manual additions between markers
   - Update recent changes (keep last 3)
   - Keep under 150 lines for token efficiency
   - Output to repository root

**Output**: data-model.md, /contracts/*, failing tests, quickstart.md, agent-specific file

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
- Load `.specify/templates/tasks-template.md` as base
- Generate tasks from Phase 1 design docs (contracts, data model, quickstart)
- Each API contract endpoint → contract test task [P]
- Each data model entity → schema validation task [P]
- Each data source integration → API client task
- Each Dagster asset → asset implementation task
- Each user story from quickstart → integration test task

**Specific Task Categories**:

1. **Contract Tests (TDD - Must Fail First)**:
   - Health check endpoint contract test
   - Teams API contract test
   - Players API contract test
   - Games API contract test
   - Stats API contract test
   - Vegas lines API contract test
   - Injuries API contract test
   - Refresh job API contract test

2. **Data Model Implementation**:
   - Team schema validation with Pandera
   - Player schema validation with Pandera
   - Game schema validation with Pandera
   - PlayerStatistics schema validation
   - VegasLine schema validation
   - InjuryReport schema validation
   - WeatherCondition schema validation

3. **Data Source Integration**:
   - NFL Data Python client implementation
   - The Odds API client implementation
   - Sleeper API client implementation
   - API rate limiting and retry logic
   - Failover mechanism between sources

4. **Dagster Assets**:
   - nfl_teams_asset implementation
   - current_rosters_asset implementation
   - weekly_schedule_asset implementation
   - player_stats_asset implementation
   - vegas_lines_asset implementation
   - injury_reports_asset implementation
   - weather_conditions_asset implementation
   - data_quality_checks_asset implementation

5. **Storage and Analytics**:
   - Parquet file storage implementation
   - DuckDB analytics database setup
   - Excel export functionality
   - Data partitioning strategy implementation

6. **Integration Tests (Real APIs)**:
   - Weekly data refresh integration test
   - Injury update processing test
   - Vegas lines market update test
   - Data source failover test
   - Historical data backfill test

7. **Deployment and Monitoring**:
   - Dagster daemon configuration
   - Data freshness monitoring
   - API usage monitoring
   - Error alerting setup

**Ordering Strategy**:
- **Phase A**: Contract tests first (TDD - must fail)
- **Phase B**: Data model schemas and validation
- **Phase C**: API clients and data sources (parallel where possible)
- **Phase D**: Dagster assets with dependency order
- **Phase E**: Storage and analytics components
- **Phase F**: Integration tests using real implementations
- **Phase G**: Deployment and monitoring setup

**Dependency Management**:
- Mark [P] for parallel execution (independent files/components)
- API clients can be developed in parallel [P]
- Dagster assets follow dependency graph (teams → players → stats)
- Storage components can be parallel with asset development [P]
- Integration tests require completed implementations

**Estimated Output**:
- 8 contract test tasks
- 7 data model schema tasks
- 6 API integration tasks
- 8 Dagster asset tasks
- 4 storage/analytics tasks
- 5 integration test tasks
- 4 deployment/monitoring tasks
- **Total: ~42 numbered, ordered tasks in tasks.md**

**Quality Gates**:
- All contract tests must fail before implementation starts
- Each data model must pass schema validation
- API clients must handle rate limits and errors
- Dagster assets must materialize successfully
- Integration tests must use real API endpoints
- Deployment must include monitoring and alerting

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)  
**Phase 4**: Implementation (execute tasks.md following constitutional principles)  
**Phase 5**: Validation (run tests, execute quickstart.md, performance validation)

## Complexity Tracking
*Fill ONLY if Constitution Check has violations that must be justified*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |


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
- [x] Complexity deviations documented (none required)

**Artifacts Generated**:
- [x] research.md - Comprehensive technology research and decisions
- [x] data-model.md - Data entities and relationships
- [x] contracts/data_ingestion_api.yml - OpenAPI specification
- [x] quickstart.md - Integration test scenarios and validation
- [x] CLAUDE.md - Agent context and development guidelines

---
*Based on Constitution v2.1.1 - See `/memory/constitution.md`*
