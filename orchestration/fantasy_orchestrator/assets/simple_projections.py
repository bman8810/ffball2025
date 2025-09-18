"""
Simplified Dagster assets for testing materialization without partitions.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import pandas as pd

from dagster import (
    asset,
    MaterializeResult,
    MetadataValue
)

from src.ffball2025.data.models import (
    Player, Team, WeeklyStats, Projection, RunMeta, League
)


@asset(
    group_name="ingestion",
    compute_kind="python"
)
def simple_raw_player_data() -> pd.DataFrame:
    """Simplified player data ingestion without partitions."""

    # Create some test data
    players_data = [
        {"name": "Josh Allen", "position": "QB", "team": "BUF", "active": True},
        {"name": "Christian McCaffrey", "position": "RB", "team": "SF", "active": True},
        {"name": "Davante Adams", "position": "WR", "team": "LV", "active": True},
        {"name": "Travis Kelce", "position": "TE", "team": "KC", "active": True},
    ]

    df = pd.DataFrame(players_data)
    return df


@asset(
    group_name="ingestion",
    compute_kind="python"
)
def simple_raw_stats_data() -> pd.DataFrame:
    """Simplified stats data ingestion without partitions."""

    # Create some test stats data
    stats_data = [
        {"player_name": "Josh Allen", "week": 1, "passing_yards": 312, "passing_tds": 2, "rushing_yards": 54},
        {"player_name": "Christian McCaffrey", "week": 1, "rushing_yards": 118, "rushing_tds": 1, "receiving_yards": 45},
        {"player_name": "Davante Adams", "week": 1, "receiving_yards": 84, "receiving_tds": 1, "receptions": 7},
        {"player_name": "Travis Kelce", "week": 1, "receiving_yards": 69, "receiving_tds": 1, "receptions": 5},
    ]

    df = pd.DataFrame(stats_data)
    return df


@asset(
    group_name="projections",
    compute_kind="python"
)
def simple_player_projections(
    simple_raw_player_data: pd.DataFrame,
    simple_raw_stats_data: pd.DataFrame
) -> pd.DataFrame:
    """Generate simple player projections based on raw data."""

    # Create some basic projections
    projections_data = [
        {"player_name": "Josh Allen", "projected_points": 23.5, "confidence": 0.85},
        {"player_name": "Christian McCaffrey", "projected_points": 21.2, "confidence": 0.90},
        {"player_name": "Davante Adams", "projected_points": 16.8, "confidence": 0.80},
        {"player_name": "Travis Kelce", "projected_points": 15.3, "confidence": 0.88},
    ]

    df = pd.DataFrame(projections_data)
    return df