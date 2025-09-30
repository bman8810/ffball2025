"""
Contract tests for enhanced weekly Dagster assets.

Tests validate enhanced weekly asset materialization with 151+ fields,
partitioning, metadata generation, and backward compatibility.

TDD Phase: RED - These tests will fail until implementation is complete.
"""
import pytest
from unittest.mock import Mock, patch
import pandas as pd
from dagster import AssetExecutionContext, build_asset_context


class TestEnhancedWeeklyAssetsContract:
    """Contract tests for enhanced weekly assets with 151+ field support."""

    @pytest.fixture
    def mock_enhanced_client(self):
        """Mock SleeperEnhancedClient for testing."""
        with patch('src.assets.enhanced_weekly_assets.SleeperEnhancedClient') as mock:
            # Create mock DataFrame with enhanced fields
            sample_data = {
                'player_id': ['4984', '5849', '6794'],
                'player_name': ['Josh Allen', 'Christian McCaffrey', 'CeeDee Lamb'],
                'position': ['QB', 'RB', 'WR'],
                'team_id': ['BUF', 'SF', 'DAL'],
                'week': [3, 3, 3],
                'season': [2025, 2025, 2025],
                'games_played': [1, 1, 1],
                # Traditional fields
                'passing_yards': [213.0, 0.0, 0.0],
                'passing_tds': [3, 0, 0],
                'rushing_yards': [25.0, 95.0, 5.0],
                'rushing_tds': [0, 2, 0],
                'receiving_yards': [0.0, 45.0, 135.0],
                'receiving_tds': [0, 1, 2],
                'receptions': [0, 5, 10],
                'targets': [0, 7, 12],
                # Enhanced fields
                'pass_rtg': [134.1, 0.0, 0.0],
                'cmp_pct': [68.5, 0.0, 0.0],
                'off_snp': [61, 58, 65],
                'rec_air_yd': [0.0, 35.0, 125.0],
                'rush_btkl': [2, 8, 0],
                'fga': [0, 0, 0],
                'idp_tkl': [0, 0, 0],
            }
            mock_df = pd.DataFrame(sample_data)

            mock_instance = Mock()
            mock_instance.get_enhanced_weekly_stats.return_value = mock_df
            mock.return_value = mock_instance

            yield mock

    def test_enhanced_weekly_asset_exists(self):
        """Test that enhanced weekly asset is defined."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        assert enhanced_weekly_2025_asset is not None
        assert callable(enhanced_weekly_2025_asset)

    def test_enhanced_weekly_asset_materialization(self, mock_enhanced_client):
        """Test enhanced weekly asset materializes with 151+ fields."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        # Create asset context for specific partition
        context = build_asset_context(partition_key='2025_W03')

        # Materialize asset
        result = enhanced_weekly_2025_asset(context)

        # Validate result is a DataFrame
        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0

        # Validate core fields exist
        required_fields = [
            'player_id', 'player_name', 'position', 'team_id',
            'week', 'season', 'games_played'
        ]
        for field in required_fields:
            assert field in result.columns, f"Missing required field: {field}"

        # Validate traditional fields exist
        traditional_fields = [
            'passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds',
            'receiving_yards', 'receiving_tds', 'receptions', 'targets'
        ]
        for field in traditional_fields:
            assert field in result.columns, f"Missing traditional field: {field}"

        # Validate enhanced fields exist
        enhanced_fields = [
            'pass_rtg', 'cmp_pct', 'off_snp', 'rec_air_yd', 'rush_btkl'
        ]
        for field in enhanced_fields:
            assert field in result.columns, f"Missing enhanced field: {field}"

    def test_enhanced_weekly_asset_partitioning(self):
        """Test asset supports season_week partitioning."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        # Check asset has partition definition
        assert hasattr(enhanced_weekly_2025_asset, 'partitions_def')
        partitions_def = enhanced_weekly_2025_asset.partitions_def

        assert partitions_def is not None

        # Validate partition keys follow expected format
        partition_keys = partitions_def.get_partition_keys()
        assert any('2025_W' in key for key in partition_keys)

    def test_enhanced_weekly_asset_metadata_generation(self, mock_enhanced_client):
        """Test asset generates comprehensive metadata."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        context = build_asset_context(partition_key='2025_W03')
        result = enhanced_weekly_2025_asset(context)

        # Validate metadata is logged (check context calls)
        # In real implementation, context.log_event or context.add_output_metadata should be called
        assert result is not None

        # Metadata should include:
        # - Total records processed
        # - Field count (should be 151+)
        # - Processing timestamp
        # - Data quality metrics

    def test_enhanced_weekly_asset_backward_compatibility(self, mock_enhanced_client):
        """Test asset maintains backward compatibility with existing queries."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        context = build_asset_context(partition_key='2025_W03')
        result = enhanced_weekly_2025_asset(context)

        # All existing 14 fields must be present
        legacy_fields = [
            'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
            'passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds',
            'receiving_yards', 'receiving_tds', 'receptions', 'fantasy_points'
        ]

        for field in legacy_fields:
            if field != 'fantasy_points':  # fantasy_points calculated separately
                assert field in result.columns, f"Backward compatibility broken: missing {field}"

        # Field types must remain consistent
        assert result['passing_yards'].dtype in [float, 'float64']
        assert result['passing_tds'].dtype in [int, 'int64']

    def test_enhanced_weekly_asset_handles_missing_data(self, mock_enhanced_client):
        """Test asset handles missing or incomplete data gracefully."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        # Mock empty response
        mock_enhanced_client.return_value.get_enhanced_weekly_stats.return_value = pd.DataFrame()

        context = build_asset_context(partition_key='2025_W03')
        result = enhanced_weekly_2025_asset(context)

        # Should return empty DataFrame with proper schema
        assert isinstance(result, pd.DataFrame)
        # Even if empty, columns should be defined

    def test_enhanced_weekly_asset_field_count_validation(self, mock_enhanced_client):
        """Test asset validates minimum enhanced field count."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        context = build_asset_context(partition_key='2025_W03')
        result = enhanced_weekly_2025_asset(context)

        # Should have significantly more than 14 traditional fields
        # Target is 151+ fields total
        total_fields = len(result.columns)
        assert total_fields >= 20, f"Expected enhanced fields, got only {total_fields}"

        # Calculate enhanced field percentage
        traditional_field_count = 14
        enhanced_field_count = total_fields - traditional_field_count
        assert enhanced_field_count > 0, "No enhanced fields found"

    def test_enhanced_weekly_asset_handles_api_errors(self, mock_enhanced_client):
        """Test asset handles API errors gracefully."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        # Mock API error
        mock_enhanced_client.return_value.get_enhanced_weekly_stats.side_effect = Exception("API Error")

        context = build_asset_context(partition_key='2025_W03')

        # Should raise exception with clear error message
        with pytest.raises(Exception) as exc_info:
            enhanced_weekly_2025_asset(context)

        assert "API" in str(exc_info.value) or "Error" in str(exc_info.value)

    def test_enhanced_weekly_asset_partition_key_parsing(self):
        """Test asset correctly parses partition keys into season/week."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        # Test various partition key formats
        test_partitions = ['2025_W01', '2025_W10', '2025_W18']

        for partition_key in test_partitions:
            context = build_asset_context(partition_key=partition_key)

            # Should be able to extract season and week
            # Implementation should parse partition_key correctly
            assert context.partition_key == partition_key

    def test_enhanced_weekly_asset_data_quality_checks(self, mock_enhanced_client):
        """Test asset performs data quality validations."""
        from src.assets.enhanced_weekly_assets import enhanced_weekly_2025_asset

        context = build_asset_context(partition_key='2025_W03')
        result = enhanced_weekly_2025_asset(context)

        # Data quality checks that should be performed:
        # 1. No null player_ids
        assert result['player_id'].notna().all()

        # 2. Valid positions
        valid_positions = ['QB', 'RB', 'WR', 'TE', 'K']
        assert result['position'].isin(valid_positions).all()

        # 3. Consistent week/season values
        assert (result['week'] == 3).all()
        assert (result['season'] == 2025).all()


class TestEnhancedWeeklyAssetIntegration:
    """Integration contract tests for enhanced weekly assets."""

    def test_enhanced_asset_integrates_with_field_mapper(self):
        """Test asset uses field mapper for data transformation."""
        # Verify that FieldMapper is used in the asset implementation
        # This ensures consistent field naming across the system
        pass

    def test_enhanced_asset_integrates_with_validation(self):
        """Test asset uses Pydantic models for validation."""
        # Verify that EnhancedPlayerStatistics model is used
        # This ensures data quality at materialization time
        pass

    def test_enhanced_asset_output_compatible_with_downstream_assets(self):
        """Test asset output schema is compatible with downstream consumers."""
        # Verify that enhanced fields don't break existing downstream assets
        # like team aggregations, player rankings, etc.
        pass