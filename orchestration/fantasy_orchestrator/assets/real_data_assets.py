"""
Real data assets that use the loaded NFL data files.
"""

import pandas as pd
from pathlib import Path
from dagster import asset, MaterializeResult, MetadataValue
from ..partitions import nfl_weekly_partitions, NFLWeeklyPartitions


@asset(
    partitions_def=nfl_weekly_partitions,
    group_name="real_data",
    compute_kind="python"
)
def real_nfl_player_data(context) -> pd.DataFrame:
    """Load real NFL player data from parquet files."""

    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # Load the real player data we saved
    players_file = Path("./data/players/season=2024/players.parquet")

    if players_file.exists():
        players = pd.read_parquet(players_file)

        # Filter to fantasy relevant positions
        fantasy_positions = ['QB', 'RB', 'WR', 'TE']
        players = players[players['position'].isin(fantasy_positions)]

        # Add partition info
        players['partition_season'] = season
        players['partition_week'] = week

        context.log.info(f"Loaded {len(players)} real NFL players for {season} Week {week}")

        return players
    else:
        context.log.warning(f"Player data file not found: {players_file}")
        return pd.DataFrame(columns=['player_id', 'player_name', 'position', 'recent_team', 'season', 'active'])


@asset(
    partitions_def=nfl_weekly_partitions,
    group_name="real_data",
    compute_kind="python"
)
def real_nfl_stats_data(context) -> pd.DataFrame:
    """Load real NFL stats data from parquet files."""

    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # Load the real stats data we saved
    stats_file = Path("./data/samples/nfl_stats_weeks_1-3_2024.parquet")

    if stats_file.exists():
        stats = pd.read_parquet(stats_file)

        # Filter to the requested week (or closest available)
        available_weeks = sorted(stats['week'].unique())
        target_week = min(available_weeks, key=lambda x: abs(x - week))

        week_stats = stats[stats['week'] == target_week].copy()

        # Filter to fantasy positions
        fantasy_positions = ['QB', 'RB', 'WR', 'TE']
        week_stats = week_stats[week_stats['position'].isin(fantasy_positions)]

        # Add partition info
        week_stats['partition_season'] = season
        week_stats['partition_week'] = week

        context.log.info(f"Loaded {len(week_stats)} real NFL stats for {season} Week {week} (using data from week {target_week})")

        return week_stats
    else:
        context.log.warning(f"Stats data file not found: {stats_file}")
        return pd.DataFrame(columns=['player_id', 'player_name', 'position', 'week', 'fantasy_points'])


@asset(
    group_name="real_data",
    compute_kind="python"
)
def real_nfl_teams_data(context) -> pd.DataFrame:
    """Load real NFL teams data."""

    teams_file = Path("./data/teams/nfl_teams.parquet")

    if teams_file.exists():
        teams = pd.read_parquet(teams_file)
        context.log.info(f"Loaded {len(teams)} real NFL teams")
        return teams
    else:
        context.log.warning(f"Teams data file not found: {teams_file}")
        return pd.DataFrame(columns=['team_abbr', 'team_name', 'team_id'])