#!/usr/bin/env python3
"""
Analyze data assets and show row counts for each dataset.
"""

import pandas as pd
import os
from pathlib import Path
import glob
from collections import defaultdict

def analyze_data_assets():
    """Analyze all data assets and show row counts."""

    print("🏈 NFL Fantasy Football Data Asset Analysis")
    print("=" * 60)

    data_dir = Path("./data")
    if not data_dir.exists():
        print("❌ Data directory not found!")
        return

    total_rows = 0
    asset_summary = defaultdict(list)

    # Find all parquet files
    parquet_files = list(data_dir.rglob("*.parquet"))
    csv_files = list(data_dir.rglob("*.csv"))

    print(f"📊 Found {len(parquet_files)} parquet files and {len(csv_files)} CSV files")
    print()

    # Analyze by category
    categories = {
        "Teams": [],
        "Players": [],
        "Stats": [],
        "Historical": [],
        "Samples": [],
        "Other": []
    }

    for file_path in parquet_files + csv_files:
        try:
            # Read the file
            if file_path.suffix == '.parquet':
                df = pd.read_parquet(file_path)
            else:
                df = pd.read_csv(file_path)

            rows = len(df)
            cols = len(df.columns)
            total_rows += rows

            # Categorize the file
            relative_path = file_path.relative_to(data_dir)
            path_str = str(relative_path)

            if "team" in path_str.lower():
                categories["Teams"].append((path_str, rows, cols))
            elif "player" in path_str.lower():
                categories["Players"].append((path_str, rows, cols))
            elif "stat" in path_str.lower():
                categories["Stats"].append((path_str, rows, cols))
            elif "historical" in path_str.lower():
                categories["Historical"].append((path_str, rows, cols))
            elif "sample" in path_str.lower():
                categories["Samples"].append((path_str, rows, cols))
            else:
                categories["Other"].append((path_str, rows, cols))

        except Exception as e:
            print(f"❌ Error reading {file_path}: {str(e)}")

    # Print summary by category
    for category, files in categories.items():
        if files:
            print(f"📂 {category} Data:")
            print("-" * 40)
            category_total = 0
            for path, rows, cols in sorted(files):
                print(f"  {path:<35} {rows:>8,} rows  {cols:>3} cols")
                category_total += rows
            print(f"  {'TOTAL':<35} {category_total:>8,} rows")
            print()

    # Summary by season for historical data
    print("📅 Historical Data by Season:")
    print("-" * 40)
    season_data = defaultdict(int)

    for file_path in parquet_files:
        if "historical" in str(file_path) and "season=" in str(file_path):
            try:
                season = str(file_path).split("season=")[1].split("/")[0]
                df = pd.read_parquet(file_path)
                season_data[season] += len(df)
            except:
                pass

    for season in sorted(season_data.keys()):
        print(f"  Season {season:<10} {season_data[season]:>8,} rows")

    print()
    print("🎯 GRAND TOTAL:")
    print("-" * 40)
    print(f"Total data files: {len(parquet_files) + len(csv_files)}")
    print(f"Total rows across all assets: {total_rows:,}")

    # Check for key assets
    print()
    print("🔍 Key Asset Check:")
    print("-" * 40)

    key_assets = [
        "./data/teams/nfl_teams.parquet",
        "./data/players/season=2024/players.parquet",
        "./data/historical/season=2020/players.parquet",
        "./data/historical/season=2024/players.parquet"
    ]

    for asset_path in key_assets:
        if Path(asset_path).exists():
            try:
                df = pd.read_parquet(asset_path)
                print(f"  ✅ {asset_path}: {len(df):,} rows")
            except:
                print(f"  ❌ {asset_path}: Error reading")
        else:
            print(f"  ❌ {asset_path}: Not found")

if __name__ == "__main__":
    analyze_data_assets()