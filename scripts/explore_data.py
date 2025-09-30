#!/usr/bin/env python3
"""Quick data exploration script"""
import pandas as pd
from pathlib import Path

data_dir = Path("data/historical")

# Load a sample week
print("📊 Exploring 2024 Week 1 data...\n")
df = pd.read_parquet(data_dir / "season=2024" / "week=01" / "stats.parquet")

print(f"✅ Total players: {len(df):,}")
print(f"✅ Total fields: {len(df.columns)}")
print()

# Show position breakdown
print("📋 Players by position:")
print(df['position'].value_counts())
print()

# Top QBs
print("🏆 Top 10 QBs by passing yards:")
qbs = df[df['position'] == 'QB'].nlargest(10, 'passing_yards')
print(qbs[['player_name', 'team_id', 'passing_yards', 'passing_tds']].to_string(index=False))
print()

# Top RBs
print("🏆 Top 10 RBs by rushing yards:")
rbs = df[df['position'] == 'RB'].nlargest(10, 'rushing_yards')
print(rbs[['player_name', 'team_id', 'rushing_yards', 'rushing_tds']].to_string(index=False))
print()

# Show enhanced fields
print("🎯 Sample enhanced fields:")
enhanced = ['pass_rtg', 'cmp_pct', 'off_snp', 'rec_air_yd', 'rush_btkl', 'idp_tkl']
for field in enhanced:
    if field in df.columns:
        count = df[df[field] > 0].shape[0]
        print(f"  ✅ {field}: {count} players with data")

print()
print(f"📂 Full dataset: {data_dir}")
print("   Query with: duckdb")
print("   Load with: pd.read_parquet('data/historical/season=2024/week=01/stats.parquet')")