# Deployment Guide - Feature 006

Complete deployment guide for Enhanced Waiver Wire Recommendations.

## Prerequisites

- Python 3.9+ with pip
- Node.js 18+ with npm
- Git
- 2GB+ available RAM
- Ports 8002 and 3002 available

## Architecture Overview

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────────┐
│   Frontend      │─────>│   Backend API    │─────>│  Parquet Data   │
│   (Next.js)     │      │   (FastAPI)      │      │  (Feature 003)  │
│   Port 3002     │      │   Port 8002      │      │  data/          │
└─────────────────┘      └──────────────────┘      └─────────────────┘
```

## Quick Start (Development)

### 1. Clone and Setup

```bash
git clone <repository>
cd ffball2025
git checkout 006-waiver-wire-ui
```

### 2. Backend Setup

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Verify installation
python3 -c "import fastapi; import uvicorn; print('Backend deps OK')"
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cd ..
```

### 4. Start Both Servers

```bash
# Option A: Use startup script
./start_servers.sh

# Option B: Manual start
# Terminal 1 - Backend
source .venv/bin/activate
python -m src.main

# Terminal 2 - Frontend
cd frontend
npm run dev
```

### 5. Access Application

- **Frontend**: http://localhost:3002/waiver-wire
- **Backend API Docs**: http://localhost:8002/docs
- **Health Check**: http://localhost:8002/health

## Detailed Setup

### Backend Configuration

#### 1. Environment Variables (Optional)

Create `.env` file:

```bash
# API Configuration
API_HOST=0.0.0.0
API_PORT=8002

# CORS Origins
CORS_ORIGINS=http://localhost:3002,http://localhost:3000

# Data Paths
DATA_DIR=data/historical

# Scoring Defaults
DEFAULT_OPPORTUNITY_WEIGHT=35
DEFAULT_EFFICIENCY_WEIGHT=25
DEFAULT_SCHEDULE_WEIGHT=20
DEFAULT_TREND_WEIGHT=15
DEFAULT_POSITIONAL_NEED_WEIGHT=5
```

#### 2. Port Configuration

Backend runs on port 8002 by default. To change:

**src/main.py**:
```python
uvicorn.run(
    "src.main:app",
    host="0.0.0.0",
    port=8002,  # Change this
    reload=True,
)
```

**Update CORS** in `src/main.py`:
```python
allow_origins=[
    "http://localhost:3002",  # Frontend port
]
```

#### 3. Database Setup

Scoring configurations use in-memory storage (default). For persistence, add SQLite:

```python
# src/api/waiver.py
import sqlite3

# Create scoring_configurations table
conn = sqlite3.connect("data/config.db")
conn.execute("""
    CREATE TABLE IF NOT EXISTS scoring_configurations (
        user_id TEXT PRIMARY KEY,
        league_id TEXT,
        opportunity_weight_pct REAL,
        efficiency_weight_pct REAL,
        schedule_weight_pct REAL,
        trend_weight_pct REAL,
        positional_need_weight_pct REAL,
        is_custom INTEGER,
        updated_at TEXT
    )
""")
```

### Frontend Configuration

#### 1. Environment Variables

Create `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8002
```

#### 2. Port Configuration

**package.json**:
```json
{
  "scripts": {
    "dev": "next dev -p 3002"
  }
}
```

#### 3. API Client Configuration

**src/services/api-client.ts**:
```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8002';
```

## Data Requirements

### Feature 003 Data (Optional for MVP)

Feature 006 displays recommendations from Feature 003 Parquet data:

```bash
# Check if data exists
ls -lh data/historical/season=2025/week=*/stats.parquet

# Expected structure
data/historical/
├── season=2025/
│   ├── week=01/stats.parquet
│   ├── week=02/stats.parquet
│   └── week=03/stats.parquet
```

**Without Feature 003 data**: API returns empty recommendations but all endpoints work.

**To load data**: Run Feature 003 Dagster assets:
```bash
dagster dev
# Navigate to http://localhost:3000
# Materialize: weekly_2025_asset
```

## Production Deployment

### 1. Backend (FastAPI)

#### Docker Deployment

Create `Dockerfile`:

```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY data/ ./data/

EXPOSE 8002

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8002"]
```

Build and run:
```bash
docker build -t ffball-backend .
docker run -p 8002:8002 ffball-backend
```

#### Systemd Service

Create `/etc/systemd/system/ffball-backend.service`:

```ini
[Unit]
Description=Fantasy Football Backend API
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/ffball2025
Environment="PATH=/var/www/ffball2025/.venv/bin"
ExecStart=/var/www/ffball2025/.venv/bin/python -m src.main
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable ffball-backend
sudo systemctl start ffball-backend
```

### 2. Frontend (Next.js)

#### Build for Production

```bash
cd frontend
npm run build
npm run start  # Runs on port 3002
```

#### Docker Deployment

Create `frontend/Dockerfile`:

```dockerfile
FROM node:18-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --only=production

COPY . .
RUN npm run build

EXPOSE 3002

CMD ["npm", "run", "start"]
```

Build and run:
```bash
cd frontend
docker build -t ffball-frontend .
docker run -p 3002:3002 -e NEXT_PUBLIC_API_URL=http://api.example.com ffball-frontend
```

#### Nginx Reverse Proxy

```nginx
server {
    listen 80;
    server_name fantasy.example.com;

    # Frontend
    location / {
        proxy_pass http://localhost:3002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Backend API
    location /api/ {
        proxy_pass http://localhost:8002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # API Docs
    location /docs {
        proxy_pass http://localhost:8002/docs;
    }
}
```

### 3. Database Migration (Production)

Replace in-memory storage with SQLite/PostgreSQL:

**SQLite** (simple):
```python
# src/api/waiver.py
DB_PATH = "data/config.db"
conn = sqlite3.connect(DB_PATH)
```

**PostgreSQL** (scalable):
```python
import psycopg2

DATABASE_URL = os.getenv("DATABASE_URL")
conn = psycopg2.connect(DATABASE_URL)
```

## Port Conflicts Resolution

If ports 8002/3002 are taken:

### Backend Port Change

1. Update `src/main.py`:
   ```python
   port=8003  # Or any available port
   ```

2. Update CORS origins:
   ```python
   allow_origins=["http://localhost:3002"]  # Frontend port
   ```

### Frontend Port Change

1. Update `package.json`:
   ```json
   "dev": "next dev -p 3003"
   ```

2. Update backend CORS to allow new frontend port

3. Update `.env.local`:
   ```bash
   NEXT_PUBLIC_API_URL=http://localhost:8003
   ```

## Monitoring and Logs

### Backend Logs

```bash
# Uvicorn logs (stdout)
python -m src.main

# With file logging
python -m src.main 2>&1 | tee logs/backend.log

# Check systemd logs
sudo journalctl -u ffball-backend -f
```

### Frontend Logs

```bash
# Next.js logs (stdout)
npm run dev

# Production logs
npm run start 2>&1 | tee logs/frontend.log
```

### Health Monitoring

```bash
# Backend health
curl http://localhost:8002/health

# Check API response time
time curl -s http://localhost:8002/api/waiver/recommendations?league_id=test&user_id=test

# Frontend availability
curl -I http://localhost:3002
```

## Testing Deployment

### 1. Smoke Tests

```bash
# Backend health
curl http://localhost:8002/health
# Expected: {"status":"healthy",...}

# Frontend home
curl http://localhost:3002
# Expected: HTML with "Fantasy Football"

# API endpoint
curl "http://localhost:8002/api/waiver/recommendations?league_id=test&user_id=test"
# Expected: {"recommendations":[],...}
```

### 2. Integration Tests

```bash
# Run backend tests
source .venv/bin/activate
pytest tests/contract/ -v
pytest tests/integration/ -v

# Expected: 46 tests passing
```

### 3. End-to-End Flow

1. Open browser: http://localhost:3002/waiver-wire
2. Verify filters render (QB/RB/WR/TE checkboxes)
3. Check sorting dropdown works
4. Click "Refresh" button (should show loading state)
5. Open DevTools Network tab, verify API calls to port 8002

## Troubleshooting

### Backend Issues

**Port already in use**:
```bash
# Find process using port 8002
lsof -i :8002
# Kill it or use different port
kill -9 <PID>
```

**Module not found**:
```bash
# Ensure venv is activated
source .venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

**CORS errors**:
- Check `allow_origins` in `src/main.py` includes frontend URL
- Verify frontend is using correct API_BASE URL

### Frontend Issues

**Dependencies missing**:
```bash
cd frontend
rm -rf node_modules package-lock.json
npm install
```

**Tailwind not working**:
```bash
# Verify config files exist
ls tailwind.config.js postcss.config.js

# Restart dev server
npm run dev
```

**API calls failing**:
- Check `NEXT_PUBLIC_API_URL` in `.env.local`
- Verify backend is running: `curl http://localhost:8002/health`
- Check browser console for CORS errors

### Data Issues

**No recommendations returned**:
- Expected if Feature 003 data not loaded
- API should return `{"recommendations": [], "count": 0}`
- Load data via Dagster or use mock data

**Stale data warning**:
- Appears if data is 48+ hours old
- Click "Refresh" to trigger new fetch
- Check `lastUpdated` timestamp in response

## Performance Optimization

### Backend

1. **Enable caching**:
   ```python
   from functools import lru_cache

   @lru_cache(maxsize=100)
   def get_recommendations(league_id: str, user_id: str):
       # Cache results for 5 minutes
   ```

2. **Connection pooling** (if using PostgreSQL)
3. **Async I/O** for Parquet reads

### Frontend

1. **Enable Next.js caching**:
   ```typescript
   // Add revalidation
   export const revalidate = 300  // 5 minutes
   ```

2. **Code splitting**:
   ```typescript
   const WaiverFilters = dynamic(() => import('./WaiverFilters'))
   ```

3. **Image optimization** (if adding player photos)

## Security Considerations

### Production Checklist

- [ ] Enable HTTPS (Let's Encrypt or cloud provider)
- [ ] Add authentication (JWT, OAuth)
- [ ] Implement rate limiting (per user/IP)
- [ ] Sanitize user inputs
- [ ] Add CSRF protection
- [ ] Use environment variables for secrets
- [ ] Enable CORS only for trusted origins
- [ ] Add request validation (Pydantic)
- [ ] Implement audit logging
- [ ] Regular dependency updates

### Environment Variables (Production)

```bash
# .env (backend)
DATABASE_URL=postgresql://user:pass@host/db
SECRET_KEY=<random-256-bit-key>
ALLOWED_ORIGINS=https://fantasy.example.com
RATE_LIMIT_PER_MINUTE=100

# .env.local (frontend)
NEXT_PUBLIC_API_URL=https://api.fantasy.example.com
NEXT_PUBLIC_AUTH_DOMAIN=auth.fantasy.example.com
```

## Rollback Procedure

If deployment fails:

1. **Stop services**:
   ```bash
   sudo systemctl stop ffball-backend
   sudo systemctl stop ffball-frontend
   ```

2. **Revert to previous version**:
   ```bash
   git checkout <previous-commit>
   ```

3. **Rebuild and restart**:
   ```bash
   source .venv/bin/activate
   pip install -r requirements.txt
   cd frontend && npm install && npm run build

   sudo systemctl start ffball-backend
   sudo systemctl start ffball-frontend
   ```

## Support

- **Documentation**: `/specs/006-waiver-wire-ui/`
- **API Docs**: http://localhost:8002/docs
- **Issues**: GitHub Issues
- **Logs**: Check `logs/` directory

---

**Last Updated**: 2025-10-01
**Feature Version**: 006-waiver-wire-ui
**Status**: Production-ready (pending Feature 003 data load)
