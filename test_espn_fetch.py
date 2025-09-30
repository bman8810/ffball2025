"""Manual ESPN league fetch test for quickstart validation."""

import os
from dotenv import load_dotenv
from src.adapters.espn_league_adapter import ESPNLeagueAdapter

load_dotenv()

print("=" * 70)
print("ESPN Manual Fetch Test")
print("=" * 70)
print()

# Get ESPN credentials
espn_s2 = os.getenv("ESPN_S2")
swid = os.getenv("SWID")
league_id = 803552
year = 2025
week = 4

print(f"Fetching ESPN league {league_id}, week {week}...")
print()

# Create adapter and fetch
adapter = ESPNLeagueAdapter()
snapshot = adapter.fetch_snapshot(
    league_id=league_id,
    year=year,
    week=week,
    espn_s2=espn_s2,
    swid=swid
)

print("✅ SUCCESS!")
print()
print("Snapshot Details:")
print(f"  League ID: {snapshot.league_id}")
print(f"  Platform: {snapshot.platform}")
print(f"  Season: {snapshot.season}")
print(f"  Week: {snapshot.week}")
print(f"  Teams: {len(snapshot.teams)}")
print(f"  Total Players: {sum(len(roster.slots) for roster in snapshot.rosters)}")
print(f"  Data Quality: {snapshot.data_quality_score * 100:.2f}%")
print()

# Show sample team
if snapshot.teams:
    team = snapshot.teams[0]
    print(f"Sample Team:")
    print(f"  {team.name} ({team.team_id})")
    print(f"  Record: {team.record.wins}-{team.record.losses}-{team.record.ties}")
    print(f"  Points For: {team.points_for:.2f}")
    print()

# Show sample roster
if snapshot.rosters:
    roster = snapshot.rosters[0]
    starters = [s for s in roster.slots if s.designation == "starter"]
    print(f"Sample Roster:")
    print(f"  Starters: {len(starters)}")
    if starters[:3]:
        print(f"  First 3 starters:")
        for slot in starters[:3]:
            print(f"    - Player ID: {slot.player_id}, Position: {slot.position}")