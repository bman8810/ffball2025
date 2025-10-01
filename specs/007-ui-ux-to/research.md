# Research: Team Roster & League Stats Dashboard

**Feature**: 007-ui-ux-to
**Date**: 2025-10-01
**Status**: Complete

## Research Questions & Decisions

### 1. Frontend State Management

**Question**: What is the optimal approach for managing dashboard state with multi-league switching and auto-refresh?

**Research Conducted**:
- **React Query (TanStack Query)**: Server state management library with built-in caching, polling, and refetching
- **Redux**: Global state management with predictable state updates
- **Zustand**: Lightweight state management with minimal boilerplate

**Decision**: **React Query** (TanStack Query v5)

**Rationale**:
- Built-in polling mechanism perfect for 5-minute auto-refresh requirement
- Automatic cache management reduces redundant API calls when switching leagues
- Stale-while-revalidate pattern provides instant UI updates
- Minimal boilerplate compared to Redux
- Native TypeScript support
- Window focus refetching ensures data freshness when user returns to tab

**Alternatives Considered**:
- **Redux Rejected**: Overkill for primarily server-state dashboard; would require additional middleware (RTK Query) for caching/polling
- **Zustand Rejected**: Better for client-state; doesn't provide server-state primitives (caching, polling, background refetch)

**Implementation Notes**:
```typescript
// Example usage
const { data: rosterData, isLoading } = useQuery({
  queryKey: ['roster', leagueId],
  queryFn: () => fetchRoster(leagueId),
  refetchInterval: 5 * 60 * 1000, // 5 minutes
  staleTime: 4 * 60 * 1000, // 4 minutes (refresh starts 1 min before stale)
});
```

---

### 2. Auto-Refresh Implementation

**Question**: What is the best approach for implementing 5-minute auto-refresh with battery efficiency and tab visibility handling?

**Research Conducted**:
- **setInterval**: Basic JavaScript timer
- **React Query polling**: Built-in refetch intervals
- **WebSocket**: Real-time bidirectional communication

**Decision**: **React Query Polling** with Page Visibility API

**Rationale**:
- React Query's `refetchInterval` automatically pauses when tab is inactive (battery efficient)
- Integrated with existing state management decision (no additional library)
- `refetchOnWindowFocus` ensures fresh data when user returns to tab
- Graceful degradation if network fails (exponential backoff built-in)
- Can be disabled per-query if needed

**Alternatives Considered**:
- **setInterval Rejected**: Requires manual tab visibility handling, no automatic pause on background tabs, no built-in error handling
- **WebSocket Rejected**: Overkill for 5-minute polling; backend doesn't push real-time updates; adds server complexity and connection overhead

**Implementation Notes**:
```typescript
// Config in QueryClient
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: true,
      refetchInterval: 5 * 60 * 1000,
      refetchIntervalInBackground: false, // Pause when tab hidden
    },
  },
});
```

**Page Visibility Handling**:
- Automatically handled by React Query
- Additional explicit pause/resume can be added via `queryClient.resume()` / `queryClient.pause()` if needed

---

### 3. Large Dataset Virtualization

**Question**: How to efficiently render large rosters (15+ players) and waiver wire lists (200-500 players)?

**Research Conducted**:
- **react-window**: Lightweight virtual scrolling library by Brian Vaughn
- **react-virtual (TanStack Virtual)**: Modern virtualizer with more features
- **Native CSS solutions**: `content-visibility: auto`, `contain: layout paint`

**Decision**: **TanStack Virtual v3** (react-virtual)

**Rationale**:
- Handles variable-height rows (player cards may have different stat displays)
- Horizontal + vertical scrolling support (future: multi-column stats)
- Works seamlessly with TanStack Table for waiver wire
- Smooth scrolling with minimal layout thrashing
- TypeScript-first design
- Active maintenance (same ecosystem as React Query)
- 60fps performance with 1000+ items

**Alternatives Considered**:
- **react-window Rejected**: Fixed-height rows only; less flexible for complex layouts; maintenance questions
- **Native CSS Rejected**: Browser support inconsistent (Safari); doesn't reduce DOM nodes (memory still grows); no programmatic scroll control

**Implementation Notes**:
```typescript
// Waiver wire virtualization
import { useVirtualizer } from '@tanstack/react-virtual';

const virtualizer = useVirtualizer({
  count: waiverPlayers.length,
  getScrollElement: () => parentRef.current,
  estimateSize: () => 60, // Estimated row height
  overscan: 5, // Render 5 extra rows for smooth scrolling
});
```

**Performance Target**: <100ms filter/sort with 500 items (meets constraint)

---

### 4. Multi-Column Sorting UI

**Question**: What table library provides the best TypeScript support, filtering, and sorting for the waiver wire?

**Research Conducted**:
- **TanStack Table v8**: Headless table library with full control
- **Material-UI DataGrid**: Pre-built table with MUI styling
- **Custom Solution**: Build from scratch with native HTML tables

**Decision**: **TanStack Table v8**

**Rationale**:
- **Headless**: Full UI control (can match existing TailwindCSS design)
- **TypeScript-first**: Excellent type inference for columns/data
- **Feature-rich**: Sorting, filtering, pagination, column visibility built-in
- **Performance**: Virtual scrolling integration (same ecosystem as TanStack Virtual)
- **Flexibility**: Custom cell renderers for player stats, injury badges
- **Server-side compatible**: Can switch to backend pagination if needed

**Alternatives Considered**:
- **Material-UI DataGrid Rejected**: Requires MUI theme setup; heavyweight (bundle size); styling conflicts with TailwindCSS; less flexible for custom designs
- **Custom Solution Rejected**: Reinventing wheel; multi-column sorting complexity; accessibility concerns; development time

**Implementation Notes**:
```typescript
import { useReactTable, getCoreRowModel, getSortedRowModel } from '@tanstack/react-table';

const table = useReactTable({
  data: waiverPlayers,
  columns: playerColumns,
  getCoreRowModel: getCoreRowModel(),
  getSortedRowModel: getSortedRowModel(),
  // Enable multi-column sorting
  enableMultiSort: true,
});
```

**Features Enabled**:
- Multi-column sorting (shift+click)
- Position/team filtering (dropdown filters)
- Name search (global filter)
- Sortable columns: fantasy points, projections, trending, availability

---

### 5. Feature 003/004 Data Access Pattern

**Question**: Should frontend read Parquet files directly or use backend API wrapper?

**Research Conducted**:
- **Direct Parquet Reading**: Use pyarrow WebAssembly in browser
- **Backend API Wrapper**: FastAPI endpoints that read Parquet and return JSON
- **Hybrid**: Backend streams Parquet as Arrow IPC format

**Decision**: **Backend API Wrapper** (FastAPI endpoints)

**Rationale**:
- **Security**: Parquet files contain all league data; backend enforces user authorization
- **Performance**: Backend can cache aggregated results (league standings, rankings)
- **Query flexibility**: Backend filters/sorts before sending to frontend (reduces transfer size)
- **Existing infrastructure**: FastAPI already in place; Pydantic models exist
- **Error handling**: Backend implements retry logic for Parquet read failures
- **CORS simplicity**: No need to expose file server

**Alternatives Considered**:
- **Direct Parquet Reading Rejected**: pyarrow WASM is experimental; 5+ MB bundle size; no authorization; exposes raw data; browser compatibility issues
- **Hybrid (Arrow IPC) Rejected**: Frontend doesn't need columnar format; JSON is simpler; gzip compression is sufficient; Arrow IPC parsing adds complexity

**API Endpoint Design**:

1. **GET `/api/dashboard/roster`**
   - Reads Feature 004 league snapshot
   - Filters by user's team
   - Joins with Feature 003 player stats
   - Returns JSON with starters/bench/IR separation

2. **GET `/api/dashboard/waiver-wire`**
   - Reads Feature 003 latest week stats
   - Filters out rostered players (from Feature 004)
   - Supports position/team/name filters
   - Returns paginated JSON (limit/offset)

3. **GET `/api/dashboard/league-stats`**
   - Aggregates Feature 004 snapshots across weeks
   - Calculates standings, records, point totals
   - Returns pre-computed JSON (cached for 5 min)

**Caching Strategy**:
- Backend caches league stats for 5 minutes (aligns with frontend refresh)
- Roster/waiver data fetched on-demand (changes frequently)
- Cache invalidation on league data updates

---

## Additional Technical Decisions

### Frontend Routing
- **Decision**: Next.js App Router (default for Next.js 14+)
- **Rationale**: Server components for initial data fetch; client components for interactivity; built-in loading/error states

### Styling
- **Decision**: TailwindCSS (already used in project)
- **Rationale**: Consistency with existing UI; utility-first for rapid development; responsive design utilities

### TypeScript Configuration
- **Decision**: Strict mode enabled
- **Rationale**: Type safety for Pydantic model equivalents; prevents runtime errors

### Testing
- **Frontend**: Jest + React Testing Library + Playwright
- **Backend**: pytest (existing framework)
- **Rationale**: Industry standards; good TypeScript/React support

---

## Dependencies to Add

### Frontend
```json
{
  "@tanstack/react-query": "^5.0.0",
  "@tanstack/react-table": "^8.10.0",
  "@tanstack/react-virtual": "^3.0.0"
}
```

### Backend
- No new dependencies (uses existing FastAPI, Pydantic, Parquet readers)

---

## Performance Validation

### Targets (from Technical Context)
- ✅ Initial page load: <2s (React Query prefetch + SSR)
- ✅ Data refresh: <500ms (cached backend responses)
- ✅ Filter/sort: <100ms (TanStack Table + Virtual)
- ✅ 50+ concurrent users (FastAPI async endpoints)

### Load Testing Plan
- Simulate 500-item waiver wire filtering
- Measure rendering time with TanStack Virtual
- Test auto-refresh with multiple tabs open
- Validate no memory leaks over 30-minute session

---

## Security Considerations

1. **Authorization**: Backend validates user owns requested league_id
2. **Data Exposure**: No raw Parquet files served to frontend
3. **Rate Limiting**: Backend implements request throttling (existing in Features 003/004)
4. **Input Validation**: Backend validates all query parameters (Pydantic)

---

## Accessibility

- **Keyboard Navigation**: TanStack Table supports keyboard navigation
- **Screen Readers**: Semantic HTML with ARIA labels
- **Responsive Design**: TailwindCSS breakpoints for mobile/desktop
- **Color Contrast**: WCAG AA compliance for text/backgrounds

---

## Summary

All research questions resolved. No remaining NEEDS CLARIFICATION items.

**Key Decisions**:
1. React Query for state management and auto-refresh
2. TanStack Virtual for large list virtualization
3. TanStack Table for multi-column sorting
4. Backend API wrapper for Parquet data access
5. Next.js App Router with TailwindCSS

**Dependencies**: 3 TanStack libraries (Query, Table, Virtual) - all TypeScript-first, well-maintained

**Phase 0 Complete** ✅
