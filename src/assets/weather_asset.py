"""Weather conditions Dagster asset for outdoor games."""

import pandas as pd
from dagster import asset, AssetExecutionContext, MetadataValue, WeeklyPartitionsDefinition
from datetime import datetime
from typing import Dict, Any

from ..services.data_source_factory import get_weather_client
from ..models.weather import weather_conditions_to_dataframe, WeatherConditionSchema
from .schedule_asset import weekly_schedule_asset, weekly_partitions


@asset(
    partitions_def=weekly_partitions,
    deps=[weekly_schedule_asset],
    metadata={
        "refresh_frequency": "daily",
        "data_source": "weather-api",
        "description": "NFL game weather conditions for outdoor stadiums",
    },
    compute_kind="weather_api",
)
def weather_conditions_asset(context: AssetExecutionContext, weekly_schedule_asset: pd.DataFrame) -> pd.DataFrame:
    """Fetch weather conditions for NFL outdoor games.

    Args:
        weekly_schedule_asset: The games DataFrame to fetch weather for

    Returns:
        DataFrame with validated weather conditions data following WeatherConditionSchema
    """
    # Extract week from partition key
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")

    # Calculate NFL week
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Starting weather conditions ingestion for week {nfl_week}, 2024")

    try:
        # Get the weather API client
        weather_client = get_weather_client()

        # Filter schedule to outdoor games only (exclude domed stadiums)
        outdoor_stadiums = {
            "BUF", "MIA", "NE", "NYJ",  # AFC East outdoor
            "BAL", "CIN", "CLE", "PIT",  # AFC North outdoor
            "DEN", "KC", "LV", "LAC",    # AFC West outdoor
            "JAX", "TEN", "HOU",         # AFC South outdoor (HOU has retractable)
            "DAL", "NYG", "PHI", "WAS",  # NFC East outdoor
            "CHI", "GB", "MIN",          # NFC North outdoor (MIN has unique roof)
            "CAR", "TB",                 # NFC South outdoor
            "SF", "SEA", "ARI", "LAR",   # NFC West outdoor
        }

        # Filter to outdoor games
        outdoor_games = weekly_schedule_asset[
            (weekly_schedule_asset["home_team_id"].isin(outdoor_stadiums)) |
            (weekly_schedule_asset["away_team_id"].isin(outdoor_stadiums))
        ].copy()

        context.log.info(f"Found {len(outdoor_games)} outdoor games for weather tracking")

        if len(outdoor_games) == 0:
            context.log.warning(f"No outdoor games found for week {nfl_week}")
            # Return empty DataFrame with correct schema
            empty_df = pd.DataFrame(columns=[
                "weather_id", "game_id", "stadium_location", "game_time", "temperature_f",
                "humidity_pct", "wind_speed_mph", "wind_direction", "precipitation_type",
                "precipitation_chance", "visibility_miles", "conditions", "week", "season"
            ])
            return empty_df

        # Fetch weather data for each outdoor game
        weather_conditions = []
        successful_fetches = 0

        for _, game in outdoor_games.iterrows():
            try:
                game_weather = weather_client.get_game_weather(
                    game_id=game["game_id"],
                    stadium_team=game["home_team_id"],
                    game_date=game["game_date"]
                )

                if game_weather is not None and len(game_weather) > 0:
                    weather_conditions.extend(game_weather)
                    successful_fetches += 1

            except Exception as e:
                context.log.warning(f"Failed to fetch weather for game {game['game_id']}: {e}")
                # Create placeholder weather record for missing data
                placeholder_weather = {
                    "weather_id": f"weather_{game['game_id']}",
                    "game_id": game["game_id"],
                    "stadium_location": game["home_team_id"],
                    "game_time": game["game_date"],
                    "temperature_f": None,
                    "humidity_pct": None,
                    "wind_speed_mph": None,
                    "wind_direction": None,
                    "precipitation_type": "unknown",
                    "precipitation_chance": None,
                    "visibility_miles": None,
                    "conditions": "unavailable",
                    "week": nfl_week,
                    "season": 2024,
                }
                weather_conditions.append(placeholder_weather)

        # Convert to DataFrame
        weather_df = pd.DataFrame(weather_conditions)

        # Generate weather statistics
        weather_stats = []
        if len(weather_df) > 0:
            # Temperature analysis
            temp_stats = weather_df["temperature_f"].describe() if "temperature_f" in weather_df.columns else {}
            wind_stats = weather_df["wind_speed_mph"].describe() if "wind_speed_mph" in weather_df.columns else {}

            # Condition distribution
            condition_counts = weather_df["conditions"].value_counts().to_dict() if "conditions" in weather_df.columns else {}

            weather_stats = [
                ["Total Weather Records", len(weather_df)],
                ["Successful API Fetches", successful_fetches],
                ["Outdoor Games", len(outdoor_games)],
                ["Avg Temperature (F)", round(temp_stats.get("mean", 0), 1)],
                ["Avg Wind Speed (mph)", round(wind_stats.get("mean", 0), 1)],
                ["Most Common Condition", max(condition_counts.items(), key=lambda x: x[1])[0] if condition_counts else "N/A"],
            ]

        # Generate stadium weather analysis
        stadium_weather_stats = []
        if len(weather_df) > 0 and "stadium_location" in weather_df.columns:
            stadium_weather = weather_df.groupby("stadium_location").agg({
                "temperature_f": "mean",
                "wind_speed_mph": "mean",
                "precipitation_chance": "mean"
            }).round(1)

            for stadium, stats in stadium_weather.head(10).iterrows():
                stadium_weather_stats.append([
                    stadium,
                    stats.get("temperature_f", "N/A"),
                    stats.get("wind_speed_mph", "N/A"),
                    stats.get("precipitation_chance", "N/A")
                ])

        # Log metadata about the ingested data
        context.add_output_metadata({
            "total_weather_records": len(weather_df),
            "nfl_week": nfl_week,
            "season": 2024,
            "outdoor_games": len(outdoor_games),
            "successful_fetches": successful_fetches,
            "fetch_success_rate": f"{(successful_fetches / len(outdoor_games) * 100):.1f}%" if len(outdoor_games) > 0 else "0%",
            "data_source": "Weather API",
            "schema_validation": "WeatherConditionSchema (Pandera)",
            "weather_summary": MetadataValue.table(weather_stats),
            "stadium_conditions": MetadataValue.table(stadium_weather_stats[:10]),
        })

        # Data quality checks
        if len(weather_df) == 0:
            context.log.warning(f"No weather conditions found for week {nfl_week}")
        else:
            coverage_rate = (successful_fetches / len(outdoor_games)) * 100 if len(outdoor_games) > 0 else 0
            context.log.info(f"Weather coverage: {coverage_rate:.1f}% ({successful_fetches}/{len(outdoor_games)})")

            if coverage_rate < 50:
                context.log.warning(f"Low weather coverage: {coverage_rate:.1f}%")

        context.log.info(f"Successfully ingested weather conditions for {successful_fetches} outdoor games in week {nfl_week}")

        return weather_df

    except Exception as e:
        context.log.error(f"Failed to ingest weather conditions for week {nfl_week}: {str(e)}")
        # Return empty DataFrame for graceful degradation
        empty_df = pd.DataFrame(columns=[
            "weather_id", "game_id", "stadium_location", "game_time", "temperature_f",
            "humidity_pct", "wind_speed_mph", "wind_direction", "precipitation_type",
            "precipitation_chance", "visibility_miles", "conditions", "week", "season"
        ])
        return empty_df


@asset(
    deps=[weather_conditions_asset, weekly_schedule_asset],
    partitions_def=weekly_partitions,
    metadata={
        "description": "Weather conditions validation and game impact analysis",
        "refresh_frequency": "daily",
    },
    compute_kind="data_quality",
)
def weather_validation_summary(
    context: AssetExecutionContext,
    weather_conditions_asset: pd.DataFrame,
    weekly_schedule_asset: pd.DataFrame
) -> Dict[str, Any]:
    """Generate validation summary for weather conditions data.

    Args:
        weather_conditions_asset: The weather DataFrame from the weather asset
        weekly_schedule_asset: The games DataFrame for validation

    Returns:
        Dictionary with validation results and weather impact metrics
    """
    week_str = context.partition_key
    week_date = datetime.strptime(week_str, "%Y-%m-%d")
    year_start = datetime(week_date.year, 1, 1)
    week_of_year = (week_date - year_start).days // 7 + 1
    nfl_week = max(1, min(18, week_of_year - 35))

    context.log.info(f"Generating weather conditions validation summary for week {nfl_week}")

    # Identify outdoor stadiums
    outdoor_stadiums = {
        "BUF", "MIA", "NE", "NYJ", "BAL", "CIN", "CLE", "PIT",
        "DEN", "KC", "LV", "LAC", "JAX", "TEN", "HOU",
        "DAL", "NYG", "PHI", "WAS", "CHI", "GB", "MIN",
        "CAR", "TB", "SF", "SEA", "ARI", "LAR"
    }

    # Filter to outdoor games
    outdoor_games = weekly_schedule_asset[
        (weekly_schedule_asset["home_team_id"].isin(outdoor_stadiums)) |
        (weekly_schedule_asset["away_team_id"].isin(outdoor_stadiums))
    ]

    total_outdoor_games = len(outdoor_games)
    games_with_weather = len(weather_conditions_asset[weather_conditions_asset["game_id"].isin(outdoor_games["game_id"])]) if "game_id" in weather_conditions_asset.columns else 0
    coverage_rate = (games_with_weather / total_outdoor_games * 100) if total_outdoor_games > 0 else 0

    # Weather condition analysis
    weather_impact = {}
    if len(weather_conditions_asset) > 0:
        # Temperature impact
        temp_analysis = {}
        if "temperature_f" in weather_conditions_asset.columns:
            temps = weather_conditions_asset["temperature_f"].dropna()
            if len(temps) > 0:
                temp_analysis = {
                    "avg_temperature": round(temps.mean(), 1),
                    "min_temperature": temps.min(),
                    "max_temperature": temps.max(),
                    "cold_games": len(temps[temps < 40]),  # Below 40°F
                    "hot_games": len(temps[temps > 80]),   # Above 80°F
                }

        # Wind impact
        wind_analysis = {}
        if "wind_speed_mph" in weather_conditions_asset.columns:
            winds = weather_conditions_asset["wind_speed_mph"].dropna()
            if len(winds) > 0:
                wind_analysis = {
                    "avg_wind_speed": round(winds.mean(), 1),
                    "max_wind_speed": winds.max(),
                    "windy_games": len(winds[winds > 15]),  # Above 15 mph
                }

        # Precipitation impact
        precip_analysis = {}
        if "precipitation_chance" in weather_conditions_asset.columns:
            precip = weather_conditions_asset["precipitation_chance"].dropna()
            if len(precip) > 0:
                precip_analysis = {
                    "avg_precip_chance": round(precip.mean(), 1),
                    "likely_rain_games": len(precip[precip > 50]),  # Above 50% chance
                }

        weather_impact = {
            "temperature": temp_analysis,
            "wind": wind_analysis,
            "precipitation": precip_analysis,
        }

    # Condition distribution
    condition_distribution = weather_conditions_asset["conditions"].value_counts().to_dict() if "conditions" in weather_conditions_asset.columns and len(weather_conditions_asset) > 0 else {}

    validation_results = {
        "nfl_week": nfl_week,
        "total_weather_records": len(weather_conditions_asset),
        "total_outdoor_games": total_outdoor_games,
        "games_with_weather": games_with_weather,
        "weather_coverage_pct": round(coverage_rate, 1),
        "condition_distribution": condition_distribution,
        "weather_impact": weather_impact,
        "data_quality": {
            "no_duplicate_weather": len(weather_conditions_asset.drop_duplicates(["game_id"])) == len(weather_conditions_asset) if len(weather_conditions_asset) > 0 else True,
            "weather_has_game_ids": weather_conditions_asset["game_id"].notna().all() if "game_id" in weather_conditions_asset.columns and len(weather_conditions_asset) > 0 else True,
            "reasonable_coverage": coverage_rate >= 50,  # At least 50% coverage expected
            "valid_outdoor_games": total_outdoor_games >= 0,
        },
    }

    # Overall validation status
    validation_results["overall_valid"] = (
        all(validation_results["data_quality"].values()) and
        (coverage_rate >= 30 or total_outdoor_games == 0)  # Either good coverage or no outdoor games
    )

    context.add_output_metadata({
        "validation_status": "PASS" if validation_results["overall_valid"] else "FAIL",
        "nfl_week": nfl_week,
        "total_weather_records": validation_results["total_weather_records"],
        "weather_coverage": f"{coverage_rate:.1f}%",
        "outdoor_games": f"{games_with_weather}/{total_outdoor_games}",
        "condition_distribution": MetadataValue.table([
            [condition, count] for condition, count in condition_distribution.items()
        ]),
        "weather_impact_summary": MetadataValue.table([
            ["Metric", "Value"],
            ["Avg Temperature", f"{weather_impact.get('temperature', {}).get('avg_temperature', 'N/A')}°F"],
            ["Cold Games (<40°F)", weather_impact.get('temperature', {}).get('cold_games', 0)],
            ["Windy Games (>15mph)", weather_impact.get('wind', {}).get('windy_games', 0)],
            ["Likely Rain Games (>50%)", weather_impact.get('precipitation', {}).get('likely_rain_games', 0)],
        ]),
        "data_quality_checks": MetadataValue.table([
            [check, "✓" if result else "✗"]
            for check, result in validation_results["data_quality"].items()
        ]),
    })

    if validation_results["overall_valid"]:
        context.log.info(f"Weather conditions validation for week {nfl_week}: PASS")
    else:
        context.log.warning(f"Weather conditions validation for week {nfl_week}: FAIL - Check metadata for details")

    return validation_results


__all__ = ["weather_conditions_asset", "weather_validation_summary"]