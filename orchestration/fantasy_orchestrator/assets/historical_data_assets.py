"""
Historical data assets for NFL fantasy football analysis.

Reads from the historical data structure created by load_historical_data.py.
Provides access to 5 years of NFL data (2020-2024) organized by season and week.
"""

import pandas as pd
from pathlib import Path
from dagster import asset, AssetIn, MetadataValue, Output
from typing import Dict, List, Optional
import glob

from ..partitions import nfl_weekly_partitions


@asset(group_name="historical", compute_kind="python")
def historical_nfl_teams() -> pd.DataFrame:
    """Load NFL teams data (consistent across all seasons)."""
    teams_file = Path("./data/teams/nfl_teams.parquet")

    if not teams_file.exists():
        raise FileNotFoundError(f"Teams data not found at {teams_file}. Run load_historical_data.py first.")

    teams = pd.read_parquet(teams_file)

    return teams


@asset(group_name="historical", compute_kind="python")
def historical_seasons_summary() -> pd.DataFrame:
    """Summary of available historical seasons and their data."""
    historical_dir = Path("./data/historical")

    if not historical_dir.exists():
        raise FileNotFoundError(f"Historical data directory not found. Run load_historical_data.py first.")

    seasons_data = []

    for season_dir in historical_dir.glob("season=*"):
        season = int(season_dir.name.split("=")[1])

        # Check for season files
        weekly_stats_file = season_dir / "weekly_stats.parquet"
        players_file = season_dir / "players.parquet"

        if weekly_stats_file.exists():
            stats_df = pd.read_parquet(weekly_stats_file)
            stats_count = len(stats_df)
            weeks_available = sorted(stats_df['week'].unique())
        else:
            stats_count = 0
            weeks_available = []

        if players_file.exists():
            players_df = pd.read_parquet(players_file)
            players_count = len(players_df)
        else:
            players_count = 0

        # Count week directories
        week_dirs = list(season_dir.glob("week=*"))
        week_dirs_count = len(week_dirs)

        seasons_data.append({
            "season": season,
            "stats_count": stats_count,
            "players_count": players_count,
            "weeks_available": len(weeks_available),
            "min_week": min(weeks_available) if weeks_available else None,
            "max_week": max(weeks_available) if weeks_available else None,
            "week_directories": week_dirs_count,
            "has_weekly_stats": weekly_stats_file.exists(),
            "has_players": players_file.exists()
        })

    summary_df = pd.DataFrame(seasons_data)

    return summary_df


@asset(group_name="historical", compute_kind="python")
def historical_weekly_stats(context) -> pd.DataFrame:
    """
    Load historical weekly stats for a specific season.

    This asset can be used to analyze trends across multiple seasons
    or to build projections based on historical performance.
    """
    # For now, load all seasons combined - you could parameterize this
    historical_dir = Path("./data/historical")

    if not historical_dir.exists():
        raise FileNotFoundError(f"Historical data directory not found. Run load_historical_data.py first.")

    all_stats = []
    seasons_loaded = []

    for season_dir in sorted(historical_dir.glob("season=*")):
        season = int(season_dir.name.split("=")[1])
        weekly_stats_file = season_dir / "weekly_stats.parquet"

        if weekly_stats_file.exists():
            season_stats = pd.read_parquet(weekly_stats_file)
            all_stats.append(season_stats)
            seasons_loaded.append(season)
            context.log.info(f"Loaded {len(season_stats)} stats for season {season}")

    if not all_stats:
        raise ValueError("No historical stats found. Run load_historical_data.py first.")

    combined_stats = pd.concat(all_stats, ignore_index=True)

    # Add some useful derived columns
    combined_stats['season_week'] = combined_stats['season'].astype(str) + '_W' + combined_stats['week'].astype(str).str.zfill(2)
    combined_stats['fantasy_points_per_game'] = combined_stats['fantasy_points']
    combined_stats['ppr_points_per_game'] = combined_stats['fantasy_points_ppr']

    return combined_stats


@asset(group_name="historical", compute_kind="python")
def historical_season_stats(context, historical_weekly_stats: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate weekly stats into season totals for each player.

    Useful for season-long analysis and year-over-year comparisons.
    """
    # Group by player and season to get season totals
    season_stats = historical_weekly_stats.groupby(['player_id', 'player_name', 'season', 'position', 'recent_team']).agg({
        'week': 'count',  # Games played
        'completions': 'sum',
        'attempts': 'sum',
        'passing_yards': 'sum',
        'passing_tds': 'sum',
        'interceptions': 'sum',
        'carries': 'sum',
        'rushing_yards': 'sum',
        'rushing_tds': 'sum',
        'rushing_fumbles': 'sum',
        'receptions': 'sum',
        'targets': 'sum',
        'receiving_yards': 'sum',
        'receiving_tds': 'sum',
        'receiving_fumbles': 'sum',
        'fantasy_points': 'sum',
        'fantasy_points_ppr': 'sum'
    }).reset_index()

    # Rename week count to games_played
    season_stats = season_stats.rename(columns={'week': 'games_played'})

    # Add per-game averages
    season_stats['fantasy_points_per_game'] = season_stats['fantasy_points'] / season_stats['games_played']
    season_stats['ppr_points_per_game'] = season_stats['fantasy_points_ppr'] / season_stats['games_played']

    # Add some useful rankings
    for position in season_stats['position'].unique():
        pos_mask = season_stats['position'] == position
        for year in season_stats['season'].unique():
            year_pos_mask = pos_mask & (season_stats['season'] == year)
            season_stats.loc[year_pos_mask, f'{position.lower()}_ppr_rank'] = (
                season_stats.loc[year_pos_mask, 'fantasy_points_ppr'].rank(ascending=False, method='min')
            )

    return season_stats


@asset(group_name="historical", compute_kind="python")
def historical_players_summary(context) -> pd.DataFrame:
    """
    Summary of all players across all historical seasons.

    Provides player career stats and activity periods.
    """
    historical_dir = Path("./data/historical")

    if not historical_dir.exists():
        raise FileNotFoundError(f"Historical data directory not found. Run load_historical_data.py first.")

    all_players = []

    for season_dir in sorted(historical_dir.glob("season=*")):
        season = int(season_dir.name.split("=")[1])
        players_file = season_dir / "players.parquet"

        if players_file.exists():
            season_players = pd.read_parquet(players_file)
            all_players.append(season_players)

    if not all_players:
        raise ValueError("No historical player data found. Run load_historical_data.py first.")

    combined_players = pd.concat(all_players, ignore_index=True)

    # Create player career summary
    player_summary = combined_players.groupby(['player_id', 'player_name', 'position']).agg({
        'season': ['min', 'max', 'count'],
        'recent_team': lambda x: list(set(x))  # All teams played for
    }).reset_index()

    # Flatten column names
    player_summary.columns = ['player_id', 'player_name', 'position', 'first_season', 'last_season', 'seasons_played', 'teams_played_for']

    # Add career span
    player_summary['career_span_years'] = player_summary['last_season'] - player_summary['first_season'] + 1
    player_summary['is_active_2024'] = player_summary['last_season'] == 2024

    return player_summary


@asset(group_name="historical", compute_kind="python")
def position_performance_trends(context, historical_season_stats: pd.DataFrame) -> pd.DataFrame:
    """
    Analyze performance trends by position over time.

    Shows how scoring has evolved for each position across seasons.
    """
    # Calculate position averages by season
    position_trends = historical_season_stats.groupby(['position', 'season']).agg({
        'fantasy_points_ppr': ['mean', 'median', 'std', 'count'],
        'games_played': 'mean'
    }).reset_index()

    # Flatten column names
    position_trends.columns = ['position', 'season', 'avg_ppr_points', 'median_ppr_points', 'std_ppr_points', 'player_count', 'avg_games_played']

    # Add year-over-year changes
    position_trends['ppr_change_pct'] = (
        position_trends.groupby('position')['avg_ppr_points'].pct_change() * 100
    )

    return position_trends