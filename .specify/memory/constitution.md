# Fantasy Football 2025 Constitution

## Core Principles

### I. Dagster-First Orchestration
Every data pipeline operation must be implemented as Dagster assets with proper dependency management; Assets must be partitioned by week where applicable; All data processing must be materialized through Dagster to ensure audit trails and lineage tracking; No direct script execution for production data workflows

### II. Data Quality Validation
All incoming data must pass Pydantic model validation; Pandera schema validation required for DataFrame operations; Data quality checks must be implemented as Dagster assets with clear SLA monitoring; Implement circuit breaker patterns for API failures with exponential backoff

### III. Test-First Development (NON-NEGOTIABLE)
TDD mandatory: Contract tests written → Integration tests → Unit tests → Implementation; All tests must use real dependencies (actual DuckDB, live API endpoints in test environment); Red-Green-Refactor cycle strictly enforced; Test import errors are blocking issues that must be resolved immediately

### IV. Multi-Source Data Strategy
Primary data sources must have defined backup sources with automatic failover; API rate limits must be respected with proper caching strategies; Data source factory pattern required for all external integrations; Priority-based failover: Primary → Backup → Manual intervention

### V. Parquet-First Storage
All data persistence must use Parquet format with proper partitioning schemes; Implement season/week/position partitioning for optimal query performance; Excel exports supported for analysis but Parquet remains source of truth; DuckDB for analytics queries with proper indexing

## Technical Constraints

### API Rate Limits & Caching
- The Odds API: 500 requests/month limit - implement aggressive caching and request batching
- nfl-data-py: Use built-in caching mechanisms, respect GitHub rate limits for data updates
- Sleeper API: No documented limits but implement respectful polling for injury updates
- All API clients must implement exponential backoff and circuit breaker patterns

### Performance Standards
- Dagster asset materialization must complete within 30 minutes for weekly data updates
- API response times should not exceed 5 seconds for cached data, 30 seconds for fresh data
- Data quality validation must run within 5 minutes of asset materialization
- Query response times on DuckDB analytics must be under 2 seconds for typical dashboard queries

### Security Requirements
- No API keys in code - use environment variables and .env files only
- All database connections use connection pooling with proper credential management
- API clients must validate SSL certificates and use HTTPS only
- Log sanitization required - no sensitive data in application logs

## Development Workflow

### Code Review Process
- All PRs must pass full test suite including contract, integration, and unit tests
- Dagster assets must be validated in development environment before merge
- Breaking changes to data models require explicit migration plans
- API contract changes require coordination with potential consumers

### Quality Gates
- Zero test import errors allowed in main branch
- All Dagster assets must have proper metadata and descriptions
- Code coverage minimum 80% for business logic, 60% for integration layers
- All data transformations must include sample data validation tests

### Deployment Process
- Development environment testing required before production deployment
- Database migrations must be backwards compatible for rolling deployments
- Dagster asset backfills require explicit approval for historical data processing
- Production deployments require smoke tests of all critical data pipelines

## Governance

### Constitution Authority
This constitution supersedes all other development practices and guidelines; Any deviation requires explicit documentation and architectural decision record (ADR); Breaking constitutional principles requires amendment process with impact analysis

### Compliance Requirements
- All PRs must verify compliance with TDD requirements (tests written first, failing before implementation)
- Dagster asset implementations must follow orchestration-first principle
- Data quality validation cannot be bypassed - all data must pass schema validation
- API rate limits must be respected - no emergency overrides without architectural review
- Technical debt must be justified with explicit remediation timeline

### Amendment Process
- Constitutional amendments require full test suite validation and documentation updates
- Changes to core principles require impact analysis on existing assets and workflows
- Use CLAUDE.md for runtime development guidance that supplements but does not override constitution
- Version increments required for any principle modifications

### Enforcement
- CI/CD pipeline must enforce test-first development (failing tests before implementation)
- Code review checklist must verify constitutional compliance
- Architecture decisions that contradict constitution require explicit ADR approval
- Regular constitutional compliance audits during sprint retrospectives

**Version**: 1.0.0 | **Ratified**: 2025-09-17 | **Last Amended**: 2025-09-17