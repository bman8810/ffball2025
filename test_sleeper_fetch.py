#!/usr/bin/env python3
"""Test manual Sleeper league data fetch."""

import sys
sys.path.insert(0, '/home/barricreed/dev/ffball2025')

from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter

print("=" * 70)
print("Sleeper Manual Fetch Test")
print("=" * 70)

league_id = "1257448634111250432"
week = 4

try:
    print(f"\nFetching Sleeper league {league_id}, week {week}...")

    adapter = SleeperLeagueAdapter()
    snapshot = adapter.fetch_snapshot(league_id, week)

    print(f"\n✅ SUCCESS!")
    print(f"\nSnapshot Details:")
    print(f"  League ID: {snapshot.league_id}")
    print(f"  Platform: {snapshot.platform}")
    print(f"  Season: {snapshot.season}")
    print(f"  Week: {snapshot.week}")
    print(f"  Teams: {snapshot.team_count}")
    print(f"  Total Players: {snapshot.total_players}")
    print(f"  Data Quality: {snapshot.data_quality_score:.2%}")

    print(f"\nSample Team:")
    if snapshot.teams:
        team = snapshot.teams[0]
        print(f"  {team.name} ({team.owner_name})")
        print(f"  Record: {team.record.wins}-{team.record.losses}")
        print(f"  Points For: {team.points_for:.2f}")

    print(f"\nSample Roster:")
    if snapshot.rosters:
        roster = snapshot.rosters[0]
        print(f"  Starters: {len(roster.starters)}")
        print(f"  Bench: {len(roster.bench)}")
        print(f"  Total: {len(roster.all_players)}")

    print("\n" + "=" * 70)
    print("✅ Sleeper Fetch Test PASSED")
    print("=" * 70)

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)