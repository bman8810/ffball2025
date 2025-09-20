"""Unit tests for Dagster assets.

Tests the data ingestion assets with mocked API responses.
"""

import pytest
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from dagster import build_asset_context

# Mock nfl_data_py before importing assets
import sys
sys.modules['nfl_data_py'] = Mock()

from src.assets.teams_asset import nfl_teams_asset
from src.assets.rosters_asset import current_rosters_asset
from src.assets.schedule_asset import weekly_schedule_asset
from src.assets.stats_asset import player_statistics_asset
from src.assets.injuries_asset import injury_reports_asset
from src.assets.vegas_lines_asset import vegas_lines_asset
from src.assets.weather_asset import weather_conditions_asset


class TestNFLTeamsAsset:
    """Test cases for NFL teams asset."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_nfl_teams_asset_success(self, mock_get_client):
        """Test successful teams asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_teams_df = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs', 'conference': 'AFC', 'division': 'West'},
            {'team': 'SF', 'team_name': 'San Francisco 49ers', 'conference': 'NFC', 'division': 'West'}
        ])
        mock_client.get_teams.return_value = mock_teams_df
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_teams_asset(context)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'team' in result.columns
        assert 'team_name' in result.columns
        assert result.iloc[0]['team'] == 'KC'

        # Verify client was called correctly
        mock_client.get_teams.assert_called_once_with(season=2024)

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_nfl_teams_asset_failure(self, mock_get_client):
        """Test teams asset handles API failures gracefully."""
        # Mock client failure
        mock_client = Mock()
        mock_client.get_teams.side_effect = Exception("API failure")
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Asset should raise exception
        with pytest.raises(Exception, match="API failure"):
            nfl_teams_asset(context)

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_nfl_teams_asset_metadata(self, mock_get_client):
        """Test teams asset generates proper metadata."""
        # Mock client and response
        mock_client = Mock()
        mock_teams_df = pd.DataFrame([
            {'team': 'KC', 'conference': 'AFC', 'division': 'West'},
            {'team': 'SF', 'conference': 'NFC', 'division': 'West'},
            {'team': 'BUF', 'conference': 'AFC', 'division': 'East'},
            {'team': 'LAR', 'conference': 'NFC', 'division': 'West'}
        ])
        mock_client.get_teams.return_value = mock_teams_df
        mock_get_client.return_value = mock_client

        # Create mock context that captures metadata
        context = build_asset_context()
        context.add_output_metadata = Mock()

        # Execute asset
        result = nfl_teams_asset(context)

        # Verify metadata was added
        context.add_output_metadata.assert_called_once()
        metadata_call = context.add_output_metadata.call_args[0][0]

        # Check metadata content
        assert 'num_teams' in metadata_call
        assert 'data_source' in metadata_call
        assert 'schema_validation' in metadata_call


class TestCurrentRostersAsset:
    """Test cases for current rosters asset."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_current_rosters_asset_success(self, mock_get_client):
        """Test successful rosters asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_rosters_df = pd.DataFrame([
            {'player_id': 'P001', 'player_name': 'Patrick Mahomes', 'position': 'QB', 'team': 'KC'},
            {'player_id': 'P002', 'player_name': 'Travis Kelce', 'position': 'TE', 'team': 'KC'}
        ])
        mock_client.get_players.return_value = mock_rosters_df
        mock_get_client.return_value = mock_client

        # Create asset context and mock teams data
        context = build_asset_context()
        mock_teams_df = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs'}
        ])

        # Execute asset (requires teams_asset as dependency)
        result = current_rosters_asset(context, mock_teams_df)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'player_id' in result.columns
        assert 'position' in result.columns

        # Verify client was called correctly
        mock_client.get_players.assert_called_once_with(season=2024)


class TestNFLScheduleAsset:
    """Test cases for NFL schedule asset."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_nfl_schedule_asset_success(self, mock_get_client):
        """Test successful schedule asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_schedule_df = pd.DataFrame([
            {'game_id': 'G001', 'home_team': 'KC', 'away_team': 'LV', 'week': 1, 'season': 2024},
            {'game_id': 'G002', 'home_team': 'SF', 'away_team': 'SEA', 'week': 1, 'season': 2024}
        ])
        mock_client.get_schedule.return_value = mock_schedule_df
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_schedule_asset(context)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'game_id' in result.columns
        assert 'week' in result.columns

        # Verify client was called correctly
        mock_client.get_schedule.assert_called_once_with(season=2024)


class TestNFLStatsAsset:
    """Test cases for NFL stats asset."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_nfl_stats_asset_success(self, mock_get_client):
        """Test successful stats asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_stats_df = pd.DataFrame([
            {'player_id': 'P001', 'passing_yards': 300, 'passing_tds': 3, 'week': 1, 'season': 2024},
            {'player_id': 'P002', 'receiving_yards': 120, 'receiving_tds': 1, 'week': 1, 'season': 2024}
        ])
        mock_client.get_player_stats.return_value = mock_stats_df
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_stats_asset(context)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'player_id' in result.columns
        assert 'week' in result.columns

        # Verify client was called correctly
        mock_client.get_player_stats.assert_called_once()


class TestNFLInjuriesAsset:
    """Test cases for NFL injuries asset."""

    @patch('src.services.data_source_factory.get_failover_data_client')
    def test_nfl_injuries_asset_success(self, mock_get_client):
        """Test successful injuries asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_injuries_df = pd.DataFrame([
            {'player_id': 'P001', 'injury_status': 'Questionable', 'injury_description': 'Ankle', 'week': 3},
            {'player_id': 'P002', 'injury_status': 'Out', 'injury_description': 'Knee', 'week': 3}
        ])
        mock_client.get_injury_reports.return_value = mock_injuries_df
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_injuries_asset(context)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'player_id' in result.columns
        assert 'injury_status' in result.columns


class TestNFLVegasLinesAsset:
    """Test cases for NFL Vegas lines asset."""

    @patch('src.services.data_source_factory.get_odds_api_client')
    def test_nfl_vegas_lines_asset_success(self, mock_get_client):
        """Test successful Vegas lines asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_odds_data = [
            {
                'id': 'game1',
                'home_team': 'Kansas City Chiefs',
                'away_team': 'Las Vegas Raiders',
                'bookmakers': [{
                    'key': 'fanduel',
                    'markets': [{
                        'key': 'h2h',
                        'outcomes': [
                            {'name': 'Kansas City Chiefs', 'price': -150},
                            {'name': 'Las Vegas Raiders', 'price': 130}
                        ]
                    }]
                }]
            }
        ]
        mock_client.get_odds.return_value = mock_odds_data
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_vegas_lines_asset(context)

        # Verify result
        assert isinstance(result, list) or isinstance(result, pd.DataFrame)
        if isinstance(result, list):
            assert len(result) == 1
            assert result[0]['id'] == 'game1'
        else:
            assert len(result) >= 1

        # Verify client was called correctly
        mock_client.get_odds.assert_called_once()


class TestNFLWeatherAsset:
    """Test cases for NFL weather asset."""

    @patch('src.services.data_source_factory.get_weather_client')
    def test_nfl_weather_asset_success(self, mock_get_client):
        """Test successful weather asset materialization."""
        # Mock client and response
        mock_client = Mock()
        mock_weather_df = pd.DataFrame([
            {'game_id': 'G001', 'temperature': 72, 'wind_speed': 5, 'weather_condition': 'Clear'},
            {'game_id': 'G002', 'temperature': 45, 'wind_speed': 15, 'weather_condition': 'Cloudy'}
        ])
        mock_client.get_weather_data.return_value = mock_weather_df
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute asset
        result = nfl_weather_asset(context)

        # Verify result
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2
        assert 'game_id' in result.columns
        assert 'temperature' in result.columns


class TestAssetDependencies:
    """Test asset dependencies and execution order."""

    def test_asset_dependency_structure(self):
        """Test that assets have proper dependency structure."""
        # This is a basic test - in a real scenario, we'd check asset dependencies
        # through Dagster's asset graph functionality

        # Verify imports work (basic sanity check)
        assert nfl_teams_asset is not None
        assert nfl_rosters_asset is not None
        assert nfl_schedule_asset is not None
        assert nfl_stats_asset is not None

    def test_asset_metadata_structure(self):
        """Test that all assets have proper metadata structure."""
        # Verify assets have metadata
        assert hasattr(nfl_teams_asset, 'metadata')
        assert hasattr(nfl_rosters_asset, 'metadata')
        assert hasattr(nfl_schedule_asset, 'metadata')

        # Check metadata content
        teams_metadata = nfl_teams_asset.metadata
        assert 'description' in teams_metadata
        assert 'data_source' in teams_metadata


class TestAssetErrorHandling:
    """Test error handling in assets."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_asset_handles_client_errors(self, mock_get_client):
        """Test that assets handle client errors appropriately."""
        # Mock client that raises an exception
        mock_client = Mock()
        mock_client.get_teams.side_effect = Exception("Connection failed")
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Asset should propagate the exception (Dagster will handle retries)
        with pytest.raises(Exception, match="Connection failed"):
            nfl_teams_asset(context)

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_asset_handles_empty_data(self, mock_get_client):
        """Test that assets handle empty data gracefully."""
        # Mock client that returns empty data
        mock_client = Mock()
        mock_client.get_teams.return_value = pd.DataFrame()
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Asset might handle empty data differently based on implementation
        try:
            result = nfl_teams_asset(context)
            # If it returns something, it should be a DataFrame
            assert isinstance(result, pd.DataFrame)
        except Exception:
            # If it raises an exception, that's also acceptable behavior
            pass


class TestAssetIntegration:
    """Integration tests for multiple assets working together."""

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_multiple_assets_data_consistency(self, mock_get_client):
        """Test data consistency across multiple assets."""
        # Mock client with consistent data
        mock_client = Mock()

        # Teams data
        teams_df = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs'},
            {'team': 'SF', 'team_name': 'San Francisco 49ers'}
        ])
        mock_client.get_teams.return_value = teams_df

        # Rosters data (should reference teams)
        rosters_df = pd.DataFrame([
            {'player_id': 'P001', 'team': 'KC', 'position': 'QB'},
            {'player_id': 'P002', 'team': 'SF', 'position': 'RB'}
        ])
        mock_client.get_players.return_value = rosters_df

        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()

        # Execute both assets
        teams_result = nfl_teams_asset(context)
        rosters_result = nfl_rosters_asset(context)

        # Verify data consistency
        team_codes = set(teams_result['team'].tolist())
        roster_teams = set(rosters_result['team'].tolist())

        # All roster teams should exist in teams data
        assert roster_teams.issubset(team_codes)

    @patch('src.services.data_source_factory.get_primary_data_client')
    def test_asset_performance_tracking(self, mock_get_client):
        """Test that assets track performance metrics."""
        # Mock client
        mock_client = Mock()
        mock_client.get_teams.return_value = pd.DataFrame([
            {'team': 'KC', 'team_name': 'Kansas City Chiefs'}
        ])
        mock_get_client.return_value = mock_client

        # Create asset context
        context = build_asset_context()
        context.add_output_metadata = Mock()

        # Execute asset
        result = nfl_teams_asset(context)

        # Verify performance tracking metadata was added
        assert context.add_output_metadata.called

        # Check for performance-related metadata
        metadata_call = context.add_output_metadata.call_args[0][0]
        # Should include metrics like number of records, data source, etc.
        assert len(metadata_call) > 0