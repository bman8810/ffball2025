"""Waiver wire API endpoints for Feature 006 (Enhanced Waiver Recommendations)."""

from datetime import datetime
from pathlib import Path
from typing import List, Literal, Optional
import pandas as pd
import numpy as np

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.models.waiver_recommendation import WaiverRecommendation
from src.models.scoring_configuration import ScoringConfiguration
from src.models.opportunity_metrics import OpportunityMetrics
from src.models.player_trend import PlayerTrend
from src.models.schedule import Schedule
from src.services.waiver_scorer import WaiverScorer
from src.services.breakout_detector import BreakoutDetector
from src.services.schedule_analyzer import ScheduleAnalyzer

# Create routers for both paths (waiver and config)
router = APIRouter(prefix="/api/waiver", tags=["waiver"])
config_router = APIRouter(prefix="/api/config", tags=["config"])

# Feature 005 compatibility router (for frontend that expects /api/v1/recommendations/waiver)
v1_router = APIRouter(prefix="/api/v1/recommendations", tags=["recommendations"])


def safe_float(value) -> Optional[float]:
    """Convert value to float, returning None for NaN/None values."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    return float(value)


def safe_int(value) -> Optional[int]:
    """Convert value to int, returning None for NaN/None values."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    return int(value)


class WaiverRecommendationsResponse(BaseModel):
    """Response model for waiver recommendations endpoint."""

    recommendations: List[WaiverRecommendation]
    count: int
    filters_applied: dict
    generated_at: str
    sort_by: str


class ScoringConfigResponse(BaseModel):
    """Response model for scoring configuration endpoints."""

    user_id: str
    opportunity_weight_pct: float
    efficiency_weight_pct: float
    schedule_weight_pct: float
    trend_weight_pct: float
    positional_need_weight_pct: float
    is_custom: bool


@router.get("/recommendations", response_model=WaiverRecommendationsResponse)
async def get_waiver_recommendations(
    league_id: str = Query(..., description="League identifier"),
    user_id: str = Query(..., description="User identifier"),
    position: Optional[str] = Query(None, description="Filter by position (QB/RB/WR/TE)"),
    min_snap_pct: Optional[float] = Query(None, ge=0, le=1, description="Minimum snap percentage"),
    breakout_only: bool = Query(False, description="Show only breakout candidates"),
    sort_by: Literal["recommendation_score", "opportunity_score", "trend_score"] = Query(
        "recommendation_score", description="Sort field"
    ),
    limit: int = Query(20, ge=1, le=100, description="Maximum results"),
) -> WaiverRecommendationsResponse:
    """
    Get opportunity-weighted waiver wire recommendations.

    Uses Feature 006 opportunity scoring (snaps, targets, carries, red zone usage)
    to identify high-upside players before they produce fantasy points.
    """
    try:
        # Initialize services
        scorer = WaiverScorer()
        breakout_detector = BreakoutDetector()
        schedule_analyzer = ScheduleAnalyzer()

        # Load user's scoring configuration (or use defaults)
        config = ScoringConfiguration(user_id=user_id, league_id=league_id)

        # Find latest available week from Feature 003 data
        data_dir = Path("data/historical")
        season = 2025

        # Find the latest week with data
        week_dirs = sorted([d for d in data_dir.glob(f"season={season}/week=*") if d.is_dir()])
        if not week_dirs:
            return WaiverRecommendationsResponse(
                recommendations=[],
                count=0,
                filters_applied={"league_id": league_id, "user_id": user_id},
                generated_at=datetime.utcnow().isoformat(),
                sort_by=sort_by
            )

        latest_week_dir = week_dirs[-1]
        current_week = int(latest_week_dir.name.split("=")[1])

        # Load current week player stats
        stats_file = latest_week_dir / "stats.parquet"
        if not stats_file.exists():
            raise HTTPException(status_code=404, detail="Player stats not found")

        df_current = pd.read_parquet(stats_file)

        # Load previous week for trend analysis (2 weeks back for stability)
        prev_week = max(1, current_week - 2)
        prev_week_dir = data_dir / f"season={season}" / f"week={prev_week:02d}"
        df_previous = None
        if prev_week_dir.exists():
            prev_stats_file = prev_week_dir / "stats.parquet"
            if prev_stats_file.exists():
                df_previous = pd.read_parquet(prev_stats_file)

        # Generate recommendations for each player
        recommendations = []

        for _, row in df_current.iterrows():
            # Skip players with missing required data
            player_pos = row.get("position", "")
            player_team = row.get("team_id", "")  # Note: column is team_id, not team
            player_name = row.get("player_name", "")

            # Skip invalid data
            if not player_pos or pd.isna(player_pos):
                continue
            if not player_team or pd.isna(player_team):
                continue
            if not player_name or pd.isna(player_name):
                continue

            # Skip non-fantasy positions (defensive players, offensive linemen, etc.)
            if player_pos not in ["QB", "RB", "WR", "TE", "K", "DEF"]:
                continue

            # Apply position filter
            if position and player_pos not in position.split(","):
                continue

            # Apply snap percentage filter
            snap_pct = row.get("snap_percentage", 0)
            if min_snap_pct and snap_pct < min_snap_pct:
                continue

            # Calculate opportunity metrics (use safe_float/safe_int to handle NaN)
            opp_metrics = OpportunityMetrics(
                player_id=str(row.get("player_id", "")),
                season=season,
                week=current_week,
                targets_per_game=safe_float(row.get("targets")),
                carries_per_game=safe_float(row.get("carries")),
                snap_count=safe_int(row.get("snap_count")),
                snap_percentage=safe_float(snap_pct),
                target_share=safe_float(row.get("target_share")),
                touch_share=safe_float(row.get("touch_share")),
                red_zone_touches=safe_int(row.get("red_zone_touches")),
                red_zone_targets=safe_int(row.get("red_zone_targets")),
                opportunity_score=scorer.calculate_opportunity_score(
                    position=player_pos,
                    targets=row.get("targets", 0) if pd.notna(row.get("targets")) else 0,
                    carries=row.get("carries", 0) if pd.notna(row.get("carries")) else 0,
                    snap_pct=snap_pct if pd.notna(snap_pct) else 0,
                    target_share=row.get("target_share", 0) if pd.notna(row.get("target_share")) else 0,
                    redzone_touches=row.get("red_zone_touches", 0) if pd.notna(row.get("red_zone_touches")) else 0
                )
            )

            # Calculate efficiency score
            efficiency_score = scorer.calculate_efficiency_score(
                yards_per_touch=row.get("yards_per_touch", 0),
                td_rate=row.get("td_rate", 0)
            )

            # Detect trends and breakouts
            trend_indicators = []
            is_breakout = False

            if df_previous is not None:
                prev_row = df_previous[df_previous["player_id"] == row["player_id"]]
                if not prev_row.empty:
                    prev_row = prev_row.iloc[0]

                    # Snap trend
                    snap_trend = breakout_detector.analyze_snap_trend(
                        current_snap_pct=snap_pct,
                        previous_snap_pct=prev_row.get("snap_percentage", 0)
                    )
                    if snap_trend:
                        trend_indicators.append(snap_trend)
                        if snap_trend.is_breakout:
                            is_breakout = True

                    # Target trend (WR/TE)
                    if player_pos in ["WR", "TE"]:
                        target_trend = breakout_detector.analyze_target_trend(
                            current_share=row.get("target_share", 0),
                            prev_share=prev_row.get("target_share", 0),
                            current_targets=row.get("targets", 0),
                            prev_targets=prev_row.get("targets", 0)
                        )
                        if target_trend:
                            trend_indicators.append(target_trend)
                            if target_trend.is_breakout:
                                is_breakout = True

            # Calculate trend score
            trend_score = scorer.calculate_trend_score(
                snap_trend=trend_indicators[0].percent_change if trend_indicators else 0,
                volume_trend=trend_indicators[1].percent_change if len(trend_indicators) > 1 else 0
            )

            # Get schedule strength
            schedule = schedule_analyzer.get_player_schedule(
                player_team=player_team,
                position=player_pos,
                current_week=current_week,
                weeks_ahead=4
            )

            # Calculate overall recommendation score
            overall_score = scorer.calculate_overall_score(
                scores={
                    "opportunity": opp_metrics.opportunity_score,
                    "efficiency": efficiency_score,
                    "schedule": schedule.schedule_strength_score if schedule else 50.0,
                    "trend": trend_score,
                    "positional_need": 50.0  # Placeholder - would come from roster analysis
                },
                config=config
            )

            # Determine priority level
            if opp_metrics.opportunity_score >= 75:
                priority = "High"
            elif opp_metrics.opportunity_score >= 50:
                priority = "Medium"
            else:
                priority = "Low"

            # Apply breakout filter
            if breakout_only and not is_breakout:
                continue

            # Generate rationale
            rationale_parts = []
            if snap_pct >= 0.7:
                rationale_parts.append(f"High snap share ({snap_pct:.0%})")
            if is_breakout:
                rationale_parts.append("Emerging usage trend")
            if schedule and schedule.schedule_strength_score >= 65:
                rationale_parts.append("Favorable upcoming schedule")

            rationale = ". ".join(rationale_parts) if rationale_parts else "Opportunity-based waiver target"

            # Create recommendation
            rec = WaiverRecommendation(
                id=f"waiver_{league_id}_{user_id}_{row['player_id']}",
                league_id=league_id,
                user_id=user_id,
                platform="sleeper",
                player_id=str(row.get("player_id", "")),
                player_name=row.get("player_name", "Unknown"),
                position=player_pos,
                nfl_team=player_team,
                opportunity_score=opp_metrics.opportunity_score,
                efficiency_score=efficiency_score,
                schedule_strength_score=schedule.schedule_strength_score if schedule else 50.0,
                trend_score=trend_score,
                recommendation_score=overall_score,
                positional_need_score=50.0,
                priority_level=priority,
                is_breakout_candidate=is_breakout,
                is_monitor_candidate=(opp_metrics.opportunity_score < 50 and efficiency_score > 70),
                rationale=rationale,
                trend_indicators=trend_indicators,
                opportunity_metrics=opp_metrics,
                schedule=schedule,
                projected_points_4wk=row.get("projected_points", 0) * 4,
                available_on_waiver=True
            )

            recommendations.append(rec)

        # Sort recommendations
        recommendations.sort(
            key=lambda x: getattr(x, sort_by),
            reverse=True
        )

        # Apply limit
        recommendations = recommendations[:limit]

        # Build filters_applied response
        filters_applied = {
            "league_id": league_id,
            "user_id": user_id,
        }
        if position:
            filters_applied["positions"] = position.split(",")
        if min_snap_pct:
            filters_applied["min_snap_pct"] = min_snap_pct
        if breakout_only:
            filters_applied["breakout_only"] = breakout_only

        return WaiverRecommendationsResponse(
            recommendations=recommendations,
            count=len(recommendations),
            filters_applied=filters_applied,
            generated_at=datetime.utcnow().isoformat(),
            sort_by=sort_by
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate recommendations: {str(e)}")


@router.get("/scoring-config", response_model=ScoringConfigResponse)
async def get_scoring_configuration(
    user_id: str = Query(..., description="User identifier")
) -> ScoringConfigResponse:
    """
    Get user's scoring configuration weights.

    Returns default weights if user has not customized.
    """
    from src.lib.database_init import DB_PATH
    import sqlite3

    # Try to load from database
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT opportunity_weight_pct, efficiency_weight_pct, schedule_weight_pct,
                       trend_weight_pct, positional_need_weight_pct, is_custom
                FROM user_scoring_configs
                WHERE user_id = ? AND league_id IS NULL
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                (user_id,),
            )
            row = cursor.fetchone()
            if row:
                return ScoringConfigResponse(
                    user_id=user_id,
                    opportunity_weight_pct=row[0],
                    efficiency_weight_pct=row[1],
                    schedule_weight_pct=row[2],
                    trend_weight_pct=row[3],
                    positional_need_weight_pct=row[4],
                    is_custom=bool(row[5])
                )

    # Return default if not found
    default_config = ScoringConfiguration(user_id=user_id)
    return ScoringConfigResponse(
        user_id=default_config.user_id,
        opportunity_weight_pct=default_config.opportunity_weight_pct,
        efficiency_weight_pct=default_config.efficiency_weight_pct,
        schedule_weight_pct=default_config.schedule_weight_pct,
        trend_weight_pct=default_config.trend_weight_pct,
        positional_need_weight_pct=default_config.positional_need_weight_pct,
        is_custom=default_config.is_custom
    )


@router.put("/scoring-config", response_model=ScoringConfigResponse)
async def update_scoring_configuration(
    user_id: str = Query(..., description="User identifier"),
    opportunity_weight_pct: float = Query(..., ge=0, le=100),
    efficiency_weight_pct: float = Query(..., ge=0, le=100),
    schedule_weight_pct: float = Query(..., ge=0, le=100),
    trend_weight_pct: float = Query(..., ge=0, le=100),
    positional_need_weight_pct: float = Query(..., ge=0, le=100),
) -> ScoringConfigResponse:
    """
    Update user's scoring configuration weights.

    Weights must sum to 100%.
    """
    # Validate and create configuration
    config = ScoringConfiguration(
        user_id=user_id,
        opportunity_weight_pct=opportunity_weight_pct,
        efficiency_weight_pct=efficiency_weight_pct,
        schedule_weight_pct=schedule_weight_pct,
        trend_weight_pct=trend_weight_pct,
        positional_need_weight_pct=positional_need_weight_pct
    )

    # Store in database
    from src.lib.database_init import DB_PATH
    import sqlite3
    import uuid
    from datetime import datetime

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        config_id = f"scoring_{uuid.uuid4().hex[:12]}"
        now = datetime.utcnow().isoformat()

        cursor.execute(
            """
            INSERT OR REPLACE INTO user_scoring_configs
            (id, user_id, league_id, opportunity_weight_pct, efficiency_weight_pct,
             schedule_weight_pct, trend_weight_pct, positional_need_weight_pct,
             is_custom, created_at, updated_at)
            VALUES (?, ?, NULL, ?, ?, ?, ?, ?, TRUE, ?, ?)
            """,
            (config_id, user_id, config.opportunity_weight_pct, config.efficiency_weight_pct,
             config.schedule_weight_pct, config.trend_weight_pct, config.positional_need_weight_pct,
             now, now),
        )
        conn.commit()

    return ScoringConfigResponse(
        user_id=config.user_id,
        opportunity_weight_pct=config.opportunity_weight_pct,
        efficiency_weight_pct=config.efficiency_weight_pct,
        schedule_weight_pct=config.schedule_weight_pct,
        trend_weight_pct=config.trend_weight_pct,
        positional_need_weight_pct=config.positional_need_weight_pct,
        is_custom=config.is_custom
    )


@router.post("/scoring-config/reset", response_model=ScoringConfigResponse)
async def reset_scoring_configuration(
    user_id: str = Query(..., description="User identifier")
) -> ScoringConfigResponse:
    """
    Reset user's scoring configuration to default weights.
    """
    # Create default configuration
    default_config = ScoringConfiguration(user_id=user_id)

    # Delete custom config from database
    from src.lib.database_init import DB_PATH
    import sqlite3

    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM user_scoring_configs WHERE user_id = ? AND league_id IS NULL",
                (user_id,),
            )
            conn.commit()

    return ScoringConfigResponse(
        user_id=default_config.user_id,
        opportunity_weight_pct=default_config.opportunity_weight_pct,
        efficiency_weight_pct=default_config.efficiency_weight_pct,
        schedule_weight_pct=default_config.schedule_weight_pct,
        trend_weight_pct=default_config.trend_weight_pct,
        positional_need_weight_pct=default_config.positional_need_weight_pct,
        is_custom=default_config.is_custom
    )


# Config router endpoints (for contract compatibility at /api/config/scoring-weights/{user_id})
class ScoringWeightsResponse(BaseModel):
    """Response model matching contract specification."""
    user_id: str
    league_id: Optional[str] = None
    opportunity_weight_pct: float
    efficiency_weight_pct: float
    schedule_weight_pct: float
    trend_weight_pct: float
    positional_need_weight_pct: float
    is_custom: bool
    updated_at: Optional[str] = None


@config_router.get("/scoring-weights/{user_id}", response_model=ScoringWeightsResponse)
async def get_scoring_weights(
    user_id: str,
    league_id: Optional[str] = Query(None, description="League-specific config")
) -> ScoringWeightsResponse:
    """Get user's scoring configuration weights (contract-compliant endpoint)."""
    from src.lib.database_init import DB_PATH
    import sqlite3

    # Try to load from database
    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT opportunity_weight_pct, efficiency_weight_pct, schedule_weight_pct,
                       trend_weight_pct, positional_need_weight_pct, is_custom, updated_at
                FROM user_scoring_configs
                WHERE user_id = ? AND (league_id = ? OR (league_id IS NULL AND ? IS NULL))
                ORDER BY updated_at DESC
                LIMIT 1
                """,
                (user_id, league_id, league_id),
            )
            row = cursor.fetchone()
            if row:
                return ScoringWeightsResponse(
                    user_id=user_id,
                    league_id=league_id,
                    opportunity_weight_pct=row[0],
                    efficiency_weight_pct=row[1],
                    schedule_weight_pct=row[2],
                    trend_weight_pct=row[3],
                    positional_need_weight_pct=row[4],
                    is_custom=bool(row[5]),
                    updated_at=row[6]
                )

    # Return defaults
    config = ScoringConfiguration(user_id=user_id, league_id=league_id)
    return ScoringWeightsResponse(
        user_id=config.user_id,
        league_id=config.league_id,
        opportunity_weight_pct=config.opportunity_weight_pct,
        efficiency_weight_pct=config.efficiency_weight_pct,
        schedule_weight_pct=config.schedule_weight_pct,
        trend_weight_pct=config.trend_weight_pct,
        positional_need_weight_pct=config.positional_need_weight_pct,
        is_custom=config.is_custom,
        updated_at=config.updated_at.isoformat() if config.updated_at else None
    )


class UpdateScoringWeightsRequest(BaseModel):
    """Request model for updating scoring weights."""
    league_id: Optional[str] = None
    opportunity_weight_pct: float
    efficiency_weight_pct: float
    schedule_weight_pct: float
    trend_weight_pct: float
    positional_need_weight_pct: float


@config_router.put("/scoring-weights/{user_id}", response_model=ScoringWeightsResponse)
async def put_scoring_weights(
    user_id: str,
    weights: UpdateScoringWeightsRequest
) -> ScoringWeightsResponse:
    """Update user's scoring weights (contract-compliant endpoint)."""
    try:
        config = ScoringConfiguration(
            user_id=user_id,
            league_id=weights.league_id,
            opportunity_weight_pct=weights.opportunity_weight_pct,
            efficiency_weight_pct=weights.efficiency_weight_pct,
            schedule_weight_pct=weights.schedule_weight_pct,
            trend_weight_pct=weights.trend_weight_pct,
            positional_need_weight_pct=weights.positional_need_weight_pct
        )
    except ValueError as e:
        # Extract clean error message (handle Pydantic validation errors)
        error_msg = str(e)
        # Extract just the meaningful part from Pydantic error
        if "Weights must sum to 100%" in error_msg:
            # Extract percentage from error message
            import re
            match = re.search(r"got ([\d.]+)%", error_msg)
            if match:
                pct = match.group(1)
                clean_msg = f"Weights must sum to 100%, got {pct}%"
            else:
                clean_msg = "Weights must sum to 100%"
            return JSONResponse(status_code=400, content={"error": clean_msg})
        return JSONResponse(status_code=400, content={"error": error_msg})

    # Store in database
    from src.lib.database_init import DB_PATH
    import sqlite3
    import uuid
    from datetime import datetime

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        config_id = f"scoring_{uuid.uuid4().hex[:12]}"
        now = datetime.utcnow().isoformat()

        cursor.execute(
            """
            INSERT OR REPLACE INTO user_scoring_configs
            (id, user_id, league_id, opportunity_weight_pct, efficiency_weight_pct,
             schedule_weight_pct, trend_weight_pct, positional_need_weight_pct,
             is_custom, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, TRUE, ?, ?)
            """,
            (config_id, user_id, weights.league_id, config.opportunity_weight_pct,
             config.efficiency_weight_pct, config.schedule_weight_pct, config.trend_weight_pct,
             config.positional_need_weight_pct, now, now),
        )
        conn.commit()

    return ScoringWeightsResponse(
        user_id=config.user_id,
        league_id=config.league_id,
        opportunity_weight_pct=config.opportunity_weight_pct,
        efficiency_weight_pct=config.efficiency_weight_pct,
        schedule_weight_pct=config.schedule_weight_pct,
        trend_weight_pct=config.trend_weight_pct,
        positional_need_weight_pct=config.positional_need_weight_pct,
        is_custom=config.is_custom,
        updated_at=now
    )


@config_router.post("/scoring-weights/{user_id}/reset", response_model=ScoringWeightsResponse)
async def post_reset_scoring_weights(
    user_id: str,
    league_id: Optional[str] = Query(None)
) -> ScoringWeightsResponse:
    """Reset scoring weights to defaults (contract-compliant endpoint)."""
    config = ScoringConfiguration(user_id=user_id, league_id=league_id)

    # Delete custom config from database
    from src.lib.database_init import DB_PATH
    import sqlite3

    if DB_PATH.exists():
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            if league_id:
                cursor.execute(
                    "DELETE FROM user_scoring_configs WHERE user_id = ? AND league_id = ?",
                    (user_id, league_id),
                )
            else:
                cursor.execute(
                    "DELETE FROM user_scoring_configs WHERE user_id = ? AND league_id IS NULL",
                    (user_id,),
                )
            conn.commit()

    return ScoringWeightsResponse(
        user_id=config.user_id,
        league_id=config.league_id,
        opportunity_weight_pct=config.opportunity_weight_pct,
        efficiency_weight_pct=config.efficiency_weight_pct,
        schedule_weight_pct=config.schedule_weight_pct,
        trend_weight_pct=config.trend_weight_pct,
        positional_need_weight_pct=config.positional_need_weight_pct,
        is_custom=config.is_custom,
        updated_at=config.updated_at.isoformat() if config.updated_at else None
    )

# ============================================================================
# Feature 005 Compatibility Endpoints (v1 API)
# ============================================================================

@v1_router.get("/waiver")
async def get_v1_waiver_recommendations(
    league_id: str,
    platform: str = "sleeper",
    user_team_id: str = "default_team",
    max_results: int = 10,
    force_refresh: bool = False
):
    """
    Feature 005 compatibility endpoint for waiver recommendations.

    Adapts Feature 006 waiver endpoint to Feature 005 API format.
    """
    # Map v1 parameters to Feature 006 parameters
    user_id = user_team_id if user_team_id != "default_team" else league_id

    # Call Feature 006 endpoint by calling the original function
    # Since they're both FastAPI endpoints, we need to forward the actual call
    return await get_waiver_recommendations(
        league_id=league_id,
        user_id=user_id,
        position=None,
        min_snap_pct=None,
        breakout_only=False,
        sort_by="recommendation_score",
        limit=max_results
    )


@v1_router.get("/trades")
async def get_v1_trade_recommendations(
    league_id: str,
    platform: str = "sleeper",
    user_team_id: str = "default_team",
    max_results: int = 5,
    force_refresh: bool = False
):
    """
    Feature 005 compatibility stub for trade recommendations.

    Trade recommendations are not implemented in Feature 006.
    Returns empty list to avoid 404 errors.
    """
    return {
        "recommendations": [],
        "count": 0,
        "filters_applied": {
            "league_id": league_id,
            "user_id": user_team_id,
            "platform": platform
        },
        "generated_at": datetime.utcnow().isoformat(),
        "message": "Trade recommendations not yet implemented"
    }
