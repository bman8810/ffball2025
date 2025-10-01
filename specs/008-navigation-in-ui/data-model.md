# Data Model: Navigation & League Management UI

**Feature Branch**: `008-navigation-in-ui`
**Created**: 2025-10-01
**Status**: Phase 1 Design

---

## Overview

This document defines the data structures for Feature 008, including navigation links, league selection state, and league configuration entities.

---

## Entity Definitions

### NavigationLink

Represents a single navigation link with visibility rules and active state.

**Type**: Frontend TypeScript Interface

**Properties**:
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `label` | `string` | ✅ | Display text for the link (e.g., "Dashboard") |
| `href` | `string` | ✅ | Destination path (e.g., "/team-dashboard") |
| `isLeagueDependent` | `boolean` | ✅ | If true, link hidden when no league selected (FR-006) |
| `icon` | `React.ReactNode` | ❌ | Optional icon component for visual enhancement |
| `requiresAuth` | `boolean` | ❌ | Future: if true, requires user authentication (default: false) |

**Example**:
```typescript
const navigationLinks: NavigationLink[] = [
  {
    label: "Dashboard",
    href: "/team-dashboard",
    isLeagueDependent: true,
    icon: <DashboardIcon />
  },
  {
    label: "Waiver Wire",
    href: "/waiver-wire",
    isLeagueDependent: true,
    icon: <WaiverIcon />
  },
  {
    label: "Leagues",
    href: "/leagues",
    isLeagueDependent: false,
    icon: <LeaguesIcon />
  },
  {
    label: "Settings",
    href: "/settings",
    isLeagueDependent: false,
    icon: <SettingsIcon />
  }
];
```

**Validation Rules**:
- `label` must be non-empty (minLength: 1)
- `href` must start with "/" (valid Next.js path)
- `isLeagueDependent` defaults to false if not specified

**Usage**:
- **Navigation Component**: Renders links, filters by `isLeagueDependent` based on league selection state
- **NavLink Component**: Displays individual link with active state styling

---

### LeagueSelectionState

Represents the currently selected league in Zustand store with localStorage persistence.

**Type**: Frontend TypeScript Interface (Zustand Store State)

**Properties**:
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `selectedLeagueId` | `string \| null` | ✅ | ID of currently selected league, null if none selected |
| `selectedUserTeamId` | `string \| null` | ✅ | ID of user's team in selected league, null if none selected |
| `selectedLeagueName` | `string \| null` | ❌ | Display name of selected league for UI (optional) |
| `selectedPlatform` | `'sleeper' \| 'espn' \| null` | ❌ | Platform of selected league (optional) |

**Example**:
```typescript
const leagueSelection: LeagueSelectionState = {
  selectedLeagueId: "1257448634111250432",
  selectedUserTeamId: "1",
  selectedLeagueName: "Example League",
  selectedPlatform: "sleeper"
};
```

**State Transitions**:
1. **Initial**: `null` for all fields (no league selected)
2. **Selected**: User clicks league in selector → all fields populated
3. **Cleared**: User logs out or deselects → all fields reset to `null`

**Persistence**:
- Stored in `localStorage` with key: `league-selection`
- Persists across browser sessions (FR-013)
- Cleared on explicit logout (future feature)

**Usage**:
- **Navigation Component**: Filters links based on `selectedLeagueId !== null`
- **LeagueGuard Component**: Redirects if `selectedLeagueId === null`
- **Page Components**: Reads IDs to fetch league-specific data

---

### LeagueConfig

Represents a user's configured fantasy league with activation status.

**Type**: Backend Pydantic Model + Frontend TypeScript Interface

**Backend (Pydantic)**:
```python
# src/models/league_config.py
from pydantic import BaseModel, Field
from typing import Literal

class LeagueConfig(BaseModel):
    """User's configured fantasy league."""

    league_id: str = Field(..., min_length=1, description="Platform-specific league ID")
    league_name: str = Field(..., min_length=1, description="League display name")
    platform: Literal["sleeper", "espn"] = Field(..., description="Fantasy platform")
    user_team_id: str = Field(..., min_length=1, description="User's team ID in this league")
    is_active: bool = Field(default=True, description="Whether league is active (FR-010)")
    user_id: str = Field(..., min_length=1, description="Owner user ID")
    created_at: str = Field(..., description="ISO 8601 timestamp of league configuration")
    updated_at: str = Field(..., description="ISO 8601 timestamp of last update")

    class Config:
        json_schema_extra = {
            "example": {
                "league_id": "1257448634111250432",
                "league_name": "Example League",
                "platform": "sleeper",
                "user_team_id": "1",
                "is_active": True,
                "user_id": "user123",
                "created_at": "2025-10-01T10:00:00Z",
                "updated_at": "2025-10-01T10:00:00Z"
            }
        }
```

**Frontend (TypeScript)**:
```typescript
// frontend/src/types/league.ts
export interface LeagueConfig {
  leagueId: string;          // league_id (camelCase)
  leagueName: string;        // league_name
  platform: 'sleeper' | 'espn';
  userTeamId: string;        // user_team_id
  isActive: boolean;         // is_active
  userId?: string;           // Optional on frontend (server manages)
  createdAt?: string;        // Optional on frontend
  updatedAt?: string;        // Optional on frontend
}
```

**Properties**:
| Property | Type | Required | Description |
|----------|------|----------|-------------|
| `league_id` | `string` | ✅ | Unique identifier from fantasy platform |
| `league_name` | `string` | ✅ | Human-readable league name |
| `platform` | `"sleeper" \| "espn"` | ✅ | Fantasy platform source |
| `user_team_id` | `string` | ✅ | User's team ID within the league |
| `is_active` | `boolean` | ✅ | Activation status (FR-010, FR-011, FR-012) |
| `user_id` | `string` | ✅ | User who owns this league configuration |
| `created_at` | `string` (ISO 8601) | ✅ | Timestamp of league configuration creation |
| `updated_at` | `string` (ISO 8601) | ✅ | Timestamp of last update (activation/deactivation) |

**Validation Rules**:
- `league_id` must be non-empty
- `league_name` must be non-empty
- `platform` must be either "sleeper" or "espn"
- `user_team_id` must be non-empty
- `is_active` defaults to `true` if not specified
- Timestamps must be valid ISO 8601 format

**Database Schema** (SQLite/PostgreSQL):
```sql
CREATE TABLE user_league_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- Internal ID
    user_id TEXT NOT NULL,                 -- User identifier
    league_id TEXT NOT NULL,               -- Platform league ID
    league_name TEXT NOT NULL,
    platform TEXT NOT NULL CHECK(platform IN ('sleeper', 'espn')),
    user_team_id TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT 1,  -- 1 = active, 0 = inactive
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, league_id)             -- Prevent duplicate configs
);

-- Index for fast user queries
CREATE INDEX idx_user_leagues ON user_league_configs(user_id, is_active);
```

**State Transitions**:
1. **Created**: User adds league via leagues page → `is_active = true`
2. **Activated**: User clicks "Activate" → `is_active = true`, `updated_at` updated (FR-011)
3. **Deactivated**: User clicks "Deactivate" → `is_active = false`, `updated_at` updated (FR-012)
4. **Deleted**: User removes league → record deleted from database

**Business Rules**:
- **BR-001**: User can have multiple leagues configured
- **BR-002**: At least one league should be active (warning if user tries to deactivate last active league)
- **BR-003**: Inactive leagues appear in leagues list but not in league selector (FR-010)
- **BR-004**: League activation status persists across sessions (FR-013)

**Usage**:
- **GET /api/dashboard/leagues**: Returns list of user's `LeagueConfig` records
- **PUT /api/leagues/{league_id}/activate**: Sets `is_active = true`
- **PUT /api/leagues/{league_id}/deactivate**: Sets `is_active = false`
- **LeagueSelector Component**: Displays active leagues for selection

---

## Entity Relationships

```
┌─────────────────────┐
│ User                │
│ (Future: Auth)      │
└──────────┬──────────┘
           │ 1
           │
           │ owns
           │
           ▼ *
┌─────────────────────┐
│ LeagueConfig        │
│ - league_id         │
│ - league_name       │
│ - platform          │
│ - user_team_id      │
│ - is_active ◄───────┼─── FR-010, FR-011, FR-012
│ - user_id           │
└──────────┬──────────┘
           │
           │ selected
           │
           ▼ 0..1
┌─────────────────────┐
│ LeagueSelectionState│
│ (Zustand Store)     │
│ - selectedLeagueId  │◄─── Drives Navigation Visibility (FR-006, FR-007)
│ - selectedUserTeamId│
└─────────────────────┘
           │
           │ filters
           │
           ▼
┌─────────────────────┐
│ NavigationLink[]    │
│ (Static Config)     │
│ - label             │
│ - href              │
│ - isLeagueDependent │◄─── Hidden if no selection (FR-006)
└─────────────────────┘
```

**Relationship Descriptions**:
1. **User → LeagueConfig**: One user owns many league configurations (1:*)
2. **LeagueConfig → LeagueSelectionState**: At most one league can be selected at a time (0..1)
3. **LeagueSelectionState → NavigationLink[]**: Selection state determines which links are visible

---

## Type Definitions (Frontend)

**Location**: `frontend/src/types/`

### navigation.ts
```typescript
import { ReactNode } from 'react';

/**
 * Configuration for a single navigation link.
 */
export interface NavigationLink {
  label: string;
  href: string;
  isLeagueDependent: boolean;
  icon?: ReactNode;
  requiresAuth?: boolean;
}

/**
 * Static navigation configuration.
 * Extend this array to add new pages (FR-002: extensible).
 */
export const NAVIGATION_LINKS: NavigationLink[] = [
  {
    label: "Dashboard",
    href: "/team-dashboard",
    isLeagueDependent: true,
  },
  {
    label: "Waiver Wire",
    href: "/waiver-wire",
    isLeagueDependent: true,
  },
  {
    label: "Leagues",
    href: "/leagues",
    isLeagueDependent: false,
  },
  {
    label: "Settings",
    href: "/settings",
    isLeagueDependent: false,
  },
];
```

### league.ts
```typescript
/**
 * User's configured fantasy league.
 */
export interface LeagueConfig {
  leagueId: string;
  leagueName: string;
  platform: 'sleeper' | 'espn';
  userTeamId: string;
  isActive: boolean;
  userId?: string;
  createdAt?: string;
  updatedAt?: string;
}

/**
 * League selection state (Zustand store).
 */
export interface LeagueSelectionState {
  selectedLeagueId: string | null;
  selectedUserTeamId: string | null;
  selectedLeagueName?: string | null;
  selectedPlatform?: 'sleeper' | 'espn' | null;
}
```

---

## Type Definitions (Backend)

**Location**: `src/models/`

### league_config.py
```python
"""League configuration models for Feature 008."""

from pydantic import BaseModel, Field
from typing import Literal
from datetime import datetime

class LeagueConfig(BaseModel):
    """User's configured fantasy league with activation status."""

    league_id: str = Field(..., min_length=1)
    league_name: str = Field(..., min_length=1)
    platform: Literal["sleeper", "espn"]
    user_team_id: str = Field(..., min_length=1)
    is_active: bool = Field(default=True)
    user_id: str = Field(..., min_length=1)
    created_at: str
    updated_at: str

class LeagueActivationRequest(BaseModel):
    """Request to activate/deactivate a league (no body needed for action endpoints)."""
    pass

class LeagueActivationResponse(BaseModel):
    """Response after league activation/deactivation."""
    league_id: str
    is_active: bool
    updated_at: str
    message: str = Field(..., description="Success or validation message")
```

---

## API Response Models

### LeaguesResponse (Existing - Modified)

**Current** (dashboard.py:20):
```python
LeaguesResponse  # Contains: leagues: List[LeagueOptionResponse]
```

**Modified** (adds `is_active` filtering support):
```python
class LeaguesResponse(BaseModel):
    """Response for GET /api/dashboard/leagues."""
    leagues: List[LeagueOptionResponse]
    total_count: int = Field(..., description="Total configured leagues")
    active_count: int = Field(..., description="Number of active leagues")

class LeagueOptionResponse(BaseModel):
    """Individual league option."""
    league_id: str
    league_name: str
    platform: Literal["sleeper", "espn"]
    user_team_id: str
    is_active: bool  # Already exists in current model
```

---

## Validation Examples

### Valid LeagueConfig
```json
{
  "league_id": "1257448634111250432",
  "league_name": "Example League",
  "platform": "sleeper",
  "user_team_id": "1",
  "is_active": true,
  "user_id": "user123",
  "created_at": "2025-10-01T10:00:00Z",
  "updated_at": "2025-10-01T10:00:00Z"
}
```

### Invalid Examples

**Missing required field**:
```json
{
  "league_id": "1257448634111250432",
  // Missing league_name
  "platform": "sleeper",
  "user_team_id": "1",
  "is_active": true
}
// ❌ Validation error: league_name is required
```

**Invalid platform**:
```json
{
  "league_id": "123",
  "league_name": "My League",
  "platform": "yahoo",  // ❌ Not in ["sleeper", "espn"]
  "user_team_id": "1",
  "is_active": true
}
// ❌ Validation error: platform must be 'sleeper' or 'espn'
```

**Empty string**:
```json
{
  "league_id": "",  // ❌ Empty string
  "league_name": "My League",
  "platform": "sleeper",
  "user_team_id": "1",
  "is_active": true
}
// ❌ Validation error: league_id must be non-empty (min_length=1)
```

---

## Migration Notes

### Database Migration (if using Alembic)
```python
# migrations/versions/008_add_league_configs.py
def upgrade():
    op.create_table(
        'user_league_configs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.String(), nullable=False),
        sa.Column('league_id', sa.String(), nullable=False),
        sa.Column('league_name', sa.String(), nullable=False),
        sa.Column('platform', sa.String(), nullable=False),
        sa.Column('user_team_id', sa.String(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.String(), nullable=False),
        sa.Column('updated_at', sa.String(), nullable=False),
        sa.UniqueConstraint('user_id', 'league_id', name='uq_user_league')
    )
    op.create_index('idx_user_leagues', 'user_league_configs', ['user_id', 'is_active'])

def downgrade():
    op.drop_index('idx_user_leagues')
    op.drop_table('user_league_configs')
```

---

## Summary

**Entities Defined**: 3
1. **NavigationLink**: Static configuration for navigation menu (extensible)
2. **LeagueSelectionState**: Reactive state for currently selected league (Zustand + localStorage)
3. **LeagueConfig**: Persistent league configuration with activation status (database-backed)

**Key Features**:
- Type-safe with Pydantic (backend) and TypeScript (frontend)
- Supports league activation/deactivation (FR-010, FR-011, FR-012)
- Enables league-dependent navigation visibility (FR-006, FR-007)
- Extensible navigation configuration (FR-002)
- Persisted state across sessions (FR-013)

---

**Phase 1 Status**: Data models complete, contracts and quickstart pending.
