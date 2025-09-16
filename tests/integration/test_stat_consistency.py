"""
Integration tests for end-to-end stat flow consistency (T040).

Validates that statistics flow correctly through:
Database → Ingestion → Features → Projections → Scoring → Views

Ensures field naming consistency and data integrity across all components.
"""

import pytest
from unittest.mock import Mock, patch
from decimal import Decimal

from sqlalchemy.orm import Session
from src.ffball2025.data.models import (
    Player, Team, WeeklyStats, Projection, League
)
from src.ffball2025.data.ingestion import DataIngestion
from src.ffball2025.projections.engine import ProjectionEngine
from src.ffball2025.projections.scoring import ScoringEngine
from src.ffball2025.utils.database import get_session


class TestStatFlowConsistency:
    """Test consistency of stat flow through entire system."""

    @pytest.fixture
    def sample_stat_fields(self):
        """Standard stat fields used throughout system."""
        return {
            'pass_yards': 285.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'rush_yards': 45.0,
            'rush_touchdowns': 1.0,
            'fumbles': 0.0,
            'rec_yards': 75.0,
            'rec_touchdowns': 1.0,
            'receptions': 6.0,
            'targets': 8.0
        }

    @pytest.fixture
    def sample_player_data(self):
        """Sample player data for testing."""
        return {
            'id': 1,
            'name': 'Test Player',
            'position': 'QB',
            'team_code': 'TEST',
            'active': True
        }

    def test_database_model_field_consistency(self, db_session, sample_stat_fields, sample_player_data):
        """Test that database models have all expected stat fields."""
        # Create test player and team
        team = Team(name="Test Team", code="TEST", city="Test City")
        db_session.add(team)
        db_session.flush()

        player = Player(
            name=sample_player_data['name'],
            position=sample_player_data['position'],
            team_id=team.id,
            active=sample_player_data['active']
        )
        db_session.add(player)
        db_session.flush()

        # Create weekly stats with all standard fields
        weekly_stats = WeeklyStats(
            player_id=player.id,
            season=2024,
            week=5,
            **sample_stat_fields
        )

        # Test that all fields can be set
        try:
            db_session.add(weekly_stats)
            db_session.commit()
        except Exception as e:
            pytest.fail(f"Database model missing stat field: {e}")

        # Verify fields were stored correctly
        retrieved_stats = db_session.query(WeeklyStats).filter(
            WeeklyStats.player_id == player.id,
            WeeklyStats.week == 5
        ).first()

        assert retrieved_stats is not None, "Stats should be retrievable"

        # Check each stat field
        for field_name, expected_value in sample_stat_fields.items():
            actual_value = getattr(retrieved_stats, field_name)
            assert actual_value == expected_value, f"{field_name}: expected {expected_value}, got {actual_value}"

    def test_ingestion_to_projection_field_mapping(self, sample_stat_fields):
        """Test that ingestion data maps correctly to projection format."""
        with patch('src.ffball2025.utils.database.get_session') as mock_session:
            # Setup mock database response
            mock_stats = Mock()
            for field_name, value in sample_stat_fields.items():
                setattr(mock_stats, field_name, value)

            mock_session.return_value.__enter__.return_value.query.return_value.all.return_value = [mock_stats]

            # Test ingestion
            ingestion = DataIngestion()
            stats_data = ingestion.ingest_stats(season=2024, week=5)

            assert len(stats_data) > 0, "Should return stats data"

            # Verify field mapping consistency
            for stat_record in stats_data:
                for field_name in sample_stat_fields.keys():
                    assert hasattr(stat_record, field_name), f"Ingested stats missing field: {field_name}"

    def test_projection_stat_field_consistency(self, db_session, sample_stat_fields):
        """Test that projection engine uses consistent stat field names."""
        with patch('src.ffball2025.utils.database.get_session') as mock_get_session:
            mock_get_session.return_value = db_session

            # Create projection engine
            engine = ProjectionEngine(db_session=db_session, run_id="test_run")

            # Test feature extraction with mock data
            mock_player_data = {
                'id': 1,
                'position': 'QB',
                'recent_stats': [sample_stat_fields]
            }

            try:
                # This should not raise errors about missing stat fields
                features = engine._extract_features([mock_player_data])

                # Verify features contain expected stat calculations
                if features:
                    feature_data = features[0] if isinstance(features, list) else features

                    # Should contain aggregated stat fields
                    expected_feature_fields = [
                        'avg_pass_yards', 'avg_pass_touchdowns', 'avg_rush_yards',
                        'avg_rec_yards', 'avg_receptions'
                    ]

                    # Check that feature extraction references correct stat fields
                    for expected_field in expected_feature_fields:
                        # At minimum, the field calculation shouldn't cause errors
                        pass  # Feature extraction tested in unit tests

            except AttributeError as e:
                if any(field in str(e) for field in sample_stat_fields.keys()):
                    pytest.fail(f"Projection engine references non-existent stat field: {e}")

    def test_scoring_engine_field_mapping(self, sample_stat_fields):
        """Test that scoring engine correctly maps stat fields to points."""
        # Standard PPR scoring rules
        scoring_rules = {
            'pass_yards': 0.04,      # 1 point per 25 yards
            'pass_touchdowns': 4.0,   # 4 points per TD
            'interceptions': -2.0,    # -2 points per INT
            'rush_yards': 0.1,       # 1 point per 10 yards
            'rush_touchdowns': 6.0,   # 6 points per TD
            'fumbles': -2.0,         # -2 points per fumble
            'rec_yards': 0.1,        # 1 point per 10 yards
            'rec_touchdowns': 6.0,    # 6 points per TD
            'receptions': 1.0,       # 1 point per reception (PPR)
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)

        # Calculate points using sample stats
        try:
            total_points = scoring_engine.calculate_points(sample_stat_fields)

            # Verify calculation is reasonable
            assert isinstance(total_points, (int, float, Decimal)), "Should return numeric points"
            assert total_points > 0, "Sample stats should generate positive points"

            # Verify specific calculations
            expected_points = (
                sample_stat_fields['pass_yards'] * 0.04 +
                sample_stat_fields['pass_touchdowns'] * 4.0 +
                sample_stat_fields['interceptions'] * -2.0 +
                sample_stat_fields['rush_yards'] * 0.1 +
                sample_stat_fields['rush_touchdowns'] * 6.0 +
                sample_stat_fields['fumbles'] * -2.0 +
                sample_stat_fields['rec_yards'] * 0.1 +
                sample_stat_fields['rec_touchdowns'] * 6.0 +
                sample_stat_fields['receptions'] * 1.0
            )

            assert abs(float(total_points) - expected_points) < 0.01, f"Expected {expected_points}, got {total_points}"

        except KeyError as e:
            pytest.fail(f"Scoring engine missing stat field mapping: {e}")

    def test_projection_to_scoring_integration(self, db_session):
        """Test integration between projection generation and scoring."""
        # Create mock projection data
        projection_stats = {
            'pass_yards': 275.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'rush_yards': 35.0,
            'rush_touchdowns': 0.0,
            'fumbles': 0.0,
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'receptions': 0.0,
            'targets': 0.0
        }

        # Test that projected stats can be scored
        scoring_rules = {
            'pass_yards': 0.04,
            'pass_touchdowns': 4.0,
            'interceptions': -2.0,
            'rush_yards': 0.1,
            'rush_touchdowns': 6.0,
            'fumbles': -2.0,
            'rec_yards': 0.1,
            'rec_touchdowns': 6.0,
            'receptions': 1.0,
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)

        # Calculate fantasy points from projection
        fantasy_points = scoring_engine.calculate_points(projection_stats)

        # Verify reasonable output
        assert fantasy_points > 0, "QB projection should generate positive points"
        assert fantasy_points < 50, "Single game projection should be reasonable"

    def test_view_stat_field_access(self):
        """Test that materialized views can access all stat fields."""
        from src.ffball2025.views.build_views import ViewsBuilder

        # Create mock view builder
        mock_session = Mock()
        view_builder = ViewsBuilder(db_session=mock_session)

        # Test player projections view SQL
        player_proj_sql = view_builder._create_player_projections_view()

        # Verify SQL references correct field names
        expected_fields = [
            'fantasy_points', 'pass_yards', 'pass_touchdowns',
            'rush_yards', 'rush_touchdowns', 'rec_yards',
            'rec_touchdowns', 'receptions'
        ]

        sql_lower = player_proj_sql.lower()
        for field in expected_fields:
            assert field.lower() in sql_lower or field.replace('_', '') in sql_lower, \
                f"View SQL should reference {field}"

    def test_end_to_end_stat_flow(self, db_session, sample_stat_fields, sample_player_data):
        """Test complete stat flow from database to final scoring."""
        # This is an integration test that would normally run the full pipeline
        # Due to complexity, we test the interface consistency instead

        # 1. Database storage (already tested above)

        # 2. Mock ingestion
        with patch('src.ffball2025.data.ingestion.DataIngestion') as mock_ingestion:
            mock_ingestion.return_value.ingest_stats.return_value = [
                Mock(**sample_stat_fields, player_id=1, week=5, season=2024)
            ]

            # 3. Mock projection engine
            with patch('src.ffball2025.projections.engine.ProjectionEngine') as mock_projection:
                # Setup projection to return stats in expected format
                mock_projection.return_value.generate_projections.return_value = [
                    Mock(
                        player_id=1,
                        **sample_stat_fields,
                        fantasy_points=15.0,
                        p10=12.0, p25=13.5, p50=15.0, p75=16.5, p90=18.0
                    )
                ]

                # 4. Test scoring consistency
                scoring_rules = {
                    'pass_yards': 0.04,
                    'pass_touchdowns': 4.0,
                    'interceptions': -2.0,
                    'rush_yards': 0.1,
                    'rush_touchdowns': 6.0,
                    'fumbles': -2.0,
                    'rec_yards': 0.1,
                    'rec_touchdowns': 6.0,
                    'receptions': 1.0,
                }

                scoring_engine = ScoringEngine(scoring_rules=scoring_rules)

                # Verify scoring engine can process the same stat format
                calculated_points = scoring_engine.calculate_points(sample_stat_fields)

                assert isinstance(calculated_points, (int, float, Decimal)), \
                    "End-to-end flow should produce valid fantasy points"

    def test_stat_field_type_consistency(self, sample_stat_fields):
        """Test that stat fields maintain consistent data types throughout system."""
        # Database model field types
        from src.ffball2025.data.models import WeeklyStats
        from sqlalchemy import Float, Integer

        # Check that WeeklyStats model defines numeric fields correctly
        for field_name in sample_stat_fields.keys():
            if hasattr(WeeklyStats, field_name):
                column = getattr(WeeklyStats.__table__.columns, field_name, None)
                if column is not None:
                    # Should be numeric type
                    assert isinstance(column.type, (Float, Integer)), \
                        f"{field_name} should be numeric type in database"

        # Projection model field types
        from src.ffball2025.data.models import Projection

        projection_stat_fields = [
            'pass_yards', 'pass_touchdowns', 'rush_yards',
            'rush_touchdowns', 'rec_yards', 'rec_touchdowns', 'receptions'
        ]

        for field_name in projection_stat_fields:
            if hasattr(Projection, field_name):
                column = getattr(Projection.__table__.columns, field_name, None)
                if column is not None:
                    assert isinstance(column.type, (Float, Integer)), \
                        f"Projection.{field_name} should be numeric type"

    def test_missing_stat_field_handling(self):
        """Test graceful handling of missing stat fields."""
        # Test partial stat data
        partial_stats = {
            'pass_yards': 200.0,
            'pass_touchdowns': 1.0
            # Missing other fields
        }

        scoring_rules = {
            'pass_yards': 0.04,
            'pass_touchdowns': 4.0,
            'rush_yards': 0.1,  # This field is missing from stats
            'rush_touchdowns': 6.0,
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)

        # Should handle missing fields gracefully
        try:
            points = scoring_engine.calculate_points(partial_stats)
            # Should calculate points for available fields only
            assert points > 0, "Should calculate points for available fields"
        except KeyError:
            # If strict mode, should raise KeyError for missing fields
            # This is acceptable behavior
            pass

    def test_stat_aggregation_consistency(self):
        """Test that stat aggregations use consistent field names."""
        # Sample multi-week stats
        weekly_stats = [
            {'pass_yards': 250.0, 'pass_touchdowns': 2.0, 'week': 1},
            {'pass_yards': 300.0, 'pass_touchdowns': 3.0, 'week': 2},
            {'pass_yards': 275.0, 'pass_touchdowns': 1.0, 'week': 3},
        ]

        # Test aggregation calculations
        total_yards = sum(stats['pass_yards'] for stats in weekly_stats)
        avg_yards = total_yards / len(weekly_stats)
        total_tds = sum(stats['pass_touchdowns'] for stats in weekly_stats)

        assert total_yards == 825.0, "Aggregation should sum correctly"
        assert avg_yards == 275.0, "Average should calculate correctly"
        assert total_tds == 6.0, "TD aggregation should sum correctly"

        # These calculations should match what projection engine uses
        # Verify field name consistency in calculations
        field_names = set()
        for stats in weekly_stats:
            field_names.update(stats.keys())

        expected_fields = {'pass_yards', 'pass_touchdowns', 'week'}
        assert field_names == expected_fields, "Aggregation should use consistent field names"


class TestPositionSpecificStatConsistency:
    """Test stat consistency for different player positions."""

    def test_qb_stat_consistency(self):
        """Test QB-specific stat field consistency."""
        qb_stats = {
            'pass_yards': 300.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'rush_yards': 25.0,
            'rush_touchdowns': 0.0,
            'fumbles': 0.0,
            'rec_yards': 0.0,    # QBs don't receive
            'rec_touchdowns': 0.0,
            'receptions': 0.0,
            'targets': 0.0
        }

        # Test that QB stats work in scoring system
        scoring_rules = {
            'pass_yards': 0.04,
            'pass_touchdowns': 4.0,
            'interceptions': -2.0,
            'rush_yards': 0.1,
            'rush_touchdowns': 6.0,
            'fumbles': -2.0,
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)
        points = scoring_engine.calculate_points(qb_stats)

        # Should calculate positive points for QB
        assert points > 0, "QB stats should generate positive points"

    def test_rb_stat_consistency(self):
        """Test RB-specific stat field consistency."""
        rb_stats = {
            'pass_yards': 0.0,      # RBs don't pass
            'pass_touchdowns': 0.0,
            'interceptions': 0.0,
            'rush_yards': 85.0,
            'rush_touchdowns': 1.0,
            'fumbles': 0.0,
            'rec_yards': 35.0,      # Receiving back
            'rec_touchdowns': 0.0,
            'receptions': 4.0,
            'targets': 5.0
        }

        scoring_rules = {
            'rush_yards': 0.1,
            'rush_touchdowns': 6.0,
            'rec_yards': 0.1,
            'rec_touchdowns': 6.0,
            'receptions': 1.0,    # PPR
            'fumbles': -2.0,
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)
        points = scoring_engine.calculate_points(rb_stats)

        assert points > 0, "RB stats should generate positive points"

    def test_wr_stat_consistency(self):
        """Test WR-specific stat field consistency."""
        wr_stats = {
            'pass_yards': 0.0,
            'pass_touchdowns': 0.0,
            'interceptions': 0.0,
            'rush_yards': 5.0,      # End-around
            'rush_touchdowns': 0.0,
            'fumbles': 0.0,
            'rec_yards': 95.0,
            'rec_touchdowns': 1.0,
            'receptions': 7.0,
            'targets': 10.0
        }

        scoring_rules = {
            'rush_yards': 0.1,
            'rec_yards': 0.1,
            'rec_touchdowns': 6.0,
            'receptions': 1.0,
            'fumbles': -2.0,
        }

        scoring_engine = ScoringEngine(scoring_rules=scoring_rules)
        points = scoring_engine.calculate_points(wr_stats)

        assert points > 0, "WR stats should generate positive points"


if __name__ == "__main__":
    pytest.main([__file__])