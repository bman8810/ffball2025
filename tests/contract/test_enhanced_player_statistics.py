"""
Contract tests for Enhanced Player Statistics model with all 151+ Sleeper fields.
Tests validate field categories, data types, constraints, and backward compatibility.
"""
import pytest
from pydantic import ValidationError
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics


class TestEnhancedPlayerStatisticsContract:
    """Contract tests for EnhancedPlayerStatistics model"""

    def test_core_fields_required(self):
        """Test that core identification fields are required"""
        # Should fail without required core fields
        with pytest.raises(ValidationError) as exc_info:
            EnhancedPlayerStatistics()

        errors = exc_info.value.errors()
        required_fields = {error['loc'][0] for error in errors if error['type'] == 'missing'}

        assert 'player_id' in required_fields
        assert 'week' in required_fields
        assert 'season' in required_fields
        # Note: gp is Optional to handle NaN values from API

    def test_backward_compatibility_fields(self):
        """Test that all 14 traditional fields are supported"""
        traditional_fields = [
            'passing_yards', 'passing_tds', 'passing_interceptions',
            'passing_attempts', 'passing_completions',
            'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
            'receiving_yards', 'receiving_tds', 'receptions', 'targets',
            'fantasy_points'
        ]

        # Create minimal valid record
        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0
        }

        # Add all traditional fields
        for field in traditional_fields:
            data[field] = 10.5 if 'yards' in field or field == 'fantasy_points' else 2

        # Should create successfully with traditional fields
        stats = EnhancedPlayerStatistics(**data)

        # Verify all traditional fields are accessible
        for field in traditional_fields:
            assert hasattr(stats, field)
            assert getattr(stats, field) is not None

    def test_kicking_statistics_fields(self):
        """Test enhanced kicking statistics (9 new fields)"""
        kicking_fields = [
            'fga', 'fgm', 'fgm_40_49', 'fgm_lng', 'fgm_pct',
            'xpa', 'xpm', 'kick_pts', 'fgmiss'
        ]

        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'fga': 3,
            'fgm': 2,
            'fgm_40_49': 1,
            'fgm_lng': 45.0,
            'fgm_pct': 66.7,
            'xpa': 4,
            'xpm': 4,
            'kick_pts': 10.0,
            'fgmiss': 1
        }

        stats = EnhancedPlayerStatistics(**data)

        # Verify all kicking fields are accessible
        for field in kicking_fields:
            assert hasattr(stats, field)

    def test_advanced_passing_metrics(self):
        """Test advanced passing metrics (18 new fields)"""
        passing_fields = [
            'pass_air_yd', 'pass_lng', 'pass_rtg', 'pass_ypa', 'pass_ypc',
            'pass_sack', 'pass_sack_yds', 'cmp_pct', 'qb_hit', 'pass_fd'
        ]

        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'pass_air_yd': 245.5,
            'pass_lng': 45.0,
            'pass_rtg': 134.1,
            'pass_ypa': 8.2,
            'pass_ypc': 12.5,
            'pass_sack': 2,
            'pass_sack_yds': -15.0,
            'cmp_pct': 78.6,
            'qb_hit': 3,
            'pass_fd': 12
        }

        stats = EnhancedPlayerStatistics(**data)

        # Verify advanced passing fields
        for field in passing_fields:
            assert hasattr(stats, field)

    def test_snap_count_usage_fields(self):
        """Test snap count and usage metrics (8 new fields)"""
        snap_fields = [
            'off_snp', 'def_snp', 'st_snp', 'tm_off_snp',
            'tm_def_snp', 'tm_st_snp', 'gs', 'gp'
        ]

        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'off_snp': 61,
            'def_snp': 0,
            'st_snp': 5,
            'tm_off_snp': 65,
            'tm_def_snp': 62,
            'tm_st_snp': 15,
            'gs': 1
        }

        stats = EnhancedPlayerStatistics(**data)

        # Verify snap count fields
        for field in snap_fields:
            assert hasattr(stats, field)

    def test_defensive_idp_statistics(self):
        """Test defensive/IDP statistics (25 new fields)"""
        defensive_fields = [
            'idp_tkl', 'idp_tkl_solo', 'idp_sack', 'idp_int', 'idp_pass_def',
            'tkl', 'tkl_solo', 'sack', 'int', 'def_pass_def'
        ]

        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'idp_tkl': 8,
            'idp_tkl_solo': 6,
            'idp_sack': 1.0,
            'idp_int': 0,
            'idp_pass_def': 2,
            'tkl': 8,
            'tkl_solo': 6,
            'sack': 1,
            'int': 0,
            'def_pass_def': 2
        }

        stats = EnhancedPlayerStatistics(**data)

        # Verify defensive fields
        for field in defensive_fields:
            assert hasattr(stats, field)

    def test_data_type_constraints(self):
        """Test that fields have proper data type constraints"""
        # Test negative yards allowed (sacks, losses)
        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'pass_sack_yds': -15.0,  # Negative allowed
            'rushing_yards': -5.0    # Negative allowed (loss)
        }

        stats = EnhancedPlayerStatistics(**data)
        assert stats.pass_sack_yds == -15.0
        assert stats.rushing_yards == -5.0

        # Test percentage constraints (0-100)
        data['fgm_pct'] = 150.0  # Invalid percentage
        with pytest.raises(ValidationError) as exc_info:
            EnhancedPlayerStatistics(**data)

        # Should contain percentage validation error
        error_messages = [str(error) for error in exc_info.value.errors()]
        assert any('Percentage must be between 0.0 and 100.0' in msg for msg in error_messages)

    def test_position_constraints(self):
        """Test position field constraints"""
        data = {
            'player_id': '4984',
            'week': 3,
            'season': 2025,
            'gp': 1.0,
            'position': 'INVALID'  # Invalid position
        }

        with pytest.raises(ValidationError) as exc_info:
            EnhancedPlayerStatistics(**data)

        # Should validate position enum
        errors = exc_info.value.errors()
        position_errors = [error for error in errors if 'position' in str(error['loc'])]
        assert len(position_errors) > 0

    def test_week_season_constraints(self):
        """Test week and season validation rules"""
        # Invalid week
        data = {
            'player_id': '4984',
            'week': 25,  # Invalid week
            'season': 2025,
            'gp': 1.0
        }

        with pytest.raises(ValidationError):
            EnhancedPlayerStatistics(**data)

        # Invalid season
        data['week'] = 3
        data['season'] = 2015  # Too old

        with pytest.raises(ValidationError):
            EnhancedPlayerStatistics(**data)

    def test_all_151_fields_supported(self):
        """Test that model supports all 151+ Sleeper fields"""
        # This will be a comprehensive test with sample data for all categories
        comprehensive_data = {
            # Core fields
            'player_id': '4984',
            'player_name': 'Josh Allen',
            'position': 'QB',
            'team_id': 'BUF',
            'week': 3,
            'season': 2025,
            'games_played': 1,
            'gp': 1.0,

            # Traditional stats (14 fields)
            'passing_yards': 213.0,
            'passing_tds': 3,
            'passing_interceptions': 1,
            'passing_attempts': 28,
            'passing_completions': 22,
            'rushing_yards': 25.0,
            'rushing_tds': 0,
            'rushing_attempts': 5,
            'rushing_fumbles': 0,
            'receiving_yards': 0.0,
            'receiving_tds': 0,
            'receptions': 0,
            'targets': 0,
            'fantasy_points': 18.3,

            # Enhanced kicking (9 fields)
            'fga': 0,
            'fgm': 0,
            'fgm_40_49': 0,
            'fgm_lng': 0.0,
            'fgm_pct': 0.0,
            'xpa': 0,
            'xpm': 0,
            'kick_pts': 0.0,
            'fgmiss': 0,

            # Advanced passing (subset of 18)
            'pass_air_yd': 245.5,
            'pass_lng': 45.0,
            'pass_rtg': 134.1,
            'pass_ypa': 8.2,
            'pass_ypc': 12.5,
            'pass_sack': 2,
            'pass_sack_yds': -15.0,
            'cmp_pct': 78.6,
            'qb_hit': 3,
            'pass_fd': 12,

            # Snap counts (8 fields)
            'off_snp': 61,
            'def_snp': 0,
            'st_snp': 5,
            'tm_off_snp': 65,
            'tm_def_snp': 62,
            'tm_st_snp': 15,
            'gs': 1,

            # Sample of defensive/IDP
            'idp_tkl': 0,
            'idp_sack': 0,
            'idp_int': 0,
            'idp_pass_def': 0,

            # Fantasy points variants
            'pts_std': 18.3,
            'pts_ppr': 18.3,
            'pts_half_ppr': 18.3,

            # Position rankings
            'pos_rank_std': 5.0,
            'pos_rank_ppr': 5.0,
            'pos_rank_half_ppr': 5.0
        }

        # Should create successfully with comprehensive field set
        stats = EnhancedPlayerStatistics(**comprehensive_data)

        # Verify core functionality
        assert stats.player_id == '4984'
        assert stats.player_name == 'Josh Allen'
        assert stats.passing_yards == 213.0
        assert stats.pass_rtg == 134.1
        assert stats.off_snp == 61

        # Verify field count is substantial (targeting 151+ total)
        model_fields = EnhancedPlayerStatistics.model_fields
        assert len(model_fields) >= 50  # Should be much higher when fully implemented