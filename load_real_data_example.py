"""
Example: How to modify your existing Dagster assets to load real NFL data.

This shows the pattern for updating your raw_player_data and raw_stats_data
assets to pull from nfl-data-py instead of an empty database.
"""

import nfl_data_py as nfl
import pandas as pd
from dagster import asset, MaterializeResult, MetadataValue
from orchestration.fantasy_orchestrator.partitions import NFLWeeklyPartitions

# Example: Modified raw_player_data asset to use real data
@asset(
    partitions_def=nfl_weekly_partitions,
    group_name="ingestion",
    compute_kind="python"
)
def raw_player_data_with_real_data(context) -> pd.DataFrame:
    """Load real NFL player data from nfl-data-py."""

    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # Get team data (static, doesn't change by week)
    teams = nfl.import_team_desc()
    context.log.info(f"Loaded {len(teams)} NFL teams")

    # For 2025, use 2024 data as the most recent complete season
    data_season = 2024 if season == 2025 else season

    try:
        # Get roster data for the season
        # Note: nfl-data-py roster function may vary, using weekly data as fallback
        player_stats = nfl.import_weekly_data(
            [data_season],
            columns=['player_id', 'player_name', 'recent_team', 'position', 'week']
        )

        # Get unique players from the stats data
        players = player_stats.drop_duplicates(subset=['player_id'])[
            ['player_id', 'player_name', 'recent_team', 'position']
        ].rename(columns={
            'player_id': 'id',
            'player_name': 'name',
            'recent_team': 'team',
            'position': 'position'
        })

        # Filter to fantasy-relevant positions
        fantasy_positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
        players = players[players['position'].isin(fantasy_positions)]

        # Add active status
        players['active'] = True
        players['season'] = season
        players['updated_week'] = week

        context.log.info(f"Loaded {len(players)} active players for {season} Week {week}")

        return players

    except Exception as e:
        context.log.warning(f"Error loading real player data: {e}")
        # Return empty DataFrame with correct schema as fallback
        return pd.DataFrame(columns=['id', 'name', 'team', 'position', 'active', 'season', 'updated_week'])


# Example: Modified raw_stats_data asset to use real data
@asset(
    partitions_def=nfl_weekly_partitions,
    group_name="ingestion",
    compute_kind="python"
)
def raw_stats_data_with_real_data(context) -> pd.DataFrame:
    """Load real NFL weekly stats from nfl-data-py."""

    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # For 2025, use 2024 data as the most recent complete season
    data_season = 2024 if season == 2025 else season

    try:
        # Load weekly stats for multiple weeks (current + previous for context)
        weeks_to_load = list(range(max(1, week-2), week+1))  # Current week + 2 previous

        stats = nfl.import_weekly_data(
            [data_season],
            columns=[
                'player_id', 'player_name', 'position', 'recent_team', 'week',
                'passing_yards', 'passing_tds', 'passing_int', 'passing_att',
                'rushing_yards', 'rushing_tds', 'rushing_att',
                'receiving_yards', 'receiving_tds', 'receptions', 'targets',
                'fantasy_points', 'fantasy_points_ppr'
            ]
        )

        # Filter to the weeks we want
        stats = stats[stats['week'].isin(weeks_to_load)]

        # Filter to fantasy positions
        fantasy_positions = ['QB', 'RB', 'WR', 'TE']
        stats = stats[stats['position'].isin(fantasy_positions)]

        # Add partition info
        stats['partition_season'] = season
        stats['partition_week'] = week

        context.log.info(f"Loaded {len(stats)} stat records for weeks {weeks_to_load} in {season}")

        return stats

    except Exception as e:
        context.log.warning(f"Error loading real stats data: {e}")
        # Return empty DataFrame with correct schema
        return pd.DataFrame(columns=[
            'player_id', 'player_name', 'position', 'recent_team', 'week',
            'passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds',
            'receiving_yards', 'receiving_tds', 'fantasy_points'
        ])


if __name__ == "__main__":
    print("This file shows examples of how to modify your Dagster assets.")
    print("To implement:")
    print("1. Replace the logic in orchestration/fantasy_orchestrator/assets/projections.py")
    print("2. Update raw_player_data() and raw_stats_data() functions")
    print("3. Re-materialize the assets with real data")