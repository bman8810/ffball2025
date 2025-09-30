#!/usr/bin/env python3
"""
Quick test script to verify ESPN API connection with configured credentials.
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get credentials
ESPN_S2 = os.getenv("ESPN_S2")
ESPN_SWID = os.getenv("ESPN_SWID")
ESPN_LEAGUE_ID = int(os.getenv("ESPN_TEST_LEAGUE_ID", "803552"))

print("=" * 60)
print("ESPN API Connection Test")
print("=" * 60)

# Check credentials
print(f"\n✓ ESPN_SWID configured: {bool(ESPN_SWID)}")
print(f"✓ ESPN_S2 configured: {bool(ESPN_S2)}")
print(f"✓ League ID: {ESPN_LEAGUE_ID}")

# Test connection
try:
    from src.services.espn_league_client import ESPNLeagueClient

    print("\n" + "-" * 60)
    print("Testing ESPN League Client...")
    print("-" * 60)

    client = ESPNLeagueClient(espn_s2=ESPN_S2, swid=ESPN_SWID)
    league = client.get_league(ESPN_LEAGUE_ID, 2025)

    print(f"\n✅ Successfully connected to ESPN league!")
    print(f"   League Name: {league.settings.name}")
    print(f"   Team Count: {league.settings.team_count}")
    print(f"   Season: {league.year}")

    # Check league type
    is_regular = client.is_regular_league(league)
    league_type = "Regular/Redraft" if is_regular else "Keeper/Dynasty"
    print(f"   League Type: {league_type}")

    # Test teams
    print(f"\n   Teams ({len(league.teams)}):")
    for i, team in enumerate(league.teams[:5], 1):  # Show first 5
        print(f"     {i}. {team.team_name} (Owner: {team.owner}) - {team.wins}-{team.losses}")

    if len(league.teams) > 5:
        print(f"     ... and {len(league.teams) - 5} more teams")

    print("\n" + "=" * 60)
    print("✅ ESPN Integration Test PASSED")
    print("=" * 60)

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    print("\nPlease check:")
    print("  1. ESPN_S2 and ESPN_SWID are correct in .env")
    print("  2. Cookies haven't expired")
    print("  3. League ID is correct")
    print("  4. League is accessible with your account")
    exit(1)