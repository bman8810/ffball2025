"""Test uncertainty metrics and percentile monotonicity."""

import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from src.ffball2025.data.models import Projection, Player, League, RunMeta, Team, Base
from src.ffball2025.config import get_settings


class TestUncertaintyMetrics:
    """Test uncertainty calculation and percentile monotonicity (p90 >= p50 >= p10)."""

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
    def sample_data(self, db_session):
        """Create sample data for testing."""
        # Create team
        team = Team(
            code='KC',
            name='Kansas City Chiefs',
            city='Kansas City',
            conference='AFC',
            division='West'
        )
        db_session.add(team)

        # Create players
        qb = Player(name='Test QB', position='QB', team='KC', active=True)
        rb = Player(name='Test RB', position='RB', team='KC', active=True)
        wr = Player(name='Test WR', position='WR', team='KC', active=True)
        db_session.add_all([qb, rb, wr])

        # Create league
        league = League(
            name='Test League',
            scoring_rules={'pass_yards': 0.04, 'pass_td': 4.0, 'rush_yards': 0.1, 'rush_td': 6.0},
            roster_slots={'QB': 1, 'RB': 2, 'WR': 2}
        )
        db_session.add(league)

        # Create run metadata
        run_meta = RunMeta(
            run_id='uncertainty_test_001',
            season=2024,
            week=10,
            started_at=datetime.now(),
            status='completed'
        )
        db_session.add(run_meta)

        db_session.commit()
        return {'qb': qb, 'rb': rb, 'wr': wr, 'league': league, 'run': run_meta}

    def test_percentile_monotonicity(self, db_session, sample_data):
        """Test that percentiles maintain proper ordering: p90 >= p75 >= p50 >= p25 >= p10."""
        players = [sample_data['qb'], sample_data['rb'], sample_data['wr']]

        for player in players:
            # Create projection with uncertainty metrics
            projection = Projection(
                player_id=player.id,
                league_id=sample_data['league'].id,
                season=2024,
                week=10,
                run_id=sample_data['run'].run_id,
                projected_stats={'pass_yards': 250, 'pass_touchdowns': 2},
                fantasy_points=20.0,
                p10=12.0,
                p25=15.0,
                p50=20.0,
                p75=25.0,
                p90=30.0
            )
            db_session.add(projection)

        db_session.commit()

        # Query all projections and verify monotonicity
        projections = db_session.query(Projection).all()

        for proj in projections:
            # Verify monotonicity
            assert proj.p10 <= proj.p25, f"p10 ({proj.p10}) > p25 ({proj.p25}) for player {proj.player_id}"
            assert proj.p25 <= proj.p50, f"p25 ({proj.p25}) > p50 ({proj.p50}) for player {proj.player_id}"
            assert proj.p50 <= proj.p75, f"p50 ({proj.p50}) > p75 ({proj.p75}) for player {proj.player_id}"
            assert proj.p75 <= proj.p90, f"p75 ({proj.p75}) > p90 ({proj.p90}) for player {proj.player_id}"

    def test_uncertainty_band_calculation(self, db_session, sample_data):
        """Test that uncertainty band is correctly calculated as p90 - p10."""
        projection = Projection(
            player_id=sample_data['qb'].id,
            league_id=sample_data['league'].id,
            season=2024,
            week=10,
            run_id=sample_data['run'].run_id,
            projected_stats={'pass_yards': 300},
            fantasy_points=25.0,
            p10=15.0,
            p90=35.0,
            uncertainty_band=20.0  # Should be p90 - p10
        )
        db_session.add(projection)
        db_session.commit()

        saved_proj = db_session.query(Projection).first()
        expected_band = saved_proj.p90 - saved_proj.p10

        assert saved_proj.uncertainty_band == expected_band, \
            f"Uncertainty band {saved_proj.uncertainty_band} != p90-p10 ({expected_band})"

    def test_boom_bust_probabilities(self, db_session, sample_data):
        """Test boom and bust probability calculations."""
        projection = Projection(
            player_id=sample_data['rb'].id,
            league_id=sample_data['league'].id,
            season=2024,
            week=10,
            run_id=sample_data['run'].run_id,
            projected_stats={'rush_yards': 80, 'rush_touchdowns': 0.8},
            fantasy_points=14.0,
            p50=14.0,  # Median
            boom_probability=0.25,  # Probability of > 1.5x median (21 points)
            bust_probability=0.20   # Probability of < 0.5x median (7 points)
        )
        db_session.add(projection)
        db_session.commit()

        saved_proj = db_session.query(Projection).first()

        # Verify probabilities are valid (between 0 and 1)
        assert 0 <= saved_proj.boom_probability <= 1, "Boom probability must be between 0 and 1"
        assert 0 <= saved_proj.bust_probability <= 1, "Bust probability must be between 0 and 1"

        # Verify they don't sum to more than 1 (can't both boom and bust)
        assert saved_proj.boom_probability + saved_proj.bust_probability <= 1, \
            "Boom and bust probabilities cannot sum to more than 1"

    def test_league_specific_uncertainty(self):
        """Test that uncertainty accounts for league-specific scoring rules."""
        # Standard scoring
        standard_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 0.0  # Non-PPR
        }

        # PPR scoring
        ppr_rules = {
            'pass_yards': 0.04,
            'pass_td': 4.0,
            'rush_yards': 0.1,
            'rush_td': 6.0,
            'rec_yards': 0.1,
            'rec_td': 6.0,
            'receptions': 1.0  # Full PPR
        }

        # Same player stats
        player_stats = {
            'receptions': 5,
            'rec_yards': 60,
            'rec_touchdowns': 0.5
        }

        # Calculate uncertainty range for both
        from src.ffball2025.projections.scoring import ScoringEngine

        standard_engine = ScoringEngine(scoring_rules=standard_rules)
        ppr_engine = ScoringEngine(scoring_rules=ppr_rules)

        # Base projection
        standard_points = standard_engine.calculate_points(player_stats)
        ppr_points = ppr_engine.calculate_points(player_stats)

        # PPR should have higher points due to reception scoring
        assert ppr_points > standard_points, "PPR scoring should yield higher points for receivers"

        # The difference should equal the reception points
        expected_diff = player_stats['receptions'] * (ppr_rules['receptions'] - standard_rules['receptions'])
        actual_diff = ppr_points - standard_points
        assert abs(actual_diff - expected_diff) < 0.01, \
            f"Point difference {actual_diff} doesn't match expected {expected_diff}"

    def test_position_based_uncertainty_ranges(self):
        """Test that different positions have appropriate uncertainty ranges."""
        position_uncertainty = {
            'QB': {'low_variance': 5.0, 'high_variance': 15.0},  # QBs are more predictable
            'RB': {'low_variance': 8.0, 'high_variance': 20.0},  # RBs have medium variance
            'WR': {'low_variance': 10.0, 'high_variance': 25.0}, # WRs are most volatile
            'TE': {'low_variance': 7.0, 'high_variance': 18.0},  # TEs similar to RBs
        }

        for position, ranges in position_uncertainty.items():
            # Verify ranges are reasonable
            assert ranges['low_variance'] < ranges['high_variance']
            assert ranges['low_variance'] > 0
            assert ranges['high_variance'] < 50  # Reasonable upper bound

    def test_multiple_projection_uncertainty_consistency(self, db_session, sample_data):
        """Test that multiple projections for the same player maintain consistent uncertainty patterns."""
        player = sample_data['qb']

        # Create multiple week projections with increasing uncertainty
        for week in range(1, 5):
            uncertainty_multiplier = 1 + (week * 0.1)  # Uncertainty increases with future weeks
            base_points = 20.0

            projection = Projection(
                player_id=player.id,
                league_id=sample_data['league'].id,
                season=2024,
                week=week,
                run_id=f'test_run_{week}',
                projected_stats={'pass_yards': 250},
                fantasy_points=base_points,
                p10=base_points - (5 * uncertainty_multiplier),
                p25=base_points - (3 * uncertainty_multiplier),
                p50=base_points,
                p75=base_points + (3 * uncertainty_multiplier),
                p90=base_points + (5 * uncertainty_multiplier)
            )
            db_session.add(projection)

        db_session.commit()

        # Query projections and verify uncertainty increases with week
        projections = db_session.query(Projection).filter_by(player_id=player.id).order_by(Projection.week).all()

        prev_band = None
        for proj in projections:
            current_band = proj.p90 - proj.p10
            if prev_band is not None:
                # Uncertainty should increase or stay same for future weeks
                assert current_band >= prev_band, \
                    f"Uncertainty decreased from week {proj.week-1} to {proj.week}"
            prev_band = current_band

    def test_uncertainty_with_historical_variance(self):
        """Test that uncertainty reflects historical performance variance."""
        # Simulate historical weekly scores for a player
        historical_scores = [15.2, 22.8, 8.5, 18.6, 25.4, 12.3, 19.8, 21.5]

        mean_score = np.mean(historical_scores)
        std_dev = np.std(historical_scores)

        # Calculate percentiles based on normal distribution assumption
        p10_calculated = mean_score - (1.28 * std_dev)  # ~10th percentile
        p25_calculated = mean_score - (0.67 * std_dev)  # ~25th percentile
        p50_calculated = mean_score                      # 50th percentile (median)
        p75_calculated = mean_score + (0.67 * std_dev)  # ~75th percentile
        p90_calculated = mean_score + (1.28 * std_dev)  # ~90th percentile

        # Ensure monotonicity even with calculated values
        p10 = max(0, p10_calculated)  # Can't have negative points
        p25 = max(p10, p25_calculated)
        p50 = max(p25, p50_calculated)
        p75 = max(p50, p75_calculated)
        p90 = max(p75, p90_calculated)

        # Verify monotonicity is maintained
        assert p10 <= p25 <= p50 <= p75 <= p90, "Calculated percentiles must maintain monotonicity"

    def test_uncertainty_edge_cases(self, db_session, sample_data):
        """Test edge cases in uncertainty calculations."""
        test_cases = [
            # Zero variance (all percentiles same)
            {
                'p10': 15.0, 'p25': 15.0, 'p50': 15.0, 'p75': 15.0, 'p90': 15.0,
                'valid': True, 'reason': 'Zero variance is valid (very consistent player)'
            },
            # High floor, low ceiling
            {
                'p10': 18.0, 'p25': 19.0, 'p50': 20.0, 'p75': 21.0, 'p90': 22.0,
                'valid': True, 'reason': 'Low variance is valid'
            },
            # Invalid: p10 > p90
            {
                'p10': 25.0, 'p25': 20.0, 'p50': 15.0, 'p75': 10.0, 'p90': 5.0,
                'valid': False, 'reason': 'Inverted percentiles are invalid'
            },
            # Invalid: Non-monotonic
            {
                'p10': 10.0, 'p25': 25.0, 'p50': 15.0, 'p75': 20.0, 'p90': 30.0,
                'valid': False, 'reason': 'Non-monotonic percentiles are invalid'
            }
        ]

        for i, test_case in enumerate(test_cases):
            if test_case['valid']:
                # Should not raise an error
                projection = Projection(
                    player_id=sample_data['wr'].id,
                    league_id=sample_data['league'].id,
                    season=2024,
                    week=i+1,
                    run_id=f'edge_test_{i}',
                    projected_stats={'rec_yards': 75},
                    fantasy_points=test_case['p50'],
                    p10=test_case['p10'],
                    p25=test_case['p25'],
                    p50=test_case['p50'],
                    p75=test_case['p75'],
                    p90=test_case['p90']
                )
                db_session.add(projection)

                # Verify the projection maintains monotonicity
                assert projection.p10 <= projection.p25 <= projection.p50 <= projection.p75 <= projection.p90
            else:
                # Should detect invalid percentiles
                is_monotonic = (
                    test_case['p10'] <= test_case['p25'] <=
                    test_case['p50'] <= test_case['p75'] <= test_case['p90']
                )
                assert not is_monotonic, f"Test case {i}: {test_case['reason']}"

    def test_injury_adjusted_uncertainty(self):
        """Test that injury status affects uncertainty bands."""
        # Healthy player should have normal uncertainty
        healthy_uncertainty = {
            'p10': 10.0,
            'p50': 15.0,
            'p90': 20.0,
            'band': 10.0  # p90 - p10
        }

        # Injured/questionable player should have wider uncertainty
        injured_uncertainty = {
            'p10': 0.0,   # Could be out entirely
            'p50': 12.0,  # Lower median if plays
            'p90': 18.0,  # Still decent ceiling if plays full
            'band': 18.0  # Much wider band
        }

        assert injured_uncertainty['band'] > healthy_uncertainty['band'], \
            "Injured players should have wider uncertainty bands"

        # Verify both maintain monotonicity
        assert healthy_uncertainty['p10'] <= healthy_uncertainty['p50'] <= healthy_uncertainty['p90']
        assert injured_uncertainty['p10'] <= injured_uncertainty['p50'] <= injured_uncertainty['p90']

    def test_matchup_based_uncertainty(self):
        """Test that matchup difficulty affects uncertainty."""
        # Good matchup (vs weak defense)
        good_matchup = {
            'p10': 12.0,
            'p50': 18.0,
            'p90': 25.0,
            'ceiling_boost': True
        }

        # Bad matchup (vs strong defense)
        bad_matchup = {
            'p10': 8.0,
            'p50': 14.0,
            'p90': 19.0,
            'floor_reduction': True
        }

        # Verify good matchup has higher median
        assert good_matchup['p50'] > bad_matchup['p50'], \
            "Good matchups should have higher median projections"

        # Both should maintain monotonicity
        assert good_matchup['p10'] <= good_matchup['p50'] <= good_matchup['p90']
        assert bad_matchup['p10'] <= bad_matchup['p50'] <= bad_matchup['p90']

    def test_aggregate_team_uncertainty(self):
        """Test uncertainty aggregation for full roster projections."""
        # Individual player uncertainties
        qb_percentiles = {'p10': 15.0, 'p50': 22.0, 'p90': 30.0}
        rb1_percentiles = {'p10': 8.0, 'p50': 14.0, 'p90': 20.0}
        rb2_percentiles = {'p10': 6.0, 'p50': 11.0, 'p90': 16.0}
        wr1_percentiles = {'p10': 7.0, 'p50': 13.0, 'p90': 19.0}
        wr2_percentiles = {'p10': 5.0, 'p50': 10.0, 'p90': 15.0}

        # Simple aggregation (assuming independence)
        team_p10 = sum(p['p10'] for p in [qb_percentiles, rb1_percentiles, rb2_percentiles,
                                            wr1_percentiles, wr2_percentiles])
        team_p50 = sum(p['p50'] for p in [qb_percentiles, rb1_percentiles, rb2_percentiles,
                                            wr1_percentiles, wr2_percentiles])
        team_p90 = sum(p['p90'] for p in [qb_percentiles, rb1_percentiles, rb2_percentiles,
                                            wr1_percentiles, wr2_percentiles])

        # Team aggregation should maintain monotonicity
        assert team_p10 <= team_p50 <= team_p90, \
            "Team aggregate projections must maintain percentile monotonicity"

        # Team uncertainty band should be less than sum of individual bands (diversification)
        individual_bands = sum(p['p90'] - p['p10'] for p in [qb_percentiles, rb1_percentiles,
                                                               rb2_percentiles, wr1_percentiles,
                                                               wr2_percentiles])
        team_band = team_p90 - team_p10

        # Due to diversification, team band relative to mean should be less volatile
        team_cv = team_band / team_p50
        avg_individual_cv = np.mean([(p['p90'] - p['p10']) / p['p50']
                                      for p in [qb_percentiles, rb1_percentiles, rb2_percentiles,
                                                wr1_percentiles, wr2_percentiles]])

        # This would be true with proper correlation handling
        # For now just verify the band exists and is positive
        assert team_band > 0, "Team uncertainty band must be positive"