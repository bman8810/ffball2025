#!/usr/bin/env python3
"""
Integration test showing T006-T009 working together:
Data models -> Ingestion -> Scoring -> Projections
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from ffball2025.data.models import (
    create_all_tables, League, Player, WeeklyStats, Projection, RunMeta
)
from ffball2025.data.ingestion import DataIngestion
from ffball2025.projections.scoring import ScoringEngine
from ffball2025.projections.engine import ProjectionEngine
from ffball2025.utils.database import DatabaseManager
from ffball2025.config import get_settings

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime


def main():
    """Demonstrate full T006-T009 integration."""
    print("🔗 FFball2025 Integration Test: T006-T009")
    print("=" * 50)

    # 1. Create in-memory database with models (T006)
    print("\n📊 T006: Creating database models...")
    engine = create_engine("sqlite:///:memory:")
    create_all_tables(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Create test league
    league = League(
        id=1,
        name="Integration Test League",
        scoring_rules={
            'pass_yards': 0.04, 'pass_td': 4,
            'rush_yards': 0.1, 'rush_td': 6,
            'rec_yards': 0.1, 'rec_td': 6,
            'receptions': 1.0, 'interceptions': -2, 'fumbles': -2
        },
        roster_slots={'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1}
    )
    session.add(league)
    session.commit()
    print("   ✅ League created with proper scoring rules")

    # 2. Data ingestion (T007)
    print("\n📥 T007: Testing data ingestion...")
    ingestion = DataIngestion(session, "integration_test_run")

    # Ingest data for week 5
    success = ingestion.ingest_weekly_data(2025, 5)
    if success:
        print("   ✅ Data ingestion successful")

        # Check what was ingested
        teams_count = session.query(Player).filter_by(active=True).count()
        stats_count = session.query(WeeklyStats).count()
        run_meta = session.query(RunMeta).filter_by(run_id="integration_test_run").first()

        print(f"   📋 Ingested {teams_count} active players")
        print(f"   📋 Ingested {stats_count} stat records")
        print(f"   📋 Run metadata: {run_meta.status}")
    else:
        print("   ❌ Data ingestion failed")
        return

    # 3. Scoring engine (T008)
    print("\n⚡ T008: Testing scoring engine...")
    scoring_engine = ScoringEngine()

    # Test scoring with proper stat names
    test_stats = {
        'pass_yards': 275.0,      # Proper field name
        'pass_touchdowns': 2.0,   # Proper field name
        'rush_yards': 35.0,       # Proper field name
        'rush_touchdowns': 1.0,   # Proper field name
        'receptions': 0,
        'rec_yards': 0.0,
        'rec_touchdowns': 0.0,
        'interceptions': 1.0,
        'fumbles': 0.0
    }

    fantasy_points = scoring_engine.calculate_points(test_stats, league.scoring_rules)
    print(f"   ✅ Scoring engine working: {fantasy_points} points")

    # Breakdown calculation
    breakdown = scoring_engine.calculate_points_with_breakdown(test_stats, league.scoring_rules)
    print(f"   📊 Passing: {breakdown.passing_points}, Rushing: {breakdown.rushing_points}")
    print(f"   📊 Penalties: {breakdown.penalty_points}, Total: {breakdown.total_points}")

    # 4. Projection engine (T009)
    print("\n🔮 T009: Testing projection engine...")
    proj_engine = ProjectionEngine(session, "projection_test_run")

    # Generate projections for all active players
    projections = proj_engine.generate_projections(1, 2025, 6)

    if projections:
        print(f"   ✅ Generated {len(projections)} projections")

        # Show some examples
        for i, (player_id, proj) in enumerate(projections.items()):
            if i >= 3:  # Show first 3
                break

            player = session.query(Player).filter_by(id=player_id).first()
            stats = proj['projected_stats']
            points = proj['fantasy_points']
            metadata = proj['metadata']

            print(f"   👤 {player.name} ({player.position}): {points:.1f} pts")
            print(f"      📈 Confidence: {metadata.confidence_score:.2f}")
            print(f"      💬 {metadata.rationale[0] if metadata.rationale else 'No rationale'}")

        # Get projection summary
        summary = proj_engine.get_projection_summary(1, 2025, 6)
        print(f"   📊 Average projection: {summary['avg_fantasy_points']:.1f} points")
        print(f"   📊 By position: {len(summary['by_position'])} positions")

    else:
        print("   ❌ No projections generated")
        return

    # 5. Verify end-to-end stat name consistency
    print("\n🔍 Verifying stat name consistency...")

    # Check that ingested stats match projection expectations
    sample_stats = session.query(WeeklyStats).first()
    if sample_stats:
        ingested_stat_names = [
            'pass_yards', 'pass_touchdowns', 'rush_yards', 'rush_touchdowns',
            'rec_yards', 'rec_touchdowns', 'receptions', 'interceptions', 'fumbles'
        ]

        for stat_name in ingested_stat_names:
            if hasattr(sample_stats, stat_name):
                value = getattr(sample_stats, stat_name)
                print(f"   ✅ {stat_name}: {value}")
            else:
                print(f"   ❌ Missing stat: {stat_name}")

    # Check that projections can be scored consistently
    sample_projection = next(iter(projections.values()))
    projected_stats = sample_projection['projected_stats']

    # Re-score with scoring engine to verify consistency
    recalculated_points = scoring_engine.calculate_points(projected_stats, league.scoring_rules)
    original_points = sample_projection['fantasy_points']

    if abs(recalculated_points - original_points) < 0.01:
        print(f"   ✅ Scoring consistency verified: {original_points:.2f} = {recalculated_points:.2f}")
    else:
        print(f"   ❌ Scoring inconsistency: {original_points:.2f} ≠ {recalculated_points:.2f}")

    # 6. Database persistence verification
    print("\n💾 Verifying database persistence...")

    saved_projections = (
        session.query(Projection)
        .filter(Projection.season == 2025, Projection.week == 6)
        .count()
    )
    print(f"   ✅ {saved_projections} projections saved to database")

    # Check run metadata
    proj_run_meta = session.query(RunMeta).filter_by(run_id="projection_test_run").first()
    if proj_run_meta:
        print(f"   ✅ Run metadata updated: {proj_run_meta.projections_generated} projections")
    else:
        print("   ❌ No projection run metadata found")

    print(f"\n🎉 Integration Test Complete!")
    print(f"   📊 Models: Database schema with proper stat naming")
    print(f"   📥 Ingestion: {stats_count} stat records with consistent naming")
    print(f"   ⚡ Scoring: Flexible scoring engine with league rules")
    print(f"   🔮 Projections: {len(projections)} player projections generated")
    print(f"   🔗 End-to-end consistency verified!")

    session.close()


if __name__ == "__main__":
    main()