"""Tests for data ingestion framework."""

import os
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.data.ingestion import DataIngestion
from ffball2025.data.models import (
    Base, Player, Team, Game, VegasLines, WeeklyStats, RunMeta, League,
    create_all_tables
)
from ffball2025.utils.database import DatabaseManager
from ffball2025.config import reset_settings, get_settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestDataIngestion:
    """Test data ingestion framework."""

    def setup_method(self):
        """Set up test database and ingestion."""
        reset_settings()

        # Use in-memory SQLite for testing
        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        # Create test ingestion instance
        self.ingestion = DataIngestion(self.session, run_id="test_run")

    def teardown_method(self):
        """Clean up after each test."""
        self.session.close()
        reset_settings()

    def test_data_ingestion_initialization(self):
        """Test DataIngestion initialization."""
        assert self.ingestion.run_id == "test_run"
        assert self.ingestion.db_session is self.session
        assert hasattr(self.ingestion, 'settings')

    def test_auto_generated_run_id(self):
        """Test automatic run ID generation."""
        ingestion = DataIngestion(self.session)

        assert ingestion.run_id.startswith("ingestion_")
        assert len(ingestion.run_id) > 10

    def test_ingest_teams_success(self):
        """Test successful team ingestion."""
        # Test the private method directly
        success = self.ingestion._ingest_teams(2025)

        assert success is True

        # Verify teams were created
        teams = self.session.query(Team).all()
        assert len(teams) >= 4  # Mock data has at least 4 teams

        # Check specific team
        kc_team = self.session.query(Team).filter_by(code='KC').first()
        assert kc_team is not None
        assert kc_team.name == 'Kansas City Chiefs'
        assert kc_team.conference == 'AFC'

    def test_ingest_players_success(self):
        """Test successful player ingestion."""
        success = self.ingestion._ingest_players(2025)

        assert success is True
        assert self.ingestion._players_processed >= 8  # Mock data has 8 players

        # Verify players were created
        players = self.session.query(Player).all()
        assert len(players) >= 8

        # Check specific player
        mahomes = self.session.query(Player).filter_by(name='Patrick Mahomes').first()
        assert mahomes is not None
        assert mahomes.position == 'QB'
        assert mahomes.team == 'KC'
        assert mahomes.active is True

    def test_ingest_games_success(self):
        """Test successful game ingestion."""
        success = self.ingestion._ingest_games(2025, 1)

        assert success is True
        assert self.ingestion._games_ingested >= 2  # Mock data has 2+ games

        # Verify games were created
        games = self.session.query(Game).all()
        assert len(games) >= 2

        # Check specific game
        kc_buf_game = self.session.query(Game).filter(Game.id.like('%KC_BUF%')).first()
        assert kc_buf_game is not None
        assert kc_buf_game.season == 2025
        assert kc_buf_game.week == 1
        assert kc_buf_game.home_team == 'KC'

    def test_ingest_vegas_lines_success(self):
        """Test successful Vegas lines ingestion."""
        # First create games
        self.ingestion._ingest_games(2025, 1)

        success = self.ingestion._ingest_vegas_lines(2025, 1)

        assert success is True

        # Verify Vegas lines were created
        vegas_lines = self.session.query(VegasLines).all()
        assert len(vegas_lines) >= 1

        # Check specific line
        line = vegas_lines[0]
        assert line.spread is not None
        assert line.total is not None
        assert line.pulled_at is not None

    def test_ingest_weekly_stats_with_proper_naming(self):
        """Test weekly stats ingestion with proper stat naming."""
        # First create players
        self.ingestion._ingest_players(2025)

        success = self.ingestion._ingest_weekly_stats(2025, 1)

        assert success is True
        assert self.ingestion._stats_ingested >= 3  # Mock data has 3 stat records

        # Verify stats were created with proper naming
        stats = self.session.query(WeeklyStats).all()
        assert len(stats) >= 3

        # Check QB stats (Mahomes)
        mahomes_stats = (
            self.session.query(WeeklyStats)
            .filter_by(player_id=1, season=2025, week=1)
            .first()
        )

        assert mahomes_stats is not None
        # Verify proper stat naming
        assert hasattr(mahomes_stats, 'pass_yards')
        assert hasattr(mahomes_stats, 'pass_touchdowns')
        assert hasattr(mahomes_stats, 'rush_yards')
        assert mahomes_stats.pass_yards == 285.0
        assert mahomes_stats.pass_touchdowns == 2.0

        # Check RB stats (CMC)
        cmc_stats = (
            self.session.query(WeeklyStats)
            .filter_by(player_id=5, season=2025, week=1)
            .first()
        )

        assert cmc_stats is not None
        assert cmc_stats.rush_yards == 115.0
        assert cmc_stats.rush_touchdowns == 1.0
        assert cmc_stats.receptions == 4

    def test_create_run_metadata(self):
        """Test run metadata creation."""
        run_meta = self.ingestion._create_run_metadata(2025, 1)

        assert run_meta is not None
        assert run_meta.run_id == "test_run"
        assert run_meta.season == 2025
        assert run_meta.week == 1
        assert run_meta.status == 'running'
        assert run_meta.started_at is not None

        # Verify it was saved to database
        retrieved = self.session.query(RunMeta).filter_by(run_id="test_run").first()
        assert retrieved is not None

    def test_complete_run_metadata(self):
        """Test run metadata completion."""
        # Create initial metadata
        run_meta = self.ingestion._create_run_metadata(2025, 1)
        self.ingestion._players_processed = 100

        # Complete it
        self.ingestion._complete_run_metadata(run_meta, success=True)

        # Verify completion
        assert run_meta.completed_at is not None
        assert run_meta.status == 'completed'
        assert run_meta.duration_seconds is not None
        assert run_meta.players_processed == 100

    def test_full_weekly_data_ingestion(self):
        """Test complete weekly data ingestion pipeline."""
        success = self.ingestion.ingest_weekly_data(2025, 1)

        assert success is True

        # Verify all data types were ingested
        teams = self.session.query(Team).all()
        players = self.session.query(Player).all()
        games = self.session.query(Game).all()
        vegas_lines = self.session.query(VegasLines).all()
        stats = self.session.query(WeeklyStats).all()

        assert len(teams) >= 4
        assert len(players) >= 8
        assert len(games) >= 2
        assert len(vegas_lines) >= 1
        assert len(stats) >= 3

        # Verify run metadata was completed
        run_meta = self.session.query(RunMeta).filter_by(run_id="test_run").first()
        assert run_meta is not None
        assert run_meta.status == 'completed'
        assert run_meta.completed_at is not None

    @patch('ffball2025.data.ingestion.subprocess.run')
    def test_git_sha_extraction(self, mock_run):
        """Test git SHA extraction for reproducibility."""
        # Mock successful git command
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = 'abc123def456\n'

        git_sha = self.ingestion._get_git_sha()

        assert git_sha == 'abc123def456'
        mock_run.assert_called_once()

    @patch('ffball2025.data.ingestion.subprocess.run')
    def test_git_sha_extraction_failure(self, mock_run):
        """Test git SHA extraction when git fails."""
        # Mock failed git command
        mock_run.return_value.returncode = 1

        git_sha = self.ingestion._get_git_sha()

        assert git_sha is None

    def test_config_hash_generation(self):
        """Test configuration hash generation."""
        config_hash = self.ingestion._get_config_hash()

        assert config_hash is not None
        assert len(config_hash) == 16  # Truncated SHA256
        assert config_hash.isalnum()

    def test_data_source_routing(self):
        """Test routing to different data sources."""
        # Test mock routing (default)
        team_data = self.ingestion._get_team_data(2025)
        assert len(team_data) >= 4

        player_data = self.ingestion._get_player_data(2025)
        assert len(player_data) >= 8

        game_data = self.ingestion._get_game_data(2025, 1)
        assert len(game_data) >= 2

        stats_data = self.ingestion._get_weekly_stats_data(2025, 1)
        assert len(stats_data) >= 3

    def test_error_handling_in_ingestion(self):
        """Test error handling during ingestion."""
        # Mock a database error
        with patch.object(self.session, 'commit', side_effect=Exception("Database error")):
            success = self.ingestion._ingest_teams(2025)
            assert success is False

    def test_update_existing_data(self):
        """Test updating existing players and teams."""
        # First ingestion
        self.ingestion._ingest_teams(2025)
        self.ingestion._ingest_players(2025)

        # Modify mock data to simulate updates
        original_get_player_data = self.ingestion._get_mock_player_data

        def modified_player_data(season):
            players = original_get_player_data(season)
            # Modify an existing player
            players[0]['team'] = 'LV'  # Mahomes traded to Las Vegas
            return players

        # Mock the method to return modified data
        self.ingestion._get_mock_player_data = modified_player_data

        # Second ingestion should update existing data
        self.ingestion._ingest_players(2025)

        # Verify update
        mahomes = self.session.query(Player).filter_by(id=1).first()
        assert mahomes.team == 'LV'  # Should be updated


class TestDataIngestionIntegration:
    """Integration tests for data ingestion."""

    def setup_method(self):
        """Set up test database."""
        reset_settings()

        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

    def teardown_method(self):
        """Clean up."""
        self.session.close()
        reset_settings()

    def test_end_to_end_ingestion_pipeline(self):
        """Test complete end-to-end ingestion pipeline."""
        ingestion = DataIngestion(self.session)

        # Run complete ingestion for multiple weeks
        weeks_to_ingest = [1, 2, 3]

        for week in weeks_to_ingest:
            success = ingestion.ingest_weekly_data(2025, week)
            assert success is True

        # Verify data consistency across weeks
        total_stats = self.session.query(WeeklyStats).count()
        assert total_stats >= len(weeks_to_ingest) * 3  # At least 3 stat records per week

        # Verify run metadata for all weeks
        runs = self.session.query(RunMeta).filter_by(season=2025).all()
        assert len(runs) == len(weeks_to_ingest)

        for run in runs:
            assert run.status == 'completed'
            assert run.week in weeks_to_ingest

    def test_ingestion_with_configuration_override(self):
        """Test ingestion with different configuration settings."""
        # Test with different data source configuration
        with patch('ffball2025.config.get_settings') as mock_settings:
            mock_config = Mock()
            mock_config.data_sources.primary = 'espn'
            mock_config.data_sources.fallback = ['yahoo', 'mock']
            mock_settings.return_value = mock_config

            ingestion = DataIngestion(self.session)

            # Should still work (falls back to mock for unimplemented ESPN)
            success = ingestion.ingest_weekly_data(2025, 1)
            assert success is True

    def test_concurrent_ingestion_handling(self):
        """Test handling of concurrent ingestion attempts."""
        ingestion1 = DataIngestion(self.session, "run_1")
        ingestion2 = DataIngestion(self.session, "run_2")

        # Both should be able to ingest simultaneously with different run IDs
        success1 = ingestion1.ingest_weekly_data(2025, 1)
        success2 = ingestion2.ingest_weekly_data(2025, 2)

        assert success1 is True
        assert success2 is True

        # Verify separate run metadata
        run1 = self.session.query(RunMeta).filter_by(run_id="run_1").first()
        run2 = self.session.query(RunMeta).filter_by(run_id="run_2").first()

        assert run1 is not None
        assert run2 is not None
        assert run1.week == 1
        assert run2.week == 2

    def test_data_validation_and_cleanup(self):
        """Test data validation during ingestion."""
        ingestion = DataIngestion(self.session)

        # Mock data with some invalid records
        original_stats_method = ingestion._get_mock_weekly_stats

        def invalid_stats_data(season, week):
            stats = original_stats_method(season, week)
            # Add an invalid record missing required fields
            stats.append({
                'season': season,
                'week': week,
                # Missing player_id - should be skipped
                'pass_yards': 100
            })
            return stats

        ingestion._get_mock_weekly_stats = invalid_stats_data

        # Should still succeed but skip invalid records
        success = ingestion.ingest_weekly_data(2025, 1)
        assert success is True

        # Verify only valid records were inserted
        stats = self.session.query(WeeklyStats).all()
        assert len(stats) >= 3  # Only valid records

        # All records should have required fields
        for stat in stats:
            assert stat.player_id is not None
            assert stat.season is not None
            assert stat.week is not None


class TestStatNamingConsistency:
    """Test stat naming consistency through ingestion pipeline."""

    def setup_method(self):
        """Set up test database."""
        reset_settings()

        self.engine = create_engine("sqlite:///:memory:")
        create_all_tables(self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()

        self.ingestion = DataIngestion(self.session)

    def teardown_method(self):
        """Clean up."""
        self.session.close()
        reset_settings()

    def test_stat_names_match_scoring_expectations(self):
        """Test that ingested stats use correct field names for scoring engine."""
        # Ingest data
        success = self.ingestion.ingest_weekly_data(2025, 1)
        assert success is True

        # Get all stats
        all_stats = self.session.query(WeeklyStats).all()

        # Required stat fields for scoring engine compatibility
        required_fields = [
            'pass_yards', 'pass_touchdowns',
            'rush_yards', 'rush_touchdowns',
            'rec_yards', 'rec_touchdowns',
            'receptions', 'interceptions', 'fumbles'
        ]

        for stat in all_stats:
            for field in required_fields:
                # Verify field exists and is accessible
                assert hasattr(stat, field)
                value = getattr(stat, field)
                # Value should be numeric or None
                assert value is None or isinstance(value, (int, float))

    def test_position_specific_stat_patterns(self):
        """Test that different positions have appropriate stat patterns."""
        self.ingestion.ingest_weekly_data(2025, 1)

        # QB should have passing stats, minimal rushing/receiving
        qb_stats = (
            self.session.query(WeeklyStats)
            .join(Player)
            .filter(Player.position == 'QB')
            .first()
        )

        assert qb_stats is not None
        assert qb_stats.pass_yards > 0
        assert qb_stats.pass_touchdowns >= 0
        assert qb_stats.rec_yards == 0  # QBs don't catch passes

        # RB should have rushing stats, some receiving
        rb_stats = (
            self.session.query(WeeklyStats)
            .join(Player)
            .filter(Player.position == 'RB')
            .first()
        )

        assert rb_stats is not None
        assert rb_stats.rush_yards > 0
        assert rb_stats.rush_touchdowns >= 0
        assert rb_stats.pass_yards == 0  # RBs don't throw passes

        # WR/TE should have receiving stats
        receiver_stats = (
            self.session.query(WeeklyStats)
            .join(Player)
            .filter(Player.position.in_(['WR', 'TE']))
            .first()
        )

        assert receiver_stats is not None
        assert receiver_stats.receptions >= 0
        assert receiver_stats.rec_yards >= 0
        assert receiver_stats.pass_yards == 0  # Receivers don't throw passes typically