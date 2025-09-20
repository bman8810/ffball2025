# Constitution Update Checklist

When amending the constitution (`/memory/constitution.md`), ensure all dependent documents are updated to maintain consistency.

## Templates to Update

### When adding/modifying ANY article:
- [ ] `/spec/*/sprint*` - Update sprint planning to reflect constitutional requirements
- [ ] `tests/contract/` - Update contract tests to verify constitutional compliance
- [ ] `CLAUDE.md` - Update runtime development guidelines
- [ ] `README.md` - Update if development workflow changes
- [ ] `config.yaml` - Update if monitoring or quality thresholds change

### Article-specific updates:

#### Article I (Dagster-First Orchestration):
- [ ] Ensure all data pipeline scripts are converted to Dagster assets
- [ ] Update development workflow to require asset materialization
- [ ] Add partitioning requirements to data processing templates
- [ ] Update audit trail documentation requirements

#### Article II (Data Quality Validation):
- [ ] Update all data models to include Pydantic validation examples
- [ ] Add Pandera schema validation to DataFrame processing templates
- [ ] Include SLA monitoring requirements in asset templates
- [ ] Update API client templates with circuit breaker patterns

#### Article III (Test-First Development):
- [ ] Update all development templates to show TDD workflow
- [ ] Emphasize contract → integration → unit test order
- [ ] Add real dependency testing requirements
- [ ] Include test import error blocking criteria

#### Article IV (Multi-Source Data Strategy):
- [ ] Update data source templates with backup source requirements
- [ ] Add API rate limit handling to all client templates
- [ ] Include data source factory pattern examples
- [ ] Update failover priority documentation

#### Article V (Parquet-First Storage):
- [ ] Update data persistence templates to show Parquet partitioning
- [ ] Add DuckDB analytics query examples
- [ ] Include Excel export guidelines as secondary format
- [ ] Update storage path conventions (season/week/position)

## Validation Steps

1. **Before committing constitution changes:**
   - [ ] All Dagster assets follow orchestration-first principles
   - [ ] Contract tests verify new constitutional requirements
   - [ ] No contradictions between constitution and CLAUDE.md
   - [ ] API rate limits properly documented and enforced

2. **After updating templates:**
   - [ ] Run full test suite to verify TDD compliance
   - [ ] Validate Dagster asset materialization works in development
   - [ ] Verify data quality validation pipeline functions
   - [ ] Check that all API clients implement failover patterns

3. **Version tracking:**
   - [ ] Update constitution version number
   - [ ] Update CLAUDE.md references to constitutional version
   - [ ] Add amendment to ADR (Architecture Decision Records)
   - [ ] Update sprint planning templates with new requirements

## Common Misses

Watch for these often-forgotten updates:
- Test import error fixes (`tests/contract/`, `tests/integration/`)
- Dagster asset metadata and dependency declarations
- API client rate limiting and caching implementations
- Data partitioning schemes (season/week/position patterns)
- Pydantic model validation updates
- DuckDB analytics query performance requirements

## Fantasy Football 2025 Specific Checks

### Data Pipeline Compliance:
- [ ] All NFL data ingestion uses Dagster assets
- [ ] API clients respect rate limits (The Odds API: 500/month)
- [ ] Parquet storage uses proper partitioning (season/week/position)
- [ ] Data quality assets run after each materialization

### Testing Compliance:
- [ ] Contract tests exist for all API endpoints
- [ ] Integration tests use real dependencies (DuckDB, live APIs)
- [ ] Test import errors resolved
- [ ] TDD workflow enforced in development process

### Performance Compliance:
- [ ] Asset materialization completes within 30 minutes
- [ ] DuckDB queries under 2 seconds for dashboard queries
- [ ] API responses under 5 seconds for cached data

## Template Sync Status

Last sync check: 2025-09-17
- Constitution version: 1.0.0
- Templates aligned: ⚠️ (needs sync with new constitutional principles)
- Critical issues: Test import errors must be resolved
- Priority updates: Contract tests, Dagster asset templates, API client patterns

---

*This checklist ensures the Fantasy Football 2025 constitution's principles are consistently applied across all project documentation and code.*