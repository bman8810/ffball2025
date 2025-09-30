"""
Contract tests for field mapping between traditional and enhanced fields.
Tests validate mapping accuracy, backward compatibility, and field categorization.
"""
import pytest
from src.lib.field_mapper import (
    FieldMapper,
    get_all_sleeper_fields,
    map_traditional_to_enhanced,
    map_enhanced_to_traditional,
    get_field_categories
)


class TestFieldMapperContract:
    """Contract tests for field mapping utilities"""

    def test_traditional_field_mapping_complete(self):
        """Test that all 14 traditional fields have enhanced mappings"""
        traditional_fields = [
            'passing_yards', 'passing_tds', 'passing_interceptions',
            'passing_attempts', 'passing_completions',
            'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
            'receiving_yards', 'receiving_tds', 'receptions', 'targets',
            'fantasy_points'
        ]

        # Each traditional field should map to an enhanced field
        for field in traditional_fields:
            enhanced_field = map_traditional_to_enhanced(field)
            assert enhanced_field is not None, f"No mapping found for traditional field: {field}"
            assert isinstance(enhanced_field, str), f"Mapping should return string for {field}"

    def test_enhanced_field_categories(self):
        """Test that enhanced fields are properly categorized"""
        expected_categories = [
            'core', 'traditional', 'kicking', 'passing', 'rushing',
            'receiving', 'defensive', 'special_teams', 'efficiency',
            'situational', 'snap_counts'
        ]

        categories = get_field_categories()

        # All expected categories should exist
        for category in expected_categories:
            assert category in categories, f"Missing field category: {category}"
            assert len(categories[category]) > 0, f"Category {category} should not be empty"

    def test_sleeper_fields_comprehensive(self):
        """Test that Sleeper field list is comprehensive (151+ fields)"""
        sleeper_fields = get_all_sleeper_fields()

        # Should have 151+ fields total
        assert len(sleeper_fields) >= 151, f"Expected 151+ fields, got {len(sleeper_fields)}"

        # Core Sleeper fields should be present
        core_sleeper_fields = [
            'player_id', 'gp', 'pass_yd', 'pass_td', 'pass_int', 'pass_att', 'pass_cmp',
            'rush_yd', 'rush_td', 'rush_att', 'rec_yd', 'rec_td', 'rec', 'rec_tgt'
        ]

        for field in core_sleeper_fields:
            assert field in sleeper_fields, f"Missing core Sleeper field: {field}"

    def test_kicking_field_mapping(self):
        """Test that kicking fields are properly mapped"""
        kicking_categories = get_field_categories()['kicking']

        # Expected kicking fields
        expected_kicking = [
            'fga', 'fgm', 'fgm_40_49', 'fgm_lng', 'fgm_pct',
            'xpa', 'xpm', 'kick_pts', 'fgmiss'
        ]

        for field in expected_kicking:
            assert field in kicking_categories, f"Missing kicking field: {field}"

    def test_advanced_passing_mapping(self):
        """Test that advanced passing metrics are properly mapped"""
        passing_categories = get_field_categories()['passing']

        # Expected advanced passing fields
        expected_passing = [
            'pass_air_yd', 'pass_lng', 'pass_rtg', 'pass_ypa', 'pass_ypc',
            'pass_sack', 'pass_sack_yds', 'cmp_pct', 'qb_hit'
        ]

        for field in expected_passing:
            assert field in passing_categories, f"Missing advanced passing field: {field}"

    def test_snap_count_mapping(self):
        """Test that snap count fields are properly mapped"""
        snap_categories = get_field_categories()['snap_counts']

        # Expected snap count fields
        expected_snaps = ['off_snp', 'def_snp', 'st_snp']

        for field in expected_snaps:
            assert field in snap_categories, f"Missing snap count field: {field}"

    def test_backward_compatibility_mapping(self):
        """Test that enhanced fields can map back to traditional"""
        # Traditional -> Enhanced -> Traditional should be consistent
        traditional_fields = [
            'passing_yards', 'rushing_yards', 'receiving_yards',
            'passing_tds', 'rushing_tds', 'receiving_tds'
        ]

        for traditional_field in traditional_fields:
            enhanced_field = map_traditional_to_enhanced(traditional_field)
            mapped_back = map_enhanced_to_traditional(enhanced_field)

            assert mapped_back == traditional_field, \
                f"Mapping inconsistency: {traditional_field} -> {enhanced_field} -> {mapped_back}"

    def test_field_mapper_instance_functionality(self):
        """Test FieldMapper class provides mapping functionality"""
        mapper = FieldMapper()

        # Should provide mapping methods
        assert hasattr(mapper, 'get_enhanced_field'), "FieldMapper missing get_enhanced_field method"
        assert hasattr(mapper, 'get_traditional_field'), "FieldMapper missing get_traditional_field method"
        assert hasattr(mapper, 'get_field_category'), "FieldMapper missing get_field_category method"

        # Test specific mappings
        passing_yards_enhanced = mapper.get_enhanced_field('passing_yards')
        assert passing_yards_enhanced is not None, "Should map passing_yards to enhanced field"

        # Test category lookup
        category = mapper.get_field_category('pass_rtg')
        assert category == 'passing', f"pass_rtg should be in passing category, got {category}"

    def test_data_sample_transformation(self):
        """Test that field mapper can transform data samples"""
        # Sample traditional data
        traditional_data = {
            'passing_yards': 213.0,
            'passing_tds': 3,
            'rushing_yards': 25.0,
            'receiving_yards': 0.0,
            'fantasy_points': 18.3
        }

        mapper = FieldMapper()
        enhanced_data = mapper.transform_to_enhanced(traditional_data)

        # Should transform to Sleeper field names
        assert 'pass_yd' in enhanced_data, "Should transform passing_yards to pass_yd"
        assert 'pass_td' in enhanced_data, "Should transform passing_tds to pass_td"
        assert 'rush_yd' in enhanced_data, "Should transform rushing_yards to rush_yd"
        assert enhanced_data['pass_yd'] == 213.0, "Should preserve values during transformation"

    def test_field_validation_rules(self):
        """Test that field mapper provides validation rules"""
        mapper = FieldMapper()

        # Should provide validation info for fields
        validation_rule = mapper.get_validation_rule('fgm_pct')
        assert validation_rule is not None, "Should provide validation rule for percentage fields"

        # Should identify field data types
        data_type = mapper.get_field_data_type('pass_yd')
        assert data_type == 'float', f"pass_yd should be float type, got {data_type}"

        data_type = mapper.get_field_data_type('pass_td')
        assert data_type == 'int', f"pass_td should be int type, got {data_type}"

    def test_comprehensive_field_coverage(self):
        """Test that mapper covers all model fields"""
        # Import the model to get all its fields
        from src.models.enhanced_player_statistics import EnhancedPlayerStatistics

        model_fields = EnhancedPlayerStatistics.model_fields
        sleeper_fields = get_all_sleeper_fields()

        # Most model fields should be in Sleeper field list (excluding computed/meta fields)
        core_model_fields = [
            field for field in model_fields.keys()
            if not field.startswith('_') and field not in ['player_name', 'position', 'team_id']
        ]

        coverage_count = sum(1 for field in core_model_fields if field in sleeper_fields)
        coverage_ratio = coverage_count / len(core_model_fields)

        assert coverage_ratio >= 0.8, \
            f"Field coverage too low: {coverage_ratio:.2f} ({coverage_count}/{len(core_model_fields)})"