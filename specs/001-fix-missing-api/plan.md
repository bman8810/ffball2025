
# Implementation Plan: Fix Missing API Client Error Handling Methods

**Branch**: `001-fix-missing-api` | **Date**: 2025-09-17 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/spec/specs/001-fix-missing-api/spec.md`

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
Implement comprehensive error handling methods for API clients in the NFL fantasy football data pipeline. The system needs exponential backoff retry logic, circuit breaker patterns, timeout handling, response validation, and error monitoring to ensure graceful degradation when external data sources fail.

## Technical Context
**Language/Version**: Python 3.9+ (existing codebase)
**Primary Dependencies**: requests, urllib3, pandas, dagster, pytest
**Storage**: Parquet files, DuckDB (analytics)
**Testing**: pytest with real API dependencies, contract tests (TDD)
**Target Platform**: Linux/macOS server, containerized deployment
**Project Type**: single - existing data pipeline system
**Performance Goals**: Handle 500 requests/month rate limits, <30s request timeouts
**Constraints**: Must integrate with existing BaseAPIClient, preserve current API interfaces
**Scale/Scope**: 3 API clients (NFL Data, The Odds API, Sleeper API), ~10 error handling methods needed

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Simplicity**:
- Projects: 1 (existing single project - API pipeline)
- Using framework directly? ✅ (extending existing BaseAPIClient, no wrappers)
- Single data model? ✅ (enhancing existing error classes, no new DTOs)
- Avoiding patterns? ✅ (no Repository/UoW - direct API client enhancement)

**Architecture**:
- EVERY feature as library? ✅ (error handling as reusable lib methods)
- Libraries listed: error_handler (retry/backoff), circuit_breaker (health monitoring), rate_limiter (enhanced)
- CLI per library: ✅ (existing CLI structure maintained)
- Library docs: ✅ (will update existing docs)

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? ✅ (tests exist and fail, TDD required)
- Git commits show tests before implementation? ✅ (existing failing contract tests)
- Order: Contract→Integration→E2E→Unit strictly followed? ✅ (contract tests already failing)
- Real dependencies used? ✅ (tests use actual API endpoints in test environment)
- Integration tests for: new libraries, contract changes, shared schemas? ✅ (existing integration test structure)
- FORBIDDEN: Implementation before test, skipping RED phase ✅ (tests already red)

**Observability**:
- Structured logging included? ✅ (existing logging.getLogger pattern)
- Frontend logs → backend? N/A (no frontend)
- Error context sufficient? ✅ (will enhance error context)

**Versioning**:
- Version number assigned? ✅ (1.0.1 - error handling enhancement)
- BUILD increments on every change? ✅ (will increment)
- Breaking changes handled? ✅ (additive only, no breaking API changes)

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

**Structure Decision**: Option 1 - Single project (existing structure maintained)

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
- Error handling method implementation tasks derived from failing contract tests
- Integration tasks for Dagster asset context and health monitoring
- Constitutional compliance validation tasks

**Specific Task Categories**:

1. **Contract Test Tasks [P]** (Parallel execution):
   - Fix test_timeout_error_handling method
   - Fix test_exponential_backoff_retry method
   - Fix test_circuit_breaker_behavior method
   - Fix test_response_validation_errors method
   - Fix test_authentication_error_detection method
   - Fix test_rate_limiting_compliance method

2. **Core Infrastructure Tasks** (Sequential dependencies):
   - Enhance BaseAPIClient with circuit breaker integration
   - Implement TokenBucket rate limiting class
   - Create CircuitBreaker state management
   - Add RetryConfig configuration model
   - Implement ErrorEvent tracking system

3. **Client-Specific Implementation Tasks [P]**:
   - Enhance OddsAPIClient with 500/month rate limiting
   - Add SleeperAPIClient exponential backoff patterns
   - Implement NFLDataClient error recovery methods
   - Add health_check methods to all clients

4. **Data Model Tasks [P]**:
   - Create CircuitBreakerState Pydantic model
   - Create TokenBucketState model
   - Create ErrorEvent model
   - Create ClientHealthStatus model
   - Add ValidatedResponse wrapper model

5. **Dagster Integration Tasks**:
   - Add circuit breaker state to asset metadata
   - Implement health monitoring assets
   - Create error metric collection assets
   - Add constitutional SLA monitoring

6. **Validation & Testing Tasks**:
   - Run quickstart.md test scenarios
   - Validate constitutional performance limits (30s timeout)
   - Test rate limiting compliance (500/month for Odds API)
   - Integration test with real API endpoints

**Ordering Strategy**:
- TDD order: Contract tests → Data models → Core infrastructure → Client implementation → Integration
- Constitutional order: Error handling → Dagster integration → Performance validation → Health monitoring
- Dependency order: BaseAPIClient enhancements → Individual client updates → Health monitoring → Testing
- Mark [P] for parallel execution (independent files like individual client updates, data models)

**Constitutional Alignment**:
- Dagster-First: All error handling integrated with asset context and metadata
- Data Quality: Pydantic validation for all error handling data models
- Test-First: Contract tests already failing (RED phase), implementation makes them pass (GREEN phase)
- Multi-Source: Circuit breaker and failover logic for backup data sources
- Performance: 30-second timeout enforcement and rate limiting compliance

**Estimated Output**: 28-32 numbered, ordered tasks in tasks.md

**Critical Dependencies**:
- Contract tests must remain failing until implementation (maintains TDD RED→GREEN cycle)
- Circuit breaker implementation before individual client enhancements
- Data models before service implementations that use them
- Health monitoring after core error handling infrastructure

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
- [x] Phase 3: Tasks generated (/tasks command)
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS
- [x] Post-Design Constitution Check: PASS
- [x] All NEEDS CLARIFICATION resolved
- [x] Complexity deviations documented (none required)

---
*Based on Constitution v2.1.1 - See `/memory/constitution.md`*
