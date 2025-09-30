#!/usr/bin/env python3
"""
Materialize weekly data using Dagster assets.
This is the production-grade way to fetch and store data.
"""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dagster import build_asset_context
from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset


def main():
    print("🏈 Materializing weekly data via Dagster...")
    print("=" * 60)

    # Materialize 2025 Week 1
    partition_key = "2025_W01"
    print(f"\n📊 Materializing partition: {partition_key}")

    context = build_asset_context(partition_key=partition_key)
    result = enhanced_weekly_2025_asset(context)

    print(f"\n✅ Success!")
    print(f"   Records: {len(result)}")
    print(f"   Fields: {len(result.columns)}")

    # Show sample
    print("\n📋 Sample (top 10 QBs by passing yards):")
    qbs = result[result['position'] == 'QB'].sort_values('passing_yards', ascending=False)
    display_cols = ['player_name', 'team_id', 'passing_yards', 'passing_tds', 'pass_rtg']
    available = [c for c in display_cols if c in qbs.columns]
    print(qbs[available].head(10))


if __name__ == "__main__":
    main()