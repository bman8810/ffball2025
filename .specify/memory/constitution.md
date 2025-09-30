<!--
Sync Impact Report
==================
Version Change: [TEMPLATE] → 1.0.0
Type: MAJOR (Initial ratification of project constitution)
Date: 2025-09-29

Modified Principles:
- [NEW] I. Test-Driven Development (TDD Mandatory)
- [NEW] II. Dagster-First Architecture
- [NEW] III. Data Quality Assurance
- [NEW] IV. Multi-Source Resilience
- [NEW] V. Partitioned Storage Strategy

Added Sections:
- Core Principles (5 principles)
- Technology Standards
- Development Workflow
- Governance

Removed Sections:
- None (initial creation)

Template Alignment:
- ✅ plan-template.md: Constitution Check section references updated
- ✅ spec-template.md: Requirements alignment verified
- ✅ tasks-template.md: Task categorization aligns with principles
- ✅ agent-file-template.md: Constitutional requirements documented

Follow-up TODOs:
- None

Rationale for Version 1.0.0:
This is the initial ratification of the project constitution, codifying the
practices established through Features 003 and 004. Principles are derived from:
- CLAUDE.md "Constitutional Requirements" section
- Implemented patterns in Feature 003 (Sleeper API standardization)
- Design decisions in Feature 004 (Live team data integration)
- Project structure and technology choices
-->

# Fantasy Football 2025 Constitution

## Core Principles

### I. Test-Driven Development (TDD Mandatory)

**NON-NEGOTIABLE**: All features MUST follow strict RED-GREEN-REFACTOR cycle.

**Requirements**:
- Contract tests written and failing BEFORE any implementation
- Integration tests validate behavior with real dependencies (no mocks)
- Unit tests cover edge cases and validation logic
- Tests execute in order: Contract → Integration → Unit → Implementation

**Rationale**: TDD ensures correctness, prevents regressions, and serves as living documentation. Real dependencies in integration tests catch API changes and data quality issues early.

**Enforcement**:
- Pull requests MUST NOT be approved without tests
- Implementation commits MUST reference failing test commits
- Test coverage gates block deployment (<80% coverage fails build)

---

### II. Dagster-First Architecture

All data operations MUST be implemented as Dagster assets with proper partitioning and metadata.

**Requirements**:
- Data fetching, transformation, and storage as partitioned assets
- Asset materialization (scheduled or on-demand) for all pipelines
- Metadata tracking: record counts, fetch duration, data quality scores
- Partitioning by natural dimensions (season, week, league, platform)

**Rationale**: Dagster provides orchestration, observability, dependency management, and retry logic out-of-the-box. Asset-based architecture enables incremental processing and clear data lineage.

**Examples**:
- Weekly player statistics → `enhanced_weekly_2025_asset` partitioned by `YYYY_WNN`
- League snapshots → `sleeper_league_data_asset` partitioned by `platform_league_id`
- Cleanup operations → `league_snapshot_cleanup_asset` scheduled daily

**Anti-patterns**:
- ❌ Standalone scripts without Dagster integration
- ❌ Manual data fetching without asset materialization
- ❌ Non-partitioned assets for time-series or multi-entity data

---

### III. Data Quality Assurance

All data MUST be validated at ingestion using Pydantic v2 models with field-level validators.

**Requirements**:
- Pydantic models for all entities (players, leagues, teams, rosters)
- Field validators for ranges, types, required fields, business rules
- Pandera schemas for DataFrame validation (optional, for complex tabular data)
- Data quality scoring: calculate completeness metrics (0.0-1.0)

**Rationale**: Validation at ingestion prevents bad data from propagating downstream. Pydantic enforces type safety and business constraints. Data quality scores enable monitoring and alerting.

**Validation Layers**:
1. **Input validation**: API responses → Pydantic models
2. **Transformation validation**: Computed fields (e.g., win_percentage)
3. **Output validation**: Pre-storage checks (e.g., roster size limits)
4. **Cross-entity validation**: Consistency checks (team/roster 1:1 mapping)

**Failure Handling**:
- Invalid records logged as warnings (graceful degradation)
- Critical validation failures (e.g., duplicate primary keys) raise exceptions
- Validation reports included in asset metadata

---

### IV. Multi-Source Resilience

Data pipelines MUST handle individual source failures gracefully without blocking unrelated operations.

**Requirements**:
- Independent platform handling (Sleeper failure doesn't block ESPN)
- Retry logic with exponential backoff (3 attempts, 2^n second delays)
- Circuit breaker pattern for persistent failures (optional, add when needed)
- Clear error messages identifying failed source/entity

**Rationale**: External APIs are unreliable. Graceful degradation ensures partial success rather than complete pipeline failure. Users prefer incomplete data over no data.

**Implementation Patterns**:
```python
# Example: League fetch with individual failure handling
for league_id in configured_leagues:
    try:
        snapshot = adapter.fetch_snapshot(league_id, week)
        snapshot.to_parquet(output_path)
    except LeagueNotFoundException:
        logger.warning(f"League {league_id} not found, skipping")
        continue  # Don't block other leagues
    except RateLimitError:
        logger.error(f"Rate limited on {league_id}, will retry")
        raise  # Retry entire asset materialization
```

**Monitoring**:
- Track success/failure rates per source/entity
- Alert on persistent failures (>3 consecutive failures)
- Expose metrics via Dagster asset metadata

---

### V. Partitioned Storage Strategy

All data MUST be stored in Parquet format with logical partitioning for efficient querying.

**Requirements**:
- Parquet files (Snappy compression) for all datasets
- Partitioning by natural dimensions:
  - Player statistics: `season=YYYY/week=WW/`
  - League snapshots: `platform={platform}/league_id={id}/date={YYYY-MM-DD}/`
- Directory structure reflects query patterns
- Retention policies enforced via Dagster cleanup assets

**Rationale**: Parquet provides columnar storage (fast analytics), compression (60% size reduction), and schema evolution. Partitioning enables time-travel queries and efficient data pruning.

**Storage Conventions**:
- Partition values in directory names (Hive-style)
- Single `stats.parquet` or `snapshot.parquet` file per partition
- Metadata files (JSON) stored alongside for human readability
- Avoid small files (<10 MB) via coalescing when possible

**Retention Policies**:
- Player statistics: Indefinite (historical analysis)
- League snapshots: 7 days (current season context only)
- Metadata: Indefinite (league names, settings)

---

## Technology Standards

### Core Stack

**Language**: Python 3.9+ (type hints required for all functions)

**Data Orchestration**: Dagster 1.5+ (asset-based architecture)

**Data Validation**: Pydantic v2 (models), Pandera (optional, DataFrame schemas)

**Data Storage**: Parquet (pandas/pyarrow), DuckDB (analytics queries)

**APIs**:
- Sleeper API (primary, public, 1000 req/min limit)
- espn-api library v0.37+ (ESPN fantasy integration)
- nfl_data_py (legacy, phase out)

**Testing**: pytest (TDD framework), pytest-mock (unit tests)

### Technology Selection Criteria

When evaluating new dependencies:
1. **Maturity**: Library must have 1+ year active development, stable API
2. **Maintenance**: Last commit within 3 months, responsive issue tracker
3. **Community**: 100+ GitHub stars OR official library from data provider
4. **License**: MIT, Apache 2.0, BSD (permissive licenses only)
5. **Type Safety**: Type stubs available (py.typed or @types package)

**Pre-approved Libraries**:
- Data: pandas, numpy, pyarrow, duckdb, polars (optional)
- Validation: pydantic, pandera, marshmallow (if Pydantic insufficient)
- Testing: pytest, hypothesis (property testing), faker (test data)
- HTTP: requests, httpx (async)
- Utilities: python-dotenv, pyyaml, click (CLI)

---

## Development Workflow

### Feature Development Cycle

1. **Specification** (`/specify` command):
   - Capture user requirements in `spec.md`
   - Identify ambiguities (mark with `[NEEDS CLARIFICATION]`)
   - Define functional requirements (FR-NNN) and acceptance scenarios

2. **Clarification** (`/clarify` command):
   - Resolve ambiguities through structured Q&A
   - Update spec with clarifications (Session YYYY-MM-DD)
   - Document decisions and rationale

3. **Planning** (`/plan` command):
   - Research technical decisions (Phase 0 → `research.md`)
   - Design data models and API contracts (Phase 1 → `data-model.md`, `contracts/`)
   - Create quickstart validation guide (Phase 1 → `quickstart.md`)
   - Verify constitutional compliance at each phase

4. **Task Generation** (`/tasks` command):
   - Generate ordered tasks following TDD cycle (Phase 2 → `tasks.md`)
   - Mark parallel tasks with `[P]` (different files, no dependencies)
   - Estimate duration and create dependency graph

5. **Implementation** (manual or `/implement` command):
   - Execute tasks in order (contract tests → models → integration → implementation)
   - Commit after each task completion
   - Run tests continuously (TDD enforcement)

6. **Validation** (manual):
   - Execute `quickstart.md` steps end-to-end
   - Verify acceptance criteria from spec
   - Performance validation (if NFRs specified)

### Code Review Standards

**Pull Request Requirements**:
- All contract and integration tests passing
- Test coverage ≥80% for new code
- Constitutional compliance verified (checklist in PR template)
- No [P] tasks blocked by file conflicts
- Quickstart validation completed (for features)

**Review Checklist**:
- [ ] Tests written before implementation (TDD verified)
- [ ] Dagster assets for all data operations
- [ ] Pydantic validation at data ingestion
- [ ] Parquet storage with proper partitioning
- [ ] Graceful error handling (multi-source resilience)
- [ ] Type hints for all functions
- [ ] Docstrings for public APIs
- [ ] No hardcoded credentials or secrets

---

## Governance

### Amendment Process

**Proposing Amendments**:
1. Create amendment document explaining:
   - Current principle/section being modified
   - Proposed change (additions, removals, modifications)
   - Rationale (why current state is insufficient)
   - Impact analysis (what code/processes must change)

2. Constitutional amendments require:
   - Explicit approval (user consent in conversation or PR approval)
   - Migration plan for affected code
   - Template synchronization (update all `.specify/templates/`)

3. Version bumping rules (semantic versioning):
   - **MAJOR**: Backward-incompatible changes (remove principle, redefine core requirement)
   - **MINOR**: Additive changes (new principle, expanded guidance)
   - **PATCH**: Clarifications, typos, non-semantic refinements

**Enforcement**:
- Constitution supersedes all other practices and preferences
- All design documents (`plan.md`) MUST include "Constitution Check" section
- Pull requests rejected if constitutional violations unjustified
- Complexity deviations require explicit justification in "Complexity Tracking" section

**Ratification and Amendments**:
- Initial ratification: 2025-09-29 (codifies Features 003-004 practices)
- Amendment history tracked in constitution file header
- Agent context files (CLAUDE.md) reference constitution for current requirements

---

**Version**: 1.0.0 | **Ratified**: 2025-09-29 | **Last Amended**: 2025-09-29