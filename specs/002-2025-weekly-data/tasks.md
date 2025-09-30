# Tasks: 2025 Weekly Data Pipeline Integration

**Input**: Design documents from `specs/002-2025-weekly-data/`
**Prerequisites**: plan.md ✓, data-model.md ✓, contracts/ ✓, quickstart.md ✓

## Implementation Strategy

**TDD Approach**: Contract tests → Integration tests → Asset implementation
**Parallel Execution**: Tasks marked [P] can run simultaneously (different files)
**Dependencies**: Tests MUST be written and MUST FAIL before implementation

## Phase 3.1: Setup
- [ ] T001 Create 2025 data directory structure: `data/weekly_stats/season=2025/`
- [ ] T002 [P] Update existing Pydantic models to support 2025 schema in `src/models/weekly_stats.py`
- [ ] T003 [P] Configure Sleeper API client rate limiting in `src/services/sleeper_api_client.py`

## Phase 3.2: Tests First (TDD) ⚠️ MUST COMPLETE BEFORE 3.3
**CRITICAL: These tests MUST be written and MUST FAIL before ANY implementation**

- [ ] T004 [P] Contract test Sleeper 2025 player data API in `tests/contract/test_sleeper_2025_player_data_contract.py`
- [ ] T005 [P] Contract test Weekly 2025 stats schema validation in `tests/contract/test_weekly_2025_stats_schema_validation.py`
- [ ] T006 [P] Contract test 2025 historical consistency in `tests/contract/test_2025_historical_consistency_contract.py`
- [ ] T007 [P] Integration test 2025 weekly data asset materialization in `tests/integration/test_weekly_2025_asset_integration.py`
- [ ] T008 [P] Integration test 2025 data validation asset in `tests/integration/test_weekly_2025_validation_integration.py`
- [ ] T009 [P] Integration test multi-season query compatibility in `tests/integration/test_multi_season_compatibility.py`

## Phase 3.3: Core Implementation (ONLY after tests are failing)

- [ ] T010 [P] Weekly2025Stats Pydantic model in `src/models/weekly_2025_stats.py`
- [ ] T011 [P] Sleeper API service methods for 2025 data in `src/services/sleeper_api_client.py`
- [ ] T012 [P] Weekly 2025 data asset implementation in `src/assets/weekly_2025_asset.py`
- [ ] T013 [P] Weekly 2025 validation asset in `src/assets/weekly_validation_2025_asset.py`
- [ ] T014 Fantasy points calculation consistency for 2025 data in `src/lib/fantasy_points.py`
- [ ] T015 2025 data transformation pipeline in `src/lib/data_transforms.py`
- [ ] T016 Error handling and logging for 2025 pipeline in assets
- [ ] T017 Data quality monitoring integration for 2025 stats

## Phase 3.4: Integration

- [ ] T018 Connect 2025 assets to existing Dagster pipeline orchestration
- [ ] T019 Configure daily schedule for 2025 data updates in Dagster
- [ ] T020 Integrate 2025 data with existing FailoverManager circuit breaker
- [ ] T021 Health monitoring for 2025 data freshness and quality
- [ ] T022 Cross-season compatibility for existing analytics queries

## Phase 3.5: Polish

- [ ] T023 [P] Unit tests for Weekly2025Stats model validation in `tests/unit/test_weekly_2025_stats_model.py`
- [ ] T024 [P] Unit tests for Sleeper API 2025 methods in `tests/unit/test_sleeper_2025_api.py`
- [ ] T025 [P] Unit tests for fantasy points calculation in `tests/unit/test_fantasy_points_2025.py`
- [ ] T026 Performance tests for 2025 asset materialization (<30 minutes)
- [ ] T027 Performance tests for multi-season query compatibility (<5 seconds)
- [ ] T028 [P] Update API documentation in `docs/api.md` for 2025 endpoints
- [ ] T029 [P] Update CLAUDE.md with 2025 data handling patterns
- [ ] T030 Remove code duplication between historical and 2025 processing
- [ ] T031 Manual verification of quickstart.md procedures

## Dependencies

**Test Dependencies**:
- Tests (T004-T009) MUST complete before implementation (T010-T017)
- Contract tests (T004-T006) can run in parallel
- Integration tests (T007-T009) can run in parallel

**Implementation Dependencies**:
- T010 (models) blocks T011, T012, T013 (services and assets)
- T011 (API service) blocks T012, T013 (asset implementation)
- T014, T015 (calculation logic) blocks T016, T017 (error handling)

**Integration Dependencies**:
- T018 (pipeline connection) blocks T019 (scheduling)
- T020 (FailoverManager) blocks T021 (health monitoring)
- Core implementation (T010-T017) blocks integration (T018-T022)

**Polish Dependencies**:
- Implementation complete before polish (T023-T031)
- Performance tests (T026-T027) require asset implementation
- Documentation (T028-T029) requires completed features

## Parallel Execution Examples

**Contract Tests (Launch Together)**:
```bash
Task: "Contract test Sleeper 2025 player data API in tests/contract/test_sleeper_2025_player_data_contract.py"
Task: "Contract test Weekly 2025 stats schema validation in tests/contract/test_weekly_2025_stats_schema_validation.py"
Task: "Contract test 2025 historical consistency in tests/contract/test_2025_historical_consistency_contract.py"
```

**Integration Tests (Launch Together)**:
```bash
Task: "Integration test 2025 weekly data asset materialization in tests/integration/test_weekly_2025_asset_integration.py"
Task: "Integration test 2025 data validation asset in tests/integration/test_weekly_2025_validation_integration.py"
Task: "Integration test multi-season query compatibility in tests/integration/test_multi_season_compatibility.py"
```

**Model Implementation (Launch Together)**:
```bash
Task: "Weekly2025Stats Pydantic model in src/models/weekly_2025_stats.py"
Task: "Sleeper API service methods for 2025 data in src/services/sleeper_api_client.py"
```

## Validation Checklist

**Contract Coverage**:
- [x] Sleeper 2025 player data contract → T004
- [x] Weekly 2025 stats schema validation → T005
- [x] 2025 historical consistency → T006

**Entity Coverage**:
- [x] Weekly2025Stats model → T010
- [x] PlayerRoster2025 integration → T011
- [x] ValidationResult2025 → T013

**Test-First Enforcement**:
- [x] All contract tests come before implementation
- [x] All integration tests written before assets
- [x] Unit tests included for polish phase

**File Independence**:
- [x] Parallel tasks target different files
- [x] No conflicts between [P] marked tasks
- [x] Each task specifies exact file path

## Notes

**TDD Compliance**:
- Contract and integration tests MUST fail initially
- Verify RED state before implementing features
- GREEN state achieved through minimal implementation
- REFACTOR in polish phase only

**2025 Data Specifics**:
- Current season requires different data source (Sleeper API vs nfl_data_py)
- Daily updates vs static historical data
- Real-time validation requirements
- Backward compatibility essential for existing analytics

**Performance Considerations**:
- Asset materialization target: <30 minutes per week
- Query performance target: <2 seconds single week, <5 seconds multi-season
- Memory usage must remain within current operational limits

**Constitutional Compliance**:
- Dagster-first orchestration maintained
- TDD strictly enforced
- Data quality validation required
- FailoverManager integration for reliability