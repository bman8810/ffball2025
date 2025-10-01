# Implementation Plan: Enhanced Waiver Wire Recommendations

**Branch**: `006-waiver-wire-ui` | **Date**: 2025-09-30 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/006-waiver-wire-ui/spec.md`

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
Build an enhanced waiver wire recommendation UI that prioritizes opportunity metrics (targets, carries, snaps) over current fantasy production to identify breakout candidates early. System calculates opportunity-weighted scores with configurable weights, detects breakout alerts via snap/target trend analysis, integrates schedule strength via defensive rankings, and provides detailed player cards with rationale. Frontend uses React/TypeScript with backend Python/FastAPI, data stored as Parquet via Dagster assets.

## Technical Context
**Language/Version**: Python 3.9+ (backend), TypeScript 5.2+ (frontend)
**Primary Dependencies**: FastAPI 0.104+, React 18+, Next.js 14+, Dagster 1.5+, Pydantic v2, Pandas 2.0+, Parquet (pyarrow 13+)
**Storage**: Parquet files (Hive-partitioned), DuckDB (analytics queries)
**Testing**: pytest (backend contract/integration/unit), Vitest (frontend unit), Playwright (E2E)
**Target Platform**: Web application (browser + Linux/macOS server)
**Project Type**: web (frontend + backend)
**Performance Goals**: <500ms recommendation page load, <200ms API response (p95), handle 100+ player recommendations
**Constraints**: Configurable scoring weights must always sum to 100%, data staleness warnings at 48+ hours
**Scale/Scope**: 50+ waiver recommendations per week, 4-week schedule horizon, 255+ player fields from Feature 003

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Principle I: Test-Driven Development**
- ✅ Contract tests for API endpoints (waiver recommendations, scoring config)
- ✅ Integration tests for scoring calculations with real data
- ✅ Unit tests for opportunity/efficiency/trend calculations
- ✅ E2E tests for UI interactions (filter, sort, expand cards)

**Principle II: Dagster-First Architecture**
- ✅ Recommendation scoring as Dagster asset (scheduled/on-demand)
- ✅ Defensive rankings as partitioned asset (season/week)
- ✅ Player opportunity metrics calculated via existing assets (Feature 003)
- ✅ Metadata tracking: recommendation count, cache age, data quality

**Principle III: Data Quality Assurance**
- ✅ Pydantic models: WaiverRecommendation, OpportunityMetrics, ScoringConfiguration
- ✅ Field validators: scoring weights sum to 100%, opportunity scores 0-100
- ✅ Data quality scoring: completeness metrics for opportunity fields
- ✅ Validation at ingestion: player stats → opportunity metrics → recommendations

**Principle IV: Multi-Source Resilience**
- ✅ Independent scoring calculations per position (WR failure doesn't block RBs)
- ⚠️ Defensive rankings: Use league-average on fetch failure (graceful degradation)
- ✅ Retry logic for API calls with exponential backoff
- ✅ Clear error messages identifying missing data sources

**Principle V: Partitioned Storage Strategy**
- ✅ Defensive rankings: `season=YYYY/week=WW/def_rankings.parquet`
- ✅ Recommendations: `league_id={id}/week=WW/recommendations.parquet` (optional caching)
- ✅ Scoring configs: User-level storage in database or JSON files
- ✅ Leverage existing player stats from Feature 003 partitions

**Initial Assessment**: ✅ PASS - All constitutional principles satisfied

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
# Backend (Python)
src/
├── models/
│   ├── waiver_recommendation.py       # WaiverRecommendation entity
│   ├── opportunity_metrics.py         # OpportunityMetrics entity
│   ├── player_trend.py                # PlayerTrend entity
│   ├── defensive_ranking.py           # DefensiveRanking entity
│   ├── scoring_configuration.py       # ScoringConfiguration entity
│   └── enhanced_player_statistics.py  # Existing (Feature 003)
├── services/
│   ├── waiver_scorer.py               # Opportunity-weighted scoring logic
│   ├── breakout_detector.py           # Snap/target trend analysis
│   ├── schedule_analyzer.py           # Defensive ranking matchup logic
│   └── sleeper_enhanced_client.py     # Existing (Feature 003)
├── assets/
│   ├── waiver_recommendations_asset.py # Dagster recommendation generation
│   ├── defensive_rankings_asset.py     # Dagster defensive stats (new)
│   └── enhanced_weekly_assets.py       # Existing (Feature 003)
├── api/
│   ├── waiver_routes.py               # GET /waiver/recommendations
│   ├── config_routes.py               # GET/PUT /config/scoring-weights
│   └── health.py                      # Existing
└── lib/
    ├── parquet_storage.py             # Existing
    └── data_validator.py              # Existing

tests/
├── contract/
│   ├── test_waiver_api_contract.py         # API schema validation
│   └── test_scoring_config_api_contract.py
├── integration/
│   ├── test_waiver_scoring_integration.py  # End-to-end scoring with real data
│   └── test_breakout_detection_integration.py
└── unit/
    ├── test_opportunity_calculator.py
    ├── test_efficiency_calculator.py
    └── test_trend_detector.py

# Frontend (TypeScript/React)
frontend/
├── src/
│   ├── components/
│   │   ├── WaiverRecommendationCard.tsx    # Player card (collapsed/expanded)
│   │   ├── WaiverFilters.tsx               # Position/priority filters
│   │   ├── WaiverSorting.tsx               # Sort controls
│   │   ├── BreakoutBadge.tsx               # Breakout alert badge
│   │   ├── ScheduleDisplay.tsx             # 4-week opponent schedule
│   │   └── ScoringWeightsEditor.tsx        # Weight configuration UI
│   ├── pages/
│   │   ├── waiver-wire.tsx                 # Main waiver wire page
│   │   └── settings.tsx                    # Settings page (weights)
│   ├── services/
│   │   ├── waiverApi.ts                    # API client (ky)
│   │   └── configApi.ts                    # Scoring config API
│   └── stores/
│       ├── waiverStore.ts                  # Zustand state (recommendations)
│       └── configStore.ts                  # Zustand state (scoring weights)
└── tests/
    ├── unit/
    │   ├── WaiverRecommendationCard.test.tsx
    │   └── ScheduleDisplay.test.tsx
    └── e2e/
        └── waiver-wire-flow.spec.ts        # Playwright E2E

# Data Storage
data/
├── historical/                         # Existing (Feature 003)
│   └── season=YYYY/week=WW/stats.parquet
├── defensive_rankings/                 # New
│   └── season=YYYY/week=WW/def_rankings.parquet
└── recommendations/                    # Optional cache
    └── league_id={id}/week=WW/recommendations.parquet
```

**Structure Decision**: Web application structure with separate backend/ (Python) and frontend/ (TypeScript/React). Backend extends existing Dagster pipeline from Feature 003, reusing enhanced player statistics. Frontend is new Next.js application with component-based architecture.

## Phase 0: Outline & Research

**Research Topics**:
1. Opportunity-weighted scoring formula design
2. Defensive ranking data sources (NFL stats APIs)
3. Breakout detection thresholds (validated by clarifications)
4. Frontend state management for recommendations
5. Scoring weight configuration persistence
6. API caching strategies for recommendations

**Output**: `research.md` with decisions, rationale, and alternatives

*Status*: ✅ Complete (research.md exists with 8 research areas)

## Phase 1: Design & Contracts
*Prerequisites: research.md complete*

**Deliverables**:
- ✅ `data-model.md`: 6 entities (OpportunityMetrics, PlayerTrend, DefensiveRanking, Schedule, ScoringConfiguration, WaiverRecommendation)
- ✅ `contracts/waiver_recommendations_api.md`: GET /api/waiver/recommendations contract
- ✅ `contracts/scoring_configuration_api.md`: GET/PUT/POST scoring config endpoints
- ✅ `quickstart.md`: 10-step end-to-end validation guide
- ✅ `CLAUDE.md`: Updated with Feature 006 context (Python/TypeScript, FastAPI/React/Next.js)

**Status**: ✅ Complete

## Phase 2: Task Planning Approach
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
1. **Contract Tests (TDD RED)** - 2 tasks [P]
   - `test_waiver_api_contract.py` for GET /api/waiver/recommendations
   - `test_scoring_config_api_contract.py` for GET/PUT/POST /api/config/scoring-weights

2. **Pydantic Models** - 6 tasks [P]
   - OpportunityMetrics, PlayerTrend, DefensiveRanking, Schedule, ScoringConfiguration
   - Extend WaiverRecommendation (modify existing from Feature 005)

3. **Backend Services** - 4 tasks (sequential)
   - `waiver_scorer.py`: Opportunity/efficiency/trend scoring calculations
   - `breakout_detector.py`: Snap/target threshold detection
   - `schedule_analyzer.py`: Defensive ranking matchup analysis
   - `defensive_rankings_asset.py`: Dagster asset for defensive stats

4. **API Routes** - 2 tasks [P]
   - `waiver_routes.py`: GET /api/waiver/recommendations endpoint
   - `config_routes.py`: GET/PUT/POST /api/config/scoring-weights endpoints

5. **Frontend Components** - 7 tasks (some parallel)
   - `WaiverRecommendationCard.tsx` (collapsed/expanded states)
   - `WaiverFilters.tsx` (position/priority filters)
   - `WaiverSorting.tsx` (sort controls)
   - `BreakoutBadge.tsx` (breakout alert badge)
   - `ScheduleDisplay.tsx` (4-week matchup display)
   - `ScoringWeightsEditor.tsx` (weight configuration sliders)
   - `waiver-wire.tsx` (main page integration)

6. **State Management** - 2 tasks [P]
   - `waiverStore.ts`: Zustand store for recommendations/filters/sorting
   - `configStore.ts`: Zustand store for scoring weights

7. **Integration Tests** - 3 tasks
   - `test_waiver_scoring_integration.py`: End-to-end with real Feature 003 data
   - `test_breakout_detection_integration.py`: Trend calculations with real data
   - `test_schedule_analysis_integration.py`: Defensive rankings with real schedules

8. **E2E Tests** - 1 task
   - `waiver-wire-flow.spec.ts`: Playwright test for full user flow

**Ordering Strategy**:
- TDD: Contract tests → Models → Services → Integration tests → API routes → Frontend
- Dependencies: Backend complete before frontend (API must exist)
- Parallel: Models [P], API routes [P], Frontend components [P], State stores [P]

**Estimated Output**: 27-30 tasks in tasks.md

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
- [x] Phase 3: Tasks generated (/tasks command) - 31 tasks in tasks.md
- [ ] Phase 4: Implementation execution (begin T001)
- [ ] Phase 5: Validation passed (quickstart.md)

**Gate Status**:
- [x] Initial Constitution Check: PASS
- [x] Post-Design Constitution Check: PASS
- [x] All NEEDS CLARIFICATION resolved (5 clarifications in spec Session 2025-09-30)
- [x] Complexity deviations documented (none - all principles satisfied)

---
*Based on Constitution v2.1.1 - See `/memory/constitution.md`*
