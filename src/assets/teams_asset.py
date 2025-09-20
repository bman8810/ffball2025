"""NFL teams Dagster asset with nfl-data-py integration."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, TableRecord
from typing import Dict, Any

from ..services.data_source_factory import get_primary_data_client
from ..models.team import teams_to_dataframe, TeamSchema


@asset(
    metadata={
        "refresh_frequency": "daily",
        "data_source": "nfl-data-py",
        "description": "NFL team information including division, conference, and stadium details",
    },
    compute_kind="nfl_data",
)
def nfl_teams_asset(context: AssetExecutionContext) -> pd.DataFrame:
    """Fetch NFL team data with automatic caching and validation.

    Returns:
        DataFrame with validated NFL team data following TeamSchema
    """
    context.log.info("Starting NFL teams data ingestion")

    try:
        # Get the primary data client (failover manager)
        client = get_primary_data_client()

        # Fetch teams data with automatic failover
        teams_df = client.get_teams(season=2024)

        # Log metadata about the ingested data
        context.add_output_metadata({
            "num_teams": len(teams_df),
            "data_source": "NFL Data Python (primary) with Sleeper API (failover)",
            "schema_validation": "TeamSchema (Pandera)",
            "teams_count_by_conference": MetadataValue.table([
                TableRecord({"Conference": "AFC", "Count": len(teams_df[teams_df["conference"] == "AFC"])}),
                TableRecord({"Conference": "NFC", "Count": len(teams_df[teams_df["conference"] == "NFC"])}),
            ]),
            "teams_count_by_division": MetadataValue.table([
                TableRecord({"Division": "North", "Count": len(teams_df[teams_df["division"] == "North"])}),
                TableRecord({"Division": "South", "Count": len(teams_df[teams_df["division"] == "South"])}),
                TableRecord({"Division": "East", "Count": len(teams_df[teams_df["division"] == "East"])}),
                TableRecord({"Division": "West", "Count": len(teams_df[teams_df["division"] == "West"])}),
            ]),
        })

        # Validate data quality
        if len(teams_df) != 32:
            context.log.warning(f"Expected 32 teams, got {len(teams_df)}")

        afc_count = len(teams_df[teams_df["conference"] == "AFC"])
        nfc_count = len(teams_df[teams_df["conference"] == "NFC"])

        if afc_count != 16 or nfc_count != 16:
            context.log.warning(f"Expected 16 teams per conference, got AFC: {afc_count}, NFC: {nfc_count}")

        context.log.info(f"Successfully ingested {len(teams_df)} NFL teams")

        return teams_df

    except Exception as e:
        context.log.error(f"Failed to ingest NFL teams data: {str(e)}")
        raise


@asset(
    deps=[nfl_teams_asset],
    metadata={
        "description": "Teams data validation summary",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def teams_validation_summary(context: AssetExecutionContext, nfl_teams_asset: pd.DataFrame) -> Dict[str, Any]:
    """Generate validation summary for teams data.

    Args:
        nfl_teams_asset: The teams DataFrame from the teams asset

    Returns:
        Dictionary with validation results and data quality metrics
    """
    context.log.info("Generating teams data validation summary")

    # Perform comprehensive validation
    validation_results = {
        "total_teams": len(nfl_teams_asset),
        "expected_teams": 32,
        "teams_valid": len(nfl_teams_asset) == 32,
        "conferences": {
            "AFC": len(nfl_teams_asset[nfl_teams_asset["conference"] == "AFC"]),
            "NFC": len(nfl_teams_asset[nfl_teams_asset["conference"] == "NFC"]),
        },
        "divisions": {
            "North": len(nfl_teams_asset[nfl_teams_asset["division"] == "North"]),
            "South": len(nfl_teams_asset[nfl_teams_asset["division"] == "South"]),
            "East": len(nfl_teams_asset[nfl_teams_asset["division"] == "East"]),
            "West": len(nfl_teams_asset[nfl_teams_asset["division"] == "West"]),
        },
        "data_quality": {
            "no_duplicates": len(nfl_teams_asset["team_id"].unique()) == len(nfl_teams_asset),
            "no_missing_cities": nfl_teams_asset["city"].notna().all(),
            "no_missing_stadiums": nfl_teams_asset["stadium"].notna().all(),
            "valid_bye_weeks": nfl_teams_asset["bye_week"].between(1, 18).all(),
        },
    }

    # Check conference balance
    validation_results["conferences_balanced"] = (
        validation_results["conferences"]["AFC"] == 16 and
        validation_results["conferences"]["NFC"] == 16
    )

    # Check division balance
    validation_results["divisions_balanced"] = all(
        count == 8 for count in validation_results["divisions"].values()
    )

    # Overall validation status
    validation_results["overall_valid"] = (
        validation_results["teams_valid"] and
        validation_results["conferences_balanced"] and
        validation_results["divisions_balanced"] and
        all(validation_results["data_quality"].values())
    )

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "total_teams": validation_results["total_teams"],
        "conferences_balanced": validation_results["conferences_balanced"],
        "divisions_balanced": validation_results["divisions_balanced"],
        "data_quality_checks": MetadataValue.table([
            TableRecord({"Check": check, "Status": "✓" if result else "✗"})
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info("Teams data validation: PASS")
    else:
        context.log.warning("Teams data validation: FAIL - Check metadata for details")

    return validation_results


__all__ = ["nfl_teams_asset", "teams_validation_summary"]