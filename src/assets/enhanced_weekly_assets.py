"""
Enhanced weekly Dagster assets with comprehensive 151+ field support.

Materializes NFL player statistics using the enhanced Sleeper API client,
providing backward compatibility while enabling advanced analytics capabilities.
"""
from typing import Dict, Any
import pandas as pd
from dagster import (
    asset,
    AssetExecutionContext,
    WeeklyPartitionsDefinition,
    MetadataValue,
)
from datetime import datetime, timedelta

from src.services.sleeper_enhanced_client import SleeperEnhancedClient
from src.lib.field_mapper import FieldMapper


# Define weekly partitioning for 2025 NFL season (18 weeks)
# Using manual StaticPartitionsDefinition for better control
from dagster import StaticPartitionsDefinition

weekly_2025_partitions = StaticPartitionsDefinition(
    [f"2025_W{week:02d}" for week in range(1, 19)]  # Weeks 1-18
)


@asset(
    name="enhanced_weekly_2025",
    partitions_def=weekly_2025_partitions,
    description="Enhanced NFL player statistics with 151+ fields from Sleeper API for 2025 season",
    metadata={
        "source": "sleeper_api",
        "field_count": "151+",
        "backward_compatible": "true",
    },
)
def enhanced_weekly_2025_asset(context: AssetExecutionContext) -> pd.DataFrame:
    """
    Materialize enhanced weekly player statistics for 2025 NFL season.

    Provides comprehensive 151+ field dataset while maintaining backward
    compatibility with existing 14-field model. Includes kicking stats,
    advanced passing/rushing/receiving metrics, snap counts, and IDP stats.

    Args:
        context: Dagster asset execution context with partition key

    Returns:
        DataFrame with enhanced player statistics for the specified week

    Raises:
        Exception: If API fetch fails or data validation errors occur
    """
    # Parse partition key to extract season and week
    partition_key = context.partition_key
    season, week = _parse_partition_key(partition_key)

    context.log.info(f"Materializing enhanced weekly stats for {season} Week {week}")

    # Initialize enhanced Sleeper client
    client = SleeperEnhancedClient()

    try:
        # Fetch enhanced weekly statistics
        context.log.info(f"Fetching data from Sleeper API...")
        stats_df = client.get_enhanced_weekly_stats(season=season, week=week)

        # Log data quality metrics
        total_records = len(stats_df)
        total_fields = len(stats_df.columns)

        context.log.info(f"Fetched {total_records} player records")
        context.log.info(f"Total fields available: {total_fields}")

        # Perform data quality checks
        _validate_data_quality(stats_df, context)

        # Calculate field categories for metadata
        field_categories = _categorize_fields(stats_df.columns)

        # Add output metadata
        context.add_output_metadata(
            metadata={
                "total_records": MetadataValue.int(total_records),
                "total_fields": MetadataValue.int(total_fields),
                "season": MetadataValue.int(season),
                "week": MetadataValue.int(week),
                "field_categories": MetadataValue.json(field_categories),
                "processing_timestamp": MetadataValue.text(
                    datetime.now().isoformat()
                ),
                "data_source": MetadataValue.text("sleeper_api"),
                "backward_compatible": MetadataValue.bool(True),
            }
        )

        context.log.info(
            f"✅ Successfully materialized enhanced weekly stats: "
            f"{total_records} players, {total_fields} fields"
        )

        return stats_df

    except Exception as e:
        context.log.error(f"Failed to materialize enhanced weekly stats: {str(e)}")
        raise Exception(f"Enhanced weekly asset materialization failed: {str(e)}")


def _parse_partition_key(partition_key: str) -> tuple[int, int]:
    """
    Parse partition key to extract season and week.

    Args:
        partition_key: Partition key in format "YYYY_WWW" (e.g., "2025_W03")

    Returns:
        Tuple of (season, week)

    Examples:
        "2025_W03" -> (2025, 3)
        "2025_W10" -> (2025, 10)
    """
    parts = partition_key.split("_")
    season = int(parts[0])

    # Extract week number from format like "W03" or "W10"
    week_str = parts[1]
    week = int(week_str.replace("W", ""))

    return season, week


def _validate_data_quality(df: pd.DataFrame, context: AssetExecutionContext) -> None:
    """
    Validate data quality of fetched statistics.

    Args:
        df: DataFrame with player statistics
        context: Dagster context for logging

    Raises:
        ValueError: If critical data quality issues are detected
    """
    if df.empty:
        context.log.warning("Empty DataFrame returned - no player data available")
        return

    # Check for null player IDs
    null_player_ids = df['player_id'].isna().sum()
    if null_player_ids > 0:
        context.log.error(f"Found {null_player_ids} records with null player_id")
        raise ValueError(f"Data quality error: {null_player_ids} null player_ids")

    # Validate positions
    valid_positions = ['QB', 'RB', 'WR', 'TE', 'K']
    invalid_positions = ~df['position'].isin(valid_positions)
    if invalid_positions.any():
        invalid_count = invalid_positions.sum()
        context.log.warning(
            f"Found {invalid_count} records with invalid positions"
        )

    # Check for consistent week/season
    unique_weeks = df['week'].nunique()
    unique_seasons = df['season'].nunique()

    if unique_weeks > 1:
        context.log.warning(f"Multiple weeks found in data: {df['week'].unique()}")

    if unique_seasons > 1:
        context.log.warning(
            f"Multiple seasons found in data: {df['season'].unique()}"
        )

    # Log data quality summary
    context.log.info(
        f"Data quality check passed: "
        f"{len(df)} records, "
        f"{len(df.columns)} fields, "
        f"0 null player_ids"
    )


def _categorize_fields(columns: pd.Index) -> Dict[str, int]:
    """
    Categorize fields into functional groups.

    Args:
        columns: DataFrame column names

    Returns:
        Dictionary mapping category names to field counts
    """
    categories = {
        "core": 0,
        "traditional": 0,
        "kicking": 0,
        "passing": 0,
        "rushing": 0,
        "receiving": 0,
        "defensive": 0,
        "special_teams": 0,
        "snap_counts": 0,
        "efficiency": 0,
    }

    # Use FieldMapper to categorize if available
    try:
        from src.lib.field_mapper import FieldMapper

        mapper = FieldMapper()

        for col in columns:
            category = mapper.get_field_category(col)
            if category in categories:
                categories[category] += 1
            else:
                categories["core"] += 1

    except (ImportError, AttributeError):
        # Fallback to basic categorization
        core_fields = [
            'player_id', 'player_name', 'position', 'team_id',
            'week', 'season', 'games_played'
        ]
        kicking_prefixes = ['fg', 'xp', 'kick']
        passing_prefixes = ['pass', 'cmp', 'qb']
        rushing_prefixes = ['rush', 'carry']
        receiving_prefixes = ['rec', 'tgt', 'target']
        defensive_prefixes = ['idp', 'tkl', 'sack', 'int', 'def']
        special_teams_prefixes = ['kr', 'pr', 'punt']
        snap_prefixes = ['snp', 'snap']

        for col in columns:
            col_lower = col.lower()

            if col in core_fields:
                categories["core"] += 1
            elif any(col_lower.startswith(prefix) for prefix in kicking_prefixes):
                categories["kicking"] += 1
            elif any(col_lower.startswith(prefix) for prefix in passing_prefixes):
                categories["passing"] += 1
            elif any(col_lower.startswith(prefix) for prefix in rushing_prefixes):
                categories["rushing"] += 1
            elif any(col_lower.startswith(prefix) for prefix in receiving_prefixes):
                categories["receiving"] += 1
            elif any(col_lower.startswith(prefix) for prefix in defensive_prefixes):
                categories["defensive"] += 1
            elif any(col_lower.startswith(prefix) for prefix in special_teams_prefixes):
                categories["special_teams"] += 1
            elif any(col_lower.startswith(prefix) for prefix in snap_prefixes):
                categories["snap_counts"] += 1
            else:
                categories["traditional"] += 1

    return categories


# Backward compatibility alias
weekly_2025_asset = enhanced_weekly_2025_asset