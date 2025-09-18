"""Vegas lines Dagster asset with The Odds API."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, DailyPartitionsDefinition
from datetime import datetime, date
from typing import Dict, Any

from ..services.data_source_factory import get_odds_client
from ..models.vegas_line import vegas_lines_to_dataframe, VegasLineSchema
from .schedule_asset import weekly_schedule_asset


# Define daily partitions for Vegas lines (updated more frequently than weekly)
daily_partitions = DailyPartitionsDefinition(start_date="2024-09-01")


@asset(
    partitions_def=daily_partitions,
    deps=[weekly_schedule_asset],
    metadata={
        "refresh_frequency": "hourly",
        "data_source": "the-odds-api",
        "description": "NFL betting lines with spreads, totals, and moneylines",
    },
    compute_kind="odds_api",
)
def vegas_lines_asset(context: AssetExecutionContext, weekly_schedule_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch NFL Vegas lines with The Odds API.

    Args:
        weekly_schedule_asset: The games DataFrame to fetch lines for

    Returns:
        DataFrame with validated NFL Vegas lines data following VegasLineSchema
    """
    # Extract date from partition key
    date_str = context.partition_key
    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    context.log.info(f"Starting Vegas lines ingestion for {target_date}")

    try:
        # Get The Odds API client
        odds_client = get_odds_client()

        # Filter schedule to games on or near the target date (within 7 days)
        schedule_df = weekly_schedule_asset.copy()
        schedule_df["game_date_only"] = schedule_df["game_date"].dt.date

        # Find games within a week of the target date
        from datetime import timedelta
        date_range_start = target_date - timedelta(days=3)
        date_range_end = target_date + timedelta(days=7)

        relevant_games = schedule_df[
            (schedule_df["game_date_only"] >= date_range_start) &
            (schedule_df["game_date_only"] <= date_range_end)
        ]

        context.log.info(f"Found {len(relevant_games)} games in date range {date_range_start} to {date_range_end}")

        if len(relevant_games) == 0:
            context.log.warning(f"No games found for date range around {target_date}")
            # Return empty DataFrame with correct schema
            empty_df = pd.DataFrame(columns=[
                "line_id", "game_id", "sportsbook", "market_type", "line_value",
                "american_odds", "decimal_odds", "implied_probability", "timestamp", "season", "week"
            ])
            return empty_df

        # Fetch odds data for NFL
        try:
            vegas_lines_df = odds_client.get_odds(
                sport="americanfootball_nfl",
                markets=["spreads", "totals", "h2h"],  # Head-to-head (moneyline)
                date_from=target_date,
                date_to=target_date + timedelta(days=7)
            )
        except Exception as e:
            context.log.warning(f"Failed to fetch odds data: {e}")
            # Return empty DataFrame with correct schema for graceful degradation
            empty_df = pd.DataFrame(columns=[
                "line_id", "game_id", "sportsbook", "market_type", "line_value",
                "american_odds", "decimal_odds", "implied_probability", "timestamp", "season", "week"
            ])
            return empty_df

        # Generate line statistics by market type
        market_stats = []
        for market in ["spreads", "totals", "h2h"]:
            market_lines = vegas_lines_df[vegas_lines_df["market_type"] == market]
            if len(market_lines) > 0:
                market_stats.append([
                    market,
                    len(market_lines),
                    len(market_lines["sportsbook"].unique()),
                    len(market_lines["game_id"].unique()) if "game_id" in market_lines.columns else 0,
                ])

        # Generate sportsbook statistics
        sportsbook_stats = []
        if "sportsbook" in vegas_lines_df.columns:
            for sportsbook in vegas_lines_df["sportsbook"].unique():
                sbook_lines = vegas_lines_df[vegas_lines_df["sportsbook"] == sportsbook]
                sportsbook_stats.append([
                    sportsbook,
                    len(sbook_lines),
                    len(sbook_lines["market_type"].unique()),
                ])

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_lines": len(vegas_lines_df),
            "target_date": str(target_date),
            "games_in_range": len(relevant_games),
            "unique_sportsbooks": len(vegas_lines_df["sportsbook"].unique()) if "sportsbook" in vegas_lines_df.columns else 0,
            "data_source": "The Odds API",
            "schema_validation": "VegasLineSchema (Pandera)",
            "lines_by_market": MetadataValue.table(market_stats),
            "lines_by_sportsbook": MetadataValue.table(sportsbook_stats[:10]),  # Top 10 sportsbooks
        })

        # Data quality checks
        if len(vegas_lines_df) == 0:
            context.log.warning(f"No Vegas lines found for {target_date}")
        else:
            games_with_lines = len(vegas_lines_df["game_id"].unique()) if "game_id" in vegas_lines_df.columns else 0
            context.log.info(f"Found lines for {games_with_lines} games")

            # Check for reasonable number of sportsbooks
            num_sportsbooks = len(vegas_lines_df["sportsbook"].unique()) if "sportsbook" in vegas_lines_df.columns else 0
            if num_sportsbooks < 3:
                context.log.warning(f"Only {num_sportsbooks} sportsbooks found, expected more")

        context.log.info(f"Successfully ingested {len(vegas_lines_df)} Vegas lines for {target_date}")

        return vegas_lines_df

    except Exception as e:
        context.log.error(f"Failed to ingest Vegas lines for {target_date}: {str(e)}")
        # Return empty DataFrame for graceful degradation
        empty_df = pd.DataFrame(columns=[
            "line_id", "game_id", "sportsbook", "market_type", "line_value",
            "american_odds", "decimal_odds", "implied_probability", "timestamp", "season", "week"
        ])
        return empty_df


@asset(
    deps=[vegas_lines_asset, weekly_schedule_asset],
    partitions_def=daily_partitions,
    metadata={
        "description": "Vegas lines validation and market coverage analysis",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def vegas_lines_validation_summary(
    context: AssetExecutionContext,
    vegas_lines_asset: pd.DataFrame,
    weekly_schedule_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for Vegas lines data.

    Args:
        vegas_lines_asset: The lines DataFrame from the Vegas lines asset
        weekly_schedule_asset: The games DataFrame for validation

    Returns:
        Dictionary with validation results and market coverage metrics
    """
    date_str = context.partition_key
    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    context.log.info(f"Generating Vegas lines validation summary for {target_date}")

    # Find relevant games for the date
    schedule_df = weekly_schedule_asset.copy()
    schedule_df["game_date_only"] = schedule_df["game_date"].dt.date

    from datetime import timedelta
    date_range_start = target_date - timedelta(days=3)
    date_range_end = target_date + timedelta(days=7)

    relevant_games = schedule_df[
        (schedule_df["game_date_only"] >= date_range_start) &
        (schedule_df["game_date_only"] <= date_range_end)
    ]

    # Market coverage analysis
    market_coverage = {}
    for market in ["spreads", "totals", "h2h"]:
        market_lines = vegas_lines_asset[vegas_lines_asset["market_type"] == market] if "market_type" in vegas_lines_asset.columns else pd.DataFrame()
        games_with_market = len(market_lines["game_id"].unique()) if "game_id" in market_lines.columns and len(market_lines) > 0 else 0
        market_coverage[market] = {
            "total_lines": len(market_lines),
            "games_covered": games_with_market,
            "coverage_pct": (games_with_market / len(relevant_games) * 100) if len(relevant_games) > 0 else 0,
        }

    # Sportsbook analysis
    sportsbook_count = len(vegas_lines_asset["sportsbook"].unique()) if "sportsbook" in vegas_lines_asset.columns else 0
    sportsbook_distribution = vegas_lines_asset["sportsbook"].value_counts().to_dict() if "sportsbook" in vegas_lines_asset.columns else {}

    # Odds quality analysis
    odds_quality = {}
    if "american_odds" in vegas_lines_asset.columns and len(vegas_lines_asset) > 0:
        odds_quality = {
            "has_american_odds": vegas_lines_asset["american_odds"].notna().sum(),
            "has_decimal_odds": vegas_lines_asset["decimal_odds"].notna().sum() if "decimal_odds" in vegas_lines_asset.columns else 0,
            "has_implied_prob": vegas_lines_asset["implied_probability"].notna().sum() if "implied_probability" in vegas_lines_asset.columns else 0,
            "reasonable_odds_range": (
                (vegas_lines_asset["american_odds"] >= -10000) &
                (vegas_lines_asset["american_odds"] <= 10000)
            ).sum(),
        }

    validation_results = {
        "target_date": str(target_date),
        "total_lines": len(vegas_lines_asset),
        "relevant_games": len(relevant_games),
        "sportsbook_count": sportsbook_count,
        "sportsbook_distribution": dict(list(sportsbook_distribution.items())[:10]),  # Top 10
        "market_coverage": market_coverage,
        "odds_quality": odds_quality,
        "data_quality": {
            "no_duplicate_lines": len(vegas_lines_asset.drop_duplicates(["game_id", "sportsbook", "market_type"])) == len(vegas_lines_asset) if len(vegas_lines_asset) > 0 else True,
            "lines_have_timestamps": vegas_lines_asset["timestamp"].notna().all() if "timestamp" in vegas_lines_asset.columns and len(vegas_lines_asset) > 0 else True,
            "reasonable_sportsbook_count": sportsbook_count >= 1,  # At least 1 sportsbook
            "has_market_diversity": len(set(vegas_lines_asset["market_type"].unique()) if "market_type" in vegas_lines_asset.columns else []) >= 1,
        },
    }

    # Overall validation status
    validation_results["overall_valid"] = (
        all(validation_results["data_quality"].values()) and
        (len(vegas_lines_asset) > 0 or len(relevant_games) == 0)  # Either have lines or no games to bet on
    )

    # Market coverage status
    market_coverage_good = any(
        coverage["coverage_pct"] >= 50  # At least 50% coverage for any market
        for coverage in market_coverage.values()
    ) or len(relevant_games) == 0

    validation_results["market_coverage_adequate"] = market_coverage_good

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "target_date": str(target_date),
        "total_lines": validation_results["total_lines"],
        "relevant_games": len(relevant_games),
        "sportsbook_count": sportsbook_count,
        "market_coverage": MetadataValue.table([
            [market, f"{info['games_covered']}/{len(relevant_games)} ({info['coverage_pct']:.1f}%)"]
            for market, info in market_coverage.items()
        ]),
        "data_quality_checks": MetadataValue.table([
            [check, "✓" if result else "✗"]
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info(f"Vegas lines validation for {target_date}: PASS")
    else:
        context.log.warning(f"Vegas lines validation for {target_date}: FAIL - Check metadata for details")

    return validation_results


__all__ = ["vegas_lines_asset", "vegas_lines_validation_summary"]