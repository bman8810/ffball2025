"""Tests for database models and stat naming consistency."""

import os
import sys
import pytest
from unittest.mock import Mock
from datetime import datetime
import tempfile

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.data.models import (
    Base,
    League,
    Player,
    Team,
    Game,
    VegasLines,
    WeeklyStats,
    Projection,
    WaiverRecommendation,
    RunMeta,
    PlayerSummaryView,
    create_all_tables,
    drop_all_tables,
    get_table_names
)
from ffball2025.utils.database import DatabaseManager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestDatabaseModels:
    """Test database model creation and relationships."""

    def setup_method(self):
        """Set up test database for each test."""
        # Use in-memory SQLite for testing
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

    def teardown_method(self):
        """Clean up after each test."""
        self.session.close()

    def test_create_tables_succeeds(self):
        """Test that all tables can be created without errors."""
        # Tables should already be created in setup
        table_names = get_table_names()

        expected_tables = {
            'leagues', 'players', 'teams', 'games', 'vegas_lines',
            'weekly_stats', 'projections', 'waiver_recommendations',
            'runs', 'player_summary_views'
        }

        actual_tables = set(table_names)
        assert expected_tables.issubset(actual_tables), f"Missing tables: {expected_tables - actual_tables}"

    def test_league_model(self):
        """Test League model creation and validation."""
        scoring_rules = {
            'pass_yards': 0.04,
            'pass_td': 4,
            'receptions': 1.0,
            'rush_yards': 0.1
        }
        roster_slots = {
            'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1, 'FLEX': 1
        }

        league = League(
            id=1,
            name="Test League",
            scoring_rules=scoring_rules,
            roster_slots=roster_slots
        )

        self.session.add(league)
        self.session.commit()

        # Verify league was created
        retrieved = self.session.query(League).filter_by(id=1).first()
        assert retrieved is not None
        assert retrieved.name == "Test League"
        assert retrieved.scoring_rules['pass_yards'] == 0.04
        assert retrieved.roster_slots['QB'] == 1

    def test_player_model(self):
        """Test Player model with proper indexing."""
        player = Player(
            id=1,
            name="Test Player",
            position="WR",
            team="KC",
            active=True
        )

        self.session.add(player)
        self.session.commit()

        # Test retrieval
        retrieved = self.session.query(Player).filter_by(id=1).first()
        assert retrieved.name == "Test Player"
        assert retrieved.position == "WR"
        assert retrieved.team == "KC"
        assert retrieved.active is True

    def test_team_model(self):
        """Test Team model."""
        team = Team(
            id=1,
            code="KC",
            name="Kansas City Chiefs",
            city="Kansas City",
            bye_week=12,
            conference="AFC",
            division="West"
        )

        self.session.add(team)
        self.session.commit()

        retrieved = self.session.query(Team).filter_by(code="KC").first()
        assert retrieved.name == "Kansas City Chiefs"
        assert retrieved.bye_week == 12

    def test_game_model_with_relationships(self):
        """Test Game model and team relationships."""
        # Create teams first
        home_team = Team(code="KC", name="Kansas City Chiefs")
        away_team = Team(code="BUF", name="Buffalo Bills")

        self.session.add_all([home_team, away_team])
        self.session.commit()

        game = Game(
            id="2025_W1_KC_BUF",
            season=2025,
            week=1,
            home_team="KC",
            away_team="BUF",
            kickoff_ts=datetime(2025, 9, 8, 17, 0),
            game_status="scheduled"
        )

        self.session.add(game)
        self.session.commit()

        # Test relationship access
        retrieved = self.session.query(Game).filter_by(id="2025_W1_KC_BUF").first()
        assert retrieved.home_team == "KC"
        assert retrieved.away_team == "BUF"
        assert retrieved.season == 2025

    def test_vegas_lines_model(self):
        """Test VegasLines model."""
        # Create game first
        game = Game(
            id="2025_W1_KC_BUF",
            season=2025,
            week=1,
            home_team="KC",
            away_team="BUF"
        )
        self.session.add(game)
        self.session.commit()

        vegas = VegasLines(
            game_id="2025_W1_KC_BUF",
            spread=3.5,
            total=52.5,
            home_implied=0.58,
            away_implied=0.42,
            home_moneyline=-150,
            away_moneyline=130
        )

        self.session.add(vegas)
        self.session.commit()

        retrieved = self.session.query(VegasLines).filter_by(game_id="2025_W1_KC_BUF").first()
        assert retrieved.spread == 3.5
        assert retrieved.total == 52.5


class TestWeeklyStatsStatNaming:
    """Test critical stat naming consistency in WeeklyStats model."""

    def setup_method(self):
        """Set up test database."""
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        # Create test player
        self.player = Player(id=1, name="Test Player", position="WR", team="KC", active=True)
        self.session.add(self.player)
        self.session.commit()

    def teardown_method(self):
        """Clean up."""
        self.session.close()

    def test_stat_field_names_match_scoring_engine_expectations(self):
        """Test that WeeklyStats field names exactly match what scoring engine expects."""

        # These are the exact field names the scoring engine looks for
        required_stat_fields = [
            'pass_yards',      # NOT 'passing_yards'
            'pass_touchdowns', # NOT 'pass_tds' or 'passing_touchdowns'
            'rush_yards',      # NOT 'rushing_yards'
            'rush_touchdowns', # NOT 'rush_tds' or 'rushing_touchdowns'
            'rec_yards',       # NOT 'receiving_yards'
            'rec_touchdowns',  # NOT 'rec_tds' or 'receiving_touchdowns'
            'receptions',      # Standard name
            'interceptions',   # Standard name
            'fumbles'          # Standard name
        ]

        # Verify WeeklyStats model has all required fields
        weekly_stats_columns = [column.name for column in WeeklyStats.__table__.columns]

        for required_field in required_stat_fields:
            assert required_field in weekly_stats_columns, f"Missing required stat field: {required_field}"

    def test_weekly_stats_creation_with_proper_stat_names(self):
        """Test creating WeeklyStats with properly named stat fields."""
        stats = WeeklyStats(
            player_id=1,
            season=2025,
            week=1,
            team="KC",
            opp_team="BUF",
            game_id="2025_W1_KC_BUF",

            # Usage metrics
            snaps=65,
            routes=32,
            targets=8,
            air_yards=120.5,
            rz_touches=2,

            # Properly named passing stats
            pass_att=35,
            pass_cmp=24,
            pass_yards=285.0,
            pass_touchdowns=2.0,
            interceptions=0.0,

            # Properly named rushing stats
            rush_att=3,
            rush_yards=15.0,
            rush_touchdowns=0.0,

            # Properly named receiving stats
            receptions=6,
            rec_yards=95.0,
            rec_touchdowns=1.0,

            # General stats
            fumbles=0.0
        )

        self.session.add(stats)
        self.session.commit()

        # Verify data persisted with correct field names
        retrieved = self.session.query(WeeklyStats).filter_by(player_id=1).first()

        # Check passing stats
        assert retrieved.pass_yards == 285.0
        assert retrieved.pass_touchdowns == 2.0
        assert retrieved.interceptions == 0.0

        # Check rushing stats
        assert retrieved.rush_yards == 15.0
        assert retrieved.rush_touchdowns == 0.0

        # Check receiving stats
        assert retrieved.receptions == 6
        assert retrieved.rec_yards == 95.0
        assert retrieved.rec_touchdowns == 1.0

        # Check general stats
        assert retrieved.fumbles == 0.0

    def test_weekly_stats_indexing(self):
        """Test that proper indexes exist for query performance."""
        # Create multiple stat records
        for week in range(1, 5):
            stats = WeeklyStats(
                player_id=1,
                season=2025,
                week=week,
                team="KC",
                pass_yards=250.0 + week * 10,
                rush_yards=20.0 + week * 5
            )
            self.session.add(stats)

        self.session.commit()

        # Test common query patterns work efficiently
        # (Note: SQLite doesn't provide index usage stats easily, but we verify queries work)

        # Query by player and recent weeks
        recent_stats = (
            self.session.query(WeeklyStats)
            .filter(WeeklyStats.player_id == 1)
            .filter(WeeklyStats.season == 2025)
            .filter(WeeklyStats.week >= 2)
            .order_by(WeeklyStats.week.desc())
            .all()
        )

        assert len(recent_stats) == 3
        assert recent_stats[0].week == 4  # Most recent first


class TestProjectionModelStatConsistency:
    """Test Projection model for stat consistency with WeeklyStats."""

    def setup_method(self):
        """Set up test database."""
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        # Create test data
        self.league = League(
            id=1,
            name="Test League",
            scoring_rules={'pass_yards': 0.04, 'receptions': 1.0},
            roster_slots={'QB': 1}
        )
        self.player = Player(id=1, name="Test Player", position="QB", team="KC", active=True)
        self.run_meta = RunMeta(
            run_id="test_run_2025_W1",
            season=2025,
            week=1,
            status="completed"
        )

        self.session.add_all([self.league, self.player, self.run_meta])
        self.session.commit()

    def teardown_method(self):
        """Clean up."""
        self.session.close()

    def test_projection_with_properly_named_stats(self):
        """Test that Projection stores stats with consistent naming."""
        # Projected stats should match WeeklyStats field names exactly
        projected_stats = {
            'snaps': 70,
            'targets': 8,

            # Properly named stats matching WeeklyStats
            'pass_yards': 275.0,
            'pass_touchdowns': 1.8,
            'interceptions': 0.7,
            'rush_yards': 12.0,
            'rush_touchdowns': 0.1,
            'receptions': 0.0,  # QB typically doesn't catch passes
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'fumbles': 0.2
        }

        projection = Projection(
            player_id=1,
            league_id=1,
            season=2025,
            week=1,
            run_id="test_run_2025_W1",
            projected_stats=projected_stats,
            fantasy_points=18.5,
            p10=12.0,
            p25=15.0,
            p50=18.5,
            p75=22.0,
            p90=26.0,
            boom_probability=0.25,
            bust_probability=0.15,
            uncertainty_band=14.0
        )

        self.session.add(projection)
        self.session.commit()

        # Verify projection was stored correctly
        retrieved = self.session.query(Projection).filter_by(player_id=1).first()

        stored_stats = retrieved.projected_stats
        assert stored_stats['pass_yards'] == 275.0
        assert stored_stats['pass_touchdowns'] == 1.8
        assert stored_stats['rush_yards'] == 12.0

        # Verify uncertainty metrics
        assert retrieved.p50 == 18.5
        assert retrieved.p90 > retrieved.p50 > retrieved.p10

    def test_projection_uncertainty_monotonicity(self):
        """Test that uncertainty percentiles maintain proper ordering."""
        projection = Projection(
            player_id=1,
            league_id=1,
            season=2025,
            week=1,
            run_id="test_run_2025_W1",
            projected_stats={'pass_yards': 250.0},
            fantasy_points=15.0,
            p10=8.0,
            p25=12.0,
            p50=15.0,
            p75=18.0,
            p90=24.0
        )

        self.session.add(projection)
        self.session.commit()

        retrieved = self.session.query(Projection).filter_by(player_id=1).first()

        # Verify monotonic ordering
        assert retrieved.p10 <= retrieved.p25
        assert retrieved.p25 <= retrieved.p50
        assert retrieved.p50 <= retrieved.p75
        assert retrieved.p75 <= retrieved.p90


class TestRunMetadataTracking:
    """Test run metadata for auditability."""

    def setup_method(self):
        """Set up test database."""
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

    def teardown_method(self):
        """Clean up."""
        self.session.close()

    def test_run_metadata_creation(self):
        """Test creating run metadata for tracking."""
        run_meta = RunMeta(
            run_id="2025_W1_20250908_120000",
            season=2025,
            week=1,
            git_sha="abc123def456",
            config_hash="hash789",
            status="running",
            duration_seconds=45.5,
            players_processed=450,
            projections_generated=450
        )

        self.session.add(run_meta)
        self.session.commit()

        retrieved = self.session.query(RunMeta).filter_by(run_id="2025_W1_20250908_120000").first()
        assert retrieved.season == 2025
        assert retrieved.week == 1
        assert retrieved.git_sha == "abc123def456"
        assert retrieved.status == "running"

    def test_run_metadata_indexing(self):
        """Test run metadata indexes for efficient querying."""
        # Create multiple runs
        for week in range(1, 4):
            run_meta = RunMeta(
                run_id=f"2025_W{week}_test",
                season=2025,
                week=week,
                status="completed"
            )
            self.session.add(run_meta)

        self.session.commit()

        # Test querying by season/week
        week_runs = (
            self.session.query(RunMeta)
            .filter(RunMeta.season == 2025)
            .filter(RunMeta.week >= 2)
            .order_by(RunMeta.week.desc())
            .all()
        )

        assert len(week_runs) == 2
        assert week_runs[0].week == 3


class TestModelIntegration:
    """Integration tests for model relationships and constraints."""

    def setup_method(self):
        """Set up test database with related data."""
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

    def teardown_method(self):
        """Clean up."""
        self.session.close()

    def test_full_data_pipeline_integration(self):
        """Test complete data flow from raw stats to projections."""
        # Create supporting data
        league = League(
            id=1,
            name="Integration Test League",
            scoring_rules={'pass_yards': 0.04, 'receptions': 1.0},
            roster_slots={'WR': 3}
        )

        player = Player(
            id=1,
            name="Integration Test Player",
            position="WR",
            team="KC",
            active=True
        )

        run_meta = RunMeta(
            run_id="integration_test_run",
            season=2025,
            week=5,
            status="running"
        )

        self.session.add_all([league, player, run_meta])
        self.session.commit()

        # Add historical stats
        for week in range(1, 5):
            stats = WeeklyStats(
                player_id=1,
                season=2025,
                week=week,
                team="KC",
                targets=8,
                receptions=5,
                rec_yards=75.0,
                rec_touchdowns=0.5,
                fumbles=0.0
            )
            self.session.add(stats)

        # Add projection
        projection = Projection(
            player_id=1,
            league_id=1,
            season=2025,
            week=5,
            run_id="integration_test_run",
            projected_stats={
                'targets': 8,
                'receptions': 6,
                'rec_yards': 80.0,
                'rec_touchdowns': 0.7,
                'fumbles': 0.0
            },
            fantasy_points=14.7,
            p50=14.7
        )
        self.session.add(projection)

        # Add waiver recommendation
        waiver = WaiverRecommendation(
            player_id=1,
            league_id=1,
            season=2025,
            week=5,
            run_id="integration_test_run",
            breakout_score=0.75,
            suggested_budget_pct=15,
            availability_confidence="high"
        )
        self.session.add(waiver)

        self.session.commit()

        # Verify all data connected properly
        retrieved_projection = self.session.query(Projection).filter_by(player_id=1).first()
        assert retrieved_projection.player.name == "Integration Test Player"
        assert retrieved_projection.league.name == "Integration Test League"
        assert retrieved_projection.run_metadata.run_id == "integration_test_run"

        # Verify historical stats accessible
        historical_stats = (
            self.session.query(WeeklyStats)
            .filter(WeeklyStats.player_id == 1)
            .filter(WeeklyStats.week < 5)
            .all()
        )
        assert len(historical_stats) == 4

        # Verify waiver recommendation
        waiver_rec = self.session.query(WaiverRecommendation).filter_by(player_id=1).first()
        assert waiver_rec.breakout_score == 0.75
        assert waiver_rec.availability_confidence == "high"