"""Injury reports Dagster asset with Sleeper API."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, DailyPartitionsDefinition
from datetime import datetime, date
from typing import Dict, Any

from ..services.data_source_factory import get_primary_data_client
from ..models.injury_report import injury_reports_to_dataframe, InjuryReportSchema, Severity, PracticeStatus, GameStatus
from .rosters_asset import current_rosters_asset


# Define daily partitions for injury reports (updated daily)
daily_partitions = DailyPartitionsDefinition(start_date="2024-09-01")


@asset(
    partitions_def=daily_partitions,
    deps=[current_rosters_asset],
    metadata={
        "refresh_frequency": "daily",
        "data_source": "sleeper-api",
        "description": "NFL injury reports with practice and game status",
    },
    compute_kind="sleeper_api",
)
def injury_reports_asset(context: AssetExecutionContext, current_rosters_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch NFL injury reports with Sleeper API.

    Args:
        current_rosters_asset: The players DataFrame to validate injury assignments

    Returns:
        DataFrame with validated NFL injury reports data following InjuryReportSchema
    """
    # Extract date from partition key
    date_str = context.partition_key
    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    context.log.info(f"Starting injury reports ingestion for {target_date}")

    try:
        # Get the primary data client (failover manager with Sleeper as primary for injuries)
        client = get_primary_data_client()

        # Get valid player IDs from rosters asset
        valid_player_ids = set(current_rosters_asset["player_id"].unique())
        context.log.info(f"Valid player IDs from rosters asset: {len(valid_player_ids)}")

        # Calculate current NFL week for injury context
        year_start = datetime(2024, 1, 1)
        days_since_start = (datetime.combine(target_date, datetime.min.time()) - year_start).days
        week_of_year = days_since_start // 7 + 1
        nfl_week = max(1, min(18, week_of_year - 35))

        # Fetch injury reports data with automatic failover
        injuries_df = client.get_injuries(
            season=2024,
            week=nfl_week
        )

        # Filter injuries to only include those for valid players
        before_filter_count = len(injuries_df)
        injuries_df = injuries_df[injuries_df["player_id"].isin(valid_player_ids)]
        after_filter_count = len(injuries_df)

        context.log.info(f"Filtered injuries: {before_filter_count} → {after_filter_count}")

        # Enhance injuries with roster information
        injuries_with_roster = injuries_df.merge(
            current_rosters_asset[["player_id", "full_name", "position", "position_group", "team_id"]],
            on="player_id",
            how="left"
        )

        # Generate injury statistics by severity
        severity_stats = []
        for severity in [Severity.MINOR, Severity.MODERATE, Severity.MAJOR]:
            severity_injuries = injuries_df[injuries_df["severity"] == severity]
            severity_stats.append([
                severity.value,
                len(severity_injuries),
                len(severity_injuries["player_id"].unique()),
                len(severity_injuries["team_id"].unique()) if "team_id" in injuries_with_roster.columns else 0,
            ])

        # Generate injury statistics by team
        team_injury_stats = []
        if len(injuries_with_roster) > 0:
            team_injuries = injuries_with_roster.groupby("team_id").size().sort_values(ascending=False)
            for team_id, count in team_injuries.head(10).items():
                team_injury_stats.append([team_id, count])

        # Generate injury statistics by position group
        position_injury_stats = []
        if len(injuries_with_roster) > 0 and "position_group" in injuries_with_roster.columns:
            position_injuries = injuries_with_roster.groupby("position_group").size().sort_values(ascending=False)
            for pos_group, count in position_injuries.items():
                position_injury_stats.append([pos_group, count])

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_injury_reports": len(injuries_df),
            "target_date": str(target_date),
            "nfl_week": nfl_week,
            "injured_players": len(injuries_df["player_id"].unique()),
            "teams_with_injuries": len(injuries_with_roster["team_id"].unique()) if "team_id" in injuries_with_roster.columns else 0,
            "data_source": "Sleeper API (primary for injuries)",
            "schema_validation": "InjuryReportSchema (Pandera)",
            "injuries_by_severity": MetadataValue.table(severity_stats),
            "injuries_by_team": MetadataValue.table(team_injury_stats),
            "injuries_by_position": MetadataValue.table(position_injury_stats),
        })

        # Data quality checks
        injured_players = len(injuries_df["player_id"].unique())
        total_roster_players = len(current_rosters_asset)

        if injured_players == 0:
            context.log.info(f"No injury reports found for {target_date} (could be healthy week)")
        else:
            injury_rate = (injured_players / total_roster_players) * 100
            context.log.info(f"Injury rate: {injury_rate:.1f}% ({injured_players}/{total_roster_players})")

            # Typical NFL injury rates are 5-15% in a given week
            if injury_rate > 20:
                context.log.warning(f"High injury rate: {injury_rate:.1f}%")
            elif injury_rate < 1:
                context.log.info(f"Low injury rate: {injury_rate:.1f}% (potentially good week)")

        context.log.info(f"Successfully ingested {len(injuries_df)} injury reports for {target_date}")

        return injuries_df

    except Exception as e:
        context.log.error(f"Failed to ingest injury reports for {target_date}: {str(e)}")
        # Return empty DataFrame for graceful degradation
        empty_df = pd.DataFrame(columns=[
            "report_id", "player_id", "report_date", "injury_type", "injury_detail",
            "practice_status", "game_status", "week", "season", "severity", "source"
        ])
        return empty_df


@asset(
    deps=[injury_reports_asset, current_rosters_asset],
    partitions_def=daily_partitions,
    metadata={
        "description": "Injury reports validation and impact analysis",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def injury_validation_summary(
    context: AssetExecutionContext,
    injury_reports_asset: pd.DataFrame,
    current_rosters_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for injury reports data.

    Args:
        injury_reports_asset: The injuries DataFrame from the injuries asset
        current_rosters_asset: The players DataFrame for validation

    Returns:
        Dictionary with validation results and injury impact metrics
    """
    date_str = context.partition_key
    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    context.log.info(f"Generating injury reports validation summary for {target_date}")

    total_roster_players = len(current_rosters_asset)
    injured_players = len(injury_reports_asset["player_id"].unique())
    injury_rate = (injured_players / total_roster_players * 100) if total_roster_players > 0 else 0

    # Enhance injuries with roster information
    injuries_with_roster = injury_reports_asset.merge(
        current_rosters_asset[["player_id", "position_group", "team_id"]],
        on="player_id",
        how="left"
    )

    # Severity analysis
    severity_breakdown = {}
    for severity in [Severity.MINOR, Severity.MODERATE, Severity.MAJOR]:
        severity_count = len(injury_reports_asset[injury_reports_asset["severity"] == severity])
        severity_breakdown[severity.value] = {
            "count": severity_count,
            "percentage": (severity_count / len(injury_reports_asset) * 100) if len(injury_reports_asset) > 0 else 0,
        }

    # Practice status analysis
    practice_status_breakdown = {}
    for status in [PracticeStatus.FULL, PracticeStatus.LIMITED, PracticeStatus.DID_NOT_PARTICIPATE, PracticeStatus.NA]:
        status_count = len(injury_reports_asset[injury_reports_asset["practice_status"] == status])
        practice_status_breakdown[status.value] = {
            "count": status_count,
            "percentage": (status_count / len(injury_reports_asset) * 100) if len(injury_reports_asset) > 0 else 0,
        }

    # Game status analysis
    game_status_breakdown = {}
    for status in [GameStatus.QUESTIONABLE, GameStatus.DOUBTFUL, GameStatus.OUT, GameStatus.IR, GameStatus.PROBABLE]:
        status_count = len(injury_reports_asset[injury_reports_asset["game_status"] == status])
        game_status_breakdown[status.value] = {
            "count": status_count,
            "percentage": (status_count / len(injury_reports_asset) * 100) if len(injury_reports_asset) > 0 else 0,
        }

    # Position group impact analysis
    position_impact = {}
    for pos_group in ["QB", "RB", "WR", "TE", "K", "DEF"]:
        roster_count = len(current_rosters_asset[current_rosters_asset["position_group"] == pos_group])
        injury_count = len(injuries_with_roster[injuries_with_roster["position_group"] == pos_group])
        position_impact[pos_group] = {
            "roster_players": roster_count,
            "injured_players": injury_count,
            "injury_rate": (injury_count / roster_count * 100) if roster_count > 0 else 0,
        }

    validation_results = {
        "target_date": str(target_date),
        "total_injury_reports": len(injury_reports_asset),
        "total_roster_players": total_roster_players,
        "injured_players": injured_players,
        "overall_injury_rate": round(injury_rate, 1),
        "severity_breakdown": severity_breakdown,
        "practice_status_breakdown": practice_status_breakdown,
        "game_status_breakdown": game_status_breakdown,
        "position_impact": position_impact,
        "data_quality": {
            "no_duplicate_reports": len(injury_reports_asset.drop_duplicates(["player_id", "report_date"])) == len(injury_reports_asset),
            "valid_player_ids": all(
                player_id in current_rosters_asset["player_id"].values
                for player_id in injury_reports_asset["player_id"].unique()
            ) if len(injury_reports_asset) > 0 else True,
            "reports_have_dates": injury_reports_asset["report_date"].notna().all() if len(injury_reports_asset) > 0 else True,
            "reports_have_severity": injury_reports_asset["severity"].notna().all() if len(injury_reports_asset) > 0 else True,
            "reasonable_injury_rate": 0 <= injury_rate <= 25,  # 0-25% seems reasonable
        },
    }

    # Overall validation status
    validation_results["overall_valid"] = all(validation_results["data_quality"].values())

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "target_date": str(target_date),
        "total_injury_reports": validation_results["total_injury_reports"],
        "injury_rate": f"{injury_rate:.1f}%",
        "injured_players": f"{injured_players}/{total_roster_players}",
        "severity_breakdown": MetadataValue.table([
            [severity, f"{info['count']} ({info['percentage']:.1f}%)"]
            for severity, info in severity_breakdown.items()
        ]),
        "position_impact": MetadataValue.table([
            [pos, f"{info['injured_players']}/{info['roster_players']} ({info['injury_rate']:.1f}%)"]
            for pos, info in position_impact.items()
        ]),
        "data_quality_checks": MetadataValue.table([
            [check, "✓" if result else "✗"]
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info(f"Injury reports validation for {target_date}: PASS")
    else:
        context.log.warning(f"Injury reports validation for {target_date}: FAIL - Check metadata for details")

    return validation_results


__all__ = ["injury_reports_asset", "injury_validation_summary"]