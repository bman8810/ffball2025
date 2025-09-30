#!/usr/bin/env python3
"""
Quick script to fetch current week's data from Sleeper API.
No credentials needed!
"""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.services.sleeper_enhanced_client import SleeperEnhancedClient
import pandas as pd


def main():
    print("🏈 Fetching NFL data from Sleeper API...")
    print("=" * 60)

    # Initialize client (no credentials needed!)
    client = SleeperEnhancedClient()

    # Fetch 2024 Week 1 data (completed season, guaranteed data)
    print("\n📊 Fetching 2024 Season, Week 1...")
    stats = client.get_enhanced_weekly_stats(season=2024, week=1)

    print(f"✅ Success! Fetched {len(stats)} players")
    print(f"✅ Fields available: {len(stats.columns)}")

    # Show sample data
    print("\n📋 Sample data (first 5 players):")
    print("-" * 60)
    display_cols = ['player_name', 'position', 'team_id', 'passing_yards',
                    'rushing_yards', 'receiving_yards', 'fantasy_points']
    available_cols = [col for col in display_cols if col in stats.columns]
    print(stats[available_cols].head())

    # Show enhanced fields
    print("\n🎯 Enhanced fields sample:")
    print("-" * 60)
    enhanced_fields = ['pass_rtg', 'cmp_pct', 'off_snp', 'rec_air_yd', 'rush_btkl']
    for field in enhanced_fields:
        if field in stats.columns:
            non_zero = stats[stats[field] > 0][field].count()
            print(f"  {field}: {non_zero} players with data")

    # Save to CSV for inspection
    output_file = Path(__file__).parent.parent / "data" / "test_fetch_2024_week1.csv"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    stats.to_csv(output_file, index=False)
    print(f"\n💾 Data saved to: {output_file}")

    print("\n" + "=" * 60)
    print("✅ Data fetch complete!")
    print(f"   Total players: {len(stats)}")
    print(f"   Total fields: {len(stats.columns)}")
    print("   No API credentials needed! 🎉")


if __name__ == "__main__":
    main()