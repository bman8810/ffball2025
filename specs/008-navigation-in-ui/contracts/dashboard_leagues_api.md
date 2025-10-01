# API Contract: Dashboard Leagues (Bug Fix)

**Feature**: 008-navigation-in-ui
**Endpoint**: `/api/dashboard/leagues`
**Type**: Bug Fix + Enhancement
**Created**: 2025-10-01
**Status**: Contract Definition (Existing endpoint, behavior change)

---

## Overview

This contract documents the **corrected behavior** for the existing `GET /api/dashboard/leagues` endpoint. Currently, this endpoint returns hardcoded example data instead of querying the database, causing FR-015 through FR-018 violations.

**Root Cause**: See research.md Decision 6 - endpoint returns hardcoded league instead of database query.

**Fix**: Query `user_league_configs` database table and return actual user leagues.

---

## Current (Incorrect) Behavior

**Location**: `src/api/dashboard.py:502-537`

**Issue**:
```python
@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(
    response: Response,
    user_id: Optional[str] = Query(None)
) -> LeaguesResponse:
    # TODO: Read from Feature 004 user_league_configs table
    # For demonstration, return example league configuration

    example_leagues = [
        LeagueOptionResponse(
            league_id="1064592949949526016",
            league_name="Example League",
            platform="sleeper",
            user_team_id="1",
            is_active=True
        )
    ]

    return LeaguesResponse(leagues=example_leagues)
```

**Problems**:
1. ❌ Ignores `user_id` parameter
2. ❌ Always returns 1 hardcoded league
3. ❌ Never queries database
4. ❌ Causes "no leagues configured" bug when user has real leagues

---

## Corrected Behavior (Contract)

### Request

**Method**: `GET`
**Path**: `/api/dashboard/leagues`
**Authentication**: None (future: require auth token)

**Query Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | `string` | ❌ | User identifier (optional, future: from auth token) |

**Headers**:
```http
Content-Type: application/json
```

**Example Requests**:

With user_id:
```http
GET /api/dashboard/leagues?user_id=user123 HTTP/1.1
Host: localhost:8002
```

Without user_id (returns all leagues - for testing):
```http
GET /api/dashboard/leagues HTTP/1.1
Host: localhost:8002
```

### Response

**Success Response** (200 OK):

**Status Code**: `200`

**Response Body** (user has leagues):
```json
{
  "leagues": [
    {
      "league_id": "1257448634111250432",
      "league_name": "Example League",
      "platform": "sleeper",
      "user_team_id": "1",
      "is_active": true
    },
    {
      "league_id": "9876543210",
      "league_name": "Inactive League",
      "platform": "espn",
      "user_team_id": "5",
      "is_active": false
    }
  ],
  "total_count": 2,
  "active_count": 1
}
```

**Response Body** (user has NO leagues):
```json
{
  "leagues": [],
  "total_count": 0,
  "active_count": 0
}
```

**Response Schema** (Pydantic - UPDATED):
```python
# src/models/dashboard_responses.py

class LeagueOptionResponse(BaseModel):
    """Individual league option (no changes to existing model)."""
    league_id: str
    league_name: str
    platform: Literal["sleeper", "espn"]
    user_team_id: str
    is_active: bool

class LeaguesResponse(BaseModel):
    """Response for GET /api/dashboard/leagues (UPDATED)."""
    leagues: List[LeagueOptionResponse]
    total_count: int = Field(..., description="Total configured leagues")
    active_count: int = Field(..., description="Number of active leagues")
```

**Error Responses**:

**500 Internal Server Error** - Database error:
```json
{
  "detail": "Failed to load leagues: Database connection error"
}
```

**500 Internal Server Error** - Table doesn't exist (Feature 004 incomplete):
```json
{
  "detail": "Leagues data not available: user_league_configs table not found"
}
```

### Behavior

**Database Query**:
```sql
SELECT league_id, league_name, platform, user_team_id, is_active
FROM user_league_configs
WHERE user_id = ? OR ? IS NULL  -- If user_id provided, filter; else all
ORDER BY is_active DESC, league_name ASC;
```

**Defensive Handling**:
- If `user_league_configs` table does not exist (Feature 004 incomplete):
  - **Option A** (Recommended): Return empty leagues array with warning in logs
  - **Option B**: Return 500 error with clear message
- If database query fails: Return 500 error

**Side Effects**: None (read-only endpoint)

**Caching**: Frontend uses React Query with 5-minute stale time (no backend caching)

---

## Contract Tests (TDD RED Phase)

**Test File**: `tests/contract/test_dashboard_leagues_api.py`

### Test Cases

#### Test 1: Get Leagues - User Has Multiple Leagues
```python
def test_get_leagues_with_user_id():
    """
    GIVEN a user with 2 configured leagues (1 active, 1 inactive)
    WHEN GET /api/dashboard/leagues?user_id={user_id} is called
    THEN response status is 200
    AND response contains 2 leagues
    AND total_count is 2
    AND active_count is 1
    AND leagues are ordered by is_active DESC, league_name ASC
    """
    user_id = "user123"
    # Setup: Insert 2 leagues in DB
    # ...

    response = client.get(f"/api/dashboard/leagues?user_id={user_id}")

    assert response.status_code == 200
    data = response.json()
    assert len(data["leagues"]) == 2
    assert data["total_count"] == 2
    assert data["active_count"] == 1

    # Verify ordering (active first)
    assert data["leagues"][0]["is_active"] is True
    assert data["leagues"][1]["is_active"] is False
```

#### Test 2: Get Leagues - User Has No Leagues
```python
def test_get_leagues_no_leagues_configured():
    """
    GIVEN a user with no configured leagues in database
    WHEN GET /api/dashboard/leagues?user_id={user_id} is called
    THEN response status is 200
    AND response contains empty leagues array
    AND total_count is 0
    AND active_count is 0
    """
    user_id = "user_no_leagues"
    # Setup: Ensure no leagues for this user
    # ...

    response = client.get(f"/api/dashboard/leagues?user_id={user_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["leagues"] == []
    assert data["total_count"] == 0
    assert data["active_count"] == 0
```

#### Test 3: Get Leagues - No User ID (All Leagues)
```python
def test_get_leagues_without_user_id():
    """
    GIVEN multiple users with configured leagues
    WHEN GET /api/dashboard/leagues is called (no user_id)
    THEN response status is 200
    AND response contains all leagues from all users
    """
    # Setup: Insert leagues for multiple users
    # ...

    response = client.get("/api/dashboard/leagues")

    assert response.status_code == 200
    data = response.json()
    assert len(data["leagues"]) > 0  # At least some leagues
```

#### Test 4: Get Leagues - Database Table Missing (Feature 004 Incomplete)
```python
def test_get_leagues_table_not_found():
    """
    GIVEN user_league_configs table does not exist
    WHEN GET /api/dashboard/leagues is called
    THEN response status is 200 (graceful degradation)
    AND response contains empty leagues array
    OR response status is 500 with clear error message
    """
    # Setup: Drop table or mock non-existent table
    # ...

    response = client.get("/api/dashboard/leagues")

    # Acceptable: Either empty array or 500 error
    assert response.status_code in [200, 500]

    if response.status_code == 200:
        assert response.json()["leagues"] == []
    else:
        assert "not available" in response.json()["detail"].lower()
```

#### Test 5: Get Leagues - Only Active Leagues
```python
def test_get_leagues_all_active():
    """
    GIVEN a user with 3 configured leagues, all active
    WHEN GET /api/dashboard/leagues?user_id={user_id} is called
    THEN response status is 200
    AND total_count is 3
    AND active_count is 3
    AND all leagues have is_active=true
    """
    user_id = "user_all_active"
    # Setup: Insert 3 active leagues
    # ...

    response = client.get(f"/api/dashboard/leagues?user_id={user_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["total_count"] == 3
    assert data["active_count"] == 3
    assert all(league["is_active"] for league in data["leagues"])
```

#### Test 6: Get Leagues - Response Schema Validation
```python
def test_get_leagues_response_schema():
    """
    GIVEN any valid request
    WHEN GET /api/dashboard/leagues is called
    THEN response matches LeaguesResponse schema
    AND each league matches LeagueOptionResponse schema
    """
    response = client.get("/api/dashboard/leagues")

    assert response.status_code == 200
    data = response.json()

    # Validate top-level schema
    assert "leagues" in data
    assert "total_count" in data
    assert "active_count" in data

    # Validate league schema
    for league in data["leagues"]:
        assert "league_id" in league
        assert "league_name" in league
        assert "platform" in league
        assert "user_team_id" in league
        assert "is_active" in league
        assert league["platform"] in ["sleeper", "espn"]
```

---

## Comparison: Before vs. After

| Aspect | Before (Broken) | After (Fixed) | Requirement |
|--------|-----------------|---------------|-------------|
| Data Source | Hardcoded array | Database query | FR-018 |
| User Filtering | Ignored | Filtered by user_id | FR-015 |
| Empty Leagues | Returns 1 fake league | Returns empty array | FR-016 |
| League Count | Always 1 | Actual count | FR-015 |
| Active Count | Not tracked | Tracked in response | FR-014 |

---

## Frontend Impact

**Before** (team-dashboard/page.tsx:25-28):
```typescript
const { data: leagues, isLoading: leaguesLoading } = useAutoRefresh({
  queryKey: ['leagues'],
  queryFn: () => fetchLeagues(),  // Always gets 1 fake league
});

// Bug: Even with real leagues configured, gets hardcoded example
// Shows league selector with wrong data
```

**After** (FIXED):
```typescript
const { data: leagues, isLoading: leaguesLoading } = useAutoRefresh({
  queryKey: ['leagues'],
  queryFn: () => fetchLeagues(),  // Gets real leagues from DB
});

// Correct behavior:
// - If user has leagues → leagues array populated
// - If user has NO leagues → leagues array empty
// - Dashboard shows "no leagues configured" ONLY when leagues.length === 0
```

**Dashboard Logic** (team-dashboard/page.tsx:73-86):
```typescript
// No league selected
if (!leagueId || !userTeamId) {
  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-7xl mx-auto">
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-6">
          <h2 className="text-xl font-bold text-blue-800 mb-2">Welcome to Team Dashboard</h2>
          <p className="text-blue-600 mb-4">
            Please select a league to view your team roster and statistics.
          </p>
          <LeagueSelector leagues={leagues || null} />  {/* NOW SHOWS REAL LEAGUES */}
        </div>
      </div>
    </div>
  );
}
```

**LeagueSelector Component** (UPDATED behavior):
```typescript
// Before: Always shows 1 fake league ("Example League")
// After: Shows actual user leagues or "No leagues configured" message
```

---

## Implementation Strategy

### Step 1: Database Helper (Defensive)
```python
# src/services/league_config_service.py (NEW FILE)

def get_user_leagues(user_id: Optional[str] = None) -> List[LeagueConfig]:
    """
    Get user's configured leagues from database.

    Args:
        user_id: User identifier (optional, returns all if None)

    Returns:
        List of LeagueConfig objects

    Raises:
        ValueError: If database table does not exist
        Exception: For other database errors
    """
    try:
        # Query database
        query = "SELECT * FROM user_league_configs"
        if user_id:
            query += " WHERE user_id = ?"
        query += " ORDER BY is_active DESC, league_name ASC"

        # Execute query (use SQLAlchemy or sqlite3)
        results = execute_query(query, [user_id] if user_id else [])

        return [LeagueConfig(**row) for row in results]
    except TableNotFoundError:
        raise ValueError("user_league_configs table not found")
    except Exception as e:
        raise Exception(f"Database error: {str(e)}")
```

### Step 2: Update Endpoint (dashboard.py)
```python
@router.get("/leagues", response_model=LeaguesResponse)
async def get_leagues(
    response: Response,
    user_id: Optional[str] = Query(None)
) -> LeaguesResponse:
    """Get user's configured leagues (FIXED)."""
    _add_rate_limit_headers(response)

    try:
        from src.services.league_config_service import get_user_leagues
        leagues = get_user_leagues(user_id)
    except ValueError as e:
        # Table not found (Feature 004 incomplete) - graceful degradation
        logger.warning(f"Leagues data unavailable: {e}")
        leagues = []
    except Exception as e:
        # Database error - return 500
        raise HTTPException(status_code=500, detail=f"Failed to load leagues: {str(e)}")

    # Calculate counts
    total_count = len(leagues)
    active_count = sum(1 for league in leagues if league.is_active)

    # Convert to response models
    league_responses = [
        LeagueOptionResponse(
            league_id=league.league_id,
            league_name=league.league_name,
            platform=league.platform,
            user_team_id=league.user_team_id,
            is_active=league.is_active
        )
        for league in leagues
    ]

    return LeaguesResponse(
        leagues=league_responses,
        total_count=total_count,
        active_count=active_count
    )
```

---

## Performance Requirements

| Metric | Target | Rationale |
|--------|--------|-----------|
| Response Time | < 200ms | Read-only query, should be fast |
| Database Query Time | < 50ms | Simple SELECT with index on user_id |
| Cache TTL (Frontend) | 5 minutes | React Query stale time |

---

## Related Requirements

- **FR-015**: Dashboard MUST correctly query and display all configured leagues (active and inactive)
- **FR-016**: Dashboard MUST show "no leagues configured" message ONLY when no leagues exist in the system
- **FR-017**: Dashboard MUST NOT show "no leagues configured" when leagues exist but none are selected
- **FR-018**: Dashboard league selector MUST fetch leagues from the correct data source (not hardcoded example data)

---

## Migration Path

1. ✅ Write contract tests (TDD RED)
2. ⏳ Create `league_config_service.py` with database helpers
3. ⏳ Update `dashboard.py` endpoint to query database
4. ⏳ Run contract tests (TDD GREEN)
5. ⏳ Test with real leagues in database
6. ⏳ Test with no leagues (empty array)
7. ⏳ Test with Feature 004 table missing (graceful degradation)

---

**Contract Status**: ✅ Defined, ⏳ Awaiting Implementation (TDD Bug Fix)
