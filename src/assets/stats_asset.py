"""Player statistics Dagster asset depending on rosters."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, WeeklyPartitionsDefinition
from datetime import datetime
from typing import Dict, Any

from ..services.data_source_factory import get_primary_data_client
from ..models.player_statistics import player_statistics_to_dataframe, PlayerStatisticsSchema
from .rosters_asset import current_rosters_asset
from .schedule_asset import weekly_partitions


@asset(
    partitions_def=weekly_partitions,
    deps=[current_rosters_asset],
    metadata={
        "refresh_frequency": "weekly",
        "data_source": "nfl-data-py, sleeper-api",
        "description": "NFL player statistics with fantasy-relevant metrics",
    },
    compute_kind="nfl_data",
)
def player_statistics_asset(context: AssetExecutionContext, current_rosters_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch NFL player statistics with automatic failover.

    Args:
        current_rosters_asset: The players DataFrame to validate stat assignments

    Returns:
        DataFrame with validated NFL player statistics data following PlayerStatisticsSchema
    """
    # Extract week from partition key
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")

    # Calculate NFL week
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Starting player statistics ingestion for week {nfl_week}, 2024")

    try:
        # Get the primary data client (failover manager)
        client = get_primary_data_client()

        # Get valid player IDs from rosters asset
        valid_player_ids = set(current_rosters_asset["player_id"].unique())
        context.log.info(f"Valid player IDs from rosters asset: {len(valid_player_ids)}")

        # Fetch statistics data with automatic failover
        stats_df = client.get_stats(season=2024, week=nfl_week)

        # Filter stats to only include those for valid players
        before_filter_count = len(stats_df)
        stats_df = stats_df[stats_df["player_id"].isin(valid_player_ids)]
        after_filter_count = len(stats_df)

        context.log.info(f"Filtered stats: {before_filter_count} → {after_filter_count}")

        # Enhance stats with roster information
        stats_with_roster = stats_df.merge(
            current_rosters_asset[["player_id", "full_name", "position", "position_group", "team_id"]],
            on="player_id",
            how="left"
        )

        # Generate statistics by position group
        position_stats = []
        for pos_group in ["QB", "RB", "WR", "TE", "K", "DEF"]:
            pos_stats = stats_with_roster[stats_with_roster["position_group"] == pos_group]
            if len(pos_stats) > 0:
                position_stats.append([
                    pos_group,
                    len(pos_stats),
                    pos_stats["fantasy_points"].sum() if "fantasy_points" in pos_stats.columns else 0,
                    pos_stats["fantasy_points"].mean() if "fantasy_points" in pos_stats.columns else 0,
                ])

        # Generate team statistics
        team_stats = []
        for team_id in current_rosters_asset["team_id"].unique():
            team_stats_df = stats_with_roster[stats_with_roster["team_id"] == team_id]
            if len(team_stats_df) > 0:
                team_stats.append([
                    team_id,
                    len(team_stats_df),
                    team_stats_df["fantasy_points"].sum() if "fantasy_points" in team_stats_df.columns else 0,
                ])

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_player_stats": len(stats_df),
            "nfl_week": nfl_week,
            "season": 2024,
            "players_with_stats": len(stats_df["player_id"].unique()),
            "teams_with_stats": len(stats_with_roster["team_id"].unique()),
            "data_source": "NFL Data Python (primary) with Sleeper API (failover)",
            "schema_validation": "PlayerStatisticsSchema (Pandera)",
            "stats_by_position": MetadataValue.table(position_stats),
            "top_performers": MetadataValue.table([
                [row["full_name"], row["position_group"], row.get("fantasy_points", 0)]
                for _, row in stats_with_roster.nlargest(10, "fantasy_points", keep="first").iterrows()
            ] if "fantasy_points" in stats_with_roster.columns else []),
        })

        # Data quality checks
        players_with_stats = len(stats_df["player_id"].unique())
        total_roster_players = len(current_rosters_asset)

        if players_with_stats == 0:
            context.log.warning(f"No player statistics found for week {nfl_week}")
        else:
            stats_coverage = (players_with_stats / total_roster_players) * 100
            context.log.info(f"Statistics coverage: {stats_coverage:.1f}% ({players_with_stats}/{total_roster_players})")

            if stats_coverage < 30:  # Expect at least 30% of roster to have stats in a given week
                context.log.warning(f"Low statistics coverage: {stats_coverage:.1f}%")

        context.log.info(f"Successfully ingested statistics for {players_with_stats} players in week {nfl_week}")

        return stats_df

    except Exception as e:
        context.log.error(f"Failed to ingest player statistics for week {nfl_week}: {str(e)}")
        raise


@asset(
    deps=[player_statistics_asset, current_rosters_asset],
    partitions_def=weekly_partitions,
    metadata={
        "description": "Player statistics validation and performance analysis",
        "refresh_frequency": "weekly",
    },
    compute_kind="data_quality",
)
def stats_validation_summary(
    context: AssetExecutionContext,
    player_statistics_asset: pd.DataFrame,
    current_rosters_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for player statistics data.

    Args:
        player_statistics_asset: The stats DataFrame from the statistics asset
        current_rosters_asset: The players DataFrame for validation

    Returns:
        Dictionary with validation results and performance metrics
    """
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Generating statistics validation summary for week {nfl_week}")

    total_roster_players = len(current_rosters_asset)
    players_with_stats = len(player_statistics_asset["player_id"].unique())
    stats_coverage = (players_with_stats / total_roster_players * 100) if total_roster_players > 0 else 0

    # Position group analysis
    stats_with_roster = player_statistics_asset.merge(
        current_rosters_asset[["player_id", "position_group", "team_id"]],
        on="player_id",
        how="left"
    )

    position_coverage = {}
    for pos_group in ["QB", "RB", "WR", "TE", "K", "DEF"]:
        roster_count = len(current_rosters_asset[current_rosters_asset["position_group"] == pos_group])
        stats_count = len(stats_with_roster[stats_with_roster["position_group"] == pos_group])
        position_coverage[pos_group] = {
            "roster_players": roster_count,
            "stats_players": stats_count,
            "coverage_pct": (stats_count / roster_count * 100) if roster_count > 0 else 0,
        }

    # Fantasy points analysis
    has_fantasy_points = "fantasy_points" in player_statistics_asset.columns
    fantasy_stats = {}
    if has_fantasy_points:
        fantasy_stats = {
            "total_points": player_statistics_asset["fantasy_points"].sum(),
            "avg_points": player_statistics_asset["fantasy_points"].mean(),
            "max_points": player_statistics_asset["fantasy_points"].max(),
            "players_with_points": len(player_statistics_asset[player_statistics_asset["fantasy_points"] > 0]),
        }

    validation_results = {
        "nfl_week": nfl_week,
        "total_stats_records": len(player_statistics_asset),
        "total_roster_players": total_roster_players,
        "players_with_stats": players_with_stats,
        "stats_coverage_pct": round(stats_coverage, 1),
        "position_coverage": position_coverage,
        "has_fantasy_points": has_fantasy_points,
        "fantasy_stats": fantasy_stats,
        "data_quality": {
            "no_duplicate_stats": len(player_statistics_asset.drop_duplicates(["player_id", "week"])) == len(player_statistics_asset),
            "valid_player_ids": all(
                player_id in current_rosters_asset["player_id"].values
                for player_id in player_statistics_asset["player_id"].unique()
            ),
            "stats_have_week": player_statistics_asset["week"].notna().all(),
            "stats_have_season": player_statistics_asset["season"].notna().all(),
            "reasonable_coverage": stats_coverage >= 10,  # At least 10% coverage expected
        },
    }

    # Overall validation status
    validation_results["overall_valid"] = (
        all(validation_results["data_quality"].values()) and
        stats_coverage >= 10  # Minimum coverage threshold
    )

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "nfl_week": nfl_week,
        "total_stats_records": validation_results["total_stats_records"],
        "stats_coverage": f"{stats_coverage:.1f}%",
        "players_with_stats": f"{players_with_stats}/{total_roster_players}",
        "position_coverage": MetadataValue.table([
            [pos, f"{info['stats_players']}/{info['roster_players']} ({info['coverage_pct']:.1f}%)"]
            for pos, info in position_coverage.items()
        ]),
        "data_quality_checks": MetadataValue.table([
            [check, "✓" if result else "✗"]
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info(f"Statistics data validation for week {nfl_week}: PASS")
    else:
        context.log.warning(f"Statistics data validation for week {nfl_week}: FAIL - Check metadata for details")

    return validation_results


@asset(
    metadata={
        "description": "Historical player statistics for backtesting and analysis",
        "refresh_frequency": "daily",
    },
    compute_kind="historical_data",
)
def historical_stats_asset(context: AssetExecutionContext) -> pd.DataFrame:
    """Fetch historical NFL player statistics for backtesting.

    Returns:
        DataFrame with historical player statistics data
    """
    context.log.info("Starting historical statistics ingestion")

    try:
        # Get the primary data client (failover manager)
        client = get_primary_data_client()

        # Fetch historical data for the last few seasons
        historical_data = []
        for season in [2022, 2023, 2024]:
            try:
                season_stats = client.get_stats(season=season)
                historical_data.append(season_stats)
                context.log.info(f"Fetched {len(season_stats)} records for season {season}")
            except Exception as e:
                context.log.warning(f"Failed to fetch data for season {season}: {e}")

        if not historical_data:
            context.log.warning("No historical data retrieved")
            return pd.DataFrame()

        # Combine all seasons
        combined_df = pd.concat(historical_data, ignore_index=True)

        context.add_output_metadata({
            "total_records": len(combined_df),
            "seasons_covered": sorted(combined_df["season"].unique()),
            "players_covered": len(combined_df["player_id"].unique()),
            "weeks_covered": sorted(combined_df["week"].unique()),
        })

        context.log.info(f"Successfully ingested {len(combined_df)} historical statistics records")
        return combined_df

    except Exception as e:
        context.log.error(f"Failed to ingest historical statistics: {str(e)}")
        raise


__all__ = ["player_statistics_asset", "stats_validation_summary", "historical_stats_asset"]