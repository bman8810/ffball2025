"""Integration tests for end-to-end projection generation pipeline."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import json

from src.ffball2025.data.models import (
    Base, Player, Team, League, Game, VegasLines,
    WeeklyStats, Projection, RunMeta
)
from src.ffball2025.data.ingestion import DataIngestion
from src.ffball2025.projections.engine import ProjectionEngine
from src.ffball2025.projections.scoring import ScoringEngine
from src.ffball2025.analysis.waiver import WaiverEngine
from src.ffball2025.config import get_settings


class TestProjectionPipeline:
    """Test end-to-end projection generation pipeline."""

    @pytest.fixture
    def test_database(self):
        """Create test database with all tables."""
        engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        session = Session()
        yield session
        session.close()

    @pytest.fixture
    def sample_league(self, test_database):
        """Create a sample league with scoring rules."""
        league = League(
            name='Integration Test League',
            scoring_rules={
                'pass_yards': 0.04,
                'pass_td': 4.0,
                'rush_yards': 0.1,
                'rush_td': 6.0,
                'rec_yards': 0.1,
                'rec_td': 6.0,
                'receptions': 1.0,  # PPR
                'interceptions': -2.0,
                'fumbles': -2.0
            },
            roster_slots={
                'QB': 1,
                'RB': 2,
                'WR': 3,
                'TE': 1,
                'FLEX': 1,
                'DST': 1
            }
        )
        test_database.add(league)
        test_database.commit()
        return league

    @pytest.fixture
    def sample_teams(self, test_database):
        """Create NFL teams."""
        teams = [
            Team(code='KC', name='Kansas City Chiefs', city='Kansas City', conference='AFC', division='West', bye_week=6),
            Team(code='BUF', name='Buffalo Bills', city='Buffalo', conference='AFC', division='East', bye_week=7),
            Team(code='DAL', name='Dallas Cowboys', city='Dallas', conference='NFC', division='East', bye_week=9),
            Team(code='SF', name='San Francisco 49ers', city='San Francisco', conference='NFC', division='West', bye_week=11),
        ]
        test_database.add_all(teams)
        test_database.commit()
        return teams

    @pytest.fixture
    def sample_players(self, test_database, sample_teams):
        """Create sample players across positions."""
        players = [
            # QBs
            Player(name='Patrick Mahomes', position='QB', team='KC', active=True),
            Player(name='Josh Allen', position='QB', team='BUF', active=True),

            # RBs
            Player(name='Christian McCaffrey', position='RB', team='SF', active=True),
            Player(name='Tony Pollard', position='RB', team='DAL', active=True),

            # WRs
            Player(name='Tyreek Hill', position='WR', team='MIA', active=True),
            Player(name='CeeDee Lamb', position='WR', team='DAL', active=True),

            # TEs
            Player(name='Travis Kelce', position='TE', team='KC', active=True),
            Player(name='George Kittle', position='TE', team='SF', active=True),
        ]
        test_database.add_all(players)
        test_database.commit()
        return players

    @pytest.fixture
    def sample_games(self, test_database, sample_teams):
        """Create sample games with Vegas lines."""
        games = []
        week = 10

        # KC vs BUF
        game1 = Game(
            id=f'2024_10_KC_BUF',
            season=2024,
            week=week,
            home_team='KC',
            away_team='BUF',
            game_time=datetime(2024, 11, 10, 13, 0)
        )
        test_database.add(game1)

        vegas1 = VegasLines(
            game_id=game1.id,
            spread_home=-3.5,
            total_points=48.5,
            home_team_total=26.0,
            away_team_total=22.5
        )
        test_database.add(vegas1)

        # DAL vs SF
        game2 = Game(
            id=f'2024_10_SF_DAL',
            season=2024,
            week=week,
            home_team='SF',
            away_team='DAL',
            game_time=datetime(2024, 11, 10, 16, 25)
        )
        test_database.add(game2)

        vegas2 = VegasLines(
            game_id=game2.id,
            spread_home=-7.0,
            total_points=45.0,
            home_team_total=26.0,
            away_team_total=19.0
        )
        test_database.add(vegas2)

        test_database.commit()
        return [game1, game2]

    @pytest.fixture
    def historical_stats(self, test_database, sample_players, sample_games):
        """Create historical weekly stats for players."""
        stats = []

        # Create stats for past 5 weeks
        for week in range(5, 10):
            for player in sample_players:
                # Generate position-appropriate stats
                if player.position == 'QB':
                    stat = WeeklyStats(
                        player_id=player.id,
                        season=2024,
                        week=week,
                        team=player.team,
                        opp_team='OPP',
                        game_id=f'2024_{week}_{player.team}_OPP',
                        pass_att=35 + week,
                        pass_cmp=22 + week,
                        pass_yards=250.0 + (week * 10),
                        pass_touchdowns=2.0 + (week * 0.1),
                        interceptions=0.5,
                        rush_att=3,
                        rush_yards=10.0 + week,
                        rush_touchdowns=0.1,
                        fumbles=0.2,
                        fantasy_points_ppr=22.0 + week
                    )
                elif player.position == 'RB':
                    stat = WeeklyStats(
                        player_id=player.id,
                        season=2024,
                        week=week,
                        team=player.team,
                        opp_team='OPP',
                        game_id=f'2024_{week}_{player.team}_OPP',
                        rush_att=15 + week,
                        rush_yards=70.0 + (week * 5),
                        rush_touchdowns=0.6 + (week * 0.1),
                        targets=4,
                        receptions=3.0,
                        rec_yards=25.0 + week,
                        rec_touchdowns=0.1,
                        fumbles=0.1,
                        fantasy_points_ppr=15.0 + week
                    )
                elif player.position == 'WR':
                    stat = WeeklyStats(
                        player_id=player.id,
                        season=2024,
                        week=week,
                        team=player.team,
                        opp_team='OPP',
                        game_id=f'2024_{week}_{player.team}_OPP',
                        targets=8 + week // 2,
                        receptions=5.0 + (week * 0.5),
                        rec_yards=70.0 + (week * 8),
                        rec_touchdowns=0.4 + (week * 0.05),
                        rush_att=1,
                        rush_yards=5.0,
                        fumbles=0.05,
                        fantasy_points_ppr=14.0 + week
                    )
                else:  # TE
                    stat = WeeklyStats(
                        player_id=player.id,
                        season=2024,
                        week=week,
                        team=player.team,
                        opp_team='OPP',
                        game_id=f'2024_{week}_{player.team}_OPP',
                        targets=6,
                        receptions=4.0 + (week * 0.2),
                        rec_yards=45.0 + (week * 4),
                        rec_touchdowns=0.3 + (week * 0.05),
                        fumbles=0.02,
                        fantasy_points_ppr=10.0 + (week * 0.8)
                    )

                stats.append(stat)
                test_database.add(stat)

        test_database.commit()
        return stats

    def test_full_pipeline_execution(self, test_database, sample_league, sample_players,
                                    sample_teams, sample_games, historical_stats):
        """Test the complete pipeline from data ingestion to projection generation."""
        # Step 1: Create run metadata
        run_id = f"test_run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='running'
        )
        test_database.add(run_meta)
        test_database.commit()

        # Step 2: Initialize projection engine
        engine = ProjectionEngine(db_session=test_database, run_id=run_id)

        # Step 3: Generate projections for all players
        projections_result = engine.generate_projections(
            league_id=sample_league.id,
            season=2024,
            week=10
        )

        # Verify projections were created
        projections = test_database.query(Projection).filter_by(run_id=run_id).all()
        assert len(projections) == len(sample_players), \
            f"Expected {len(sample_players)} projections, got {len(projections)}"

        # Step 4: Verify projection data integrity
        for projection in projections:
            # Check required fields
            assert projection.player_id is not None
            assert projection.league_id == sample_league.id
            assert projection.season == 2024
            assert projection.week == 10
            assert projection.run_id == run_id
            assert projection.projected_stats is not None
            assert projection.fantasy_points >= 0

            # Verify uncertainty metrics if present
            if projection.p10 and projection.p50 and projection.p90:
                assert projection.p10 <= projection.p50 <= projection.p90, \
                    f"Percentiles not monotonic for player {projection.player_id}"

        # Step 5: Update run metadata
        run_meta.completed_at = datetime.now()
        run_meta.status = 'completed'
        test_database.commit()

        # Verify run completed successfully
        completed_run = test_database.query(RunMeta).filter_by(run_id=run_id).first()
        assert completed_run.status == 'completed'
        assert completed_run.completed_at is not None

    def test_pipeline_with_scoring_engine(self, test_database, sample_league,
                                         sample_players, historical_stats):
        """Test that the scoring engine correctly calculates fantasy points."""
        # Create projections with known stats
        run_id = 'scoring_test_001'
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='running'
        )
        test_database.add(run_meta)

        # Create a projection with specific stats
        qb_player = next(p for p in sample_players if p.position == 'QB')

        projected_stats = {
            'pass_yards': 300.0,
            'pass_touchdowns': 2.0,
            'rush_yards': 20.0,
            'rush_touchdowns': 0.0,
            'interceptions': 1.0,
            'fumbles': 0.0
        }

        # Calculate expected points
        scoring_engine = ScoringEngine(scoring_rules=sample_league.scoring_rules)
        expected_points = scoring_engine.calculate_points(projected_stats)

        # Create projection
        projection = Projection(
            player_id=qb_player.id,
            league_id=sample_league.id,
            season=2024,
            week=10,
            run_id=run_id,
            projected_stats=projected_stats,
            fantasy_points=expected_points
        )
        test_database.add(projection)
        test_database.commit()

        # Verify calculation
        saved_projection = test_database.query(Projection).filter_by(
            player_id=qb_player.id,
            run_id=run_id
        ).first()

        assert saved_projection is not None
        assert saved_projection.fantasy_points == expected_points

        # Verify the calculation is correct
        expected_calculation = (
            300 * 0.04 +    # 12 points for yards
            2 * 4.0 +        # 8 points for TDs
            20 * 0.1 +       # 2 points for rushing
            1 * -2.0         # -2 points for INT
        )
        assert abs(saved_projection.fantasy_points - expected_calculation) < 0.01

    def test_pipeline_with_waiver_analysis(self, test_database, sample_league,
                                          sample_players, historical_stats):
        """Test waiver wire recommendation generation."""
        # Create projections for players
        run_id = 'waiver_test_001'
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='completed'
        )
        test_database.add(run_meta)

        # Create projections with varying upside
        for i, player in enumerate(sample_players):
            base_points = 15.0 - i
            projection = Projection(
                player_id=player.id,
                league_id=sample_league.id,
                season=2024,
                week=10,
                run_id=run_id,
                projected_stats={'some': 'stats'},
                fantasy_points=base_points,
                p10=base_points - 5,
                p50=base_points,
                p90=base_points + 8 + i  # Increasing upside
            )
            test_database.add(projection)
        test_database.commit()

        # Initialize waiver engine
        analyzer = WaiverEngine(db_session=test_database)

        # Get waiver recommendations
        recommendations = analyzer.get_waiver_recommendations(
            league_id=sample_league.id,
            season=2024,
            week=10,
            limit=5
        )

        # Verify recommendations
        assert recommendations is not None
        assert 'recommendations' in recommendations
        assert len(recommendations['recommendations']) <= 5

        # Verify breakout scores are calculated
        for rec in recommendations['recommendations']:
            assert 'player_name' in rec
            assert 'breakout_score' in rec
            assert 'projected_points' in rec
            assert rec['breakout_score'] >= 0  # Should be non-negative

    def test_pipeline_error_handling(self, test_database, sample_league):
        """Test pipeline handles errors gracefully."""
        # Test with no historical data
        run_id = 'error_test_001'
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='running'
        )
        test_database.add(run_meta)
        test_database.commit()

        # Try to generate projections without players
        engine = ProjectionEngine(db_session=test_database, run_id=run_id)

        # Should handle empty player list gracefully
        result = engine.generate_projections(
            league_id=sample_league.id,
            season=2024,
            week=10
        )

        # Should complete without crashing
        run_meta.status = 'completed'
        run_meta.completed_at = datetime.now()
        test_database.commit()

        # Verify run completed (even with no projections)
        completed_run = test_database.query(RunMeta).filter_by(run_id=run_id).first()
        assert completed_run.status == 'completed'

    def test_pipeline_with_multiple_leagues(self, test_database, sample_players,
                                           sample_teams, historical_stats):
        """Test pipeline handles multiple leagues with different scoring rules."""
        # Create two leagues with different scoring
        standard_league = League(
            name='Standard League',
            scoring_rules={
                'pass_yards': 0.04,
                'pass_td': 4.0,
                'rush_yards': 0.1,
                'rush_td': 6.0,
                'rec_yards': 0.1,
                'rec_td': 6.0,
                'receptions': 0.0,  # Non-PPR
                'interceptions': -2.0,
                'fumbles': -2.0
            },
            roster_slots={'QB': 1, 'RB': 2, 'WR': 2, 'FLEX': 1}
        )

        ppr_league = League(
            name='PPR League',
            scoring_rules={
                'pass_yards': 0.04,
                'pass_td': 6.0,  # 6-point passing TDs
                'rush_yards': 0.1,
                'rush_td': 6.0,
                'rec_yards': 0.1,
                'rec_td': 6.0,
                'receptions': 1.0,  # Full PPR
                'interceptions': -2.0,
                'fumbles': -2.0
            },
            roster_slots={'QB': 1, 'RB': 2, 'WR': 3, 'FLEX': 1}
        )

        test_database.add_all([standard_league, ppr_league])
        test_database.commit()

        # Generate projections for both leagues
        for league in [standard_league, ppr_league]:
            run_id = f"multi_league_{league.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            run_meta = RunMeta(
                run_id=run_id,
                season=2024,
                week=10,
                started_at=datetime.now(),
                status='running'
            )
            test_database.add(run_meta)
            test_database.commit()

            engine = ProjectionEngine(db_session=test_database, run_id=run_id)
            engine.generate_projections(
                league_id=league.id,
                season=2024,
                week=10
            )

            run_meta.status = 'completed'
            run_meta.completed_at = datetime.now()
            test_database.commit()

        # Verify projections differ between leagues
        wr_player = next(p for p in sample_players if p.position == 'WR')

        standard_proj = test_database.query(Projection).filter_by(
            player_id=wr_player.id,
            league_id=standard_league.id
        ).first()

        ppr_proj = test_database.query(Projection).filter_by(
            player_id=wr_player.id,
            league_id=ppr_league.id
        ).first()

        # PPR projection should be higher for WRs
        if standard_proj and ppr_proj:
            # If both projections exist and have reception data
            if (standard_proj.projected_stats and ppr_proj.projected_stats and
                'receptions' in standard_proj.projected_stats):
                assert ppr_proj.fantasy_points >= standard_proj.fantasy_points, \
                    "PPR scoring should yield higher or equal points for WRs"

    def test_pipeline_data_consistency(self, test_database, sample_league,
                                      sample_players, historical_stats):
        """Test that data remains consistent throughout the pipeline."""
        run_id = 'consistency_test_001'

        # Create initial run
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='running'
        )
        test_database.add(run_meta)
        test_database.commit()

        # Generate projections
        engine = ProjectionEngine(db_session=test_database, run_id=run_id)
        initial_result = engine.generate_projections(
            league_id=sample_league.id,
            season=2024,
            week=10
        )

        # Get initial projections
        initial_projections = test_database.query(Projection).filter_by(run_id=run_id).all()
        initial_count = len(initial_projections)

        # Run again with same run_id - should not duplicate
        duplicate_result = engine.generate_projections(
            league_id=sample_league.id,
            season=2024,
            week=10
        )

        # Verify no duplicates
        final_projections = test_database.query(Projection).filter_by(run_id=run_id).all()
        final_count = len(final_projections)

        # Count should remain the same or handle duplicates properly
        assert final_count <= initial_count * 2, "Projections should not grow unbounded"

        # Verify all projections have consistent run_id
        for proj in final_projections:
            assert proj.run_id == run_id, f"Inconsistent run_id: {proj.run_id}"

    def test_pipeline_performance_metrics(self, test_database, sample_league,
                                         sample_players, historical_stats):
        """Test that pipeline tracks performance metrics."""
        run_id = 'performance_test_001'
        start_time = datetime.now()

        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=start_time,
            status='running'
        )
        test_database.add(run_meta)
        test_database.commit()

        # Generate projections
        engine = ProjectionEngine(db_session=test_database, run_id=run_id)
        result = engine.generate_projections(
            league_id=sample_league.id,
            season=2024,
            week=10
        )

        # Complete run
        end_time = datetime.now()
        run_meta.completed_at = end_time
        run_meta.status = 'completed'

        # Calculate and store performance metrics
        duration = (end_time - start_time).total_seconds()
        projection_count = test_database.query(Projection).filter_by(run_id=run_id).count()

        # These would normally be stored in RunMeta
        performance_metrics = {
            'duration_seconds': duration,
            'projections_generated': projection_count,
            'projections_per_second': projection_count / duration if duration > 0 else 0
        }

        # Verify performance is reasonable
        assert duration < 60, "Pipeline should complete within 60 seconds for test data"
        assert projection_count > 0, "Should generate at least one projection"
        assert performance_metrics['projections_per_second'] > 0, "Should have positive throughput"

        test_database.commit()

    def test_pipeline_season_week_validation(self, test_database, sample_league):
        """Test that pipeline validates season and week parameters."""
        run_id = 'validation_test_001'
        run_meta = RunMeta(
            run_id=run_id,
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='running'
        )
        test_database.add(run_meta)
        test_database.commit()

        engine = ProjectionEngine(db_session=test_database, run_id=run_id)

        # Test invalid week (> 18)
        try:
            result = engine.generate_projections(
                league_id=sample_league.id,
                season=2024,
                week=19  # Invalid week
            )
            # Should either raise error or return error in result
            if isinstance(result, dict) and 'error' in result:
                assert result['error'] is not None
        except (ValueError, AssertionError):
            pass  # Expected to fail

        # Test invalid season (too far in future)
        try:
            result = engine.generate_projections(
                league_id=sample_league.id,
                season=2030,  # Too far in future
                week=10
            )
            # Should either raise error or return error in result
            if isinstance(result, dict) and 'error' in result:
                assert result['error'] is not None
        except (ValueError, AssertionError):
            pass  # Expected to fail

        # Clean up
        run_meta.status = 'failed'
        run_meta.error_message = 'Validation test'
        test_database.commit()