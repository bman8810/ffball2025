#!/usr/bin/env python3
"""
Load current 2025 NFL season data using Sleeper API.
Since nfl_data_py doesn't have 2025 data yet, we use Sleeper.
"""

import requests
import pandas as pd
from pathlib import Path
import json
from datetime import datetime

def load_2025_teams():
    """Load current NFL teams for 2025."""
    print("Loading 2025 NFL teams...")

    # Use the teams from our existing data (teams don't change much)
    teams_file = Path("./data/teams/nfl_teams.parquet")
    if teams_file.exists():
        teams = pd.read_parquet(teams_file)
        print(f"✅ Using existing teams data: {len(teams)} teams")
        return teams
    else:
        print("❌ No teams data found. Run load_data_cli.py --teams-only first")
        return None

def load_2025_players_from_sleeper():
    """Load 2025 players from Sleeper API."""
    print("Loading 2025 NFL players from Sleeper API...")

    try:
        # Get players from Sleeper API
        url = 'https://api.sleeper.app/v1/players/nfl'
        response = requests.get(url, timeout=30)

        if response.status_code != 200:
            raise Exception(f"API returned {response.status_code}")

        players_data = response.json()
        print(f"Received {len(players_data)} total players from Sleeper")

        # Convert to DataFrame
        players_list = []
        for player_id, player_info in players_data.items():
            if (player_info.get('active') and
                player_info.get('position') in ['QB', 'RB', 'WR', 'TE', 'K'] and
                player_info.get('team') is not None):

                players_list.append({
                    'player_id': player_id,
                    'player_name': player_info.get('full_name', ''),
                    'position': player_info.get('position', ''),
                    'team_id': player_info.get('team', ''),
                    'jersey_number': player_info.get('number'),
                    'years_exp': player_info.get('years_exp', 0),
                    'college': player_info.get('college', ''),
                    'height': player_info.get('height', ''),
                    'weight': player_info.get('weight', ''),
                    'age': player_info.get('age'),
                    'birth_date': player_info.get('birth_date'),
                    'rookie_year': 2025 - (player_info.get('years_exp', 0) if player_info.get('years_exp') else 0)
                })

        players_df = pd.DataFrame(players_list)

        # Create directory structure
        players_dir = Path("./data/players/season=2025")
        players_dir.mkdir(parents=True, exist_ok=True)

        # Save players data
        players_file = players_dir / "players.parquet"
        players_df.to_parquet(players_file, index=False)

        print(f"✅ Saved {len(players_df)} active fantasy players to {players_file}")

        # Show breakdown by position
        position_counts = players_df['position'].value_counts()
        for pos, count in position_counts.items():
            print(f"  {pos}: {count} players")

        return players_df

    except Exception as e:
        print(f"❌ Error loading 2025 players: {e}")
        return None

def load_2025_current_week_stats():
    """
    Try to load current week stats.
    Note: Sleeper might not have weekly stats readily available via simple API.
    """
    print("Checking for 2025 weekly stats...")

    # For now, we'll create placeholder data structure
    # Real stats would need to be pulled from a different endpoint or service
    current_week = 3  # Week 3 as mentioned

    print(f"Current week: {current_week}")
    print("Note: Live weekly stats require more complex API integration")
    print("For now, we have the current roster data which is the foundation")

    return None

def main():
    """Load all available 2025 current season data."""
    print("🏈 Loading 2025 Current NFL Season Data")
    print("=" * 50)

    # Load teams
    teams = load_2025_teams()

    # Load current players
    players = load_2025_players_from_sleeper()

    # Try to load current stats
    stats = load_2025_current_week_stats()

    if players is not None:
        print()
        print("🎉 2025 Season Data Loading Complete!")
        print("=" * 50)
        print(f"✅ Players: {len(players)} active fantasy players")
        print(f"✅ Teams: {len(teams) if teams is not None else 'Using existing'}")
        print(f"📅 Data as of: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print()
        print("Data Structure Created:")
        print("./data/players/season=2025/players.parquet")
        print()
        print("Next Steps:")
        print("1. Run your data analysis script to see updated totals")
        print("2. Weekly stats will need live API integration")
        print("3. Consider setting up scheduled updates for roster changes")
    else:
        print("❌ Failed to load 2025 data")

if __name__ == "__main__":
    main()