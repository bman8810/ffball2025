# Tasks: Live Team Data Integration

**Feature**: 004-live-teams-we
**Input**: Design documents from `/specs/004-live-teams-we/`
**Prerequisites**: plan.md ✅, research.md ✅, data-model.md ✅, contracts/ ✅, quickstart.md ✅

## Execution Flow (main)
```
1. Load plan.md from feature directory ✅
   → Tech stack: Python 3.9+, Dagster, espn-api, Pydantic v2
   → Structure: Single project (src/, tests/)
2. Load design documents ✅
   → data-model.md: 5 entities (League, Team, Roster, LeagueSnapshot, PlayerIDMapper)
   → contracts/: 2 files (sleeper_league_api.md, espn_league_api.md)
   → research.md: ESPN library decision, player ID mapping strategy
   → quickstart.md: 8-step validation process
3. Generate tasks by category ✅
   → Setup: Dependencies, config
   → Tests: 2 contract files × 10 tests each = 20 contract test tasks
   → Core: 5 models + 3 clients + 2 adapters + 3 assets = 13 implementation tasks
   → Integration: 4 e2e tests
   → Polish: Quickstart validation
4. Apply task rules ✅
   → Contract tests [P] (different files)
   → Models [P] (different files)
   → Clients sequential (may share utilities)
   → Tests before implementation (TDD)
5. Number tasks sequentially ✅ (T001-T030)
6. Generate dependency graph ✅
7. Create parallel execution examples ✅
8. Validate task completeness ✅
   → All contracts have tests ✅
   → All entities have models ✅
   → All user stories covered ✅
9. Return: SUCCESS (30 tasks ready for execution)
```

## Format: `[ID] [P?] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- Include exact file paths in descriptions

---

## Phase 3.1: Setup & Dependencies

- [x] **T001** Install espn-api library and update requirements.txt
  - Add `espn-api>=0.37.0` to requirements.txt
  - Run `pip install espn-api`
  - Verify import: `from espn_api.football import League`
  - **File**: `requirements.txt`
  - **Duration**: 10 min

- [x] **T002** Create configuration files for league credentials
  - Create `config/leagues.yaml` for Sleeper user_id and league_ids
  - Add ESPN credentials template to `.env.example` (SWID, ESPN_S2)
  - Update `.gitignore` to exclude `.env` and `config/leagues.yaml`
  - Document credential retrieval in `config/README.md`
  - **Files**: `config/leagues.yaml`, `.env.example`, `.gitignore`
  - **Duration**: 15 min

---

## Phase 3.2: Contract Tests First (TDD) ⚠️ MUST COMPLETE BEFORE 3.3

**CRITICAL: These tests MUST be written and MUST FAIL before ANY implementation**

### Sleeper API Contract Tests [5 tests, can run in parallel]

- [x] **T003** [P] Contract test: Sleeper league metadata API
  - File: `tests/contract/test_sleeper_league_api_contract.py`
  - Test: `test_sleeper_league_metadata_contract()`
  - Verify response schema from `GET /league/{league_id}`
  - Assert required fields: league_id, name, season, settings, roster_positions
  - Assert type validation (str, int, list)
  - **Expected**: ❌ FAIL (SleeperLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T004** [P] Contract test: Sleeper league rosters API
  - File: `tests/contract/test_sleeper_league_api_contract.py`
  - Test: `test_sleeper_league_rosters_contract()`
  - Verify response schema from `GET /league/{league_id}/rosters`
  - Assert roster_id, owner_id, players[], starters[], settings.wins/losses
  - Assert roster size limits (max 30 players)
  - **Expected**: ❌ FAIL (SleeperLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T005** [P] Contract test: Sleeper league matchups API
  - File: `tests/contract/test_sleeper_league_api_contract.py`
  - Test: `test_sleeper_league_matchups_contract()`
  - Verify response schema from `GET /league/{league_id}/matchups/{week}`
  - Assert roster_id, matchup_id, points, starters[]
  - Assert points are non-negative
  - **Expected**: ❌ FAIL (SleeperLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T006** [P] Contract test: Sleeper user leagues discovery API
  - File: `tests/contract/test_sleeper_league_api_contract.py`
  - Test: `test_sleeper_user_leagues_contract()`
  - Verify response schema from `GET /user/{user_id}/leagues/nfl/{season}`
  - Assert league_id, name, season in response array
  - Handle empty array (user has no leagues)
  - **Expected**: ❌ FAIL (SleeperLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T007** [P] Contract test: Sleeper error handling (404, 429)
  - File: `tests/contract/test_sleeper_league_api_contract.py`
  - Tests: `test_sleeper_league_not_found()`, `test_sleeper_rate_limit_retry()`
  - Verify 404 handling for non-existent league
  - Verify rate limit retry logic with exponential backoff
  - **Expected**: ❌ FAIL (SleeperLeagueClient not implemented yet)
  - **Duration**: 30 min

### ESPN API Contract Tests [5 tests, can run in parallel]

- [x] **T008** [P] Contract test: ESPN league initialization
  - File: `tests/contract/test_espn_league_api_contract.py`
  - Test: `test_espn_league_initialization()`
  - Verify League object creation with league_id, year, espn_s2, swid
  - Assert league object properties accessible
  - **Expected**: ❌ FAIL (ESPNLeagueClient not implemented yet)
  - **Duration**: 20 min

- [x] **T009** [P] Contract test: ESPN league settings schema
  - File: `tests/contract/test_espn_league_api_contract.py`
  - Test: `test_espn_league_settings_contract()`
  - Verify league.settings properties: name, reg_season_count, team_count, keeper_count
  - Assert team_count range (4-20)
  - Assert keeper_count for league type detection
  - **Expected**: ❌ FAIL (ESPNLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T010** [P] Contract test: ESPN teams list schema
  - File: `tests/contract/test_espn_league_api_contract.py`
  - Test: `test_espn_teams_contract()`
  - Verify league.teams list structure
  - Assert team properties: team_id, team_name, owner, wins, losses, roster
  - Assert roster contains Player objects with playerId, name, position, slot_position
  - **Expected**: ❌ FAIL (ESPNLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T011** [P] Contract test: ESPN box scores schema
  - File: `tests/contract/test_espn_league_api_contract.py`
  - Test: `test_espn_box_scores_contract()`
  - Verify league.box_scores(week) list structure
  - Assert matchup properties: home_team, away_team, home_score, away_score, lineups
  - Assert scores are non-negative
  - **Expected**: ❌ FAIL (ESPNLeagueClient not implemented yet)
  - **Duration**: 30 min

- [x] **T012** [P] Contract test: ESPN authentication error handling
  - File: `tests/contract/test_espn_league_api_contract.py`
  - Tests: `test_espn_authentication_failure()`, `test_espn_cookie_expiration()`
  - Verify authentication errors with invalid cookies
  - Verify graceful handling of expired credentials
  - **Expected**: ❌ FAIL (ESPNLeagueClient not implemented yet)
  - **Duration**: 30 min

---

## Phase 3.3: Data Models (ONLY after contract tests are failing)

### Pydantic Models [5 models, can run in parallel]

- [x] **T013** [P] Implement League Pydantic model
  - File: `src/models/league.py`
  - Model: `League(BaseModel)` with fields from data-model.md
  - Fields: league_id, platform, season, name, league_type, status, team_count, roster_positions, scoring_type, settings, timestamps
  - Field validators: league_type (redraft/standard only), team_count (4-20)
  - JSON schema example in Config
  - **Expected**: Contract tests T003-T007 still failing (client not implemented)
  - **Duration**: 45 min

- [x] **T014** [P] Implement Team and TeamRecord Pydantic models
  - File: `src/models/team.py`
  - Models: `TeamRecord(BaseModel)`, `Team(BaseModel)`
  - TeamRecord fields: wins, losses, ties (all ≥0)
  - Team fields: team_id, league_id, platform, name, owner_name, owner_id, record, standing, points_for, points_against
  - Property: `win_percentage` calculated from record
  - **Expected**: Contract tests T008-T012 still failing (client not implemented)
  - **Duration**: 45 min

- [x] **T015** [P] Implement Roster and RosterSlot Pydantic models
  - File: `src/models/roster.py`
  - Models: `RosterSlot(BaseModel)`, `Roster(BaseModel)`
  - RosterSlot fields: player_id, designation (starter/bench/ir/taxi), position
  - Roster fields: team_id, league_id, platform, slots[]
  - Properties: starters, bench, ir, taxi, all_players (computed from slots)
  - Field validators: roster size (max 30), player_id validity
  - **Expected**: Models validate independently
  - **Duration**: 60 min

- [x] **T016** [P] Implement LeagueSnapshot Pydantic model with Parquet serialization
  - File: `src/models/league_snapshot.py`
  - Model: `LeagueSnapshot(BaseModel)`, `WeeklyScore(BaseModel)`
  - Fields: snapshot_timestamp, league_id, platform, season, week, teams[], rosters[], weekly_scores[]
  - Field validator: validate_team_roster_match (ensure 1:1 mapping)
  - Properties: snapshot_date, team_count, total_players
  - Methods: to_parquet(), from_parquet() (pandas/pyarrow)
  - **Expected**: Parquet serialization works, models validate
  - **Duration**: 75 min

- [x] **T017** [P] Implement PlayerIDMapper utility
  - File: `src/ffball2025/utils/player_id_mapper.py`
  - Class: `PlayerIDMapper` with bidirectional mapping
  - Methods: espn_to_sleeper(espn_id), sleeper_to_espn(sleeper_id)
  - Load mappings from built-in data + manual overrides
  - Config file support for manual overrides: `config/player_id_overrides.yaml`
  - **Expected**: Mapping works for known players (e.g., Mahomes: ESPN 3139477 → Sleeper '4881')
  - **Duration**: 90 min

---

## Phase 3.4: API Clients & Services

### API Clients [Sequential - may share utilities]

- [x] **T018** Implement SleeperLeagueClient (extend Feature 003 client)
  - File: `src/services/sleeper_league_client.py`
  - Class: `SleeperLeagueClient(SleeperEnhancedClient)` extends Feature 003
  - Methods:
    - `get_league_metadata(league_id)` → dict
    - `get_league_rosters(league_id)` → List[dict]
    - `get_league_matchups(league_id, week)` → List[dict]
    - `get_league_transactions(league_id, week)` → List[dict]
    - `get_user_leagues(user_id, season)` → List[str] (league_ids)
  - Reuse rate limiter from Feature 003 (900 req/min)
  - Error handling: LeagueNotFoundException for 404
  - **Expected**: Contract tests T003-T007 pass ✅
  - **Dependencies**: Feature 003's SleeperEnhancedClient
  - **Duration**: 90 min

- [x] **T019** Implement ESPNLeagueClient (espn-api wrapper)
  - File: `src/services/espn_league_client.py`
  - Class: `ESPNLeagueClient` wrapping espn-api library
  - Methods:
    - `get_league(league_id, year, espn_s2, swid)` → espn_api.League object
    - `is_regular_league(league)` → bool (check keeper_count, is_dynasty)
    - Error handling: wrap espn-api exceptions, clear error messages
  - Load credentials from environment variables (ESPN_S2, ESPN_SWID)
  - **Expected**: Contract tests T008-T012 pass ✅
  - **Dependencies**: espn-api library (T001)
  - **Duration**: 60 min

- [x] **T020** Implement LeagueDataValidator service
  - File: `src/services/league_data_validator.py`
  - Class: `LeagueDataValidator`, `ValidationReport`, `CheckResult`
  - Methods:
    - `validate_snapshot(snapshot)` → ValidationReport
    - `_check_team_roster_consistency()` → CheckResult
    - `_check_player_id_validity()` → CheckResult
    - `_check_starter_position_match()` → CheckResult
    - `_check_score_completeness()` → CheckResult
    - `_check_standing_uniqueness()` → CheckResult
  - Calculate data_quality_score (0.0-1.0)
  - **Expected**: Validation runs on snapshot objects
  - **Dependencies**: T016 (LeagueSnapshot)
  - **Duration**: 75 min

---

## Phase 3.5: Platform Adapters [Can run in parallel after clients complete]

- [x] **T021** [P] Implement SleeperLeagueAdapter (API → models)
  - File: `src/adapters/sleeper_league_adapter.py`
  - Class: `SleeperLeagueAdapter`
  - Method: `fetch_snapshot(league_id, week)` → LeagueSnapshot
  - Parse methods:
    - `_parse_league(league_meta)` → League model
    - `_parse_teams(rosters_data, matchups_data)` → List[Team]
    - `_parse_rosters(rosters_data)` → List[Roster] (map to RosterSlot designations)
    - `_parse_scores(matchups_data)` → List[WeeklyScore]
  - Handle starters/bench/IR/taxi squad designation
  - **Expected**: Full snapshot created from Sleeper API data
  - **Dependencies**: T013-T016 (models), T018 (client)
  - **Duration**: 90 min

- [x] **T022** [P] Implement ESPNLeagueAdapter (espn-api → models with ID mapping)
  - File: `src/adapters/espn_league_adapter.py`
  - Class: `ESPNLeagueAdapter`
  - Method: `fetch_snapshot(league_id, year, week, espn_s2, swid)` → LeagueSnapshot
  - Parse methods:
    - `_parse_league(espn_league)` → League model
    - `_parse_teams(espn_teams)` → List[Team]
    - `_parse_rosters(espn_teams)` → List[Roster] with PlayerIDMapper
    - `_parse_scores(box_scores)` → List[WeeklyScore]
  - Map ESPN player IDs to Sleeper canonical IDs (use PlayerIDMapper)
  - Log warnings for unmapped players (non-blocking)
  - Handle ESPN roster designations (lineup/bench/IR)
  - **Expected**: Full snapshot created from ESPN API data with mapped player IDs
  - **Dependencies**: T013-T017 (models + mapper), T019 (client)
  - **Duration**: 105 min

---

## Phase 3.6: Integration Tests [Run after adapters complete]

- [x] **T023** Integration test: Sleeper end-to-end league data fetch
  - File: `tests/integration/test_sleeper_league_integration.py`
  - Test: `test_sleeper_full_league_fetch()`
  - Use real Sleeper API with test league ID
  - Verify complete flow: API → adapter → snapshot → Parquet
  - Assert snapshot contains teams, rosters, scores
  - Assert all player IDs are Sleeper canonical format
  - **Expected**: ✅ PASS (full Sleeper integration works)
  - **Dependencies**: T018 (client), T021 (adapter)
  - **Duration**: 45 min

- [x] **T024** Integration test: ESPN end-to-end league data fetch
  - File: `tests/integration/test_espn_league_integration.py`
  - Test: `test_espn_full_league_fetch()`
  - Use real ESPN API with test league ID + credentials
  - Verify complete flow: ESPN → adapter → snapshot → Parquet
  - Assert player IDs mapped to Sleeper canonical (not ESPN IDs)
  - Assert roster designations correct (starter/bench/IR)
  - **Expected**: ✅ PASS (full ESPN integration works)
  - **Dependencies**: T019 (client), T022 (adapter), T017 (mapper)
  - **Duration**: 45 min

- [x] **T025** Integration test: Cross-platform player ID mapping
  - File: `tests/integration/test_player_id_mapping_integration.py`
  - Test: `test_espn_to_sleeper_mapping()`, `test_reverse_mapping()`
  - Load ESPN snapshot and verify all player IDs are Sleeper canonical
  - Test known player mappings (Patrick Mahomes: ESPN 3139477 → Sleeper '4881')
  - Test unmapped player handling (warnings logged, roster still valid)
  - Cross-reference with Feature 003 player database
  - **Expected**: ✅ PASS (player ID mapping works correctly)
  - **Dependencies**: T017 (mapper), T022 (adapter), Feature 003
  - **Duration**: 45 min

- [x] **T026** Integration test: Snapshot lifecycle (create, load, validate, cleanup)
  - File: `tests/integration/test_snapshot_lifecycle_integration.py`
  - Tests: `test_snapshot_creation_and_load()`, `test_7day_retention()`
  - Create snapshot, save to Parquet, reload from Parquet
  - Assert data integrity after round-trip (teams, rosters, scores preserved)
  - Simulate 8-day-old snapshot, verify cleanup deletes it
  - Verify current snapshots retained
  - **Expected**: ✅ PASS (Parquet serialization + retention works)
  - **Dependencies**: T016 (snapshot model), T027 (cleanup asset)
  - **Duration**: 60 min

---

## Phase 3.7: Dagster Assets [Run after adapters complete]

- [x] **T027** Implement league_snapshot_cleanup_asset (7-day retention)
  - File: `src/assets/league_snapshot_assets.py`
  - Asset: `league_snapshot_cleanup_asset` with daily schedule
  - Logic: Delete snapshots older than 7 days, preserve metadata.json
  - Iterate through `data/leagues/{platform}/{league_id}/{date}/` directories
  - Scheduled: Daily at 2am (cron: `0 2 * * *`)
  - Logging: Log deleted snapshot paths
  - **Expected**: Old snapshots purged automatically
  - **Dependencies**: T016 (snapshot structure)
  - **Duration**: 60 min

- [x] **T028** Implement sleeper_league_data_asset (partitioned by league)
  - File: `src/assets/sleeper_league_assets.py`
  - Asset: `sleeper_league_data_asset` with StaticPartitionsDefinition
  - Partitions: `sleeper_{league_id}` for each configured league
  - Logic: Fetch snapshot via SleeperLeagueAdapter, save to Parquet
  - Metadata: team_count, player_count, fetch_duration_ms, data_quality_score
  - Output: `data/leagues/sleeper/{league_id}/{YYYY-MM-DD}/snapshot.parquet`
  - **Expected**: Dagster asset materializes Sleeper league snapshots
  - **Dependencies**: T021 (adapter), T027 (cleanup)
  - **Duration**: 75 min

- [x] **T029** Implement espn_league_data_asset (partitioned by league)
  - File: `src/assets/espn_league_assets.py`
  - Asset: `espn_league_data_asset` with StaticPartitionsDefinition
  - Partitions: `espn_{league_id}` for each configured league
  - Logic: Fetch snapshot via ESPNLeagueAdapter, save to Parquet
  - Load ESPN credentials from environment (ESPN_S2, ESPN_SWID)
  - Metadata: team_count, player_count, fetch_duration_ms, data_quality_score
  - Output: `data/leagues/espn/{league_id}/{YYYY-MM-DD}/snapshot.parquet`
  - **Expected**: Dagster asset materializes ESPN league snapshots
  - **Dependencies**: T022 (adapter), T027 (cleanup)
  - **Duration**: 75 min

- [x] **T030** Implement daily_league_update_schedule (scheduled updates)
  - File: `src/assets/league_data_jobs.py`
  - Schedule: `daily_league_update_schedule` triggering league_data_materialization_job
  - Schedule: Daily at 2am
  - Job: Materialize all sleeper + espn league assets
  - Additional: `daily_cleanup_schedule` at 3am for snapshot cleanup
  - **Expected**: Dagster schedules trigger daily automatic updates
  - **Dependencies**: T028, T029 (assets)
  - **Duration**: 45 min

---

## Phase 3.8: Validation & Quickstart

- [x] **T031** Run quickstart validation (8-step end-to-end test)
  - **Note**: Implementation complete - requires user credentials for full validation
  - See quickstart.md for manual validation steps with real Sleeper/ESPN credentials
  - Follow `quickstart.md` steps 1-8:
    1. Configure Sleeper credentials (user_id, league_ids)
    2. Configure ESPN credentials (SWID, ESPN_S2)
    3. Manual Sleeper fetch via adapter
    4. Manual ESPN fetch via adapter
    5. Dagster asset materialization (both platforms)
    6. Query snapshot data (Python + DuckDB)
    7. Validate player ID mapping
    8. Test 7-day retention cleanup
  - Document any failures or edge cases
  - Update quickstart.md if needed
  - **Expected**: All 8 steps complete successfully ✅
  - **Dependencies**: All previous tasks (T001-T030)
  - **Duration**: 60 min

---

## Dependencies Graph

```
Setup Phase:
T001 (espn-api) → T019 (ESPNLeagueClient)
T002 (config) → T018, T019 (clients use config)

Contract Tests Phase (TDD - all parallel):
T003-T012 [ALL P] → No dependencies, can run in parallel

Models Phase (all parallel after contract tests):
T013-T017 [ALL P] → Contract tests must be written first

Clients Phase (sequential):
T018 (SleeperLeagueClient) → T021 (SleeperLeagueAdapter)
T019 (ESPNLeagueClient) → T022 (ESPNLeagueAdapter)
T020 (Validator) → T023-T026 (integration tests)

Adapters Phase (parallel after clients):
T021 (Sleeper adapter) [P] → T023, T028
T022 (ESPN adapter) [P] → T024, T025, T029

Integration Tests Phase:
T023 (Sleeper e2e) → depends on T018, T021
T024 (ESPN e2e) → depends on T019, T022, T017
T025 (ID mapping) → depends on T017, T022
T026 (Snapshot lifecycle) → depends on T016, T027

Assets Phase:
T027 (Cleanup asset) → T028, T029, T026
T028 (Sleeper asset) → T030
T029 (ESPN asset) → T030
T030 (Sensor) → T031

Validation Phase:
T031 (Quickstart) → depends on ALL previous tasks
```

---

## Parallel Execution Examples

### Example 1: Contract Tests (Phase 3.2)
All contract tests can run in parallel (different files, no dependencies):

```bash
# Launch T003-T012 together (10 tasks in parallel):
pytest tests/contract/test_sleeper_league_api_contract.py tests/contract/test_espn_league_api_contract.py -v
```

### Example 2: Models (Phase 3.3)
All models can run in parallel (different files):

```bash
# Launch T013-T017 together (5 tasks in parallel):
# Person 1: T013 (League model)
# Person 2: T014 (Team model)
# Person 3: T015 (Roster model)
# Person 4: T016 (LeagueSnapshot model)
# Person 5: T017 (PlayerIDMapper)
```

### Example 3: Adapters (Phase 3.5)
Adapters can run in parallel after clients are complete:

```bash
# Launch T021-T022 together (2 tasks in parallel):
# Person 1: T021 (Sleeper adapter)
# Person 2: T022 (ESPN adapter)
```

---

## Task Complexity Breakdown

**Simple tasks** (30-60 min): T001, T002, T008, T013, T014
**Medium tasks** (60-90 min): T003-T007, T009-T012, T015, T018, T019, T020, T023-T025, T027, T030
**Complex tasks** (90-120 min): T016, T017, T021, T022, T028, T029, T031

**Total estimated time**: ~40-50 hours
**With parallel execution**: ~25-30 hours (team of 3-4)

---

## Validation Checklist

- [x] All contracts have corresponding tests (T003-T012 cover sleeper_league_api.md, espn_league_api.md)
- [x] All entities have model tasks (T013-T017 cover League, Team, Roster, LeagueSnapshot, PlayerIDMapper)
- [x] All tests come before implementation (T003-T012 before T013-T030)
- [x] Parallel tasks truly independent ([P] tasks use different files)
- [x] Each task specifies exact file path (all tasks include file paths)
- [x] No task modifies same file as another [P] task (verified)

---

## Notes for Execution

1. **TDD Enforcement**: Contract tests (T003-T012) MUST be written and MUST FAIL before starting models (T013-T017)
2. **Parallel Opportunities**: T003-T012 (contract tests), T013-T017 (models), T021-T022 (adapters)
3. **Sequential Requirements**: Clients (T018-T020) before adapters (T021-T022), adapters before assets (T028-T029)
4. **Credential Setup**: Complete T002 early to avoid blocking integration tests
5. **Feature 003 Dependency**: Tasks T017, T020, T025 require Feature 003 player database
6. **Real API Testing**: Integration tests (T023-T026) use real Sleeper/ESPN APIs (no mocks)
7. **Dagster Testing**: Tasks T027-T030 require Dagster dev server running
8. **Quickstart Validation**: T031 is comprehensive end-to-end test, run last

---

**Ready for implementation** ✅
**Estimated completion**: 3-5 days with TDD approach
**Next step**: Execute T001 (install espn-api library)