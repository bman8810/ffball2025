# Research: Fantasy Football Recommendation Application

**Feature**: 005-find-an-application
**Date**: 2025-09-30
**Phase**: 0 (Research & Technical Decisions)

## Research Questions

### 1. Frontend Framework Choice (React vs Next.js vs Other)

**Decision**: Next.js 14+ (App Router)

**Rationale**:
- **Server-Side Rendering**: Faster initial page load for dashboard
- **API Routes**: Can proxy backend API calls, simplify CORS
- **Type Safety**: Native TypeScript support, tRPC integration option
- **File-based Routing**: Matches our page structure (dashboard, leagues, settings)
- **Built-in Optimization**: Image optimization, code splitting, font optimization
- **Deployment**: Vercel deployment simplifies hosting (alternative to self-hosting)

**Alternatives Considered**:
- **Vite + React**: Faster dev experience, but lacks SSR and API routes
- **SvelteKit**: Smaller bundle size, but team unfamiliarity and smaller ecosystem
- **Plain React (CRA)**: Simpler, but deprecated and lacks modern features

**Implementation Notes**:
- Use App Router (not Pages Router) for modern patterns
- TypeScript strict mode enabled
- API client uses fetch with automatic retry (via ky or similar)

---

### 2. Recommendation Storage Format (Parquet vs SQLite vs PostgreSQL)

**Decision**: SQLite (local file-based database)

**Rationale**:
- **Query Patterns**: Need filtering by league_id, date, user_id (relational queries)
- **Write Frequency**: Recommendations generated on-demand, infrequent writes
- **Read Patterns**: Lookup by league + date, filter by position, sort by score
- **Complexity**: SQLite simpler than PostgreSQL for MVP (10-50 users)
- **Dagster Integration**: SQLite supports Dagster IOManagers for asset storage
- **7-Day Retention**: Simple DELETE WHERE date < (NOW() - 7 days) cleanup query

**Alternatives Considered**:
- **Parquet**: Great for batch analytics, but slower for transactional lookups
- **PostgreSQL**: Over-engineered for MVP scale, adds deployment complexity
- **In-Memory (Redis)**: Fast but loses history on restart, no persistence guarantees

**Implementation Notes**:
- Database file: `data/recommendations.db`
- Tables: `waiver_recommendations`, `trade_recommendations`, `user_leagues`
- Indexes on: (league_id, date), (user_id, date)
- Dagster cleanup asset runs daily: DELETE WHERE date < NOW() - INTERVAL '7 days'

**Schema Sketch**:
```sql
CREATE TABLE waiver_recommendations (
    id TEXT PRIMARY KEY,
    league_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    player_name TEXT NOT NULL,
    position TEXT NOT NULL,
    projected_points REAL NOT NULL,
    recommendation_score REAL NOT NULL,
    rationale TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_league_date (league_id, created_at)
);

CREATE TABLE trade_recommendations (
    id TEXT PRIMARY KEY,
    league_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    trade_partner_team_id TEXT NOT NULL,
    players_out TEXT NOT NULL,  -- JSON array of player IDs
    players_in TEXT NOT NULL,   -- JSON array of player IDs
    fairness_score REAL NOT NULL,
    user_benefit TEXT NOT NULL,
    partner_benefit TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_league_date (league_id, created_at)
);

CREATE TABLE user_leagues (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    platform TEXT NOT NULL,  -- 'sleeper' or 'espn'
    league_id TEXT NOT NULL,
    league_name TEXT,
    credentials TEXT NOT NULL,  -- JSON: {sleeper_user_id} or {swid, espn_s2}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, platform, league_id)
);
```

---

### 3. Dagster Integration Strategy (Pre-generate vs On-Demand)

**Decision**: Hybrid Approach (On-Demand Generation + Scheduled Cleanup)

**Rationale**:
- **Recommendation Freshness**: Must use latest player data (injuries, waiver changes)
- **Latency Requirements**: <2s generation time (pre-generation adds staleness)
- **Storage Efficiency**: Avoid storing stale recommendations for all leagues
- **Dagster Use Cases**:
  - ✅ Scheduled cleanup (7-day retention)
  - ✅ Leverage existing Feature 003/004 data assets
  - ❌ Pre-generation impractical (user-specific, time-sensitive)

**Alternatives Considered**:
- **Pre-generate All**: Would require nightly asset materialization for all leagues (expensive, stale)
- **No Dagster**: Would lose observability and scheduling benefits (cleanup becomes manual)

**Implementation Pattern**:
```python
# FastAPI endpoint (on-demand generation)
@router.get("/recommendations/waiver")
async def get_waiver_recommendations(league_id: str, user_id: str):
    # 1. Fetch latest player stats from Feature 003 assets
    player_stats = load_latest_player_stats()

    # 2. Fetch league roster from Feature 004 clients
    league_data = fetch_league_data(league_id, platform)

    # 3. Generate recommendations
    recommendations = waiver_analyzer.analyze(
        user_roster=league_data.user_roster,
        available_players=league_data.available_players,
        player_stats=player_stats
    )

    # 4. Store in SQLite for history
    store_recommendations(recommendations)

    return recommendations

# Dagster asset (scheduled cleanup)
@asset(partitions_def=DailyPartitionsDefinition(...))
def recommendation_cleanup_asset(context: AssetExecutionContext) -> None:
    """Delete recommendations older than 7 days."""
    cutoff_date = datetime.now() - timedelta(days=7)

    with sqlite3.connect("data/recommendations.db") as conn:
        cursor = conn.cursor()

        # Delete old waiver recommendations
        cursor.execute(
            "DELETE FROM waiver_recommendations WHERE created_at < ?",
            (cutoff_date,)
        )
        waiver_deleted = cursor.rowcount

        # Delete old trade recommendations
        cursor.execute(
            "DELETE FROM trade_recommendations WHERE created_at < ?",
            (cutoff_date,)
        )
        trade_deleted = cursor.rowcount

        conn.commit()

    context.log_event(
        AssetMaterialization(
            asset_key=context.asset_key,
            metadata={
                "waiver_recommendations_deleted": waiver_deleted,
                "trade_recommendations_deleted": trade_deleted,
                "cutoff_date": cutoff_date.isoformat(),
            }
        )
    )
```

---

### 4. Frontend Testing Strategy (Jest vs Playwright vs Vitest)

**Decision**: Vitest (unit/component) + Playwright (E2E)

**Rationale**:
- **Vitest**: Native Vite/Next.js integration, faster than Jest, ESM support
- **Playwright**: Already configured in project (MCP server available), cross-browser testing
- **Separation of Concerns**: Unit tests for components, E2E for user flows

**Testing Strategy**:
- **Unit Tests (Vitest)**: Component rendering, prop handling, API client logic
- **Integration Tests (Vitest + MSW)**: Mock backend API responses
- **E2E Tests (Playwright)**: Full user workflows (login → view recommendations → add league)

**Alternatives Considered**:
- **Jest**: Older, slower, CJS-focused (Next.js moving away from it)
- **Cypress**: Heavier than Playwright, slower test execution

---

### 5. Recommendation Algorithm Design Decisions

**Decision**: Multi-Factor Scoring System

**Scoring Factors**:

#### Waiver Wire Recommendations
1. **Projected Points** (40% weight): Next 4 weeks average projection
2. **Positional Need** (30% weight): How weak is user's position depth?
3. **Schedule Strength** (15% weight): Opponent defensive rankings next 4 weeks
4. **Injury Risk** (10% weight): Player injury history and current status
5. **Recent Performance** (5% weight): Last 3 weeks trend vs season average

**Formula**:
```
waiver_score = (
    0.40 * normalize(projected_points_4wk) +
    0.30 * positional_need_score +
    0.15 * (1 - opponent_defense_rank) +
    0.10 * (1 - injury_risk_score) +
    0.05 * recent_trend_score
)
```

#### Trade Recommendations
1. **Value Fairness** (35% weight): Are projected points roughly equal?
2. **Positional Fit** (30% weight): Do both teams fill a need?
3. **Schedule Optimization** (20% weight): Do players have complementary bye weeks?
4. **Win-Now vs Build** (15% weight): Does trade fit team's competitive window?

**Rationale**:
- Weights derived from fantasy football expert consensus (FantasyPros, The Athletic)
- Positional scarcity matters more than raw points (RB scarcity > WR depth)
- Multi-week projections smooth out variance (single-week noise)

**Alternatives Considered**:
- **Machine Learning Model**: Over-engineered for MVP, requires training data
- **Single-Factor (Proj Points Only)**: Too simplistic, misses context
- **Expert Rankings Integration**: Adds API dependency, latency, cost

---

### 6. Authentication & User Management

**Decision**: Cookie-Based Session Storage (No User Accounts MVP)

**Rationale**:
- **MVP Simplicity**: No user registration, login, password management
- **Browser Storage**: Store league credentials in localStorage (encrypted)
- **Session Management**: HTTP-only cookie for API authentication
- **Security Trade-Off**: Acceptable for MVP with 10-50 trusted users

**Implementation**:
```typescript
// Frontend: Store league credentials
const leagueConfig = {
  platform: 'espn',
  league_id: '12345',
  credentials: {
    swid: '{SWID-VALUE}',
    espn_s2: 'ESPN_S2_VALUE'
  }
};

// Encrypt before storing (crypto-js or similar)
const encrypted = AES.encrypt(JSON.stringify(leagueConfig), userSecret).toString();
localStorage.setItem('league_configs', encrypted);

// Backend: Validate credentials on each request
@router.get("/recommendations/waiver")
async def get_waiver_recommendations(
    league_id: str,
    credentials: str = Cookie(None)  # From cookie
):
    # Decrypt and validate credentials
    config = decrypt_credentials(credentials)

    # Use config to fetch league data
    ...
```

**Future Enhancement** (post-MVP):
- Add proper user accounts (Auth0, Supabase, or Firebase)
- OAuth integration with Sleeper/ESPN if available
- Encrypted credential storage in database (not localStorage)

**Alternatives Considered**:
- **Full User Auth**: Over-engineered for MVP, adds significant complexity
- **API Keys**: Less secure, users must manage keys manually
- **OAuth**: Not supported by Sleeper API, ESPN unofficial

---

### 7. Recommendation Refresh Strategy

**Decision**: On-Demand Refresh (User-Triggered)

**Rationale**:
- **Data Freshness**: Recommendations only generated when user requests
- **Cost Efficiency**: No wasted computation for inactive users
- **Latency Acceptable**: <2s generation time acceptable for user-triggered action
- **Caching**: Cache recommendations in SQLite for 1 hour (avoid re-computation)

**Implementation**:
```python
def get_cached_or_generate_recommendations(league_id: str, user_id: str):
    # Check cache (SQLite) - recommendations < 1 hour old
    cached = get_cached_recommendations(league_id, user_id, max_age_hours=1)
    if cached:
        return cached

    # Generate fresh recommendations
    recommendations = generate_recommendations(league_id, user_id)

    # Store in cache
    store_recommendations(recommendations)

    return recommendations
```

**Alternatives Considered**:
- **Scheduled Pre-generation**: Wasteful for inactive users, stale data
- **Real-Time Updates**: Requires websockets, over-engineered for MVP
- **No Caching**: Unnecessary API calls, slower UX

---

## Technology Decisions Summary

| Decision Area | Choice | Rationale |
|---------------|--------|-----------|
| Frontend Framework | Next.js 14 (App Router) | SSR, API routes, TypeScript native, modern patterns |
| Recommendation Storage | SQLite | Relational queries, simpler than PostgreSQL for MVP |
| Dagster Strategy | Hybrid (on-demand + cleanup) | Fresh recommendations, scheduled retention policy |
| Frontend Testing | Vitest + Playwright | Faster than Jest, Playwright already configured |
| Recommendation Algorithm | Multi-factor scoring | Balances projected points with positional need/schedule |
| Authentication | Cookie-based (no accounts) | MVP simplicity, acceptable security for trusted users |
| Refresh Strategy | On-demand + 1hr cache | Balances freshness and performance |

---

## Dependencies to Add

### Backend (Python)
```toml
[tool.poetry.dependencies]
fastapi = "^0.104.0"           # Existing
uvicorn = "^0.24.0"            # Existing
pydantic = "^2.5.0"            # Existing (Feature 003)
dagster = "^1.5.0"             # Existing (Feature 003/004)
sqlite3 = "standard library"   # NEW: Recommendation storage
cryptography = "^41.0.0"       # NEW: Credential encryption
```

### Frontend (JavaScript/TypeScript)
```json
{
  "dependencies": {
    "next": "^14.0.0",
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "typescript": "^5.2.0",
    "ky": "^1.1.0",              // HTTP client with retry
    "zustand": "^4.4.0",         // State management
    "crypto-js": "^4.2.0"        // Client-side encryption
  },
  "devDependencies": {
    "vitest": "^1.0.0",
    "@testing-library/react": "^14.0.0",
    "@playwright/test": "^1.40.0",  // Already available via MCP
    "msw": "^2.0.0"              // Mock Service Worker for API mocking
  }
}
```

---

## Research Completion Checklist

- [x] Frontend framework decision (Next.js 14)
- [x] Recommendation storage format (SQLite)
- [x] Dagster integration strategy (hybrid on-demand + cleanup)
- [x] Frontend testing tools (Vitest + Playwright)
- [x] Recommendation algorithm design (multi-factor scoring)
- [x] Authentication approach (cookie-based, no accounts)
- [x] Refresh strategy (on-demand + 1hr cache)
- [x] All "NEEDS CLARIFICATION" items from Technical Context resolved

**Next Phase**: Phase 1 (Design & Contracts) - Generate data models, API contracts, and quickstart validation guide.
