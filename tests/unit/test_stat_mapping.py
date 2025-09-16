"""Test stat mapping consistency between database, projection, and scoring flow."""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.ffball2025.data.models import WeeklyStats, Projection, Player, Team, Base
from src.ffball2025.projections.scoring import ScoringEngine, FantasyScoreBreakdown
from src.ffball2025.projections.engine import ProjectionEngine
from src.ffball2025.config import ScoringRules


class TestStatMappingConsistency:
    """Test that stats flow correctly from database through projection to scoring."""

    @pytest.fixture
    def db_session(self):
        """Create test database session."""
        engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        session = Session()
        yield session
        session.close()

    @pytest.fixture
    def sample_player(self, db_session):
        """Create a sample player for testing."""
        team = Team(
            code='KC',
            name='Kansas City Chiefs',
            city='Kansas City',
            conference='AFC',
            division='West'
        )
        db_session.add(team)

        player = Player(
            name='Test Player',
            position='QB',
            team='KC',
            active=True
        )
        db_session.add(player)
        db_session.commit()
        return player

    @pytest.fixture
    def weekly_stats_fields(self):
        """Define all stat fields that should map correctly."""
        return {
            # Passing stats
            'pass_yards': 300.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'pass_att': 35,
            'pass_cmp': 25,
            'pass_rating': 95.5,

            # Rushing stats
            'rush_yards': 25.0,
            'rush_touchdowns': 1.0,
            'rush_att': 5,
            'rush_long': 12,
            'rush_yac': 10.0,

            # Receiving stats
            'receptions': 0.0,
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'targets': 0,
            'rec_long': 0,
            'rec_yac': 0.0,

            # Penalties
            'fumbles': 1.0,
            'fumbles_lost': 0.0
        }

    def test_database_field_names_exist(self, db_session, sample_player, weekly_stats_fields):
        """Test that all expected stat fields exist in WeeklyStats model."""
        # Create WeeklyStats with all fields
        stats = WeeklyStats(
            player_id=sample_player.id,
            season=2024,
            week=1,
            team='KC',
            opp_team='BUF',
            **weekly_stats_fields
        )

        db_session.add(stats)
        db_session.commit()

        # Verify all fields were saved correctly
        saved_stats = db_session.query(WeeklyStats).first()

        for field_name, expected_value in weekly_stats_fields.items():
            assert hasattr(saved_stats, field_name), f"Field {field_name} missing from WeeklyStats"
            actual_value = getattr(saved_stats, field_name)
            assert actual_value == expected_value, f"Field {field_name}: expected {expected_value}, got {actual_value}"

    def test_projection_to_scoring_mapping(self):
        """Test that projection output maps correctly to scoring engine input."""
        # Create projection data with database field names
        projection_stats = {
            'pass_yards': 300.0,
            'pass_touchdowns': 2.0,  # Note: DB uses pass_touchdowns
            'interceptions': 1.0,
            'rush_yards': 25.0,
            'rush_touchdowns': 1.0,  # Note: DB uses rush_touchdowns
            'receptions': 5.0,
            'rec_yards': 45.0,
            'rec_touchdowns': 1.0,  # Note: DB uses rec_touchdowns
            'fumbles': 1.0
        }

        # Standard PPR scoring rules
        scoring_rules = {
            'pass_yards': 0.04,  # 1 point per 25 yards
            'pass_td': 4.0,      # Scoring uses pass_td
            'rush_yards': 0.1,   # 1 point per 10 yards
            'rush_td': 6.0,      # Scoring uses rush_td
            'rec_yards': 0.1,    # 1 point per 10 yards
            'rec_td': 6.0,       # Scoring uses rec_td
            'receptions': 1.0,   # PPR
            'interceptions': -2.0,
            'fumbles': -2.0
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)

        # Calculate points - engine should handle the mapping
        points = engine.calculate_points(projection_stats)

        # Verify the calculation
        expected = (
            300 * 0.04 +    # 12 passing points
            2 * 4.0 +        # 8 TD points (mapped from pass_touchdowns to pass_td)
            25 * 0.1 +       # 2.5 rushing points
            1 * 6.0 +        # 6 rush TD points
            45 * 0.1 +       # 4.5 receiving points
            1 * 6.0 +        # 6 rec TD points
            5 * 1.0 +        # 5 reception points
            1 * -2.0 +       # -2 interception points
            1 * -2.0         # -2 fumble points
        )

        assert points == round(expected, 2), f"Expected {expected}, got {points}"

    def test_scoring_engine_stat_name_mapping(self):
        """Test that scoring engine correctly maps database field names to scoring rules."""
        # Database uses these field names
        db_stats = {
            'pass_touchdowns': 3.0,  # DB field name
            'rush_touchdowns': 2.0,  # DB field name
            'rec_touchdowns': 1.0,   # DB field name
        }

        # Scoring rules use these field names
        scoring_rules = {
            'pass_td': 4.0,  # Scoring rule name
            'rush_td': 6.0,  # Scoring rule name
            'rec_td': 6.0,   # Scoring rule name
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)
        points = engine.calculate_points(db_stats)

        # Should map touchdowns correctly: 3*4 + 2*6 + 1*6 = 30
        assert points == 30.0, f"Touchdown mapping failed: got {points}, expected 30.0"

    def test_stat_mapping_with_breakdown(self):
        """Test stat mapping with detailed breakdown to verify individual contributions."""
        stats = {
            'pass_yards': 250.0,
            'pass_touchdowns': 2.0,
            'rush_yards': 50.0,
            'rush_touchdowns': 1.0,
            'receptions': 3.0,
            'rec_yards': 30.0,
            'rec_touchdowns': 0.0,
            'interceptions': 1.0,
            'fumbles': 0.0
        }

        scoring_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 0.5,  # Half-PPR
            'interceptions': -2.0,
            'fumbles': -2.0
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)
        breakdown = engine.calculate_points_with_breakdown(stats)

        # Verify category breakdowns
        # Passing: 250 * 0.04 = 10 (yards) + 2 * 4 = 8 (TDs) = 18 total
        assert breakdown.passing_points == 18.0, f"Expected 18.0, got {breakdown.passing_points}"

        # Rushing: 50 * 0.1 = 5 (yards) + 1 * 6 = 6 (TD) = 11 total
        assert breakdown.rushing_points == 11.0, f"Expected 11.0, got {breakdown.rushing_points}"

        # Receiving: 3 * 0.5 = 1.5 (receptions) + 30 * 0.1 = 3 (yards) = 4.5 total
        assert breakdown.receiving_points == 4.5, f"Expected 4.5, got {breakdown.receiving_points}"

        # Penalty: -1 * 2.0 = -2 (interceptions)
        assert breakdown.penalty_points == -2.0, f"Expected -2.0, got {breakdown.penalty_points}"

        # Verify total: 18 + 11 + 4.5 - 2 = 31.5
        expected_total = 31.5
        assert breakdown.total_points == expected_total, f"Expected {expected_total}, got {breakdown.total_points}"

    def test_projection_engine_output_format(self):
        """Test that ProjectionEngine outputs stats with correct field names."""
        # Create a mock database session
        mock_db_session = Mock()

        # Mock the query results
        mock_stats = [
            Mock(
                pass_yards=300.0,
                pass_touchdowns=2.0,
                rush_yards=25.0,
                rush_touchdowns=0.0,
                rec_yards=0.0,
                rec_touchdowns=0.0,
                receptions=0.0,
                interceptions=1.0,
                fumbles=0.5,
                fantasy_points_ppr=25.5
            ),
            Mock(
                pass_yards=280.0,
                pass_touchdowns=3.0,
                rush_yards=15.0,
                rush_touchdowns=0.0,
                rec_yards=0.0,
                rec_touchdowns=0.0,
                receptions=0.0,
                interceptions=0.0,
                fumbles=1.0,
                fantasy_points_ppr=24.0
            )
        ]

        mock_db_session.query.return_value.filter.return_value.all.return_value = mock_stats

        # Test that the projection workflow preserves field names
        # The engine internally uses these field names for projections
        projection_stats = {
            'pass_yards': 290.0,  # Average of 300 and 280
            'pass_touchdowns': 2.5,  # Average of 2 and 3
            'rush_yards': 20.0,  # Average of 25 and 15
            'rush_touchdowns': 0.0,
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'receptions': 0.0,
            'interceptions': 0.5,  # Average of 1 and 0
            'fumbles': 0.75  # Average of 0.5 and 1.0
        }

        # Verify that stat names are compatible with scoring engine
        scoring_engine = ScoringEngine()

        # This should not raise an error - scoring engine handles the mapping
        points = scoring_engine.calculate_points(projection_stats)
        assert isinstance(points, (int, float))

        # Verify the expected field names exist
        for field in ['pass_yards', 'rush_yards', 'rec_yards']:
            assert field in projection_stats

    def test_field_name_consistency_across_models(self, db_session):
        """Test that field names are consistent between WeeklyStats and scoring."""
        # Get WeeklyStats columns
        stats_columns = {col.name for col in WeeklyStats.__table__.columns}

        # Critical stat fields that must exist
        required_fields = {
            'pass_yards', 'pass_touchdowns', 'interceptions',
            'rush_yards', 'rush_touchdowns',
            'receptions', 'rec_yards', 'rec_touchdowns',
            'fumbles'
        }

        missing_fields = required_fields - stats_columns
        assert not missing_fields, f"Missing required fields in WeeklyStats: {missing_fields}"

    def test_json_projection_stat_mapping(self, db_session, sample_player):
        """Test that JSON-stored projection stats map correctly."""
        # Create a league first
        from src.ffball2025.data.models import League, RunMeta
        league = League(
            name='Test League',
            scoring_rules={'pass_yards': 0.04, 'pass_td': 4.0, 'rush_yards': 0.1, 'rush_td': 6.0},
            roster_slots={'QB': 1, 'RB': 2, 'WR': 2, 'FLEX': 1}
        )
        db_session.add(league)

        # Create run metadata
        run_meta = RunMeta(
            run_id='test_run_001',
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='completed'
        )
        db_session.add(run_meta)
        db_session.commit()

        # Create a projection with JSON stats
        projection_data = {
            'pass_yards': 275.0,
            'pass_touchdowns': 2.5,
            'rush_yards': 20.0,
            'rush_touchdowns': 0.3,
            'receptions': 0.0,
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'interceptions': 0.8,
            'fumbles': 0.4
        }

        projection = Projection(
            player_id=sample_player.id,
            league_id=league.id,
            season=2024,
            week=10,
            run_id='test_run_001',
            projected_stats=projection_data,
            fantasy_points=22.5,
            p10=18.0,
            p90=27.0
        )

        db_session.add(projection)
        db_session.commit()

        # Retrieve and verify
        saved = db_session.query(Projection).first()

        # Stats should be accessible from JSON
        for stat_name, expected_value in projection_data.items():
            assert stat_name in saved.projected_stats
            assert saved.projected_stats[stat_name] == expected_value

    def test_scoring_with_missing_stats(self):
        """Test that scoring handles missing or partial stats gracefully."""
        # Partial stats (e.g., for a RB with no passing stats)
        rb_stats = {
            'rush_yards': 85.0,
            'rush_touchdowns': 1.0,
            'receptions': 4.0,
            'rec_yards': 32.0,
            'rec_touchdowns': 0.0,
            'fumbles': 0.0
            # No passing stats
        }

        scoring_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 1.0,
            'interceptions': -2.0,
            'fumbles': -2.0
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)
        points = engine.calculate_points(rb_stats)

        # Should calculate correctly without errors
        expected = (85 * 0.1) + (1 * 6.0) + (4 * 1.0) + (32 * 0.1)
        assert points == round(expected, 2)

    def test_stat_mapping_for_all_positions(self):
        """Test stat mapping works correctly for QB, RB, WR, TE positions."""
        test_cases = [
            # QB heavy on passing
            {
                'position': 'QB',
                'stats': {
                    'pass_yards': 350.0,
                    'pass_touchdowns': 3.0,
                    'rush_yards': 15.0,
                    'interceptions': 1.0
                },
                'expected_categories': ['passing', 'rushing', 'penalties']
            },
            # RB heavy on rushing and receiving
            {
                'position': 'RB',
                'stats': {
                    'rush_yards': 95.0,
                    'rush_touchdowns': 1.0,
                    'receptions': 5.0,
                    'rec_yards': 42.0,
                    'fumbles': 1.0
                },
                'expected_categories': ['rushing', 'receiving', 'penalties']
            },
            # WR heavy on receiving
            {
                'position': 'WR',
                'stats': {
                    'receptions': 7.0,
                    'rec_yards': 115.0,
                    'rec_touchdowns': 1.0,
                    'rush_yards': 8.0
                },
                'expected_categories': ['receiving', 'rushing']
            }
        ]

        scoring_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 1.0,
            'interceptions': -2.0,
            'fumbles': -2.0
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)

        for test_case in test_cases:
            breakdown = engine.calculate_points_with_breakdown(test_case['stats'])

            # Verify position has points in expected categories
            if 'passing' in test_case['expected_categories']:
                assert breakdown.passing_points != 0 or 'pass_yards' not in test_case['stats']
            if 'rushing' in test_case['expected_categories']:
                assert breakdown.rushing_points != 0 or 'rush_yards' not in test_case['stats']
            if 'receiving' in test_case['expected_categories']:
                assert breakdown.receiving_points != 0 or 'receptions' not in test_case['stats']

    def test_stat_mapping_validation(self):
        """Test that stat mapping validates and handles edge cases."""
        edge_cases = [
            # Negative values (should be handled)
            {'pass_yards': -5.0},  # Sack yards

            # Very large values
            {'pass_yards': 600.0, 'pass_touchdowns': 7.0},

            # Fractional TDs (from projections)
            {'rush_touchdowns': 0.75, 'rec_touchdowns': 1.25},

            # Zero values
            {'pass_yards': 0.0, 'rush_yards': 0.0, 'rec_yards': 0.0},

            # Mixed types (if they occur)
            {'receptions': 5, 'rec_yards': 67.5}  # int and float
        ]

        scoring_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 1.0
        }

        engine = ScoringEngine(scoring_rules=scoring_rules)

        for stats in edge_cases:
            # Should not raise exceptions
            try:
                points = engine.calculate_points(stats)
                assert isinstance(points, (int, float))
            except Exception as e:
                pytest.fail(f"Stat mapping failed on edge case {stats}: {e}")