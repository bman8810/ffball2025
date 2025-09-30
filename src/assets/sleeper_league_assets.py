"""
Sleeper league data assets for Dagster orchestration.

Fetches live league data from Sleeper API, transforms to internal models,
and persists as partitioned Parquet files.
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any
import time
import yaml

from dagster import (
    asset,
    AssetExecutionContext,
    StaticPartitionsDefinition,
    DagsterLogManager,
    Output,
    MetadataValue,
)

from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter
from src.services.sleeper_league_client import LeagueNotFoundException


logger = logging.getLogger(__name__)


def _load_sleeper_league_ids() -> list[str]:
    """
    Load configured Sleeper league IDs from config/leagues.yaml.

    Returns:
        List of Sleeper league IDs to fetch
    """
    config_path = Path("config/leagues.yaml")

    if not config_path.exists():
        logger.warning(f"Config file not found: {config_path}")
        return []

    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)

        sleeper_config = config.get("sleeper", {})
        league_ids = sleeper_config.get("league_ids", [])

        logger.info(f"Loaded {len(league_ids)} Sleeper league IDs from config")
        return [str(lid) for lid in league_ids]

    except Exception as e:
        logger.error(f"Failed to load Sleeper config: {e}")
        return []


# Create partitions for each configured Sleeper league
sleeper_league_ids = _load_sleeper_league_ids()
sleeper_partitions = StaticPartitionsDefinition(
    [f"sleeper_{league_id}" for league_id in sleeper_league_ids]
)


@asset(
    name="sleeper_league_data",
    description="Fetch and store Sleeper league snapshots (partitioned by league)",
    partitions_def=sleeper_partitions,
    group_name="league_data",
)
def sleeper_league_data_asset(context: AssetExecutionContext) -> Output[Dict[str, Any]]:
    """
    Fetch current league snapshot from Sleeper API and save to Parquet.

    Partition format: sleeper_{league_id}
    Output path: data/leagues/sleeper/{league_id}/{YYYY-MM-DD}/snapshot.parquet

    Metadata logged:
    - team_count: Number of teams in league
    - player_count: Total players across all rosters
    - fetch_duration_ms: API fetch time
    - data_quality_score: 0.0-1.0 quality score

    Returns:
        Output with snapshot metadata
    """
    log: DagsterLogManager = context.log

    # Parse partition key to get league_id
    partition_key = context.partition_key
    league_id = partition_key.replace("sleeper_", "")

    log.info(f"Fetching Sleeper league data: {league_id}")

    # Initialize adapter
    adapter = SleeperLeagueAdapter()

    # Determine current NFL week (simplified - use week 1-18 based on date)
    # In production, this should query NFL season service
    current_week = _estimate_current_week()
    log.info(f"Using NFL week: {current_week}")

    # Fetch snapshot
    start_time = time.time()

    try:
        snapshot = adapter.fetch_snapshot(league_id, current_week)
        fetch_duration_ms = int((time.time() - start_time) * 1000)

        log.info(
            f"Successfully fetched snapshot: {snapshot.team_count} teams, "
            f"{snapshot.total_players} players, "
            f"quality={snapshot.data_quality_score:.2f}"
        )

    except LeagueNotFoundException as e:
        log.error(f"League not found: {league_id} - {e}")
        raise

    except Exception as e:
        log.error(f"Failed to fetch league {league_id}: {e}")
        raise

    # Save snapshot to Parquet
    output_dir = Path(f"data/leagues/sleeper/{league_id}/{datetime.now().strftime('%Y-%m-%d')}")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "snapshot.parquet"

    try:
        snapshot.to_parquet(output_path)
        log.info(f"Saved snapshot to: {output_path}")

    except Exception as e:
        log.error(f"Failed to save snapshot: {e}")
        raise

    # Prepare metadata
    metadata = {
        "league_id": league_id,
        "platform": "sleeper",
        "week": current_week,
        "team_count": snapshot.team_count,
        "player_count": snapshot.total_players,
        "fetch_duration_ms": fetch_duration_ms,
        "data_quality_score": snapshot.data_quality_score,
        "snapshot_date": snapshot.snapshot_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "output_path": str(output_path),
    }

    # Return Output with metadata for Dagster UI
    return Output(
        value=metadata,
        metadata={
            "team_count": MetadataValue.int(snapshot.team_count),
            "player_count": MetadataValue.int(snapshot.total_players),
            "fetch_duration_ms": MetadataValue.int(fetch_duration_ms),
            "data_quality_score": MetadataValue.float(snapshot.data_quality_score),
            "output_path": MetadataValue.path(output_path),
        },
    )


def _estimate_current_week() -> int:
    """
    Estimate current NFL week based on date.

    Simplified heuristic:
    - Regular season: Week 1 starts first Thursday of September
    - 18 weeks total (extended season)

    In production, this should query NFL season service or use nfl_data_py.

    Returns:
        Estimated NFL week (1-18)
    """
    now = datetime.now()

    # NFL season typically starts first Thursday of September
    # This is a simplified approximation
    if now.month < 9:
        # Pre-season
        return 1
    elif now.month > 12:
        # Playoffs or off-season
        return 18
    else:
        # Rough estimate: week of year - 35 (first week of September)
        week_of_year = now.isocalendar()[1]
        estimated_week = max(1, min(18, week_of_year - 35))
        return estimated_week