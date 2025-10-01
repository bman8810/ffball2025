"""Dagster asset for defensive ranking calculation and caching."""

from pathlib import Path
from typing import List
import pandas as pd
from dagster import asset, AssetExecutionContext, AssetMaterialization
from src.services.schedule_analyzer import ScheduleAnalyzer
from src.models.defensive_ranking import DefensiveRanking


@asset(
    description="Calculate and cache position-specific defensive rankings",
    metadata={
        "partition_expr": "season/week",
        "output_path": "data/defensive_rankings/season={season}/week={week}/def_rankings.parquet",
    },
)
def defensive_rankings_asset(context: AssetExecutionContext) -> None:
    """
    Calculate defensive rankings from player statistics.

    Aggregates fantasy points allowed by each defense (by position) over
    a rolling 4-week window to rank defenses for schedule strength analysis.

    Outputs Parquet file with defensive rankings partitioned by season/week.
    """
    # TODO: Get actual season/week from partition context
    # For now, use current defaults
    season = 2025
    week = 4

    context.log.info(f"Calculating defensive rankings for {season} Week {week}")

    # Initialize ScheduleAnalyzer
    analyzer = ScheduleAnalyzer()

    # Calculate defensive rankings
    # TODO: Load actual player stats from Feature 003 Parquet files
    # For now, generate estimated rankings
    rankings = analyzer.get_defensive_rankings(
        season=season,
        week_end=week,
        stats_data=None  # Would load from Feature 003 data
    )

    context.log.info(f"Calculated {len(rankings)} defensive rankings")

    # Convert to DataFrame for Parquet storage
    rankings_data = [
        {
            "defense_team": r.defense_team,
            "position": r.position,
            "season": r.season,
            "week_end": r.week_end,
            "rank": r.rank,
            "points_allowed_avg": r.points_allowed_avg,
            "games_analyzed": r.games_analyzed,
            "matchup_label": r.matchup_label,
        }
        for r in rankings
    ]

    df = pd.DataFrame(rankings_data)

    # Create output directory
    output_path = Path(f"data/defensive_rankings/season={season}/week={week}")
    output_path.mkdir(parents=True, exist_ok=True)

    # Save to Parquet
    parquet_file = output_path / "def_rankings.parquet"
    df.to_parquet(parquet_file, compression="snappy", index=False)

    context.log.info(f"Saved defensive rankings to {parquet_file}")
    context.log.info(f"File size: {parquet_file.stat().st_size / 1024:.2f} KB")

    # Log asset materialization metadata
    context.log_event(
        AssetMaterialization(
            asset_key=context.asset_key,
            description=f"Defensive rankings for {season} Week {week}",
            metadata={
                "record_count": len(rankings),
                "positions": 4,  # QB, RB, WR, TE
                "teams": 32,
                "file_path": str(parquet_file),
                "file_size_kb": parquet_file.stat().st_size / 1024,
            },
        )
    )


def load_defensive_rankings(season: int, week: int) -> List[DefensiveRanking]:
    """
    Load defensive rankings from Parquet cache.

    Args:
        season: NFL season
        week: NFL week

    Returns:
        List of DefensiveRanking objects
    """
    parquet_file = Path(
        f"data/defensive_rankings/season={season}/week={week}/def_rankings.parquet"
    )

    if not parquet_file.exists():
        # Rankings not cached, return empty list
        return []

    df = pd.read_parquet(parquet_file)

    rankings = []
    for _, row in df.iterrows():
        rankings.append(
            DefensiveRanking(
                defense_team=row["defense_team"],
                position=row["position"],
                season=row["season"],
                week_end=row["week_end"],
                rank=row["rank"],
                points_allowed_avg=row["points_allowed_avg"],
                games_analyzed=row["games_analyzed"],
                matchup_label=row["matchup_label"],
            )
        )

    return rankings
