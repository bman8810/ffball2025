"""Main FastAPI application for Fantasy Football 2025.

Feature 005: Recommendation Application
Provides REST API for waiver and trade recommendations.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Feature 005 router temporarily disabled - missing dependencies
# from src.api.recommendations import router as recommendations_router
from src.api.leagues import router as leagues_router  # Feature 004 (enabled for Feature 006)
from src.api.waiver import router as waiver_router, config_router, v1_router  # Feature 006 + v1 compatibility
from src.api.dashboard import router as dashboard_router  # Feature 007: Team Roster & League Stats Dashboard

# Create FastAPI app
app = FastAPI(
    title="Fantasy Football 2025 API",
    description="AI-powered waiver wire and trade recommendations",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configure CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Next.js dev server
        "http://127.0.0.1:3000",
        "http://localhost:3001",  # Frontend on port 3001
        "http://127.0.0.1:3001",
        "http://localhost:3002",  # Frontend on port 3002
        "http://127.0.0.1:3002",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
# app.include_router(recommendations_router)  # Feature 005 (disabled - missing dependencies)
app.include_router(leagues_router)  # Feature 004: League Configuration (enabled for Feature 006)
app.include_router(waiver_router)  # Feature 006: Enhanced Waiver Wire
app.include_router(config_router)  # Feature 006: Scoring Configuration
app.include_router(v1_router)  # Feature 005 compatibility layer for Feature 006
app.include_router(dashboard_router)  # Feature 007: Team Roster & League Stats Dashboard


# Health check endpoint
@app.get("/health")
async def health_check():
    """System health check endpoint."""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "features": {
            "feature_003": "complete",
            "feature_004": "complete",
            "feature_005": "active",
        },
    }


# Root endpoint
@app.get("/")
async def root():
    """API root endpoint."""
    return {
        "message": "Fantasy Football 2025 API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8002,  # Using 8002 to avoid conflicts with apps on 8000/8001
        reload=True,
        log_level="info",
    )
