#!/usr/bin/env python3
"""
CLI script to load real NFL data into your pipeline.

Usage:
    python load_data_cli.py --season 2024 --weeks 1,2,3
    python load_data_cli.py --season 2024 --all-weeks
    python load_data_cli.py --teams-only
"""

import argparse
import nfl_data_py as nfl
import pandas as pd
from pathlib import Path

def load_teams_data():
    """Load NFL teams data."""
    print("Loading NFL teams data...")
    teams = nfl.import_team_desc()

    # Create data directory
    data_dir = Path("./data/teams")
    data_dir.mkdir(parents=True, exist_ok=True)

    # Save to parquet
    teams_file = data_dir / "nfl_teams.parquet"
    teams.to_parquet(teams_file, index=False)

    print(f"✅ Saved {len(teams)} teams to {teams_file}")
    return teams

def load_weekly_data(season: int, weeks: list[int]):
    """Load weekly player stats."""
    print(f"Loading weekly data for {season}, weeks: {weeks}")

    # Load comprehensive weekly data
    stats = nfl.import_weekly_data(
        [season],
        columns=[
            'player_id', 'player_name', 'position', 'recent_team', 'week',
            'passing_yards', 'passing_tds', 'passing_int', 'passing_att', 'passing_cmp',
            'rushing_yards', 'rushing_tds', 'rushing_att', 'rushing_fumbles',
            'receiving_yards', 'receiving_tds', 'receptions', 'targets', 'receiving_fumbles',
            'fantasy_points', 'fantasy_points_ppr'
        ]
    )

    # Filter to requested weeks
    if weeks:
        stats = stats[stats['week'].isin(weeks)]

    # Create partitioned directory structure
    base_dir = Path("./data")

    for week in stats['week'].unique():
        week_data = stats[stats['week'] == week]

        # Save by position for easier querying
        for position in week_data['position'].unique():
            pos_data = week_data[week_data['position'] == position]

            # Create directory structure: data/stats/season=2024/week=1/position=QB/
            save_dir = base_dir / "stats" / f"season={season}" / f"week={week}" / f"position={position}"
            save_dir.mkdir(parents=True, exist_ok=True)

            save_file = save_dir / "stats.parquet"
            pos_data.to_parquet(save_file, index=False)

            print(f"✅ Saved {len(pos_data)} {position} records for week {week} to {save_file}")

def load_player_data(season: int):
    """Load player/roster data."""
    print(f"Loading player data for {season}...")

    # Get player data from weekly stats (as roster data might not be available)
    stats = nfl.import_weekly_data([season], columns=['player_id', 'player_name', 'position', 'recent_team'])

    # Get unique players
    players = stats.drop_duplicates(subset=['player_id']).reset_index(drop=True)
    players['season'] = season
    players['active'] = True

    # Create directory
    players_dir = Path(f"./data/players/season={season}")
    players_dir.mkdir(parents=True, exist_ok=True)

    # Save to parquet
    players_file = players_dir / "players.parquet"
    players.to_parquet(players_file, index=False)

    print(f"✅ Saved {len(players)} players to {players_file}")
    return players

def main():
    parser = argparse.ArgumentParser(description="Load real NFL data for fantasy football pipeline")
    parser.add_argument("--season", type=int, default=2024, help="NFL season year")
    parser.add_argument("--weeks", type=str, help="Comma-separated weeks (e.g., '1,2,3')")
    parser.add_argument("--all-weeks", action="store_true", help="Load all available weeks")
    parser.add_argument("--teams-only", action="store_true", help="Load only teams data")
    parser.add_argument("--players-only", action="store_true", help="Load only players data")

    args = parser.parse_args()

    print(f"🏈 NFL Data Loader - Season {args.season}")
    print("=" * 50)

    try:
        if args.teams_only:
            load_teams_data()
            return

        if args.players_only:
            load_player_data(args.season)
            return

        # Load teams first
        load_teams_data()

        # Load players
        load_player_data(args.season)

        # Determine weeks to load
        if args.all_weeks:
            weeks = list(range(1, 23))  # Weeks 1-22
        elif args.weeks:
            weeks = [int(w.strip()) for w in args.weeks.split(',')]
        else:
            weeks = [1, 2, 3]  # Default: first 3 weeks

        # Load weekly data
        load_weekly_data(args.season, weeks)

        print("\n🎉 Data loading complete!")
        print(f"Data saved to: ./data/")
        print("\nNext steps:")
        print("1. Check the ./data/ directory for loaded files")
        print("2. Re-materialize your Dagster assets to use this data")
        print("3. Run: dagster asset materialize --select raw_player_data --partition '2025_W01'")

    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return 1

    return 0

if __name__ == "__main__":
    exit(main())