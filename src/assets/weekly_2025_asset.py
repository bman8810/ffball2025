"""Weekly 2025 data asset for current season statistics.

This asset collects current 2025 NFL season weekly statistics using the Sleeper API,
maintaining compatibility with historical data format and Dagster orchestration patterns.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any
import logging

from dagster import (
    asset, AssetExecutionContext, MetadataValue, AssetMaterialization,
    WeeklyPartitionsDefinition, StaticPartitionsDefinition
)

from ..services.sleeper_api_client import SleeperAPIClient
from ..services.sleeper_enhanced_client import SleeperEnhancedClient
from ..services.data_source_factory import get_primary_data_client
from ..models.weekly_2025_stats import (
    Weekly2025Stats, weekly_2025_stats_to_dataframe, ensure_historical_compatibility,
    HISTORICAL_COLUMN_ORDER
)
from ..models.enhanced_player_statistics import EnhancedPlayerStatistics
from ..lib.error_handling.retry_config import RetryConfig


logger = logging.getLogger(__name__)

# Weekly partitions for 2025 season (weeks 1-22)
weekly_2025_partitions = StaticPartitionsDefinition([
    f"2025_W{week:02d}" for week in range(1, 23)
])


@asset(
    partitions_def=weekly_2025_partitions,
    group_name="weekly_2025_data",
    description="Current 2025 NFL season weekly statistics from Sleeper API",
    metadata={
        "source": "Sleeper API",
        "season": "2025",
        "update_frequency": "daily",
        "data_format": "parquet"
    }
)
def weekly_2025_asset(context: AssetExecutionContext) -> pd.DataFrame:
    """Materialize 2025 weekly statistics for fantasy football analysis.

    This asset:
    1. Fetches current 2025 weekly stats from Sleeper API
    2. Validates data using Pydantic models
    3. Ensures historical compatibility
    4. Saves to partitioned parquet files
    5. Generates comprehensive metadata

    Args:
        context: Dagster asset execution context with partition key

    Returns:
        DataFrame with 2025 weekly statistics in historical format
    """
    try:
        # Parse partition key to extract week
        partition_key = context.partition_key
        context.log.info(f"Materializing 2025 weekly data for partition: {partition_key}")

        # Extract week number from partition key (format: "2025_W03")
        week_str = partition_key.split("_W")[1]
        week_number = int(week_str)

        if not (1 <= week_number <= 22):
            raise ValueError(f"Invalid week number: {week_number}. Must be 1-22.")

        context.log.info(f"Processing 2025 Week {week_number} data")

        # Use enhanced Sleeper API client with 151+ fields
        context.log.info("Initializing enhanced Sleeper API client")
        enhanced_client = SleeperEnhancedClient()

        # Fetch enhanced weekly statistics with all 151+ fields
        context.log.info(f"Fetching enhanced weekly statistics for 2025 Week {week_number}")
        enhanced_weekly_data = enhanced_client.get_enhanced_weekly_stats(season=2025, week=week_number)

        if enhanced_weekly_data.empty:
            context.log.warning(f"No weekly stats data returned for Week {week_number}")
            # Return empty DataFrame with correct schema
            empty_data = {col: [] for col in HISTORICAL_COLUMN_ORDER}
            df_empty = pd.DataFrame(empty_data)
            df_empty = ensure_historical_compatibility(df_empty)

            # Create output directory and save empty file
            output_path = _get_output_path(week_number)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            df_empty.to_parquet(output_path, index=False)

            # Log metadata for empty result
            context.add_output_metadata({
                "player_count": MetadataValue.int(0),
                "total_fantasy_points": MetadataValue.float(0.0),
                "data_freshness": MetadataValue.text("empty"),
                "validation_status": MetadataValue.text("n/a"),
                "file_path": MetadataValue.path(str(output_path)),
                "materialization_time": MetadataValue.timestamp(datetime.now(timezone.utc))
            })

            return df_empty

        # Enhanced data processing with 151+ fields
        context.log.info(f"Processing {len(enhanced_weekly_data)} player records with enhanced fields")

        # Log enhanced field availability
        enhanced_field_count = len([col for col in enhanced_weekly_data.columns
                                   if col not in HISTORICAL_COLUMN_ORDER])
        context.log.info(f"Enhanced fields available: {enhanced_field_count}")

        # Convert to both enhanced and traditional models for validation
        validated_records = []
        enhanced_records = []
        validation_errors = []

        for _, row in enhanced_weekly_data.iterrows():
            try:
                # Fill required fields if missing
                record_data = row.to_dict()
                record_data['week'] = week_number
                record_data['season'] = 2025

                # Handle missing optional stats (set to 0.0/0 for consistency)
                for field in ['passing_yards', 'passing_tds', 'passing_interceptions',
                             'passing_attempts', 'passing_completions', 'rushing_yards',
                             'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
                             'receiving_yards', 'receiving_tds', 'receptions', 'targets',
                             'fantasy_points', 'fantasy_points_ppr']:
                    if pd.isna(record_data.get(field)):
                        if 'yards' in field or 'points' in field:
                            record_data[field] = 0.0
                        else:
                            record_data[field] = 0

                # Set games_played based on whether player has any stats
                if record_data.get('games_played') is None:
                    has_stats = any(
                        record_data.get(field, 0) > 0
                        for field in ['passing_yards', 'rushing_yards', 'receiving_yards', 'targets']
                    )
                    record_data['games_played'] = 1 if has_stats else 0

                # Create and validate enhanced model first
                enhanced_data = {k: v for k, v in record_data.items() if pd.notna(v)}
                enhanced_model = EnhancedPlayerStatistics(**enhanced_data)
                enhanced_records.append(enhanced_model)

                # Create traditional model with defaults for missing required fields
                traditional_data = record_data.copy()

                # Handle NaN values for required string fields
                if pd.isna(traditional_data.get('player_name')):
                    traditional_data['player_name'] = f"Player_{record_data.get('player_id', 'unknown')}"
                if pd.isna(traditional_data.get('position')):
                    traditional_data['position'] = 'QB'  # Default to QB
                if pd.isna(traditional_data.get('games_played')):
                    traditional_data['games_played'] = 0

                # Handle team_id mapping - use a default valid team if missing
                if pd.isna(traditional_data.get('team_id')) or not traditional_data.get('team_id') or traditional_data.get('team_id') == 'UNK':
                    # Check if it's a team record (player_id starts with TEAM_)
                    if str(traditional_data.get('player_id', '')).startswith('TEAM_'):
                        team_code = str(traditional_data['player_id']).replace('TEAM_', '')
                        traditional_data['team_id'] = team_code if team_code in ['ARI', 'ATL', 'BAL', 'BUF', 'CAR', 'CHI', 'CIN', 'CLE', 'DAL', 'DEN', 'DET', 'GB', 'HOU', 'IND', 'JAX', 'KC', 'LAC', 'LAR', 'LV', 'MIA', 'MIN', 'NE', 'NO', 'NYG', 'NYJ', 'PHI', 'PIT', 'SEA', 'SF', 'TB', 'TEN', 'WAS'] else 'ARI'
                    else:
                        traditional_data['team_id'] = 'ARI'  # Default for unknown players

                traditional_model = Weekly2025Stats(**traditional_data)
                validated_records.append(traditional_model)

            except Exception as e:
                validation_errors.append(f"Player {record_data.get('player_id', 'unknown')}: {str(e)}")
                context.log.warning(f"Validation error for player {record_data.get('player_id', 'unknown')}: {e}")

        if not validated_records:
            raise ValueError(f"No valid player records after validation. Errors: {validation_errors}")

        context.log.info(f"Successfully validated {len(validated_records)} traditional and {len(enhanced_records)} enhanced player records")
        if validation_errors:
            context.log.warning(f"Encountered {len(validation_errors)} validation errors")

        # Convert to DataFrame and ensure historical compatibility
        df_validated = weekly_2025_stats_to_dataframe(validated_records)
        df_compatible = ensure_historical_compatibility(df_validated)

        # Calculate enhanced metadata
        metadata = _calculate_enhanced_asset_metadata(
            df_compatible, enhanced_weekly_data, week_number, validation_errors, enhanced_field_count
        )

        # Save to partitioned file
        output_path = _get_output_path(week_number)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df_compatible.to_parquet(output_path, index=False)

        context.log.info(f"Saved {len(df_compatible)} records to {output_path}")

        # Add Dagster metadata
        metadata["file_path"] = MetadataValue.path(str(output_path))
        metadata["materialization_time"] = MetadataValue.timestamp(datetime.now(timezone.utc))
        context.add_output_metadata(metadata)

        return df_compatible

    except Exception as e:
        context.log.error(f"Failed to materialize 2025 weekly data for {partition_key}: {e}")
        # Log error but don't re-raise to allow Dagster to handle gracefully
        context.add_output_metadata({
            "error": MetadataValue.text(str(e)),
            "status": MetadataValue.text("failed"),
            "materialization_time": MetadataValue.timestamp(datetime.now(timezone.utc))
        })
        raise


def _get_output_path(week_number: int) -> Path:
    """Get output path for weekly data file."""
    return Path(f"data/weekly_stats/season=2025/week={week_number:02d}/weekly_stats.parquet")


def _calculate_enhanced_asset_metadata(
    df: pd.DataFrame,
    enhanced_df: pd.DataFrame,
    week_number: int,
    validation_errors: list,
    enhanced_field_count: int
) -> Dict[str, MetadataValue]:
    """Calculate comprehensive metadata for the asset."""
    metadata = {}

    # Basic counts
    metadata["player_count"] = MetadataValue.int(len(df))
    metadata["week_number"] = MetadataValue.int(week_number)
    metadata["season"] = MetadataValue.int(2025)

    # Enhanced fields information
    metadata["enhanced_field_count"] = MetadataValue.int(enhanced_field_count)
    metadata["total_field_count"] = MetadataValue.int(len(enhanced_df.columns))
    metadata["enhanced_data_model"] = MetadataValue.text("Sleeper Enhanced (151+ fields)")

    if len(df) > 0:
        # Fantasy points statistics
        total_points = df['fantasy_points'].sum()
        total_ppr_points = df['fantasy_points_ppr'].sum()
        avg_points = df['fantasy_points'].mean()
        avg_ppr_points = df['fantasy_points_ppr'].mean()

        metadata["total_fantasy_points"] = MetadataValue.float(round(total_points, 2))
        metadata["total_ppr_points"] = MetadataValue.float(round(total_ppr_points, 2))
        metadata["avg_fantasy_points"] = MetadataValue.float(round(avg_points, 2))
        metadata["avg_ppr_points"] = MetadataValue.float(round(avg_ppr_points, 2))

        # Top performers
        top_scorer = df.loc[df['fantasy_points_ppr'].idxmax()]
        metadata["top_scorer"] = MetadataValue.text(
            f"{top_scorer['player_name']} ({top_scorer['position']}) - {top_scorer['fantasy_points_ppr']:.1f} pts"
        )

        # Position breakdown
        position_counts = df['position'].value_counts().to_dict()
        position_breakdown = ", ".join([f"{pos}: {count}" for pos, count in position_counts.items()])
        metadata["positions_breakdown"] = MetadataValue.text(position_breakdown)

        # Games played statistics
        active_players = df[df['games_played'] > 0]
        bye_week_players = df[df['games_played'] == 0]

        metadata["active_players"] = MetadataValue.int(len(active_players))
        metadata["bye_week_players"] = MetadataValue.int(len(bye_week_players))

        # Data quality metrics
        metadata["data_completeness"] = MetadataValue.float(
            round((len(df) - df.isnull().sum().sum() / len(df.columns)) / len(df) * 100, 2)
        )
    else:
        # Empty dataset metadata
        metadata["total_fantasy_points"] = MetadataValue.float(0.0)
        metadata["avg_fantasy_points"] = MetadataValue.float(0.0)
        metadata["top_scorer"] = MetadataValue.text("No players")
        metadata["positions_breakdown"] = MetadataValue.text("No data")
        metadata["active_players"] = MetadataValue.int(0)
        metadata["bye_week_players"] = MetadataValue.int(0)
        metadata["data_completeness"] = MetadataValue.float(0.0)

    # Validation results
    metadata["validation_errors"] = MetadataValue.int(len(validation_errors))
    metadata["validation_status"] = MetadataValue.text(
        "success" if len(validation_errors) == 0 else f"warnings ({len(validation_errors)} errors)"
    )

    # Data freshness
    metadata["data_freshness"] = MetadataValue.text("fresh")
    metadata["data_source"] = MetadataValue.text("Sleeper API")

    return metadata


# Export for use in other modules
__all__ = ["weekly_2025_asset", "weekly_2025_partitions"]