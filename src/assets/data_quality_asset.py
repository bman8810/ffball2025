"""Data quality checks Dagster asset for comprehensive validation."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, WeeklyPartitionsDefinition
from datetime import datetime
from typing import Dict, Any, List

from .teams_asset import nfl_teams_asset
from .rosters_asset import current_rosters_asset, roster_validation_summary
from .schedule_asset import weekly_schedule_asset, schedule_validation_summary, weekly_partitions
from .stats_asset import player_statistics_asset, stats_validation_summary
from .vegas_lines_asset import vegas_lines_asset, vegas_lines_validation_summary
from .injuries_asset import injury_reports_asset, injury_validation_summary
from .weather_asset import weather_conditions_asset, weather_validation_summary


@asset(
    partitions_def=weekly_partitions,
    deps=[
        nfl_teams_asset,
        current_rosters_asset,
        weekly_schedule_asset,
        player_statistics_asset,
        vegas_lines_asset,
        injury_reports_asset,
        weather_conditions_asset,
        # Validation summaries
        roster_validation_summary,
        schedule_validation_summary,
        stats_validation_summary,
        vegas_lines_validation_summary,
        injury_validation_summary,
        weather_validation_summary,
    ],
    metadata={
        "description": "Comprehensive data quality checks across all NFL data assets",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def data_quality_checks(
    context: AssetExecutionContext,
    # Primary assets
    nfl_teams_asset: pd.DataFrame,
    current_rosters_asset: pd.DataFrame,
    weekly_schedule_asset: pd.DataFrame,
    player_statistics_asset: pd.DataFrame,
    vegas_lines_asset: pd.DataFrame,
    injury_reports_asset: pd.DataFrame,
    weather_conditions_asset: pd.DataFrame,
    # Validation summaries
    roster_validation_summary: Dict[str, Any],
    schedule_validation_summary: Dict[str, Any],
    stats_validation_summary: Dict[str, Any],
    vegas_lines_validation_summary: Dict[str, Any],
    injury_validation_summary: Dict[str, Any],
    weather_validation_summary: Dict[str, Any],
) -> Dict[str, Any]:
    """Comprehensive data quality validation across all NFL data assets.

    Args:
        All NFL data assets and their validation summaries

    Returns:
        Dictionary with comprehensive data quality metrics and validation results
    """
    # Extract week from partition key
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Running comprehensive data quality checks for week {nfl_week}")

    # Asset completeness checks
    asset_completeness = {
        "teams": len(nfl_teams_asset),
        "rosters": len(current_rosters_asset),
        "schedule": len(weekly_schedule_asset),
        "statistics": len(player_statistics_asset),
        "vegas_lines": len(vegas_lines_asset),
        "injuries": len(injury_reports_asset),
        "weather": len(weather_conditions_asset),
    }

    # Cross-asset consistency checks
    consistency_checks = {}

    # Check 1: All roster players belong to valid teams
    if len(current_rosters_asset) > 0 and len(nfl_teams_asset) > 0:
        valid_team_ids = set(nfl_teams_asset["team_id"])
        roster_team_ids = set(current_rosters_asset["team_id"])
        consistency_checks["rosters_have_valid_teams"] = roster_team_ids.issubset(valid_team_ids)
        consistency_checks["rosters_invalid_teams"] = list(roster_team_ids - valid_team_ids)
    else:
        consistency_checks["rosters_have_valid_teams"] = True
        consistency_checks["rosters_invalid_teams"] = []

    # Check 2: All schedule games use valid team IDs
    if len(weekly_schedule_asset) > 0 and len(nfl_teams_asset) > 0:
        valid_team_ids = set(nfl_teams_asset["team_id"])
        schedule_home_teams = set(weekly_schedule_asset["home_team_id"])
        schedule_away_teams = set(weekly_schedule_asset["away_team_id"])
        all_schedule_teams = schedule_home_teams | schedule_away_teams
        consistency_checks["schedule_has_valid_teams"] = all_schedule_teams.issubset(valid_team_ids)
        consistency_checks["schedule_invalid_teams"] = list(all_schedule_teams - valid_team_ids)
    else:
        consistency_checks["schedule_has_valid_teams"] = True
        consistency_checks["schedule_invalid_teams"] = []

    # Check 3: All player stats belong to valid roster players
    if len(player_statistics_asset) > 0 and len(current_rosters_asset) > 0:
        valid_player_ids = set(current_rosters_asset["player_id"])
        stats_player_ids = set(player_statistics_asset["player_id"])
        consistency_checks["stats_have_valid_players"] = stats_player_ids.issubset(valid_player_ids)
        consistency_checks["stats_invalid_players"] = len(stats_player_ids - valid_player_ids)
    else:
        consistency_checks["stats_have_valid_players"] = True
        consistency_checks["stats_invalid_players"] = 0

    # Check 4: All injury reports belong to valid roster players
    if len(injury_reports_asset) > 0 and len(current_rosters_asset) > 0:
        valid_player_ids = set(current_rosters_asset["player_id"])
        injury_player_ids = set(injury_reports_asset["player_id"])
        consistency_checks["injuries_have_valid_players"] = injury_player_ids.issubset(valid_player_ids)
        consistency_checks["injuries_invalid_players"] = len(injury_player_ids - valid_player_ids)
    else:
        consistency_checks["injuries_have_valid_players"] = True
        consistency_checks["injuries_invalid_players"] = 0

    # Check 5: Vegas lines reference valid scheduled games
    if len(vegas_lines_asset) > 0 and len(weekly_schedule_asset) > 0 and "game_id" in vegas_lines_asset.columns:
        valid_game_ids = set(weekly_schedule_asset["game_id"])
        lines_game_ids = set(vegas_lines_asset["game_id"])
        consistency_checks["vegas_lines_have_valid_games"] = lines_game_ids.issubset(valid_game_ids)
        consistency_checks["vegas_lines_invalid_games"] = len(lines_game_ids - valid_game_ids)
    else:
        consistency_checks["vegas_lines_have_valid_games"] = True
        consistency_checks["vegas_lines_invalid_games"] = 0

    # Check 6: Weather conditions reference valid scheduled games
    if len(weather_conditions_asset) > 0 and len(weekly_schedule_asset) > 0 and "game_id" in weather_conditions_asset.columns:
        valid_game_ids = set(weekly_schedule_asset["game_id"])
        weather_game_ids = set(weather_conditions_asset["game_id"])
        consistency_checks["weather_has_valid_games"] = weather_game_ids.issubset(valid_game_ids)
        consistency_checks["weather_invalid_games"] = len(weather_game_ids - valid_game_ids)
    else:
        consistency_checks["weather_has_valid_games"] = True
        consistency_checks["weather_invalid_games"] = 0

    # Validation summary aggregation
    validation_summaries = {
        "rosters": roster_validation_summary,
        "schedule": schedule_validation_summary,
        "statistics": stats_validation_summary,
        "vegas_lines": vegas_lines_validation_summary,
        "injuries": injury_validation_summary,
        "weather": weather_validation_summary,
    }

    # Calculate overall validation status
    individual_validations = [
        summary.get("overall_valid", False) for summary in validation_summaries.values()
    ]

    consistency_validations = [
        consistency_checks["rosters_have_valid_teams"],
        consistency_checks["schedule_has_valid_teams"],
        consistency_checks["stats_have_valid_players"],
        consistency_checks["injuries_have_valid_players"],
        consistency_checks["vegas_lines_have_valid_games"],
        consistency_checks["weather_has_valid_games"],
    ]

    # Expected data completeness thresholds
    completeness_checks = {
        "teams_complete": asset_completeness["teams"] >= 32,  # All 32 NFL teams
        "rosters_reasonable": asset_completeness["rosters"] >= 500,  # At least 500 total players
        "schedule_exists": asset_completeness["schedule"] >= 0,  # Games can be 0 in bye weeks
        "stats_reasonable": asset_completeness["statistics"] >= 50,  # At least 50 player stats
        "lines_available": True,  # Vegas lines are optional
        "injuries_tracked": True,  # Injuries are optional (could be healthy week)
        "weather_tracked": True,  # Weather is optional (indoor games, off-season)
    }

    # Critical errors that should fail the entire pipeline
    critical_errors = []

    if not consistency_checks["rosters_have_valid_teams"]:
        critical_errors.append(f"Roster players assigned to invalid teams: {consistency_checks['rosters_invalid_teams']}")

    if not consistency_checks["schedule_has_valid_teams"]:
        critical_errors.append(f"Schedule contains invalid teams: {consistency_checks['schedule_invalid_teams']}")

    if consistency_checks["stats_invalid_players"] > 50:  # Allow some tolerance
        critical_errors.append(f"Too many invalid player stats: {consistency_checks['stats_invalid_players']}")

    if consistency_checks["injuries_invalid_players"] > 20:  # Allow some tolerance
        critical_errors.append(f"Too many invalid injury reports: {consistency_checks['injuries_invalid_players']}")

    # Overall data quality score
    all_checks = individual_validations + consistency_validations + list(completeness_checks.values())
    passed_checks = sum(all_checks)
    total_checks = len(all_checks)
    quality_score = (passed_checks / total_checks * 100) if total_checks > 0 else 0

    # Compile final results
    data_quality_results = {
        "nfl_week": nfl_week,
        "timestamp": datetime.now().isoformat(),
        "overall_quality_score": round(quality_score, 1),
        "critical_errors": critical_errors,
        "has_critical_errors": len(critical_errors) > 0,
        "asset_completeness": asset_completeness,
        "completeness_checks": completeness_checks,
        "consistency_checks": consistency_checks,
        "validation_summaries": {
            name: {
                "overall_valid": summary.get("overall_valid", False),
                "total_records": summary.get("total_players", summary.get("total_games", summary.get("total_stats_records", summary.get("total_lines", summary.get("total_injury_reports", summary.get("total_weather_records", 0)))))),
            }
            for name, summary in validation_summaries.items()
        },
        "pipeline_health": {
            "individual_asset_failures": sum(1 for valid in individual_validations if not valid),
            "consistency_failures": sum(1 for valid in consistency_validations if not valid),
            "completeness_failures": sum(1 for valid in completeness_checks.values() if not valid),
        },
    }

    # Overall pipeline status
    data_quality_results["pipeline_status"] = (
        "HEALTHY" if quality_score >= 90 and len(critical_errors) == 0 else
        "DEGRADED" if quality_score >= 70 and len(critical_errors) == 0 else
        "UNHEALTHY"
    )

    # Generate detailed metadata tables
    asset_summary_table = [
        ["Asset", "Records", "Valid", "Status"]
    ]
    for asset_name, summary in validation_summaries.items():
        record_count = summary.get("total_players", summary.get("total_games", summary.get("total_stats_records", summary.get("total_lines", summary.get("total_injury_reports", summary.get("total_weather_records", 0))))))
        asset_summary_table.append([
            asset_name.title(),
            str(record_count),
            "✓" if summary.get("overall_valid", False) else "✗",
            "PASS" if summary.get("overall_valid", False) else "FAIL"
        ])

    consistency_table = [
        ["Check", "Status", "Issues"],
        ["Rosters → Teams", "✓" if consistency_checks["rosters_have_valid_teams"] else "✗", str(len(consistency_checks["rosters_invalid_teams"]))],
        ["Schedule → Teams", "✓" if consistency_checks["schedule_has_valid_teams"] else "✗", str(len(consistency_checks["schedule_invalid_teams"]))],
        ["Stats → Players", "✓" if consistency_checks["stats_have_valid_players"] else "✗", str(consistency_checks["stats_invalid_players"])],
        ["Injuries → Players", "✓" if consistency_checks["injuries_have_valid_players"] else "✗", str(consistency_checks["injuries_invalid_players"])],
        ["Vegas Lines → Games", "✓" if consistency_checks["vegas_lines_have_valid_games"] else "✗", str(consistency_checks["vegas_lines_invalid_games"])],
        ["Weather → Games", "✓" if consistency_checks["weather_has_valid_games"] else "✗", str(consistency_checks["weather_invalid_games"])],
    ]

    # Log comprehensive metadata
    context.add_output_metadata({
        "pipeline_status": data_quality_results["pipeline_status"],
        "overall_quality_score": f"{quality_score:.1f}%",
        "nfl_week": nfl_week,
        "critical_errors_count": len(critical_errors),
        "has_critical_errors": len(critical_errors) > 0,
        "asset_summary": MetadataValue.table(asset_summary_table),
        "consistency_checks": MetadataValue.table(consistency_table),
        "completeness_summary": MetadataValue.table([
            [check, "✓" if result else "✗"]
            for check, result in completeness_checks.items()
        ]),
        "pipeline_health": MetadataValue.table([
            ["Metric", "Count"],
            ["Individual Asset Failures", data_quality_results["pipeline_health"]["individual_asset_failures"]],
            ["Consistency Failures", data_quality_results["pipeline_health"]["consistency_failures"]],
            ["Completeness Failures", data_quality_results["pipeline_health"]["completeness_failures"]],
        ]),
    })

    # Log critical errors
    if critical_errors:
        for error in critical_errors:
            context.log.error(f"CRITICAL: {error}")
        context.log.error(f"Data quality check FAILED with {len(critical_errors)} critical errors")
    else:
        context.log.info(f"Data quality check completed: {data_quality_results['pipeline_status']} ({quality_score:.1f}% score)")

    return data_quality_results


__all__ = ["data_quality_checks"]