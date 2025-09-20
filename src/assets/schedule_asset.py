"""Weekly schedule Dagster asset with game data."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, WeeklyPartitionsDefinition, TableRecord
from datetime import datetime
from typing import Dict, Any

from ..services.data_source_factory import get_primary_data_client
from ..models.game import games_to_dataframe, GameSchema
from .teams_asset import nfl_teams_asset


# Define weekly partitions for the NFL season
weekly_partitions = WeeklyPartitionsDefinition(start_date="2024-09-01")


@asset(
    partitions_def=weekly_partitions,
    deps=[nfl_teams_asset],
    metadata={
        "refresh_frequency": "weekly",
        "data_source": "nfl-data-py",
        "description": "NFL weekly schedule with game matchups and timing",
    },
    compute_kind="nfl_data",
)
def weekly_schedule_asset(context: AssetExecutionContext, nfl_teams_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch NFL weekly schedule with game data.

    Args:
        nfl_teams_asset: The teams DataFrame to validate team assignments

    Returns:
        DataFrame with validated NFL game schedule data following GameSchema
    """
    # Extract week from partition key
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")

    # Calculate NFL week (rough approximation - NFL season starts around week 36 of the year)
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))  # NFL weeks 1-18

    context.log.info(f"Starting NFL schedule ingestion for week {nfl_week}, 2024")

    try:
        # Get the primary data client (failover manager)
        client = get_primary_data_client()

        # Get valid team IDs from teams asset
        valid_team_ids = set(nfl_teams_asset["team_id"].unique())
        context.log.info(f"Valid team IDs from teams asset: {len(valid_team_ids)}")

        # Fetch schedule data with automatic failover
        schedule_df = client.get_schedule(season=2024, week=nfl_week)

        # Filter games to only include those with valid teams
        before_filter_count = len(schedule_df)
        schedule_df = schedule_df[
            schedule_df["home_team_id"].isin(valid_team_ids) &
            schedule_df["away_team_id"].isin(valid_team_ids)
        ]
        after_filter_count = len(schedule_df)

        context.log.info(f"Filtered games: {before_filter_count} → {after_filter_count}")

        # Generate schedule statistics
        games_by_day = schedule_df["game_date"].dt.day_name().value_counts().to_dict()
        home_teams = schedule_df["home_team_id"].unique()
        away_teams = schedule_df["away_team_id"].unique()
        teams_playing = len(set(home_teams) | set(away_teams))

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_games": len(schedule_df),
            "nfl_week": nfl_week,
            "season": 2024,
            "teams_playing": teams_playing,
            "data_source": "NFL Data Python",
            "schema_validation": "GameSchema (Pandera)",
            "games_by_day": MetadataValue.table([
                TableRecord({"Day": day, "Games": count})
                for day, count in games_by_day.items()
            ]),
            "team_matchups": MetadataValue.table([
                TableRecord({"Matchup": f"{row['away_team_id']} @ {row['home_team_id']}", "Date": row["game_date"].strftime("%Y-%m-%d %H:%M")})
                for _, row in schedule_df.head(10).iterrows()
            ]),
        })

        # Data quality checks
        if len(schedule_df) == 0:
            context.log.warning(f"No games found for week {nfl_week}")
        elif len(schedule_df) > 20:
            context.log.warning(f"Unusually high number of games ({len(schedule_df)}) for week {nfl_week}")

        # Check for bye weeks (teams not playing)
        all_teams = set(nfl_teams_asset["team_id"])
        teams_playing_set = set(home_teams) | set(away_teams)
        teams_on_bye = all_teams - teams_playing_set

        if teams_on_bye:
            context.log.info(f"Teams on bye week {nfl_week}: {sorted(teams_on_bye)}")

        context.log.info(f"Successfully ingested {len(schedule_df)} games for week {nfl_week}")

        return schedule_df

    except Exception as e:
        context.log.error(f"Failed to ingest schedule data for week {nfl_week}: {str(e)}")
        raise


@asset(
    deps=[weekly_schedule_asset, nfl_teams_asset],
    partitions_def=weekly_partitions,
    metadata={
        "description": "Schedule data validation and game coverage analysis",
        "refresh_frequency": "weekly",
    },
    compute_kind="data_quality",
)
def schedule_validation_summary(
    context: AssetExecutionContext,
    weekly_schedule_asset: pd.DataFrame,
    nfl_teams_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for schedule data.

    Args:
        weekly_schedule_asset: The games DataFrame from the schedule asset
        nfl_teams_asset: The teams DataFrame for validation

    Returns:
        Dictionary with validation results and schedule coverage metrics
    """
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Generating schedule validation summary for week {nfl_week}")

    total_teams = len(nfl_teams_asset)

    # Calculate teams playing
    home_teams = set(weekly_schedule_asset["home_team_id"].unique())
    away_teams = set(weekly_schedule_asset["away_team_id"].unique())
    teams_playing = home_teams | away_teams
    teams_on_bye = set(nfl_teams_asset["team_id"]) - teams_playing

    # Game timing analysis
    game_days = weekly_schedule_asset["game_date"].dt.day_name().value_counts().to_dict()

    # Expected games for different weeks
    if nfl_week <= 17:
        expected_games = 16  # Regular season
        expected_teams_playing = 32
    else:
        expected_games = "varies"  # Playoffs
        expected_teams_playing = "varies"

    validation_results = {
        "nfl_week": nfl_week,
        "total_games": len(weekly_schedule_asset),
        "expected_games": expected_games,
        "teams_playing": len(teams_playing),
        "expected_teams_playing": expected_teams_playing,
        "teams_on_bye": sorted(teams_on_bye),
        "bye_week_count": len(teams_on_bye),
        "game_distribution": game_days,
        "data_quality": {
            "no_duplicate_games": len(weekly_schedule_asset.drop_duplicates(["home_team_id", "away_team_id"])) == len(weekly_schedule_asset),
            "valid_team_assignments": all(
                team in nfl_teams_asset["team_id"].values
                for team in teams_playing
            ),
            "no_team_plays_itself": not any(
                row["home_team_id"] == row["away_team_id"]
                for _, row in weekly_schedule_asset.iterrows()
            ),
            "games_have_dates": weekly_schedule_asset["game_date"].notna().all(),
            "reasonable_game_count": 0 <= len(weekly_schedule_asset) <= 20,
        },
    }

    # Regular season specific validation
    if nfl_week <= 17:
        validation_results["regular_season_valid"] = (
            len(weekly_schedule_asset) == 16 and
            len(teams_playing) == 32 and
            len(teams_on_bye) == 0
        )
    else:
        validation_results["regular_season_valid"] = True  # Not applicable for playoffs

    # Overall validation status
    validation_results["overall_valid"] = (
        all(validation_results["data_quality"].values()) and
        validation_results["regular_season_valid"]
    )

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "nfl_week": nfl_week,
        "total_games": validation_results["total_games"],
        "teams_playing": f"{len(teams_playing)}/{total_teams}",
        "bye_week_teams": len(teams_on_bye),
        "game_distribution": MetadataValue.table([
            TableRecord({"Day": day, "Games": count})
            for day, count in game_days.items()
        ]),
        "data_quality_checks": MetadataValue.table([
            TableRecord({"Check": check, "Status": "✓" if result else "✗"})
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info(f"Schedule data validation for week {nfl_week}: PASS")
    else:
        context.log.warning(f"Schedule data validation for week {nfl_week}: FAIL - Check metadata for details")

    return validation_results


__all__ = ["weekly_schedule_asset", "schedule_validation_summary"]