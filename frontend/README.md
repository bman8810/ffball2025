# Frontend - Fantasy Football 2025

Next.js frontend for Enhanced Waiver Wire Recommendations (Feature 006).

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript 5.2+
- **UI**: React 18 + Tailwind CSS
- **State**: Zustand 4.4+
- **HTTP**: ky library

## Quick Start

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Start Development Server

```bash
npm run dev
```

Frontend runs on: **http://localhost:3002**

### 3. Access the App

- **Home**: http://localhost:3002
- **Waiver Wire**: http://localhost:3002/waiver-wire
- **Dashboard**: http://localhost:3002/dashboard

## Project Structure

```
frontend/
├── src/
│   ├── app/                    # Next.js App Router pages
│   │   ├── waiver-wire/        # Waiver recommendations page
│   │   ├── dashboard/          # Dashboard page
│   │   ├── settings/           # Settings page
│   │   ├── layout.tsx          # Root layout
│   │   └── page.tsx            # Home page
│   │
│   ├── components/             # React components
│   │   ├── WaiverRecommendationCard.tsx
│   │   ├── BreakoutBadge.tsx
│   │   ├── ScheduleDisplay.tsx
│   │   ├── WaiverFilters.tsx
│   │   ├── WaiverSorting.tsx
│   │   └── ScoringWeightsEditor.tsx
│   │
│   ├── stores/                 # Zustand state management
│   │   ├── waiverStore.ts      # Recommendations state
│   │   └── configStore.ts      # Scoring config state
│   │
│   └── services/               # API clients
│       └── api-client.ts       # Backend API client
│
├── package.json                # Dependencies
├── tsconfig.json               # TypeScript config
├── tailwind.config.js          # Tailwind config
└── next.config.js              # Next.js config
```

## API Integration

Frontend communicates with FastAPI backend on port 8002:

- **Recommendations**: `GET /api/waiver/recommendations`
- **Scoring Config**: `GET/PUT /api/config/scoring-weights/{user_id}`

API base URL: `http://localhost:8002` (configurable via `NEXT_PUBLIC_API_URL`)

## Features

### Waiver Wire Page

- ✅ Opportunity-based player recommendations
- ✅ Breakout candidate detection
- ✅ 4-week schedule strength analysis
- ✅ Position and priority filters
- ✅ Multi-criteria sorting
- ✅ Custom scoring weight configuration
- ✅ Real-time data refresh
- ✅ Staleness warnings (48+ hour old data)

### Components

**WaiverRecommendationCard**
- Expandable card with player details
- Opportunity/efficiency/trend scores
- Breakout alerts and monitor indicators
- 4-week schedule preview

**WaiverFilters**
- Position filtering (QB/RB/WR/TE)
- Priority filtering (High/Medium/Low)
- Active filter count display

**WaiverSorting**
- Sort by: recommendation score, opportunity score, projected points, trend score, player name

**ScoringWeightsEditor**
- Customizable scoring weights
- Real-time validation (weights sum to 100%)
- Save to backend

**BreakoutBadge**
- Breakout alert indicator
- Tooltip with snap/target share details

**ScheduleDisplay**
- 4-week matchup grid
- Color-coded difficulty (Favorable/Average/Tough)
- Bye week handling

## State Management

### Waiver Store (`waiverStore`)

```typescript
const {
  recommendations,      // All recommendations
  filters,              // Active filters (position, priority)
  sortBy,              // Current sort field
  loading,             // Loading state
  error,               // Error message
  lastUpdated,         // Last fetch timestamp
  setRecommendations,  // Update recommendations
  setFilter,           // Update filter
  setSortBy            // Update sort order
} = useWaiverStore();
```

### Config Store (`configStore`)

```typescript
const {
  scoringWeights,      // Current configuration
  loading,             // Loading state
  error,               // Error message
  setScoringWeights,   // Update weights
  updateWeight,        // Update single weight
  resetToDefaults,     // Reset to 35/25/20/15/5
  saveConfig           // Save to backend
} = useConfigStore();
```

## Development

### Run Tests (Future)

```bash
# Unit tests
npm run test

# E2E tests
npm run test:e2e
```

### Build for Production

```bash
npm run build
npm run start
```

### Linting

```bash
npm run lint
```

## Environment Variables

Create `.env.local` for custom configuration:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8002
```

## Troubleshooting

### Port Already in Use

If port 3002 is taken, use a different port:

```bash
npm run dev -- -p 3003
```

Update `NEXT_PUBLIC_API_URL` in backend CORS if needed.

### API Connection Failed

Ensure backend is running on port 8002:

```bash
curl http://localhost:8002/health
```

### Styling Not Working

If Tailwind styles aren't applied:

1. Check `tailwind.config.js` content paths
2. Verify `globals.css` imports Tailwind directives
3. Restart dev server

## Production Checklist

- [ ] Replace hardcoded `TEST_USER_ID` and `TEST_LEAGUE_ID` with auth context
- [ ] Add actual authentication/authorization
- [ ] Implement proper error boundaries
- [ ] Add loading skeletons for better UX
- [ ] Enable real-time updates (WebSocket or polling)
- [ ] Add user preferences persistence
- [ ] Implement responsive mobile design optimizations
- [ ] Add accessibility (ARIA labels, keyboard navigation)
- [ ] Set up analytics tracking
- [ ] Configure production environment variables

## Related Documentation

- **Feature Spec**: `/specs/006-waiver-wire-ui/spec.md`
- **API Contracts**: `/specs/006-waiver-wire-ui/contracts/`
- **Quickstart Guide**: `/specs/006-waiver-wire-ui/quickstart.md`
- **Backend README**: `/README.md`
