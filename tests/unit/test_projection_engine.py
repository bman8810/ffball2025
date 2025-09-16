"""Tests for projection engine with consistent stat naming."""

import os
import sys
import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
import numpy as np

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.projections.engine import ProjectionEngine, ProjectionMetadata
from ffball2025.data.models import (
    Base, Player, Team, League, WeeklyStats, Projection, RunMeta,
    create_all_tables
)
from ffball2025.config import reset_settings, ScoringRules
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestProjectionEngine:
    """Test projection engine functionality."""

    def setup_method(self):
        """Set up test database and projection engine."""
        reset_settings()

        # Use in-memory SQLite for testing
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        # Create test league
        self.league = League(
            id=1,
            name="Test League",
            scoring_rules={
                'pass_yards': 0.04, 'pass_td': 4,
                'rush_yards': 0.1, 'rush_td': 6,
                'rec_yards': 0.1, 'rec_td': 6,
                'receptions': 1.0, 'interceptions': -2, 'fumbles': -2
            },
            roster_slots={'QB': 1, 'RB': 2, 'WR': 3}
        )
        self.session.add(self.league)

        # Create test run metadata
        self.run_meta = RunMeta(
            run_id="test_projection_run",
            season=2025,
            week=5,
            status="running"
        )
        self.session.add(self.run_meta)

        self.session.commit()

        # Initialize projection engine
        self.proj_engine = ProjectionEngine(self.session, "test_projection_run")

    def teardown_method(self):
        """Clean up after each test."""
        self.session.close()
        reset_settings()

    def test_projection_engine_initialization(self):
        """Test projection engine initialization."""
        assert self.proj_engine.run_id == "test_projection_run"
        assert self.proj_engine.db_session is self.session
        assert hasattr(self.proj_engine, 'scoring_engine')
        assert hasattr(self.proj_engine, 'recency_weights')

    def test_position_baselines_have_proper_stat_names(self):
        """Test that position baselines use correct stat field names."""
        # Test all positions
        positions = ['QB', 'RB', 'WR', 'TE']

        for position in positions:
            baseline = self.proj_engine._get_position_baseline(position)

            # Required stat fields that match WeeklyStats model
            required_fields = [
                'pass_yards', 'pass_touchdowns',  # NOT 'passing_yards', 'pass_tds'
                'rush_yards', 'rush_touchdowns',  # NOT 'rushing_yards', 'rush_tds'
                'rec_yards', 'rec_touchdowns',    # NOT 'receiving_yards', 'rec_tds'
                'receptions', 'interceptions', 'fumbles'
            ]

            for field in required_fields:
                assert field in baseline, f"Missing {field} in {position} baseline"
                assert isinstance(baseline[field], (int, float)), f"{field} should be numeric"

    def test_project_single_player_with_no_data(self):
        """Test projecting a player with no historical data."""
        # Create test player
        player = Player(
            id=1, name="New Player", position="WR", team="KC", active=True
        )
        self.session.add(player)
        self.session.commit()

        # Project player with no historical data
        projection_data = self.proj_engine._project_single_player(
            player, self.league, 2025, 5
        )

        assert projection_data is not None
        assert projection_data['player_id'] == 1
        assert projection_data['fantasy_points'] > 0

        # Should use position baseline
        projected_stats = projection_data['projected_stats']
        assert 'rec_yards' in projected_stats
        assert 'rec_touchdowns' in projected_stats
        assert projected_stats['rec_yards'] > 0  # WR should have receiving yards

        # Metadata should indicate low confidence
        metadata = projection_data['metadata']
        assert metadata.confidence_score < 0.5
        assert metadata.weeks_of_data == 0
        assert "baseline" in " ".join(metadata.rationale).lower()

    def test_project_single_player_with_historical_data(self):
        """Test projecting a player with historical performance data."""
        # Create test player
        player = Player(
            id=2, name="Veteran Player", position="RB", team="SF", active=True
        )
        self.session.add(player)

        # Create historical stats (weeks 1-4 for week 5 projection)
        for week in range(1, 5):
            stats = WeeklyStats(
                player_id=2,
                season=2025,
                week=week,
                team="SF",
                snaps=55,
                rush_att=18 + week,  # Increasing trend
                rush_yards=80.0 + (week * 10),  # 90, 100, 110, 120
                rush_touchdowns=1.0,
                targets=4,
                receptions=3,
                rec_yards=25.0,
                rec_touchdowns=0.0,
                fumbles=0.0
            )
            self.session.add(stats)

        self.session.commit()

        # Project player
        projection_data = self.proj_engine._project_single_player(
            player, self.league, 2025, 5
        )

        assert projection_data is not None
        projected_stats = projection_data['projected_stats']

        # Should reflect historical performance trend
        assert projected_stats['rush_yards'] > 80  # Should be weighted average of 90-120
        assert projected_stats['rush_touchdowns'] == 1.0
        assert projected_stats['rush_att'] > 18

        # Metadata should show higher confidence with data
        metadata = projection_data['metadata']
        assert metadata.confidence_score > 0.5
        assert metadata.weeks_of_data == 4
        assert any("games" in rationale for rationale in metadata.rationale)

    def test_weighted_projection_calculation(self):
        """Test weighted average calculation for projections."""
        # Create mock recent stats
        mock_stats = []
        for i, yards in enumerate([120, 100, 80, 60]):  # Recent to oldest
            stat = Mock()
            stat.rush_yards = yards
            stat.rush_att = 20
            stat.rush_touchdowns = 1.0
            stat.receptions = 3
            stat.rec_yards = 20.0
            stat.rec_touchdowns = 0.0
            # Set all other fields to 0
            for field in ['snaps', 'routes', 'targets', 'air_yards', 'rz_touches',
                         'pass_att', 'pass_cmp', 'pass_yards', 'pass_touchdowns',
                         'interceptions', 'fumbles']:
                setattr(stat, field, 0.0)
            mock_stats.append(stat)

        projected = self.proj_engine._calculate_weighted_projection(mock_stats)

        # With default weights [0.4, 0.3, 0.2, 0.1], rush_yards should be:
        # 120*0.4 + 100*0.3 + 80*0.2 + 60*0.1 = 48 + 30 + 16 + 6 = 100
        assert abs(projected['rush_yards'] - 100.0) < 0.1

        # All stat fields should be present
        assert 'rush_touchdowns' in projected
        assert 'receptions' in projected
        assert 'pass_yards' in projected  # Even if 0

    def test_generate_projections_for_multiple_players(self):
        """Test generating projections for multiple players."""
        # Create multiple test players with different positions
        players_data = [
            {'id': 10, 'name': 'QB Test', 'position': 'QB', 'team': 'KC'},
            {'id': 11, 'name': 'RB Test', 'position': 'RB', 'team': 'SF'},
            {'id': 12, 'name': 'WR Test', 'position': 'WR', 'team': 'BUF'},
            {'id': 13, 'name': 'TE Test', 'position': 'TE', 'team': 'PHI'}
        ]

        for player_data in players_data:
            player = Player(active=True, **player_data)
            self.session.add(player)

        self.session.commit()

        # Generate projections
        projections = self.proj_engine.generate_projections(1, 2025, 5)

        # Should have projections for all active players
        assert len(projections) == 4

        # Each projection should have required structure
        for player_id, projection in projections.items():
            assert 'player_id' in projection
            assert 'projected_stats' in projection
            assert 'fantasy_points' in projection
            assert 'metadata' in projection

            # Fantasy points should be calculated
            assert projection['fantasy_points'] >= 0

            # Projected stats should have proper field names
            stats = projection['projected_stats']
            assert 'pass_yards' in stats
            assert 'rush_yards' in stats
            assert 'rec_yards' in stats

    def test_projection_persistence(self):
        """Test that projections are saved to database."""
        # Create test player
        player = Player(
            id=20, name="Persist Test", position="WR", team="DAL", active=True
        )
        self.session.add(player)
        self.session.commit()

        # Generate projections
        projections = self.proj_engine.generate_projections(1, 2025, 5)

        # Verify projection was saved to database
        saved_projection = (
            self.session.query(Projection)
            .filter(
                Projection.player_id == 20,
                Projection.league_id == 1,
                Projection.season == 2025,
                Projection.week == 5,
                Projection.run_id == "test_projection_run"
            ).first()
        )

        assert saved_projection is not None
        assert saved_projection.fantasy_points > 0
        assert saved_projection.projected_stats is not None
        assert saved_projection.rationale is not None

    def test_confidence_score_calculation(self):
        """Test confidence score calculation logic."""
        # Test with no data
        confidence = self.proj_engine._calculate_confidence_score([], 'WR')
        assert confidence == 0.3

        # Create mock stats with consistent performance
        consistent_stats = []
        for i in range(4):
            stat = Mock()
            stat.rec_yards = 60.0  # Very consistent
            consistent_stats.append(stat)

        high_confidence = self.proj_engine._calculate_confidence_score(consistent_stats, 'WR')

        # Create mock stats with inconsistent performance
        inconsistent_stats = []
        for yards in [20, 100, 30, 90]:  # Very inconsistent
            stat = Mock()
            stat.rec_yards = yards
            inconsistent_stats.append(stat)

        low_confidence = self.proj_engine._calculate_confidence_score(inconsistent_stats, 'WR')

        # Consistent performance should have higher confidence
        assert high_confidence > low_confidence
        assert high_confidence <= 1.0
        assert low_confidence >= 0.3

    def test_rationale_generation(self):
        """Test projection rationale generation."""
        player = Player(id=30, name="Rationale Test", position="WR", team="MIA")

        # High-volume projection
        high_volume_stats = {
            'targets': 10,
            'snaps': 70,
            'rush_att': 2,
            'air_yards': 90,
            'rz_touches': 3
        }

        # Mock recent stats
        recent_stats = [Mock(), Mock()]

        rationale = self.proj_engine._generate_rationale(
            player, high_volume_stats, recent_stats
        )

        assert len(rationale) <= 4  # Should be limited
        assert any("high target volume" in r.lower() for r in rationale)
        assert any("high snap count" in r.lower() for r in rationale)
        assert any("deep target" in r.lower() for r in rationale)
        assert any("red zone" in r.lower() for r in rationale)

    def test_projection_summary_statistics(self):
        """Test projection summary generation."""
        # Create test players and generate projections
        for i, pos in enumerate(['QB', 'RB', 'WR'], 40):
            player = Player(
                id=i, name=f"Summary Test {pos}", position=pos, team="TB", active=True
            )
            self.session.add(player)

        self.session.commit()

        # Generate projections
        self.proj_engine.generate_projections(1, 2025, 5)

        # Get summary
        summary = self.proj_engine.get_projection_summary(1, 2025, 5)

        assert summary['total_projections'] == 3
        assert 'avg_fantasy_points' in summary
        assert 'by_position' in summary
        assert len(summary['by_position']) == 3  # QB, RB, WR

        # Position breakdown should have required fields
        for pos_data in summary['by_position'].values():
            assert 'count' in pos_data
            assert 'avg_points' in pos_data
            assert 'max_points' in pos_data

    def test_run_metadata_update(self):
        """Test updating run metadata with projection count."""
        # Create test player
        player = Player(id=50, name="Meta Test", position="K", team="NE", active=True)
        self.session.add(player)
        self.session.commit()

        # Generate projections (should be 1)
        projections = self.proj_engine.generate_projections(1, 2025, 5)

        # Update run metadata
        self.proj_engine.update_run_metadata_projections(len(projections))

        # Verify metadata was updated
        updated_meta = self.session.query(RunMeta).filter_by(run_id="test_projection_run").first()
        assert updated_meta.projections_generated == 1

    def test_stat_name_consistency_with_scoring_engine(self):
        """Test that projected stat names work correctly with scoring engine."""
        # Create test player with historical data
        player = Player(id=60, name="Scoring Test", position="QB", team="GB", active=True)
        self.session.add(player)

        # Add historical stats with proper field names
        stats = WeeklyStats(
            player_id=60,
            season=2025,
            week=4,
            pass_yards=300.0,
            pass_touchdowns=3.0,
            rush_yards=20.0,
            rush_touchdowns=1.0,
            interceptions=1.0,
            fumbles=0.0
        )
        self.session.add(stats)
        self.session.commit()

        # Project player
        projection_data = self.proj_engine._project_single_player(
            player, self.league, 2025, 5
        )

        # Verify projected stats can be scored
        projected_stats = projection_data['projected_stats']
        scoring_engine = self.proj_engine.scoring_engine

        # Should score without errors
        points_from_engine = scoring_engine.calculate_points(
            projected_stats, self.league.scoring_rules
        )

        # Should match the projection's fantasy points
        assert abs(points_from_engine - projection_data['fantasy_points']) < 0.01


class TestProjectionEngineIntegration:
    """Integration tests for projection engine."""

    def setup_method(self):
        """Set up test database."""
        reset_settings()

        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        # Create comprehensive test setup
        self._create_test_data()

    def teardown_method(self):
        """Clean up."""
        self.session.close()
        reset_settings()

    def _create_test_data(self):
        """Create comprehensive test data."""
        # Create league
        self.league = League(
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
        self.session.add(self.league)

        # Create players for each position
        self.players = [
            Player(id=100, name="Test QB", position="QB", team="KC", active=True),
            Player(id=101, name="Test RB1", position="RB", team="SF", active=True),
            Player(id=102, name="Test RB2", position="RB", team="DAL", active=True),
            Player(id=103, name="Test WR1", position="WR", team="BUF", active=True),
            Player(id=104, name="Test WR2", position="WR", team="MIA", active=True),
            Player(id=105, name="Test TE", position="TE", team="LV", active=True)
        ]

        for player in self.players:
            self.session.add(player)

        # Create run metadata
        self.run_meta = RunMeta(
            run_id="integration_test_run",
            season=2025,
            week=6,
            status="running"
        )
        self.session.add(self.run_meta)

        self.session.commit()

    def test_full_projection_workflow(self):
        """Test complete projection workflow."""
        proj_engine = ProjectionEngine(self.session, "integration_test_run")

        # Generate projections for all players
        projections = proj_engine.generate_projections(1, 2025, 6)

        # Should have projections for all active players
        assert len(projections) == 6

        # Verify projections were persisted
        saved_projections = (
            self.session.query(Projection)
            .filter(
                Projection.season == 2025,
                Projection.week == 6,
                Projection.run_id == "integration_test_run"
            ).all()
        )

        assert len(saved_projections) == 6

        # Verify run metadata was updated
        updated_run = (
            self.session.query(RunMeta)
            .filter_by(run_id="integration_test_run")
            .first()
        )
        assert updated_run.projections_generated == 6

        # Verify summary statistics
        summary = proj_engine.get_projection_summary(1, 2025, 6)
        assert summary['total_projections'] == 6
        assert len(summary['by_position']) >= 3  # At least QB, RB, WR, TE

    def test_projection_with_mixed_data_availability(self):
        """Test projections with some players having data and others not."""
        # Add historical data for only some players
        test_stats = [
            # QB with good data
            WeeklyStats(
                player_id=100, season=2025, week=5, team="KC",
                pass_yards=320.0, pass_touchdowns=2.0, interceptions=1.0,
                rush_yards=25.0, rush_touchdowns=1.0, fumbles=0.0
            ),
            # RB with limited data
            WeeklyStats(
                player_id=101, season=2025, week=5, team="SF",
                rush_yards=95.0, rush_touchdowns=1.0,
                receptions=3, rec_yards=20.0, fumbles=0.0
            )
            # Other players will use baselines
        ]

        for stat in test_stats:
            self.session.add(stat)
        self.session.commit()

        proj_engine = ProjectionEngine(self.session, "mixed_data_run")

        # Generate projections
        projections = proj_engine.generate_projections(1, 2025, 6)

        # Should still have projections for all players
        assert len(projections) == 6

        # Players with data should have higher confidence
        qb_projection = projections[100]
        wr_no_data_projection = projections[103]  # WR with no historical data

        qb_confidence = qb_projection['metadata'].confidence_score
        wr_confidence = wr_no_data_projection['metadata'].confidence_score

        assert qb_confidence > wr_confidence
        assert qb_projection['metadata'].weeks_of_data > 0
        assert wr_no_data_projection['metadata'].weeks_of_data == 0

    def test_position_specific_projection_accuracy(self):
        """Test that position-specific projections make sense."""
        proj_engine = ProjectionEngine(self.session, "position_test_run")

        projections = proj_engine.generate_projections(1, 2025, 6)

        # Get projections by position
        qb_proj = projections[100]  # QB
        rb_proj = projections[101]  # RB
        wr_proj = projections[103]  # WR
        te_proj = projections[105]  # TE

        # QB should have passing stats
        assert qb_proj['projected_stats']['pass_yards'] > 0
        assert qb_proj['projected_stats']['pass_touchdowns'] > 0
        assert qb_proj['projected_stats']['rec_yards'] == 0  # QB doesn't catch

        # RB should have rushing stats
        assert rb_proj['projected_stats']['rush_yards'] > 0
        assert rb_proj['projected_stats']['pass_yards'] == 0  # RB doesn't pass

        # WR should have receiving stats
        assert wr_proj['projected_stats']['rec_yards'] > 0
        assert wr_proj['projected_stats']['receptions'] > 0
        assert wr_proj['projected_stats']['pass_yards'] == 0  # WR doesn't pass

        # TE should have receiving stats (like WR)
        assert te_proj['projected_stats']['rec_yards'] > 0
        assert te_proj['projected_stats']['receptions'] > 0

    def test_league_scoring_rule_integration(self):
        """Test that projections work with different league scoring rules."""
        # Create different league with different scoring
        ppr_league = League(
            id=2,
            name="PPR League",
            scoring_rules={
                'receptions': 1.0,  # Full PPR
                'rec_yards': 0.1,
                'rec_td': 6
            },
            roster_slots={'WR': 3}
        )

        standard_league = League(
            id=3,
            name="Standard League",
            scoring_rules={
                'receptions': 0.0,  # No PPR
                'rec_yards': 0.1,
                'rec_td': 6
            },
            roster_slots={'WR': 3}
        )

        self.session.add_all([ppr_league, standard_league])
        self.session.commit()

        proj_engine = ProjectionEngine(self.session, "scoring_test_run")

        # Generate projections for same week with different leagues
        ppr_projections = proj_engine.generate_projections(2, 2025, 6)
        standard_projections = proj_engine.generate_projections(3, 2025, 6)

        # Get WR projections from both leagues
        wr_ppr = ppr_projections[103]
        wr_standard = standard_projections[103]

        # PPR should score higher for same projected stats (if player has receptions)
        if wr_ppr['projected_stats']['receptions'] > 0:
            assert wr_ppr['fantasy_points'] > wr_standard['fantasy_points']