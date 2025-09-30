#!/usr/bin/env python3
"""
Direct test of ESPN API without internal dependencies.
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

ESPN_S2 = os.getenv("ESPN_S2")
ESPN_SWID = os.getenv("ESPN_SWID")
ESPN_LEAGUE_ID = 803552
YEAR = 2025

print("=" * 70)
print("ESPN API Direct Connection Test")
print("=" * 70)

print(f"\n✓ ESPN_SWID configured: {bool(ESPN_SWID)}")
print(f"✓ ESPN_S2 configured: {bool(ESPN_S2)}")
print(f"✓ League ID: {ESPN_LEAGUE_ID}")
print(f"✓ Year: {YEAR}")

# Test direct ESPN API connection
try:
    from espn_api.football import League

    print("\n" + "-" * 70)
    print("Connecting to ESPN Fantasy League...")
    print("-" * 70)

    league = League(
        league_id=ESPN_LEAGUE_ID,
        year=YEAR,
        espn_s2=ESPN_S2,
        swid=ESPN_SWID
    )

    print(f"\n✅ Successfully connected to ESPN!")
    print(f"\n📋 League Information:")
    print(f"   Name: {league.settings.name}")
    print(f"   Year: {league.year}")
    print(f"   Team Count: {league.settings.team_count}")
    print(f"   Regular Season Weeks: {league.settings.reg_season_count}")

    # Check league type
    keeper_count = league.settings.keeper_count
    is_dynasty = getattr(league.settings, 'is_dynasty', False)

    if keeper_count > 0:
        league_type = f"Keeper League ({keeper_count} keepers)"
    elif is_dynasty:
        league_type = "Dynasty League"
    else:
        league_type = "Redraft League ✅"

    print(f"   League Type: {league_type}")

    # Show teams
    print(f"\n👥 Teams:")
    for i, team in enumerate(league.teams, 1):
        wins = team.wins
        losses = team.losses
        ties = getattr(team, 'ties', 0)
        # ESPN team has 'owners' dict with owner info
        owners = getattr(team, 'owners', {})
        if isinstance(owners, dict):
            owner = list(owners.values())[0] if owners else 'Unknown'
        else:
            owner = str(owners) if owners else 'Unknown'
        print(f"   {i:2d}. {team.team_name:30s} ({str(owner)[:20]:20s}) {wins}-{losses}-{ties}")

    # Show sample roster
    if league.teams:
        sample_team = league.teams[0]
        print(f"\n🏈 Sample Roster (Team: {sample_team.team_name}):")

        if hasattr(sample_team, 'roster') and sample_team.roster:
            print(f"   Total players: {len(sample_team.roster)}")
            print(f"   Sample players:")
            for player in sample_team.roster[:5]:  # Show first 5
                player_name = getattr(player, 'name', 'Unknown')
                player_pos = getattr(player, 'position', 'N/A')
                player_id = getattr(player, 'playerId', 'N/A')
                print(f"      {player_pos:4s} {player_name:30s} (ESPN ID: {player_id})")
            if len(sample_team.roster) > 5:
                print(f"      ... and {len(sample_team.roster) - 5} more players")

    print("\n" + "=" * 70)
    print("✅ ESPN API Test PASSED - Your credentials are working!")
    print("=" * 70)

    print("\n💡 Next Steps:")
    print("   1. ESPN integration is ready")
    print("   2. Player IDs will be mapped to Sleeper format automatically")
    print("   3. Run Dagster to materialize ESPN league data")

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    print(f"\nError type: {type(e).__name__}")

    import traceback
    print("\nFull traceback:")
    traceback.print_exc()

    print("\n🔍 Troubleshooting:")
    print("   1. Check ESPN_S2 and ESPN_SWID in .env file")
    print("   2. Cookies may have expired (get fresh ones from browser)")
    print("   3. Verify league ID is correct")
    print("   4. Make sure you have access to the league")
    exit(1)