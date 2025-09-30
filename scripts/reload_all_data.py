#!/usr/bin/env python3
"""
Complete data reload script - Drop and reload all data from 2020 to current.

This script:
1. Clears existing data
2. Fetches fresh data from Sleeper API (2020-2025 Week 3)
3. Saves to organized parquet files
4. No migration locks - direct API fetch
"""
import sys
import shutil
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.services.sleeper_enhanced_client import SleeperEnhancedClient
import pandas as pd


def clear_existing_data(data_dir: Path):
    """Clear existing historical data"""
    print("🗑️  Clearing existing data...")

    dirs_to_clear = [
        data_dir / "historical",
        data_dir / "enhanced",
        data_dir / "weekly"
    ]

    for dir_path in dirs_to_clear:
        if dir_path.exists():
            shutil.rmtree(dir_path)
            print(f"   Cleared: {dir_path}")

    print("✅ Data cleared\n")


def fetch_and_save_week(client: SleeperEnhancedClient, season: int, week: int, output_dir: Path):
    """Fetch and save a single week of data"""
    try:
        # Fetch data
        stats = client.get_enhanced_weekly_stats(season=season, week=week)

        if len(stats) == 0:
            print(f"   ⚠️  {season} W{week:02d}: No data available")
            return False

        # Create output directory
        week_dir = output_dir / f"season={season}" / f"week={week:02d}"
        week_dir.mkdir(parents=True, exist_ok=True)

        # Save to parquet
        output_file = week_dir / "stats.parquet"
        stats.to_parquet(output_file, index=False)

        print(f"   ✅ {season} W{week:02d}: {len(stats):,} players, {len(stats.columns)} fields → {output_file}")
        return True

    except Exception as e:
        print(f"   ❌ {season} W{week:02d}: {str(e)}")
        return False


def main():
    print("=" * 80)
    print("🏈 COMPLETE DATA RELOAD: 2020-2025 Week 3")
    print("=" * 80)
    print()

    # Setup
    data_dir = Path(__file__).parent.parent / "data"
    output_dir = data_dir / "historical"

    # Step 1: Clear existing data
    clear_existing_data(data_dir)

    # Step 2: Initialize client
    print("📡 Initializing Sleeper API client...")
    client = SleeperEnhancedClient()
    print("✅ Client ready (no credentials needed!)\n")

    # Step 3: Fetch all data
    print("📊 Fetching historical data...")
    print("-" * 80)

    total_weeks = 0
    successful_weeks = 0
    failed_weeks = 0

    # 2020-2023: Full seasons (18 weeks each)
    for season in range(2020, 2024):
        print(f"\n📅 Season {season} (18 weeks)")
        for week in range(1, 19):
            if fetch_and_save_week(client, season, week, output_dir):
                successful_weeks += 1
            else:
                failed_weeks += 1
            total_weeks += 1

    # 2024: Full season (18 weeks)
    print(f"\n📅 Season 2024 (18 weeks)")
    for week in range(1, 19):
        if fetch_and_save_week(client, 2024, week, output_dir):
            successful_weeks += 1
        else:
            failed_weeks += 1
        total_weeks += 1

    # 2025: Weeks 1-3 only
    print(f"\n📅 Season 2025 (Weeks 1-3)")
    for week in range(1, 4):
        if fetch_and_save_week(client, 2025, week, output_dir):
            successful_weeks += 1
        else:
            failed_weeks += 1
        total_weeks += 1

    # Step 4: Summary
    print()
    print("=" * 80)
    print("📊 RELOAD SUMMARY")
    print("=" * 80)
    print(f"Total weeks processed: {total_weeks}")
    print(f"✅ Successful: {successful_weeks}")
    print(f"❌ Failed: {failed_weeks}")
    print(f"Success rate: {successful_weeks/total_weeks*100:.1f}%")
    print()

    # Check data size
    if output_dir.exists():
        parquet_files = list(output_dir.rglob("*.parquet"))
        print(f"📁 Total parquet files: {len(parquet_files)}")

        total_size = sum(f.stat().st_size for f in parquet_files)
        print(f"💾 Total data size: {total_size / 1024 / 1024:.2f} MB")

    print()
    print("=" * 80)
    print("✅ DATA RELOAD COMPLETE!")
    print("=" * 80)
    print()
    print(f"📂 Data location: {output_dir}")
    print()
    print("Next steps:")
    print("  1. Validate data: python3 scripts/validate_migration.py")
    print("  2. Query data: duckdb data/historical/")
    print("  3. Build analytics: See examples/ folder")
    print()


if __name__ == "__main__":
    main()