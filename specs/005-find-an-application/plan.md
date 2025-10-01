
# Implementation Plan: Fantasy Football Recommendation Application

**Branch**: `005-find-an-application` | **Date**: 2025-09-30 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/005-find-an-application/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path
   → If not found: ERROR "No feature spec at {path}"
2. Fill Technical Context (scan for NEEDS CLARIFICATION)
   → Detect Project Type from file system structure or context (web=frontend+backend, mobile=app+api)
   → Set Structure Decision based on project type
3. Fill the Constitution Check section based on the content of the constitution document.
4. Evaluate Constitution Check section below
   → If violations exist: Document in Complexity Tracking
   → If no justification possible: ERROR "Simplify approach first"
   → Update Progress Tracking: Initial Constitution Check
5. Execute Phase 0 → research.md
   → If NEEDS CLARIFICATION remain: ERROR "Resolve unknowns"
6. Execute Phase 1 → contracts, data-model.md, quickstart.md, agent-specific template file (e.g., `CLAUDE.md` for Claude Code, `.github/copilot-instructions.md` for GitHub Copilot, `GEMINI.md` for Gemini CLI, `QWEN.md` for Qwen Code or `AGENTS.md` for opencode).
7. Re-evaluate Constitution Check section
   → If new violations: Refactor design, return to Phase 1
   → Update Progress Tracking: Post-Design Constitution Check
8. Plan Phase 2 → Describe task generation approach (DO NOT create tasks.md)
9. STOP - Ready for /tasks command
```

**IMPORTANT**: The /plan command STOPS at step 7. Phases 2-4 are executed by other commands:
- Phase 2: /tasks command creates tasks.md
- Phase 3-4: Implementation execution (manual or via tools)

## Summary
Build a web-based recommendation system that analyzes fantasy football team rosters and suggests optimal waiver wire pickups and mutually beneficial trades. The system integrates with both Sleeper and ESPN league platforms, uses existing Sleeper API player statistics (Feature 003 data), and provides personalized recommendations based on roster composition, league standings, and scoring settings. Users authenticate via platform-specific credentials (SWID/ESPN_S2 for ESPN, user_id for Sleeper) and can manage unlimited leagues through a browser-based dashboard.

## Technical Context
**Language/Version**: Python 3.9+
**Primary Dependencies**: FastAPI (web framework), Dagster (data orchestration), Pydantic v2 (validation), existing espn-api library (Feature 004), React/Next.js (frontend - NEEDS CLARIFICATION: specific framework choice)
**Storage**: Parquet files (existing Feature 003 player stats), DuckDB (analytics queries), NEEDS CLARIFICATION: recommendation history storage (SQLite, PostgreSQL, or Parquet)
**Testing**: pytest (backend TDD), Jest/Playwright (frontend testing - NEEDS CLARIFICATION)
**Target Platform**: Linux server (backend), Modern browsers (frontend)
**Project Type**: web (frontend + backend)
**Performance Goals**: <2s recommendation generation, <500ms API response times, support 100+ concurrent users
**Constraints**: Must leverage existing Feature 003/004 infrastructure, cookie-based auth (no OAuth complexity), 7-day recommendation history retention
**Scale/Scope**: 10-50 users (MVP), unlimited leagues per user, 255+ player fields from Feature 003, ~15-20 API endpoints

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

### I. Test-Driven Development (TDD Mandatory)
- ✅ **COMPLIANT**: Contract tests for all API endpoints before implementation
- ✅ **COMPLIANT**: Integration tests with real Sleeper/ESPN APIs (Feature 004 patterns)
- ✅ **COMPLIANT**: Unit tests for recommendation algorithms and scoring logic
- ✅ **COMPLIANT**: Test execution order: Contract → Integration → Unit → Implementation

### II. Dagster-First Architecture
- ⚠️ **PARTIAL**: Recommendation generation should be Dagster assets with partitioning
- ✅ **COMPLIANT**: Leverage existing Feature 003 player stats assets (no new ingestion)
- ✅ **COMPLIANT**: Leverage existing Feature 004 league data assets (ESPN/Sleeper integration)
- ⚠️ **PARTIAL**: Recommendation history cleanup as scheduled Dagster asset (7-day retention)
- **DECISION NEEDED**: Should recommendations be pre-generated via Dagster assets or computed on-demand via API?

### III. Data Quality Assurance
- ✅ **COMPLIANT**: Pydantic models for WaiverRecommendation, TradeRecommendation entities
- ✅ **COMPLIANT**: Validation for recommendation scores, player IDs, league settings
- ✅ **COMPLIANT**: Data quality scoring for recommendation confidence metrics
- ✅ **COMPLIANT**: Leverage existing Feature 003 EnhancedPlayerStatistics validation

### IV. Multi-Source Resilience
- ✅ **COMPLIANT**: Independent Sleeper/ESPN handling (Feature 004 patterns)
- ✅ **COMPLIANT**: Graceful degradation if one league fetch fails
- ✅ **COMPLIANT**: Retry logic with exponential backoff for API calls
- ✅ **COMPLIANT**: Clear error messages identifying failed platform/league

### V. Partitioned Storage Strategy
- ✅ **COMPLIANT**: Recommendation history in Parquet with partitioning (league_id/date)
- ✅ **COMPLIANT**: 7-day retention policy enforced via Dagster cleanup asset
- ⚠️ **NEEDS CLARIFICATION**: Recommendation storage format (Parquet vs SQLite for query patterns)
- ✅ **COMPLIANT**: Leverage existing Feature 003 player stats Parquet (season/week partitions)

**Initial Assessment**: Mostly compliant, requires research on Dagster integration strategy (pre-generate vs on-demand) and storage format for recommendation history.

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
src/
├── models/                              # Existing: EnhancedPlayerStatistics, League, Team, Roster
│   ├── waiver_recommendation.py         # NEW: WaiverRecommendation Pydantic model
│   ├── trade_recommendation.py          # NEW: TradeRecommendation Pydantic model
│   └── user_config.py                   # NEW: UserConfig (league credentials)
│
├── services/                            # Existing: SleeperEnhancedClient, ESPNLeagueClient
│   ├── recommendation_engine.py         # NEW: Core recommendation logic
│   ├── waiver_analyzer.py               # NEW: Waiver wire analysis
│   ├── trade_analyzer.py                # NEW: Trade suggestion logic
│   └── scoring_calculator.py            # NEW: Custom scoring system support
│
├── assets/                              # Existing: Dagster assets
│   ├── recommendation_assets.py         # NEW: Recommendation generation/cleanup assets
│   └── [existing assets from F003/F004]
│
├── api/                                 # Existing: FastAPI endpoints
│   ├── recommendations.py               # NEW: GET /recommendations/waiver, /recommendations/trades
│   ├── leagues.py                       # NEW: GET /leagues, POST /leagues (add league config)
│   ├── users.py                         # NEW: GET /users/config, PUT /users/config
│   └── [existing endpoints]
│
└── lib/
    ├── recommendation_scorer.py         # NEW: Scoring algorithms
    └── [existing utilities]

frontend/                                # NEW: Web dashboard
├── src/
│   ├── components/
│   │   ├── RecommendationCard.tsx       # Recommendation display component
│   │   ├── LeagueSelector.tsx           # Multi-league switcher
│   │   ├── WaiverList.tsx               # Waiver wire recommendations list
│   │   └── TradeList.tsx                # Trade recommendations list
│   ├── pages/
│   │   ├── dashboard.tsx                # Main dashboard page
│   │   ├── leagues.tsx                  # League management page
│   │   └── settings.tsx                 # User settings (credentials)
│   ├── services/
│   │   └── api-client.ts                # API client for backend calls
│   └── lib/
│       └── types.ts                     # TypeScript types from backend models
└── tests/
    ├── components/                      # Component tests
    └── e2e/                             # Playwright end-to-end tests

tests/
├── contract/
│   ├── test_recommendation_api.py       # NEW: API contract tests
│   └── test_league_api.py               # NEW: League config API tests
├── integration/
│   ├── test_waiver_recommendations.py   # NEW: End-to-end waiver tests
│   └── test_trade_recommendations.py    # NEW: End-to-end trade tests
└── unit/
    ├── test_recommendation_scorer.py    # NEW: Scoring algorithm tests
    └── test_analyzers.py                # NEW: Analyzer logic tests

data/
├── recommendations/                     # NEW: Recommendation history
│   └── league_id={id}/date={YYYY-MM-DD}/recommendations.parquet
└── [existing Feature 003/004 data]
```

**Structure Decision**: Web application (frontend + backend). Backend extends existing Python src/ with new recommendation modules and API endpoints. Frontend is new React/Next.js application consuming backend APIs. Leverages existing Dagster infrastructure and Feature 003/004 data assets.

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
   - Run `.specify/scripts/bash/update-agent-context.sh claude`
     **IMPORTANT**: Execute it exactly as specified above. Do not add or remove any arguments.
   - If exists: Add only NEW tech from current plan
   - Preserve manual additions between markers
   - Update recent changes (keep last 3)
   - Keep under 150 lines for token efficiency
   - Output to repository root

**Output**: data-model.md, /contracts/*, failing tests, quickstart.md, agent-specific file

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
The `/tasks` command will generate ordered tasks following TDD RED-GREEN-REFACTOR cycle:

### Backend Tasks (Python)
1. **Contract Tests** (TDD RED phase) [P]:
   - `test_recommendations_api_contract.py` - Waiver/trade endpoints schema validation
   - `test_leagues_api_contract.py` - League CRUD endpoints schema validation

2. **Data Models** (TDD GREEN phase) [P]:
   - `waiver_recommendation.py` - WaiverRecommendation Pydantic model
   - `trade_recommendation.py` - TradeRecommendation, TradePlayer models
   - `user_config.py` - UserLeagueConfig, credentials models

3. **Database Schema**:
   - Create SQLite schema (waiver_recommendations, trade_recommendations, user_league_configs)
   - Add indexes for performance

4. **Recommendation Engine** (TDD GREEN):
   - `recommendation_scorer.py` - Multi-factor scoring algorithms
   - `waiver_analyzer.py` - Waiver wire analysis logic
   - `trade_analyzer.py` - Trade suggestion logic
   - `scoring_calculator.py` - Custom scoring system support

5. **API Endpoints** (TDD GREEN):
   - `recommendations.py` - GET /waiver, GET /trades with caching
   - `leagues.py` - GET, POST, DELETE league configs
   - `users.py` - GET user config

6. **Dagster Assets**:
   - `recommendation_assets.py` - Cleanup asset (7-day retention)

7. **Integration Tests** (TDD GREEN):
   - `test_waiver_recommendations_integration.py` - End-to-end with real Sleeper API
   - `test_trade_recommendations_integration.py` - End-to-end with real ESPN API
   - `test_league_config_integration.py` - Add/list/delete leagues

### Frontend Tasks (TypeScript/React)
8. **Component Development** [P]:
   - `RecommendationCard.tsx` - Display single recommendation
   - `LeagueSelector.tsx` - Multi-league dropdown
   - `WaiverList.tsx` - Waiver recommendations list
   - `TradeList.tsx` - Trade recommendations list

9. **Pages**:
   - `dashboard.tsx` - Main dashboard (waiver/trade tabs)
   - `leagues.tsx` - League management (add/remove)
   - `settings.tsx` - User settings

10. **API Client**:
    - `api-client.ts` - Fetch wrapper with retry, error handling

11. **Frontend Tests**:
    - Vitest unit tests for components [P]
    - Playwright E2E test for full user flow

### Documentation & Validation
12. **Quickstart Execution**:
    - Execute all 10 steps from quickstart.md
    - Verify performance benchmarks

**Ordering Strategy**:
1. **TDD Order**: Contract tests → Models → Integration tests → Implementation
2. **Dependency Order**: Backend models → Backend services → API endpoints → Frontend
3. **Parallel Tasks**: Mark with [P] when files don't conflict

**Estimated Task Count**: 35-40 tasks
- Backend: 25 tasks (contract tests, models, services, APIs, Dagster, integration tests)
- Frontend: 10 tasks (components, pages, API client, tests)
- Validation: 5 tasks (quickstart execution steps)

**Task Dependencies**:
```
Contract Tests (RED) → Models (GREEN) → Services (GREEN) → APIs (GREEN) → Frontend → Validation
                 ↓
         Integration Tests (GREEN)
                 ↓
           Dagster Assets
```

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)  
**Phase 4**: Implementation (execute tasks.md following constitutional principles)  
**Phase 5**: Validation (run tests, execute quickstart.md, performance validation)

## Complexity Tracking
*Fill ONLY if Constitution Check has violations that must be justified*

**No constitutional violations detected.** All design decisions comply with project constitution v1.0.0:
- ✅ TDD enforced (contract tests → models → integration → implementation)
- ✅ Dagster-First Architecture (hybrid approach: on-demand recommendations + scheduled cleanup)
- ✅ Data Quality Assurance (Pydantic models for all entities)
- ✅ Multi-Source Resilience (independent Sleeper/ESPN handling via Feature 004)
- ✅ Partitioned Storage Strategy (SQLite for recommendations with date indexes, leverage existing Feature 003 Parquet)


## Progress Tracking
*This checklist is updated during execution flow*

**Phase Status**:
- [x] Phase 0: Research complete (/plan command) - research.md created
- [x] Phase 1: Design complete (/plan command) - data-model.md, contracts/, quickstart.md created
- [x] Phase 2: Task planning approach described (/plan command)
- [x] Phase 3: Tasks generated (/tasks command) - tasks.md created (40 tasks)
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS (mostly compliant, hybrid Dagster strategy resolved)
- [x] Post-Design Constitution Check: PASS
- [x] All NEEDS CLARIFICATION resolved (research.md decisions finalized)
- [x] Complexity deviations documented (none - no constitutional violations)

---
*Based on Constitution v2.1.1 - See `/memory/constitution.md`*
