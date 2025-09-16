#!/usr/bin/env python3
"""
Demo script showing how to use the configuration system.
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from ffball2025.config import (
    get_settings,
    get_scoring_rules_for_type,
    reset_settings
)


def main():
    """Demonstrate configuration loading and usage."""
    print("FFball2025 Configuration Demo")
    print("=" * 40)

    # Load configuration
    settings = get_settings()

    print(f"\n📊 League Configuration:")
    print(f"  Name: {settings.league.name}")
    print(f"  Type: {settings.league.type}")
    print(f"  ID: {settings.league.id}")

    print(f"\n🏈 Scoring Rules:")
    scoring = settings.league.scoring_rules
    print(f"  Pass Yards: {scoring.pass_yards} pts/yard")
    print(f"  Pass TDs: {scoring.pass_td} pts/td")
    print(f"  Receptions (PPR): {scoring.receptions} pts/catch")
    print(f"  Rush TDs: {scoring.rush_td} pts/td")

    print(f"\n👥 Roster Slots:")
    roster = settings.league.roster_slots
    print(f"  QB: {roster.QB}, RB: {roster.RB}, WR: {roster.WR}")
    print(f"  TE: {roster.TE}, FLEX: {roster.FLEX}")
    print(f"  Bench: {roster.BENCH}")

    print(f"\n🤖 Model Configuration:")
    model = settings.model
    print(f"  Recency Weights: {model.recency_weights}")
    print(f"  Variance Window: {model.variance_window} weeks")
    print(f"  Simulation Runs: {model.simulation_runs}")
    print(f"  Matchup Influence: {model.matchup_influence}")

    print(f"\n⏰ Scheduling:")
    schedule = settings.scheduling
    print(f"  Timezone: {schedule.timezone}")
    print(f"  Weekly Run: {schedule.weekly_run}")
    print(f"  Sunday Refresh: {schedule.sunday_refresh}")

    print(f"\n📡 Data Sources:")
    data = settings.data_sources
    print(f"  Primary: {data.primary}")
    print(f"  Fallback: {data.fallback}")

    print(f"\n🔍 Monitoring:")
    monitor = settings.monitoring
    print(f"  Log Level: {monitor.log_level}")
    print(f"  Alert Email: {monitor.alert_email}")
    print(f"  Freshness Threshold: {monitor.freshness_threshold_hours}h")

    print(f"\n💾 Database:")
    db = settings.database
    print(f"  URL: {db.url[:25]}...")
    print(f"  Pool Size: {db.pool_size}")
    print(f"  Echo SQL: {db.echo}")

    print(f"\n📋 Scoring Rules Helper Demo:")
    for league_type in ['ppr', 'half_ppr', 'standard']:
        rules = get_scoring_rules_for_type(league_type)
        print(f"  {league_type.upper()}: {rules.receptions} pts per reception")

    print(f"\n✅ Configuration loaded successfully!")
    print(f"   Use get_settings() anywhere in your code to access config")
    print(f"   Environment variables override config.yaml values")
    print(f"   Example: FFBALL_DATABASE__URL=... python script.py")


if __name__ == "__main__":
    main()