"""
ESPN league data assets for Dagster orchestration.

Fetches live league data from ESPN API (via espn-api library), transforms to
internal models with player ID mapping, and persists as partitioned Parquet files.
"""

import logging
import os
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

from src.adapters.espn_league_adapter import ESPNLeagueAdapter


logger = logging.getLogger(__name__)


def _load_espn_league_config() -> list[Dict[str, Any]]:
    """
    Load configured ESPN league configurations from config/leagues.yaml.

    Returns:
        List of dicts with {league_id, year} for each ESPN league
    """
    config_path = Path("config/leagues.yaml")

    if not config_path.exists():
        logger.warning(f"Config file not found: {config_path}")
        return []

    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)

        espn_config = config.get("espn", {})
        leagues = espn_config.get("leagues", [])

        logger.info(f"Loaded {len(leagues)} ESPN league configurations from config")
        return leagues

    except Exception as e:
        logger.error(f"Failed to load ESPN config: {e}")
        return []


# Create partitions for each configured ESPN league
espn_league_configs = _load_espn_league_config()
espn_partitions = StaticPartitionsDefinition(
    [f"espn_{league['league_id']}" for league in espn_league_configs]
)


@asset(
    name="espn_league_data",
    description="Fetch and store ESPN league snapshots with player ID mapping (partitioned by league)",
    partitions_def=espn_partitions,
    group_name="league_data",
)
def espn_league_data_asset(context: AssetExecutionContext) -> Output[Dict[str, Any]]:
    """
    Fetch current league snapshot from ESPN API and save to Parquet.

    Partition format: espn_{league_id}
    Output path: data/leagues/espn/{league_id}/{YYYY-MM-DD}/snapshot.parquet

    Player IDs are mapped from ESPN to Sleeper canonical IDs for cross-platform
    consistency.

    Metadata logged:
    - team_count: Number of teams in league
    - player_count: Total players across all rosters (mapped)
    - fetch_duration_ms: API fetch time
    - data_quality_score: 0.0-1.0 quality score

    Returns:
        Output with snapshot metadata
    """
    log: DagsterLogManager = context.log

    # Parse partition key to get league_id
    partition_key = context.partition_key
    league_id_str = partition_key.replace("espn_", "")
    league_id = int(league_id_str)

    log.info(f"Fetching ESPN league data: {league_id}")

    # Find league config (to get year)
    league_config = next(
        (cfg for cfg in espn_league_configs if cfg['league_id'] == league_id),
        None
    )

    if not league_config:
        log.error(f"No config found for ESPN league {league_id}")
        raise ValueError(f"ESPN league {league_id} not in config")

    year = league_config.get('year', datetime.now().year)

    # Load ESPN credentials from environment
    espn_s2 = os.getenv("ESPN_S2")
    swid = os.getenv("ESPN_SWID")

    if not espn_s2 or not swid:
        log.error(
            "ESPN credentials not configured. "
            "Set ESPN_S2 and ESPN_SWID environment variables."
        )
        raise ValueError("ESPN credentials not configured")

    # Initialize adapter
    adapter = ESPNLeagueAdapter()

    # Determine current NFL week
    current_week = _estimate_current_week()
    log.info(f"Using NFL week: {current_week}")

    # Fetch snapshot
    start_time = time.time()

    try:
        snapshot = adapter.fetch_snapshot(
            league_id=league_id,
            year=year,
            week=current_week,
            espn_s2=espn_s2,
            swid=swid
        )
        fetch_duration_ms = int((time.time() - start_time) * 1000)

        log.info(
            f"Successfully fetched snapshot: {snapshot.team_count} teams, "
            f"{snapshot.total_players} players (ESPN IDs mapped to Sleeper), "
            f"quality={snapshot.data_quality_score:.2f}"
        )

    except ValueError as e:
        # League type validation failed (keeper/dynasty)
        log.warning(f"Skipping league {league_id}: {e}")
        raise

    except Exception as e:
        log.error(f"Failed to fetch league {league_id}: {e}")
        raise

    # Save snapshot to Parquet
    output_dir = Path(f"data/leagues/espn/{league_id}/{datetime.now().strftime('%Y-%m-%d')}")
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
        "league_id": str(league_id),
        "platform": "espn",
        "year": year,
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