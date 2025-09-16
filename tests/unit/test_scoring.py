"""Tests for scoring engine with proper stat mappings."""

import os
import sys
import pytest
from unittest.mock import Mock, patch

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.projections.scoring import (
    ScoringEngine,
    FantasyScoreBreakdown,
    quick_calculate_points,
    validate_player_stats
)
from ffball2025.config import ScoringRules, get_settings, reset_settings


class TestScoringEngine:
    """Test scoring engine functionality."""

    def setup_method(self):
        """Set up for each test."""
        reset_settings()

    def teardown_method(self):
        """Clean up after each test."""
        reset_settings()

    def test_scoring_engine_initialization(self):
        """Test scoring engine initialization with different rule types."""
        # Test with default settings
        engine = ScoringEngine()
        assert engine.scoring_rules is not None

        # Test with dict rules
        custom_rules = {
            'pass_yards': 0.05,
            'pass_td': 6,
            'receptions': 1.5
        }
        engine_dict = ScoringEngine(custom_rules)
        assert engine_dict.scoring_rules.pass_yards == 0.05

        # Test with ScoringRules object
        scoring_rules_obj = ScoringRules(**custom_rules)
        engine_obj = ScoringEngine(scoring_rules_obj)
        assert engine_obj.scoring_rules.pass_td == 6

    def test_calculate_points_qb_stats(self):
        """Test QB scoring with proper stat names."""
        engine = ScoringEngine()

        qb_stats = {
            'pass_yards': 300.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'rush_yards': 25.0,
            'rush_touchdowns': 1.0,
            # QB typically doesn't have receiving stats
            'receptions': 0,
            'rec_yards': 0.0,
            'rec_touchdowns': 0.0,
            'fumbles': 0.0
        }

        points = engine.calculate_points(qb_stats)

        # Expected calculation with default PPR rules:
        # Pass yards: 300 * 0.04 = 12.0
        # Pass TDs: 2 * 4 = 8.0
        # INTs: 1 * -2 = -2.0
        # Rush yards: 25 * 0.1 = 2.5
        # Rush TDs: 1 * 6 = 6.0
        # Total: 26.5

        assert points == 26.5

    def test_calculate_points_rb_stats(self):
        """Test RB scoring with proper stat names."""
        engine = ScoringEngine()

        rb_stats = {
            'pass_yards': 0.0,
            'pass_touchdowns': 0.0,
            'interceptions': 0.0,
            'rush_yards': 120.0,
            'rush_touchdowns': 1.0,
            'receptions': 4,
            'rec_yards': 35.0,
            'rec_touchdowns': 0.0,
            'fumbles': 1.0
        }

        points = engine.calculate_points(rb_stats)

        # Expected calculation with default PPR rules:
        # Rush yards: 120 * 0.1 = 12.0
        # Rush TDs: 1 * 6 = 6.0
        # Receptions: 4 * 1.0 = 4.0
        # Rec yards: 35 * 0.1 = 3.5
        # Fumbles: 1 * -2 = -2.0
        # Total: 23.5

        assert points == 23.5

    def test_calculate_points_wr_stats(self):
        """Test WR scoring with proper stat names."""
        engine = ScoringEngine()

        wr_stats = {
            'pass_yards': 0.0,
            'pass_touchdowns': 0.0,
            'interceptions': 0.0,
            'rush_yards': 5.0,  # End around
            'rush_touchdowns': 0.0,
            'receptions': 8,
            'rec_yards': 95.0,
            'rec_touchdowns': 1.0,
            'fumbles': 0.0
        }

        points = engine.calculate_points(wr_stats)

        # Expected calculation with default PPR rules:
        # Rush yards: 5 * 0.1 = 0.5
        # Receptions: 8 * 1.0 = 8.0
        # Rec yards: 95 * 0.1 = 9.5
        # Rec TDs: 1 * 6 = 6.0
        # Total: 24.0

        assert points == 24.0

    def test_calculate_points_with_league_rules_override(self):
        """Test scoring with custom league rules override."""
        engine = ScoringEngine()

        # Custom league with different PPR settings
        custom_league_rules = {
            'pass_yards': 0.04,
            'pass_td': 4,
            'rush_yards': 0.1,
            'rush_td': 6,
            'rec_yards': 0.1,
            'rec_td': 6,
            'receptions': 0.5,  # Half PPR
            'interceptions': -2,
            'fumbles': -2
        }

        wr_stats = {
            'receptions': 8,
            'rec_yards': 80.0,
            'rec_touchdowns': 1.0
        }

        points = engine.calculate_points(wr_stats, custom_league_rules)

        # Expected: 8 * 0.5 + 80 * 0.1 + 1 * 6 = 4 + 8 + 6 = 18.0
        assert points == 18.0

    def test_calculate_points_with_breakdown(self):
        """Test detailed point breakdown calculation."""
        engine = ScoringEngine()

        mixed_stats = {
            'pass_yards': 250.0,
            'pass_touchdowns': 1.0,
            'rush_yards': 30.0,
            'rush_touchdowns': 1.0,
            'receptions': 2,
            'rec_yards': 15.0,
            'rec_touchdowns': 0.0,
            'interceptions': 1.0,
            'fumbles': 0.0
        }

        breakdown = engine.calculate_points_with_breakdown(mixed_stats)

        # Verify breakdown categories
        assert breakdown.passing_points == 250 * 0.04 + 1 * 4  # 10 + 4 = 14.0
        assert breakdown.rushing_points == 30 * 0.1 + 1 * 6    # 3 + 6 = 9.0
        assert breakdown.receiving_points == 2 * 1.0 + 15 * 0.1  # 2 + 1.5 = 3.5
        assert breakdown.penalty_points == 1 * -2               # -2.0

        assert breakdown.total_points == 24.5

        # Verify individual stat contributions
        assert 'pass_yards' in breakdown.stat_contributions
        assert 'pass_touchdowns' in breakdown.stat_contributions
        assert breakdown.stat_contributions['pass_yards'] == 10.0

    def test_stat_name_consistency_with_database_models(self):
        """Test that scoring engine expects exactly the stat names used in database models."""
        engine = ScoringEngine()

        # These are the exact field names from WeeklyStats model
        model_stat_names = {
            'pass_yards': 275.0,      # NOT 'passing_yards'
            'pass_touchdowns': 2.0,   # NOT 'pass_tds'
            'rush_yards': 45.0,       # NOT 'rushing_yards'
            'rush_touchdowns': 1.0,   # NOT 'rush_tds'
            'rec_yards': 85.0,        # NOT 'receiving_yards'
            'rec_touchdowns': 1.0,    # NOT 'rec_tds'
            'receptions': 6,          # Standard name
            'interceptions': 0.0,     # Standard name
            'fumbles': 0.0            # Standard name
        }

        # Should calculate without errors using exact model field names
        points = engine.calculate_points(model_stat_names)
        assert points > 0

        # Test validation passes for correct field names
        errors = engine.validate_stat_mapping(model_stat_names)
        assert len(errors) == 0

    def test_validate_stat_mapping(self):
        """Test stat mapping validation."""
        engine = ScoringEngine()

        # Valid stats
        valid_stats = {
            'pass_yards': 250.0,
            'rush_yards': 50,
            'receptions': 5
        }

        errors = engine.validate_stat_mapping(valid_stats)
        assert len(errors) == 0

        # Invalid stats (wrong types)
        invalid_stats = {
            'pass_yards': "250 yards",  # String instead of number
            'receptions': [1, 2, 3],    # List instead of number
            'rush_yards': 50.0          # This is valid
        }

        errors = engine.validate_stat_mapping(invalid_stats)
        assert len(errors) == 2
        assert "must be numeric" in errors[0]

    def test_get_default_scoring_rules(self):
        """Test default scoring rule generation."""
        engine = ScoringEngine()

        # PPR rules
        ppr_rules = engine.get_default_scoring('ppr')
        assert ppr_rules.receptions == 1.0
        assert ppr_rules.pass_td == 4
        assert ppr_rules.rush_td == 6

        # Half PPR rules
        half_ppr_rules = engine.get_default_scoring('half_ppr')
        assert half_ppr_rules.receptions == 0.5

        # Standard rules (no PPR)
        standard_rules = engine.get_default_scoring('standard')
        assert standard_rules.receptions == 0.0

        # Unknown type defaults to PPR
        unknown_rules = engine.get_default_scoring('unknown_type')
        assert unknown_rules.receptions == 1.0

    def test_position_specific_scoring_summary(self):
        """Test position-specific scoring summaries."""
        engine = ScoringEngine()

        # QB summary should include passing and rushing
        qb_summary = engine.get_position_scoring_summary('QB')
        expected_qb_keys = ['pass_yards', 'pass_td', 'rush_yards', 'rush_td', 'interceptions', 'fumbles']
        for key in expected_qb_keys:
            assert key in qb_summary

        # RB summary should include rushing and receiving
        rb_summary = engine.get_position_scoring_summary('RB')
        expected_rb_keys = ['rush_yards', 'rush_td', 'rec_yards', 'rec_td', 'receptions', 'fumbles']
        for key in expected_rb_keys:
            assert key in rb_summary

        # WR summary should include receiving and some rushing
        wr_summary = engine.get_position_scoring_summary('WR')
        expected_wr_keys = ['rec_yards', 'rec_td', 'receptions', 'rush_yards', 'rush_td', 'fumbles']
        for key in expected_wr_keys:
            assert key in wr_summary

    def test_multiple_players_scoring(self):
        """Test scoring multiple players efficiently."""
        engine = ScoringEngine()

        players_stats = [
            {
                'pass_yards': 300.0,
                'pass_touchdowns': 2.0,
                'interceptions': 1.0
            },
            {
                'rush_yards': 100.0,
                'rush_touchdowns': 1.0,
                'receptions': 3,
                'rec_yards': 25.0
            },
            {
                'receptions': 7,
                'rec_yards': 90.0,
                'rec_touchdowns': 1.0
            }
        ]

        results = engine.calculate_points_for_multiple_players(players_stats)

        assert len(results) == 3
        assert all(isinstance(points, float) for points in results)
        assert all(points >= 0 for points in results)  # All should have positive scores

    def test_scoring_system_comparison(self):
        """Test comparing scoring across different systems."""
        engine = ScoringEngine()

        wr_stats = {
            'receptions': 8,
            'rec_yards': 80.0,
            'rec_touchdowns': 1.0
        }

        comparison = engine.compare_scoring_systems(wr_stats, ['ppr', 'half_ppr', 'standard'])

        # PPR should score highest due to receptions
        assert comparison['ppr'] > comparison['half_ppr']
        assert comparison['half_ppr'] > comparison['standard']

        # All should have same base points from yards and TDs
        base_points = 80 * 0.1 + 1 * 6  # 14.0
        assert comparison['standard'] == base_points
        assert comparison['half_ppr'] == base_points + 8 * 0.5  # +4.0
        assert comparison['ppr'] == base_points + 8 * 1.0       # +8.0


class TestScoringEngineIntegration:
    """Integration tests for scoring engine."""

    def setup_method(self):
        """Set up for each test."""
        reset_settings()

    def teardown_method(self):
        """Clean up after each test."""
        reset_settings()

    def test_scoring_with_configuration_integration(self):
        """Test scoring engine integration with configuration system."""
        # Mock configuration with custom scoring
        with patch('ffball2025.projections.scoring.get_settings') as mock_settings:
            mock_config = Mock()
            mock_config.league.scoring_rules = ScoringRules(
                pass_yards=0.05,  # 1 point per 20 yards instead of 25
                pass_td=6,        # 6 points instead of 4
                receptions=2.0    # 2 points per reception
            )
            mock_settings.return_value = mock_config

            engine = ScoringEngine()

            qb_stats = {
                'pass_yards': 200.0,
                'pass_touchdowns': 1.0
            }

            points = engine.calculate_points(qb_stats)

            # Expected: 200 * 0.05 + 1 * 6 = 10 + 6 = 16.0
            assert points == 16.0

    def test_end_to_end_stat_flow(self):
        """Test complete stat flow from ingestion naming to scoring."""
        engine = ScoringEngine()

        # Simulate stats coming from ingestion with exact database field names
        ingested_stats = {
            # These match WeeklyStats model field names exactly
            'player_id': 1,
            'season': 2025,
            'week': 1,
            'team': 'KC',
            'pass_att': 32,
            'pass_cmp': 24,
            'pass_yards': 285.0,        # Exact field name
            'pass_touchdowns': 2.0,     # Exact field name
            'interceptions': 1.0,       # Exact field name
            'rush_att': 4,
            'rush_yards': 18.0,         # Exact field name
            'rush_touchdowns': 0.0,     # Exact field name
            'receptions': 0,            # Exact field name
            'rec_yards': 0.0,           # Exact field name
            'rec_touchdowns': 0.0,      # Exact field name
            'fumbles': 0.0              # Exact field name
        }

        # Should score correctly using exact field names
        points = engine.calculate_points(ingested_stats)

        # Expected QB scoring: 285*0.04 + 2*4 + 1*-2 + 18*0.1 = 11.4 + 8 - 2 + 1.8 = 19.2
        assert points == 19.2

    def test_scoring_engine_edge_cases(self):
        """Test edge cases in scoring calculations."""
        engine = ScoringEngine()

        # Empty stats
        empty_stats = {}
        points = engine.calculate_points(empty_stats)
        assert points == 0.0

        # Stats with None values
        none_stats = {
            'pass_yards': None,
            'receptions': 5,
            'rec_yards': 50.0
        }
        points = engine.calculate_points(none_stats)
        # Should only count non-None stats: 5*1.0 + 50*0.1 = 10.0
        assert points == 10.0

        # Very large numbers
        huge_stats = {
            'pass_yards': 1000.0,
            'pass_touchdowns': 10.0
        }
        points = engine.calculate_points(huge_stats)
        assert points == 1000 * 0.04 + 10 * 4  # 40 + 40 = 80.0

        # Negative penalty points
        penalty_stats = {
            'interceptions': 5.0,
            'fumbles': 3.0
        }
        points = engine.calculate_points(penalty_stats)
        assert points == -16.0  # 5*-2 + 3*-2


class TestUtilityFunctions:
    """Test utility functions."""

    def test_quick_calculate_points(self):
        """Test quick calculation utility."""
        stats = {
            'receptions': 5,
            'rec_yards': 60.0,
            'rec_touchdowns': 1.0
        }

        # PPR calculation
        ppr_points = quick_calculate_points(stats, 'ppr')
        expected = 5 * 1.0 + 60 * 0.1 + 1 * 6  # 5 + 6 + 6 = 17.0
        assert ppr_points == expected

        # Standard calculation
        std_points = quick_calculate_points(stats, 'standard')
        expected_std = 60 * 0.1 + 1 * 6  # 6 + 6 = 12.0
        assert std_points == expected_std

    def test_validate_player_stats_utility(self):
        """Test stats validation utility."""
        # Valid stats
        valid_stats = {
            'pass_yards': 250.0,
            'receptions': 5
        }
        assert validate_player_stats(valid_stats) is True

        # Invalid stats
        invalid_stats = {
            'pass_yards': "not_a_number",
            'receptions': 5
        }
        assert validate_player_stats(invalid_stats) is False


class TestScoringEngineStatNameMapping:
    """Specific tests for stat name mapping consistency."""

    def test_all_database_stat_fields_mappable(self):
        """Test that all WeeklyStats fields can be scored."""
        engine = ScoringEngine()

        # All scoring-relevant fields from WeeklyStats model
        all_stat_fields = {
            'pass_yards': 250.0,
            'pass_touchdowns': 2.0,
            'interceptions': 1.0,
            'rush_yards': 50.0,
            'rush_touchdowns': 1.0,
            'receptions': 4,
            'rec_yards': 40.0,
            'rec_touchdowns': 0.0,
            'fumbles': 1.0
        }

        # Should process all fields without errors
        points = engine.calculate_points(all_stat_fields)
        assert points is not None

        breakdown = engine.calculate_points_with_breakdown(all_stat_fields)
        assert breakdown.total_points == points

        # All stat fields should appear in breakdown
        for field in all_stat_fields:
            if all_stat_fields[field] > 0:  # Only non-zero stats appear
                assert field in breakdown.stat_contributions

    def test_incorrect_stat_names_ignored(self):
        """Test that incorrect stat names are ignored gracefully."""
        engine = ScoringEngine()

        stats_with_wrong_names = {
            'passing_yards': 250.0,      # Wrong name (should be pass_yards)
            'receiving_yards': 80.0,     # Wrong name (should be rec_yards)
            'rushing_yards': 100.0,      # Wrong name (should be rush_yards)
            'pass_yards': 300.0,         # Correct name
            'rec_yards': 90.0            # Correct name
        }

        points = engine.calculate_points(stats_with_wrong_names)

        # Should only score the correctly named stats
        expected = 300 * 0.04 + 90 * 0.1  # 12 + 9 = 21.0
        assert points == expected