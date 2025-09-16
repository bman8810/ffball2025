# Tasks: League-Aware Fantasy Football Projection System

**Input**: Implementation plan from `./spec/plans/2025-09-15_fantasy-projection-system_plan.md`
**Prerequisites**: plan.md (completed), data models (from plan), Dagster orchestration requirements

## 🚀 **Progress Summary**
- **Phase 1 (T001-T005)**: ✅ **COMPLETED** - Project foundation and infrastructure
- **Phase 2 (T006-T015)**: ✅ **COMPLETED** - Test-first implementation (TDD)
- **Phase 3 (T016-T021)**: ✅ **COMPLETED** - Database models and utilities
- **Phase 4 (T022-T029)**: ✅ **COMPLETED** - Core engines
- **Phase 5 (T030-T037)**: ✅ **COMPLETED** - Dagster orchestration
- **Phase 6 (T038-T042)**: ✅ **COMPLETED** - Quality assurance testing
- **Phase 7 (T043-T045)**: ✅ **COMPLETED** - Documentation and polish

**Overall Progress: 45/45 tasks completed (100%)**

## Execution Flow (main)
```
1. Load implementation plan from spec/plans/
   → Extracted: Python + Dagster + PostgreSQL + SQLAlchemy stack
   → Structure: src/ with data/projections/views/config modules + orchestration/
2. Extract entities from plan:
   → League, Player, Team, Game, VegasLines, WeeklyStats, Projection, RunMeta
3. Extract API contracts from plan:
   → OpenAPI spec with /projections and /waivers endpoints
4. Generate tasks by category:
   → Setup: project structure, dependencies, database
   → Tests: data models, engines, uncertainty, Dagster assets
   → Core: models, engines, waiver analysis, views
   → Orchestration: Dagster assets, jobs, schedules
   → Polish: comprehensive testing, documentation
5. Apply dependency rules:
   → Tests before implementation (TDD)
   → Models before engines
   → Engines before Dagster assets
   → Different files marked [P] for parallel execution
6. Number tasks sequentially (T001-T045)
7. SUCCESS: All tasks ready for execution
```

## Format: `[ID] [P?] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- Exact file paths included for each task

---

## Phase 1: Setup & Infrastructure

### T001-T005: Project Foundation
- [x] **T001** Create project structure: src/{data,projections,views,config,utils}/ + orchestration/ + tests/ directories
- [x] **T002** Initialize Python project with requirements.txt, setup.py, and config.yaml from plan
- [x] **T003** [P] Configure Python tooling: pytest, linting, .env.example
- [x] **T004** [P] Create database connection utilities in src/utils/database.py
- [x] **T005** [P] Create configuration loader in src/config/settings.py with Pydantic validation

---

## Phase 2: Test-First Implementation (TDD) ⚠️ MUST COMPLETE BEFORE PHASE 3

### T006-T015: Core Model Tests (All [P] - Different Files)
- [x] **T006** [P] Database model tests in tests/unit/test_models.py - verify schema creation, indexes, relationships
- [x] **T007** [P] Data ingestion tests in tests/unit/test_ingestion.py - mock data creation, run metadata tracking
- [x] **T008** [P] Projection engine tests in tests/unit/test_projection_engine.py - baseline generation, stat consistency
- [x] **T009** [P] Scoring engine tests in tests/unit/test_scoring.py - PPR/standard/custom league calculations
- [x] **T010** [P] Stat mapping tests in tests/unit/test_stat_mapping.py - database→projection→scoring flow consistency
- [x] **T011** [P] Uncertainty tests in tests/unit/test_uncertainty.py - percentile monotonicity (p90≥p50≥p10)
- [x] **T012** [P] Waiver analysis tests in tests/unit/test_waivers.py - breakout score calculation, availability filtering
- [x] **T013** [P] Views builder tests in tests/unit/test_views.py - materialized view creation and queries
- [x] **T014** [P] Configuration tests in tests/unit/test_config.py - YAML loading, Pydantic validation
- [x] **T015** [P] Integration tests in tests/integration/test_pipeline.py - end-to-end projection generation

---

## Phase 3: Core Data Models & Infrastructure

### T016-T021: Database Models (Some [P] - Independent Models)
- [x] **T016** [P] Base model setup in src/data/models.py - SQLAlchemy declarative_base, common imports
- [x] **T017** [P] Core entity models in src/data/models.py - League, Player, Team classes with proper indexing
- [x] **T018** [P] Game context models in src/data/models.py - Game, VegasLines classes with relationships
- [x] **T019** WeeklyStats model in src/data/models.py - all stat fields with proper naming (pass_yards, rush_yards, rec_yards)
- [x] **T020** Projection and RunMeta models in src/data/models.py - projection storage with run tracking
- [x] **T021** Database utilities in src/utils/database.py - session management, connection pooling

---

## Phase 4: Core Engines & Logic

### T022-T029: Projection System Core
- [x] **T022** [P] Scoring engine in src/projections/scoring.py - PPR/standard/custom scoring with stat mappings
- [x] **T023** [P] Data ingestion framework in src/data/ingestion.py - mock data, run metadata creation
- [x] **T024** Basic projection engine in src/projections/engine.py - weighted averages, position baselines
- [x] **T025** Enhanced projection engine in src/projections/engine.py - add uncertainty methods with fixed league rules bug
- [x] **T026** [P] Waiver analyzer in src/analysis/waiver.py - breakout scores, availability filtering
- [x] **T027** [P] Views builder in src/views/build_views.py - materialized views for UI consumption
- [x] **T028** [P] OpenAPI specification in src/api/openapi_spec.yaml - contract definition
- [x] **T029** Configuration integration in src/config/settings.py - league rules, model parameters

---

## Phase 5: Dagster Orchestration

### T030-T037: Orchestration Layer
- [x] **T030** [P] Dagster partitions in orchestration/fantasy_orchestrator/partitions.py - weekly partitions definition
- [x] **T031** [P] Dagster resources in orchestration/fantasy_orchestrator/resources.py - database connections
- [x] **T032** [P] Core assets in orchestration/fantasy_orchestrator/assets/projections.py - raw data ingestion asset
- [x] **T033** Feature assets in orchestration/fantasy_orchestrator/assets/projections.py - player features generation
- [x] **T034** Projection assets in orchestration/fantasy_orchestrator/assets/projections.py - base and uncertainty projections
- [x] **T035** [P] Waiver assets in orchestration/fantasy_orchestrator/assets/projections.py - waiver recommendations asset
- [x] **T036** [P] Jobs and schedules in orchestration/fantasy_orchestrator/{jobs,schedules}.py - weekly/Sunday runs
- [x] **T037** Main definitions in orchestration/fantasy_orchestrator/defs.py - wire everything together

---

## Phase 6: Testing & Quality Assurance

### T038-T042: Comprehensive Testing (Most [P] - Different Test Files)
- [x] **T038** [P] Dagster integration tests in tests/integration/test_dagster_pipeline.py - single partition materialization
- [x] **T039** [P] Backfill tests in tests/integration/test_dagster_pipeline.py - multi-week backfill scenarios
- [x] **T040** [P] Stat mapping validation in tests/integration/test_stat_consistency.py - end-to-end stat flow
- [x] **T041** [P] Uncertainty monotonicity tests in tests/integration/test_uncertainty_validation.py - p90>p50>p10 across all players
- [x] **T042** [P] Backtesting framework in tests/backtesting/test_accuracy.py - MAE vs baseline comparison

---

## Phase 7: Documentation & Polish

### T043-T045: Final Polish (All [P] - Different Documentation Files)
- [x] **T043** [P] API documentation in docs/api.md - OpenAPI spec, example requests/responses
- [x] **T044** [P] Runbook in docs/runbook.md - weekly operations, backfill procedures, troubleshooting
- [x] **T045** [P] Development guide in docs/development.md - setup instructions, testing procedures

---

## Dependencies

### Critical Path Dependencies:
- **Tests First**: T006-T015 MUST complete before any implementation (T016+)
- **Models Foundation**: T016-T021 before engines (T022-T029)
- **Engines Complete**: T022-T029 before Dagster assets (T030-T037)
- **Core System**: T016-T037 before integration testing (T038-T042)

### Specific Blocking Dependencies:
- T019 (WeeklyStats) blocks T024 (projection engine)
- T022 (scoring engine) blocks T025 (uncertainty projection)
- T024,T025 (projection engines) block T032-T034 (Dagster projection assets)
- T026 (waiver analyzer) blocks T035 (waiver assets)
- T030 (partitions) blocks T032-T037 (all Dagster assets)

---

## Parallel Execution Examples

### Phase 2 - Test Creation (All Parallel):
```bash
# Launch T006-T015 together - all different test files:
Task: "Database model tests in tests/unit/test_models.py"
Task: "Data ingestion tests in tests/unit/test_ingestion.py"
Task: "Projection engine tests in tests/unit/test_projection_engine.py"
Task: "Scoring engine tests in tests/unit/test_scoring.py"
Task: "Stat mapping tests in tests/unit/test_stat_mapping.py"
Task: "Uncertainty tests in tests/unit/test_uncertainty.py"
Task: "Waiver analysis tests in tests/unit/test_waivers.py"
Task: "Views builder tests in tests/unit/test_views.py"
```

### Phase 3 - Independent Models:
```bash
# Launch T016,T017,T018 together - same file but independent classes:
Task: "Base model setup in src/data/models.py"
Task: "Core entity models in src/data/models.py"
Task: "Game context models in src/data/models.py"
```

### Phase 4 - Engine Components:
```bash
# Launch T022,T023,T026,T027,T028 together - different files:
Task: "Scoring engine in src/projections/scoring.py"
Task: "Data ingestion framework in src/data/ingestion.py"
Task: "Waiver analyzer in src/projections/waivers.py"
Task: "Views builder in src/views/build_views.py"
Task: "OpenAPI specification in src/api/openapi_spec.yaml"
```

---

## Validation Checklist

### Task Completeness:
- [x] All entities from plan have model tasks (League, Player, Team, Game, VegasLines, WeeklyStats, Projection, RunMeta)
- [x] All engines from plan have implementation tasks (scoring, projection, waiver, views)
- [x] All Dagster components have tasks (assets, jobs, schedules, partitions)
- [x] Critical bugs addressed (stat naming consistency, uncertainty league rules)
- [x] All tests come before implementation (TDD enforced)

### Parallel Task Independence:
- [x] [P] tasks work on different files or independent code sections
- [x] No [P] task modifies same file as another [P] task
- [x] Dependencies clearly marked as sequential

### File Path Specificity:
- [x] Each task specifies exact file path
- [x] Paths match implementation plan structure
- [x] Test files separate from implementation files

---

## Success Criteria

**Each task must result in:**
1. **Passing tests** - implement just enough to make tests pass
2. **Consistent stat naming** - database fields match scoring engine expectations
3. **Proper Dagster integration** - assets with partitions and checks
4. **5-10% accuracy improvement** - measured via backtesting framework
5. **Complete audit trail** - all projections tracked with (season, week, run_id)

**Overall system must:**
- Generate weekly projections with uncertainty bands
- Recommend waiver pickups with breakout scores
- Support custom league scoring rules
- Run automated Dagster workflows
- Persist data for future UI development