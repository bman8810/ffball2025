"""Current rosters Dagster asset depending on teams asset."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, TableRecord
from typing import Dict, Any

from ..services.data_source_factory import get_primary_data_client
from ..models.player import players_to_dataframe, PlayerSchema
from .teams_asset import nfl_teams_asset


@asset(
    deps=[nfl_teams_asset],
    metadata={
        "refresh_frequency": "daily",
        "data_source": "nfl-data-py, sleeper-api",
        "description": "Current NFL player rosters with position and team assignments",
    },
    compute_kind="nfl_data",
)
def current_rosters_asset(context: AssetExecutionContext, nfl_teams_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch current NFL player rosters with automatic failover.

    Args:
        nfl_teams_asset: The teams DataFrame to validate roster team assignments

    Returns:
        DataFrame with validated NFL player roster data following PlayerSchema
    """
    context.log.info("Starting current rosters data ingestion")

    try:
        # Get the primary data client (failover manager)
        client = get_primary_data_client()

        # Get valid team IDs from teams asset
        valid_team_ids = set(nfl_teams_asset["team_id"].unique())
        context.log.info(f"Valid team IDs from teams asset: {len(valid_team_ids)}")

        # Fetch players data with automatic failover
        players_df = client.get_players(season=2024)

        # Filter players to only include those on valid teams
        before_filter_count = len(players_df)
        players_df = players_df[players_df["team_id"].isin(valid_team_ids)]
        after_filter_count = len(players_df)

        context.log.info(f"Filtered players: {before_filter_count} → {after_filter_count}")

        # Generate roster statistics by team
        roster_stats = []
        for team_id in valid_team_ids:
            team_players = players_df[players_df["team_id"] == team_id]
            roster_stats.append([
                team_id,
                len(team_players),
                len(team_players[team_players["position_group"] == "QB"]),
                len(team_players[team_players["position_group"] == "RB"]),
                len(team_players[team_players["position_group"] == "WR"]),
                len(team_players[team_players["position_group"] == "TE"]),
                len(team_players[team_players["position_group"] == "K"]),
                len(team_players[team_players["position_group"] == "DEF"]),
            ])

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_players": len(players_df),
            "teams_with_players": len(players_df["team_id"].unique()),
            "data_source": "NFL Data Python (primary) with Sleeper API (failover)",
            "schema_validation": "PlayerSchema (Pandera)",
            "players_by_position_group": MetadataValue.table([
                TableRecord({"Position Group": pos_group, "Count": len(players_df[players_df["position_group"] == pos_group])})
                for pos_group in ["QB", "RB", "WR", "TE", "K", "DEF"]
            ]),
            "roster_summary": MetadataValue.table([
                TableRecord({
                    "Team": stats[0], "Total": stats[1], "QB": stats[2],
                    "RB": stats[3], "WR": stats[4], "TE": stats[5],
                    "K": stats[6], "DEF": stats[7]
                })
                for stats in roster_stats[:10]
            ]),  # Show first 10 teams
        })

        # Data quality checks
        teams_with_players = len(players_df["team_id"].unique())
        if teams_with_players < 32:
            context.log.warning(f"Only {teams_with_players} teams have players, expected 32")

        # Check for reasonable roster sizes
        avg_roster_size = len(players_df) / teams_with_players if teams_with_players > 0 else 0
        if avg_roster_size < 20:
            context.log.warning(f"Average roster size is {avg_roster_size:.1f}, seems low")

        context.log.info(f"Successfully ingested {len(players_df)} players across {teams_with_players} teams")

        return players_df

    except Exception as e:
        context.log.error(f"Failed to ingest current rosters data: {str(e)}")
        raise


@asset(
    deps=[current_rosters_asset, nfl_teams_asset],
    metadata={
        "description": "Roster data validation and team coverage analysis",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def roster_validation_summary(
    context: AssetExecutionContext,
    current_rosters_asset: pd.DataFrame,
    nfl_teams_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for roster data.

    Args:
        current_rosters_asset: The players DataFrame from the rosters asset
        nfl_teams_asset: The teams DataFrame for validation

    Returns:
        Dictionary with validation results and roster coverage metrics
    """
    context.log.info("Generating roster data validation summary")

    total_teams = len(nfl_teams_asset)
    teams_with_players = len(current_rosters_asset["team_id"].unique())

    # Position group analysis
    position_counts = current_rosters_asset["position_group"].value_counts().to_dict()

    # Team coverage analysis
    teams_without_players = set(nfl_teams_asset["team_id"]) - set(current_rosters_asset["team_id"])

    # Roster size analysis by team
    roster_sizes = current_rosters_asset["team_id"].value_counts()
    min_roster_size = roster_sizes.min() if len(roster_sizes) > 0 else 0
    max_roster_size = roster_sizes.max() if len(roster_sizes) > 0 else 0
    avg_roster_size = roster_sizes.mean() if len(roster_sizes) > 0 else 0

    validation_results = {
        "total_players": len(current_rosters_asset),
        "total_teams": total_teams,
        "teams_with_players": teams_with_players,
        "team_coverage_percentage": (teams_with_players / total_teams * 100) if total_teams > 0 else 0,
        "teams_without_players": list(teams_without_players),
        "position_groups": position_counts,
        "roster_sizes": {
            "min": int(min_roster_size),
            "max": int(max_roster_size),
            "avg": round(avg_roster_size, 1),
        },
        "data_quality": {
            "no_duplicate_players": len(current_rosters_asset["player_id"].unique()) == len(current_rosters_asset),
            "all_teams_have_qb": all(
                len(current_rosters_asset[
                    (current_rosters_asset["team_id"] == team_id) &
                    (current_rosters_asset["position_group"] == "QB")
                ]) > 0
                for team_id in current_rosters_asset["team_id"].unique()
            ),
            "reasonable_roster_sizes": min_roster_size >= 10 and max_roster_size <= 100,
            "all_players_have_teams": current_rosters_asset["team_id"].notna().all(),
            "all_players_have_positions": current_rosters_asset["position"].notna().all(),
        },
    }

    # Overall validation status
    validation_results["overall_valid"] = (
        validation_results["team_coverage_percentage"] >= 90 and  # At least 90% team coverage
        all(validation_results["data_quality"].values())
    )

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "total_players": validation_results["total_players"],
        "team_coverage": f"{validation_results['team_coverage_percentage']:.1f}%",
        "teams_with_players": f"{teams_with_players}/{total_teams}",
        "position_distribution": MetadataValue.table([
            TableRecord({"Position Group": pos_group, "Count": count})
            for pos_group, count in position_counts.items()
        ]),
        "data_quality_checks": MetadataValue.table([
            TableRecord({"Check": check, "Status": "✓" if result else "✗"})
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info("Roster data validation: PASS")
    else:
        context.log.warning("Roster data validation: FAIL - Check metadata for details")

    return validation_results


__all__ = ["current_rosters_asset", "roster_validation_summary"]