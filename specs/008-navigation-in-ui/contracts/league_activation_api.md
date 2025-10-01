# API Contract: League Activation

**Feature**: 008-navigation-in-ui
**Endpoint Group**: League Management
**Created**: 2025-10-01
**Status**: Contract Definition (TDD RED Phase)

---

## Overview

This contract defines the API endpoints for activating and deactivating user league configurations. These endpoints enable users to toggle the active status of their configured fantasy leagues (FR-011, FR-012).

---

## Endpoint 1: Activate League

### Request

**Method**: `PUT`
**Path**: `/api/leagues/{league_id}/activate`
**Authentication**: None (future: require auth token)

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `league_id` | `string` | ✅ | Unique league identifier from fantasy platform |

**Query Parameters**: None

**Request Body**: None (action-based endpoint)

**Headers**:
```http
Content-Type: application/json
```

**Example Request**:
```http
PUT /api/leagues/1257448634111250432/activate HTTP/1.1
Host: localhost:8002
Content-Type: application/json
```

### Response

**Success Response** (200 OK):

**Status Code**: `200`

**Response Body**:
```json
{
  "league_id": "1257448634111250432",
  "is_active": true,
  "updated_at": "2025-10-01T14:30:00Z",
  "message": "League activated successfully"
}
```

**Response Schema** (Pydantic):
```python
class LeagueActivationResponse(BaseModel):
    league_id: str
    is_active: bool
    updated_at: str  # ISO 8601 timestamp
    message: str
```

**Error Responses**:

**404 Not Found** - League not configured for user:
```json
{
  "detail": "League not found: 1257448634111250432"
}
```

**400 Bad Request** - League already active:
```json
{
  "detail": "League is already active"
}
```

**500 Internal Server Error** - Database error:
```json
{
  "detail": "Failed to activate league: Database connection error"
}
```

### Behavior

**Idempotency**: ✅ Yes
- Calling multiple times has same effect as calling once
- If league already active, returns 400 with message (idempotent result)

**Side Effects**:
1. Updates `user_league_configs` table: `SET is_active = true WHERE league_id = ?`
2. Updates `updated_at` timestamp to current time
3. No other leagues are affected

**Validation Rules**:
- `league_id` must exist in `user_league_configs` for the user
- `league_id` must be non-empty string
- Database transaction must succeed or rollback

---

## Endpoint 2: Deactivate League

### Request

**Method**: `PUT`
**Path**: `/api/leagues/{league_id}/deactivate`
**Authentication**: None (future: require auth token)

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `league_id` | `string` | ✅ | Unique league identifier from fantasy platform |

**Query Parameters**: None

**Request Body**: None (action-based endpoint)

**Headers**:
```http
Content-Type: application/json
```

**Example Request**:
```http
PUT /api/leagues/1257448634111250432/deactivate HTTP/1.1
Host: localhost:8002
Content-Type: application/json
```

### Response

**Success Response** (200 OK):

**Status Code**: `200`

**Response Body**:
```json
{
  "league_id": "1257448634111250432",
  "is_active": false,
  "updated_at": "2025-10-01T14:35:00Z",
  "message": "League deactivated successfully"
}
```

**Response Schema** (Pydantic):
```python
class LeagueActivationResponse(BaseModel):
    league_id: str
    is_active: bool
    updated_at: str  # ISO 8601 timestamp
    message: str
```

**Error Responses**:

**404 Not Found** - League not configured for user:
```json
{
  "detail": "League not found: 1257448634111250432"
}
```

**400 Bad Request** - League already inactive:
```json
{
  "detail": "League is already inactive"
}
```

**400 Bad Request** - Last active league (business rule):
```json
{
  "detail": "Cannot deactivate last active league. Activate another league first."
}
```

**500 Internal Server Error** - Database error:
```json
{
  "detail": "Failed to deactivate league: Database connection error"
}
```

### Behavior

**Idempotency**: ✅ Yes
- Calling multiple times has same effect as calling once
- If league already inactive, returns 400 with message

**Side Effects**:
1. Updates `user_league_configs` table: `SET is_active = false WHERE league_id = ?`
2. Updates `updated_at` timestamp to current time
3. If currently selected league (in Zustand store), frontend should clear selection

**Validation Rules**:
- `league_id` must exist in `user_league_configs` for the user
- `league_id` must be non-empty string
- **Business Rule**: User must have at least one other active league (optional warning, not enforced)
- Database transaction must succeed or rollback

---

## Contract Tests (TDD RED Phase)

**Test File**: `tests/contract/test_league_activation_api.py`

### Test Cases

#### Test 1: Activate Inactive League
```python
def test_activate_league_success():
    """
    GIVEN a league configured for the user with is_active=false
    WHEN PUT /api/leagues/{league_id}/activate is called
    THEN response status is 200
    AND response body contains is_active=true
    AND updated_at is recent timestamp
    AND database record is updated
    """
    # Setup: Create inactive league in DB
    league_id = "test_league_123"
    # ... setup code ...

    response = client.put(f"/api/leagues/{league_id}/activate")

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert response.json()["league_id"] == league_id
    assert "updated_at" in response.json()

    # Verify database
    db_record = get_league_from_db(league_id)
    assert db_record.is_active is True
```

#### Test 2: Activate Already Active League
```python
def test_activate_already_active_league():
    """
    GIVEN a league configured for the user with is_active=true
    WHEN PUT /api/leagues/{league_id}/activate is called
    THEN response status is 400
    AND response body contains error message
    """
    league_id = "active_league_456"
    # ... setup active league ...

    response = client.put(f"/api/leagues/{league_id}/activate")

    assert response.status_code == 400
    assert "already active" in response.json()["detail"].lower()
```

#### Test 3: Activate Non-Existent League
```python
def test_activate_nonexistent_league():
    """
    GIVEN a league_id that does not exist in user_league_configs
    WHEN PUT /api/leagues/{league_id}/activate is called
    THEN response status is 404
    AND response body contains "not found" message
    """
    league_id = "nonexistent_999"

    response = client.put(f"/api/leagues/{league_id}/activate")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
```

#### Test 4: Deactivate Active League
```python
def test_deactivate_league_success():
    """
    GIVEN a league configured for the user with is_active=true
    WHEN PUT /api/leagues/{league_id}/deactivate is called
    THEN response status is 200
    AND response body contains is_active=false
    AND database record is updated
    """
    league_id = "test_league_789"
    # ... setup active league ...

    response = client.put(f"/api/leagues/{league_id}/deactivate")

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert response.json()["league_id"] == league_id

    # Verify database
    db_record = get_league_from_db(league_id)
    assert db_record.is_active is False
```

#### Test 5: Deactivate Already Inactive League
```python
def test_deactivate_already_inactive_league():
    """
    GIVEN a league configured for the user with is_active=false
    WHEN PUT /api/leagues/{league_id}/deactivate is called
    THEN response status is 400
    AND response body contains error message
    """
    league_id = "inactive_league_012"
    # ... setup inactive league ...

    response = client.put(f"/api/leagues/{league_id}/deactivate")

    assert response.status_code == 400
    assert "already inactive" in response.json()["detail"].lower()
```

#### Test 6: Deactivate Last Active League (Business Rule)
```python
def test_deactivate_last_active_league():
    """
    GIVEN a user with only one active league
    WHEN PUT /api/leagues/{league_id}/deactivate is called
    THEN response status is 400
    AND response body contains warning about last active league
    """
    league_id = "last_active_345"
    # ... setup user with only this active league ...

    response = client.put(f"/api/leagues/{league_id}/deactivate")

    assert response.status_code == 400
    assert "last active league" in response.json()["detail"].lower()
```

#### Test 7: Idempotency - Multiple Activate Calls
```python
def test_activate_idempotency():
    """
    GIVEN an inactive league
    WHEN PUT /api/leagues/{league_id}/activate is called twice
    THEN first call returns 200 with is_active=true
    AND second call returns 400 with "already active"
    AND database has is_active=true (single update)
    """
    league_id = "idem_test_678"
    # ... setup inactive league ...

    # First call
    response1 = client.put(f"/api/leagues/{league_id}/activate")
    assert response1.status_code == 200
    assert response1.json()["is_active"] is True

    # Second call (idempotent)
    response2 = client.put(f"/api/leagues/{league_id}/activate")
    assert response2.status_code == 400
    assert "already active" in response2.json()["detail"].lower()

    # Database still has is_active=true
    db_record = get_league_from_db(league_id)
    assert db_record.is_active is True
```

---

## Performance Requirements

| Metric | Target | Rationale |
|--------|--------|-----------|
| Response Time | < 500ms | NFR-002: League activation within 500ms |
| Throughput | 10 req/sec per user | Rate limiting: prevent abuse |
| Database Query Time | < 100ms | Single UPDATE statement |

---

## Security Considerations

1. **Authentication**: Currently none, but endpoints should require user auth token (future)
2. **Authorization**: Verify user owns the league_id before allowing activation/deactivation
3. **Rate Limiting**: 10 requests per minute per user to prevent abuse
4. **Input Validation**: Reject empty or malformed league_id (400 Bad Request)
5. **SQL Injection**: Use parameterized queries (SQLAlchemy ORM handles this)

---

## Implementation Checklist

- [ ] Create `src/api/leagues.py` with router
- [ ] Define `LeagueActivationResponse` Pydantic model
- [ ] Write contract tests in `tests/contract/test_league_activation_api.py`
- [ ] Run tests (expect RED - tests fail before implementation)
- [ ] Implement `PUT /api/leagues/{league_id}/activate` endpoint
- [ ] Implement `PUT /api/leagues/{league_id}/deactivate` endpoint
- [ ] Create database helper functions (activate_league, deactivate_league)
- [ ] Add business rule validation (last active league check)
- [ ] Run tests (expect GREEN - tests pass after implementation)
- [ ] Register router in `src/main.py`
- [ ] Add integration tests
- [ ] Update API documentation

---

## Related Requirements

- **FR-011**: Users MUST be able to toggle a league's active status from inactive to active
- **FR-012**: Users MUST be able to toggle a league's active status from active to inactive
- **FR-013**: System MUST persist league active/inactive status across sessions
- **FR-014**: System MUST update league selection dropdowns to reflect activation status changes immediately
- **NFR-002**: League activation toggle MUST complete within 500ms

---

## API Client (Frontend)

**TypeScript Implementation** (frontend/src/services/leagueAPI.ts):

```typescript
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8002';

/**
 * Activate a league.
 */
export async function activateLeague(leagueId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/leagues/${leagueId}/activate`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Failed to activate league');
  }

  return response.json();
}

/**
 * Deactivate a league.
 */
export async function deactivateLeague(leagueId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/leagues/${leagueId}/deactivate`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Failed to deactivate league');
  }

  return response.json();
}
```

---

**Contract Status**: ✅ Defined, ⏳ Awaiting Implementation (TDD RED Phase)
