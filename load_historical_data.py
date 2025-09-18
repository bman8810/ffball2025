#!/usr/bin/env python3
"""
Load 5 years of historical NFL data (2020-2024).

This script efficiently loads and organizes historical data for fantasy football analysis.

Usage:
    python load_historical_data.py                    # Load all 5 years
    python load_historical_data.py --years 2022,2023,2024  # Specific years
    python load_historical_data.py --quick             # Load sample data only
"""

import argparse
import nfl_data_py as nfl
import pandas as pd
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor
import os

def load_teams_data():
    """Load NFL teams data (same for all years)."""
    print("📋 Loading NFL teams...")
    teams = nfl.import_team_desc()

    teams_dir = Path("./data/teams")
    teams_dir.mkdir(parents=True, exist_ok=True)

    teams_file = teams_dir / "nfl_teams.parquet"
    teams.to_parquet(teams_file, index=False)

    print(f"✅ Saved {len(teams)} teams to {teams_file}")
    return teams

def load_season_data(season: int, quick_mode: bool = False):
    """Load all data for a specific season."""
    print(f"\n🏈 Loading {season} season data...")
    start_time = time.time()

    try:
        # Load weekly stats with all fantasy-relevant columns
        columns = [
            'player_id', 'player_name', 'player_display_name', 'position', 'recent_team',
            'week', 'season', 'season_type',
            # Passing stats
            'completions', 'attempts', 'passing_yards', 'passing_tds', 'interceptions',
            # Rushing stats
            'carries', 'rushing_yards', 'rushing_tds', 'rushing_fumbles',
            # Receiving stats
            'receptions', 'targets', 'receiving_yards', 'receiving_tds', 'receiving_fumbles',
            # Fantasy points
            'fantasy_points', 'fantasy_points_ppr'
        ]

        print(f"  📊 Downloading {season} weekly stats...")
        stats = nfl.import_weekly_data([season], columns=columns)

        if quick_mode:
            # In quick mode, only keep first 3 weeks for testing
            stats = stats[stats['week'].isin([1, 2, 3])]
            print(f"  ⚡ Quick mode: Limited to weeks 1-3")

        # Filter to fantasy positions
        fantasy_positions = ['QB', 'RB', 'WR', 'TE']
        stats = stats[stats['position'].isin(fantasy_positions)]

        print(f"  ✅ Loaded {len(stats):,} records for {season}")

        # Save season data
        season_dir = Path(f"./data/historical/season={season}")
        season_dir.mkdir(parents=True, exist_ok=True)

        # Save full season file
        season_file = season_dir / "weekly_stats.parquet"
        stats.to_parquet(season_file, index=False)

        # Save by week for easier querying
        weeks_saved = 0
        for week in sorted(stats['week'].unique()):
            week_data = stats[stats['week'] == week]
            week_dir = season_dir / f"week={week}"
            week_dir.mkdir(exist_ok=True)

            week_file = week_dir / "stats.parquet"
            week_data.to_parquet(week_file, index=False)
            weeks_saved += 1

        # Get unique players for this season
        players = stats[['player_id', 'player_name', 'player_display_name', 'position', 'recent_team']].drop_duplicates()
        players['season'] = season
        players['active'] = True

        players_file = season_dir / "players.parquet"
        players.to_parquet(players_file, index=False)

        elapsed = time.time() - start_time
        print(f"  ✅ {season} complete: {len(stats):,} stats, {weeks_saved} weeks, {len(players)} players ({elapsed:.1f}s)")

        return {
            'season': season,
            'stats_count': len(stats),
            'weeks_count': weeks_saved,
            'players_count': len(players),
            'elapsed': elapsed
        }

    except Exception as e:
        print(f"  ❌ Error loading {season}: {e}")
        return None

def load_historical_data(years: list[int], quick_mode: bool = False, parallel: bool = True):
    """Load historical data for multiple years."""

    print(f"🏈 NFL Historical Data Loader")
    print(f"Years: {years}")
    print(f"Quick mode: {quick_mode}")
    print(f"Parallel loading: {parallel}")
    print("=" * 50)

    start_time = time.time()

    # Load teams first (same for all years)
    load_teams_data()

    # Load season data
    results = []

    if parallel and len(years) > 1:
        print(f"\n🚀 Loading {len(years)} seasons in parallel...")
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(load_season_data, year, quick_mode) for year in years]
            for future in futures:
                result = future.result()
                if result:
                    results.append(result)
    else:
        print(f"\n📥 Loading {len(years)} seasons sequentially...")
        for year in years:
            result = load_season_data(year, quick_mode)
            if result:
                results.append(result)

    # Summary
    total_time = time.time() - start_time
    total_stats = sum(r['stats_count'] for r in results)
    total_weeks = sum(r['weeks_count'] for r in results)
    total_players = sum(r['players_count'] for r in results)

    print(f"\n🎉 Historical data loading complete!")
    print(f"📊 Summary:")
    print(f"  • Years loaded: {len(results)}")
    print(f"  • Total stats: {total_stats:,}")
    print(f"  • Total weeks: {total_weeks}")
    print(f"  • Total players: {total_players}")
    print(f"  • Total time: {total_time:.1f}s")
    print(f"  • Data saved to: ./data/historical/")

    # Show file structure
    print(f"\n📁 Data structure:")
    for root, dirs, files in os.walk("./data/historical"):
        level = root.replace("./data/historical", "").count(os.sep)
        indent = " " * 2 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = " " * 2 * (level + 1)
        for file in files[:3]:  # Show first 3 files
            print(f"{subindent}{file}")
        if len(files) > 3:
            print(f"{subindent}... and {len(files) - 3} more files")

    return results

def main():
    parser = argparse.ArgumentParser(description="Load historical NFL data")
    parser.add_argument("--years", type=str, help="Comma-separated years (e.g., '2020,2021,2022')")
    parser.add_argument("--quick", action="store_true", help="Quick mode: load only weeks 1-3 for testing")
    parser.add_argument("--sequential", action="store_true", help="Load seasons one at a time (slower)")

    args = parser.parse_args()

    # Determine years to load
    if args.years:
        years = [int(y.strip()) for y in args.years.split(',')]
    else:
        # Default: past 5 years (2020-2024)
        years = [2020, 2021, 2022, 2023, 2024]

    # Validate years
    available_years = [2020, 2021, 2022, 2023, 2024]
    invalid_years = [y for y in years if y not in available_years]
    if invalid_years:
        print(f"❌ Invalid years: {invalid_years}. Available: {available_years}")
        return 1

    # Load data
    parallel = not args.sequential
    results = load_historical_data(years, quick_mode=args.quick, parallel=parallel)

    if results:
        print(f"\n🚀 Next steps:")
        print(f"1. Check data: ls -la data/historical/")
        print(f"2. Test with: python -c \"import pandas as pd; print(pd.read_parquet('data/historical/season=2024/weekly_stats.parquet').head())\"")
        print(f"3. Update your Dagster assets to use this historical data")
        return 0
    else:
        print(f"❌ No data was loaded successfully")
        return 1

if __name__ == "__main__":
    exit(main())