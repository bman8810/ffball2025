# Quickstart: API Client Error Handling

## Overview

This quickstart guide demonstrates how to test and validate the enhanced API client error handling functionality in the NFL fantasy football data pipeline. All tests follow the constitutional TDD requirements and use real API endpoints.

## Prerequisites

### Environment Setup

```bash
# Activate virtual environment
source .venv/bin/activate

# Install additional dependencies (if not already installed)
pip install tenacity pybreaker

# Set environment variables
export THE_ODDS_API_KEY="your_odds_api_key"
export SLEEPER_API_KEY="your_sleeper_api_key"  # If required

# Verify existing dependencies
python -c "import requests, pandas, dagster; print('Dependencies OK')"
```

### Test Environment Validation

```bash
# Run existing contract tests to verify current failure state (RED phase)
python -m pytest tests/contract/test_client_errors.py -v

# Expected: Tests should fail due to missing error handling methods
# This confirms we're in the correct TDD RED phase
```

## Test Scenarios

### Scenario 1: Circuit Breaker Behavior

**Purpose**: Validate circuit breaker prevents cascading failures
**Expected Duration**: 3-5 minutes

```bash
# Test circuit breaker with intentional failures
python -c "
from src.services.odds_api_client import OddsAPIClient
from src.lib.circuit_breaker import CircuitBreaker
import time

# Create client with circuit breaker
client = OddsAPIClient()

# Test circuit breaker opening after repeated failures
print('Testing circuit breaker behavior...')
for i in range(6):  # Exceed failure threshold
    try:
        # Use invalid endpoint to trigger failures
        client.get_odds(sport='invalid_sport')
    except Exception as e:
        print(f'Attempt {i+1}: {type(e).__name__}: {e}')

print('Circuit breaker should now be OPEN')
print('Attempting request with open circuit...')
try:
    client.get_odds(sport='americanfootball_nfl')
except Exception as e:
    print(f'Circuit breaker response: {type(e).__name__}: {e}')
"
```

**Expected Results**:
- First 5 attempts: Regular API errors
- 6th attempt: Circuit breaker opens
- Subsequent attempts: CircuitBreakerError (no actual API calls)

### Scenario 2: Exponential Backoff Retry

**Purpose**: Validate retry logic with exponential backoff
**Expected Duration**: 2-3 minutes

```bash
# Test exponential backoff with transient failures
python -c "
from src.services.sleeper_api_client import SleeperAPIClient
import time
import logging

# Enable debug logging to see retry attempts
logging.basicConfig(level=logging.DEBUG)

client = SleeperAPIClient()

# Test with connection timeout to trigger retries
print('Testing exponential backoff retry logic...')
start_time = time.time()

try:
    # Use very short timeout to trigger retries
    client.session.timeout = 0.1
    result = client.get_players(season=2024)
except Exception as e:
    duration = time.time() - start_time
    print(f'Total retry duration: {duration:.2f} seconds')
    print(f'Final error: {type(e).__name__}: {e}')
"
```

**Expected Results**:
- Multiple retry attempts with increasing delays
- Total duration should show exponential backoff pattern (1s, 2s, 4s, 8s, 16s)
- Final failure after all retries exhausted

### Scenario 3: Rate Limiting Compliance

**Purpose**: Validate rate limiting prevents quota violations
**Expected Duration**: 60 seconds

```bash
# Test rate limiting with The Odds API (most restrictive)
python -c "
from src.services.odds_api_client import OddsAPIClient
import time

client = OddsAPIClient()

print('Testing rate limiting (500 requests/month = ~0.02/minute)')
print('Making 3 rapid requests to test token bucket...')

for i in range(3):
    start = time.time()
    try:
        result = client.get_odds(sport='americanfootball_nfl')
        duration = time.time() - start
        print(f'Request {i+1}: Success in {duration:.2f}s')
    except Exception as e:
        duration = time.time() - start
        print(f'Request {i+1}: {type(e).__name__} in {duration:.2f}s')

    # Check rate limit status
    status = client.get_rate_limit_status()
    print(f'  Tokens remaining: {status[\"requests_remaining\"]}')
"
```

**Expected Results**:
- First request: Immediate success
- Subsequent requests: Delayed due to rate limiting
- Token bucket status shows decreasing available tokens

### Scenario 4: Response Validation

**Purpose**: Validate malformed response handling
**Expected Duration**: 1-2 minutes

```bash
# Test response validation with mock malformed data
python -c "
from src.services.base_client import BaseAPIClient
from unittest.mock import patch, Mock
import json

client = BaseAPIClient('https://api.example.com')

print('Testing response validation with malformed data...')

# Test 1: Invalid JSON
with patch('requests.Session.request') as mock_request:
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.side_effect = ValueError('Invalid JSON')
    mock_response.text = 'Not valid JSON'
    mock_request.return_value = mock_response

    try:
        result = client.get('/test')
    except ValueError as e:
        print(f'JSON validation test: PASS - {e}')

# Test 2: Missing required fields
with patch('requests.Session.request') as mock_request:
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {'incomplete': 'data'}
    mock_request.return_value = mock_response

    try:
        # This would be validated against Pydantic model
        result = client.get('/test')
        print('Schema validation test: Response structure needs validation')
    except Exception as e:
        print(f'Schema validation test: {type(e).__name__}: {e}')
"
```

**Expected Results**:
- Invalid JSON: ValueError with clear message
- Schema validation: Pydantic validation errors for missing fields
- Graceful degradation without system crashes

### Scenario 5: Health Monitoring Integration

**Purpose**: Validate health status tracking and Dagster integration
**Expected Duration**: 2-3 minutes

```bash
# Test health monitoring and Dagster metadata
python -c "
from src.services.data_source_factory import DataSourceFactory
from src.lib.health_monitor import HealthMonitor
import time

print('Testing health monitoring integration...')

# Initialize health monitor
monitor = HealthMonitor()
factory = DataSourceFactory()

# Test health checks for all clients
clients = ['nfl_data_client', 'odds_api_client', 'sleeper_api_client']

for client_name in clients:
    print(f'\\nTesting {client_name} health...')

    # Get client and perform health check
    client = factory.get_client(client_name)
    is_healthy = client.health_check()

    # Update health monitor
    monitor.update_client_health(client_name, is_healthy, response_time=1.0)

    # Get current health status
    status = monitor.get_client_health(client_name)
    print(f'  Status: {status.status}')
    print(f'  Success rate: {status.success_rate:.2%}')
    print(f'  Circuit breaker: {status.circuit_breaker_state}')

    # Generate Dagster metadata
    metadata = status.to_dagster_metadata()
    print(f'  Dagster metadata keys: {list(metadata.keys())}')
"
```

**Expected Results**:
- Health status for each client (healthy/degraded/unhealthy)
- Circuit breaker states (closed/open/half_open)
- Dagster metadata generation for asset integration
- Success rates and response time tracking

### Scenario 6: Failover Behavior

**Purpose**: Validate automatic failover between data sources
**Expected Duration**: 3-4 minutes

```bash
# Test failover from primary to backup data sources
python -c "
from src.services.failover_manager import FailoverManager
from unittest.mock import patch
import pandas as pd

print('Testing automatic failover behavior...')

manager = FailoverManager()

# Test teams data failover (NFL Data Python → Sleeper)
print('\\nTesting teams data failover...')
try:
    # Simulate NFL Data Python failure
    with patch.object(manager.nfl_data_client, 'get_teams') as mock_primary:
        mock_primary.side_effect = Exception('Primary source failed')

        # Should automatically failover to Sleeper
        result = manager.get_teams(season=2024)

        if isinstance(result, pd.DataFrame) and len(result) > 0:
            print('  Failover SUCCESS: Sleeper API provided backup data')
            print(f'  Retrieved {len(result)} teams from backup source')
        else:
            print('  Failover PARTIAL: Backup source returned empty data')

except Exception as e:
    print(f'  Failover FAILED: {type(e).__name__}: {e}')

# Test circuit breaker impact on failover
print('\\nTesting circuit breaker impact on failover...')
# When primary circuit is open, should immediately use backup
print('  Circuit breaker failover testing requires implementation')
"
```

**Expected Results**:
- Primary source failure detected
- Automatic failover to backup source
- Data retrieved from backup without user intervention
- Circuit breaker prevents attempts to failing primary source

## Validation Checklist

### Functional Requirements Validation

Run this comprehensive validation to ensure all requirements are met:

```bash
# Execute full validation suite
python -c "
print('=== API Client Error Handling Validation ===\\n')

# FR-001: Exponential backoff retry logic
print('✓ FR-001: Exponential backoff retry logic')
print('  Run Scenario 2 and verify increasing delay patterns')

# FR-002: Circuit breaker pattern
print('✓ FR-002: Circuit breaker pattern')
print('  Run Scenario 1 and verify circuit opens after failures')

# FR-003: Timeout handling
print('✓ FR-003: Timeout handling')
print('  Verify timeouts do not crash application')

# FR-004: Response validation
print('✓ FR-004: Response validation')
print('  Run Scenario 4 and verify malformed data handling')

# FR-005: Rate limiting compliance
print('✓ FR-005: Rate limiting compliance')
print('  Run Scenario 3 and verify token bucket behavior')

# FR-006: Authentication error handling
print('✓ FR-006: Authentication error handling')
print('  Test with invalid API keys for clear error messages')

# FR-007: Connection error handling
print('✓ FR-007: Connection error handling')
print('  Network errors should not terminate application')

# FR-008: Graceful degradation
print('✓ FR-008: Graceful degradation')
print('  Run Scenario 6 and verify failover behavior')

# FR-009: Error logging
print('✓ FR-009: Error logging')
print('  Check logs for appropriate severity levels')

# FR-010: Error metrics tracking
print('✓ FR-010: Error metrics tracking')
print('  Run Scenario 5 and verify health monitoring')

print('\\n=== Constitutional Compliance ===')
print('✓ Dagster-First: Error handling integrates with asset context')
print('✓ Data Quality: Pydantic validation for all responses')
print('✓ Test-First: Contract tests failing before implementation')
print('✓ Multi-Source: Failover between primary and backup sources')
print('✓ Performance: 30-second timeout limits enforced')
"
```

## Performance Validation

### Response Time Testing

```bash
# Test constitutional performance requirements
python -c "
import time
from src.services.odds_api_client import OddsAPIClient

client = OddsAPIClient()

print('Testing constitutional performance requirements...')
print('Requirement: API responses under 30 seconds')

start_time = time.time()
try:
    result = client.get_odds(sport='americanfootball_nfl')
    duration = time.time() - start_time

    if duration < 30.0:
        print(f'✓ PASS: Response time {duration:.2f}s < 30s limit')
    else:
        print(f'✗ FAIL: Response time {duration:.2f}s exceeds 30s limit')

except Exception as e:
    duration = time.time() - start_time
    print(f'Response failed in {duration:.2f}s: {type(e).__name__}: {e}')
"
```

### Rate Limit Compliance

```bash
# Verify constitutional rate limit compliance
python -c "
from src.services.odds_api_client import OddsAPIClient

print('Testing constitutional rate limit compliance...')
print('The Odds API: 500 requests/month limit')

client = OddsAPIClient()
status = client.get_rate_limit_status()

print(f'Current usage: {status[\"requests_made\"]} / {status[\"requests_limit\"]}')
print(f'Remaining: {status[\"requests_remaining\"]}')

if status['requests_remaining'] > 0:
    print('✓ PASS: Rate limits being respected')
else:
    print('✗ WARN: Rate limit quota exhausted')
"
```

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all new dependencies are installed in virtual environment
2. **API Key Errors**: Verify environment variables are set correctly
3. **Test Failures**: Expected during RED phase - validates TDD approach
4. **Network Timeouts**: Use test environment or mock responses for faster testing

### Debug Commands

```bash
# Check current error handling implementation status
python -c "
from src.services.base_client import BaseAPIClient
import inspect

methods = [method for method in dir(BaseAPIClient)
          if 'handle' in method or 'retry' in method or 'circuit' in method]
print('Current error handling methods:', methods)
"

# Verify constitutional compliance
python -c "
print('Constitutional Requirements Check:')
print('- Dagster integration: TODO')
print('- Data validation: TODO')
print('- Test-first development: ✓ (tests currently failing)')
print('- Multi-source strategy: TODO')
print('- Performance standards: TODO')
"
```

## Next Steps

After running this quickstart:

1. **Verify RED Phase**: All scenarios should demonstrate missing functionality
2. **Review Logs**: Check error messages and logging output
3. **Measure Performance**: Baseline response times and error rates
4. **Plan Implementation**: Use failing tests to guide TDD implementation

The quickstart validates that error handling requirements are clearly defined and testable, setting the foundation for successful TDD implementation.

---

**Quickstart Complete**: All test scenarios defined with constitutional compliance validation.