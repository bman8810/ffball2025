"""Contract tests for players API endpoint.

These tests validate that the players endpoint returns the expected Player data model
as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.players import get_players, get_player_by_id  # Will fail - not implemented yet
from src.models.player import Player, PlayerSchema  # Will fail - not implemented yet


class TestPlayersEndpointContract:
    """Test suite for GET /players endpoint contract compliance."""

    def test_players_endpoint_returns_active_players(self):
        """Test that players endpoint returns appropriate number of active NFL players."""
        response = get_players(season=2024)

        # Should return between 1500-2000 active players
        assert 1500 <= len(response) <= 2500, f"Expected 1500-2500 players, got {len(response)}"

        # Response should be a list
        assert isinstance(response, list), "Players response must be a list"

    def test_player_model_structure(self):
        """Test that each player has the required fields from our data model."""
        players = get_players(season=2024, limit=10)  # Limit for faster testing

        # Required fields based on Player model in data-model.md
        required_fields = {
            'player_id',
            'full_name',
            'first_name',
            'last_name',
            'position',
            'position_group',
            'team_id',
            'status',
            'updated_at'
        }

        optional_fields = {
            'gsis_id',
            'sleeper_id',
            'jersey_number',
            'height',
            'weight',
            'age',
            'years_exp',
            'college',
            'rookie_year'
        }

        for player in players:
            assert isinstance(player, dict), "Each player must be a dictionary"

            # Check all required fields are present
            player_fields = set(player.keys())
            missing_fields = required_fields - player_fields
            assert not missing_fields, f"Player {player.get('player_id', 'unknown')} missing required fields: {missing_fields}"

    def test_player_id_validation(self):
        """Test that player_id is unique and properly formatted."""
        players = get_players(season=2024)

        player_ids = [player['player_id'] for player in players]

        # All player IDs should be unique
        assert len(player_ids) == len(set(player_ids)), "Player IDs must be unique"

        # Player IDs should be non-empty strings
        for player in players:
            player_id = player['player_id']
            assert isinstance(player_id, str), f"player_id must be string, got {type(player_id)}"
            assert len(player_id.strip()) > 0, f"player_id cannot be empty"

    def test_position_validation(self):
        """Test that position field contains only valid NFL positions."""
        players = get_players(season=2024)

        valid_positions = {
            'QB',   # Quarterback
            'RB',   # Running Back
            'WR',   # Wide Receiver
            'TE',   # Tight End
            'K',    # Kicker
            'DEF',  # Defense/Special Teams
            'OL',   # Offensive Line
            'DL',   # Defensive Line
            'LB',   # Linebacker
            'DB',   # Defensive Back
            'C',    # Center
            'G',    # Guard
            'T',    # Tackle
            'DE',   # Defensive End
            'DT',   # Defensive Tackle
            'NT',   # Nose Tackle
            'OLB',  # Outside Linebacker
            'ILB',  # Inside Linebacker
            'MLB',  # Middle Linebacker
            'CB',   # Cornerback
            'S',    # Safety
            'FS',   # Free Safety
            'SS',   # Strong Safety
            'P',    # Punter
            'LS'    # Long Snapper
        }

        for player in players:
            position = player['position']
            assert position in valid_positions, f"Invalid position: {position} for player {player['player_id']}"

    def test_position_group_validation(self):
        """Test that position_group field contains only valid fantasy positions."""
        players = get_players(season=2024)

        valid_position_groups = {'QB', 'RB', 'WR', 'TE', 'K', 'DEF'}

        position_group_counts = {group: 0 for group in valid_position_groups}

        for player in players:
            position_group = player['position_group']
            assert position_group in valid_position_groups, f"Invalid position_group: {position_group} for player {player['player_id']}"
            position_group_counts[position_group] += 1

        # Sanity check on position group distribution
        assert position_group_counts['QB'] >= 32, "Should have at least 32 QBs (one per team)"
        assert position_group_counts['RB'] >= 64, "Should have at least 64 RBs (two per team)"
        assert position_group_counts['WR'] >= 96, "Should have at least 96 WRs (three per team)"

    def test_team_id_validation(self):
        """Test that team_id references valid NFL teams."""
        players = get_players(season=2024)

        valid_team_ids = {
            'BUF', 'MIA', 'NE', 'NYJ',  # AFC East
            'BAL', 'CIN', 'CLE', 'PIT',  # AFC North
            'HOU', 'IND', 'JAX', 'TEN',  # AFC South
            'DEN', 'KC', 'LV', 'LAC',   # AFC West
            'DAL', 'NYG', 'PHI', 'WAS',  # NFC East
            'CHI', 'DET', 'GB', 'MIN',   # NFC North
            'ATL', 'CAR', 'NO', 'TB',    # NFC South
            'ARI', 'LAR', 'SF', 'SEA'    # NFC West
        }

        for player in players:
            team_id = player['team_id']
            assert team_id in valid_team_ids, f"Invalid team_id: {team_id} for player {player['player_id']}"

    def test_status_validation(self):
        """Test that status field contains only valid player statuses."""
        players = get_players(season=2024)

        valid_statuses = {'Active', 'Inactive', 'PUP', 'IR', 'Suspended'}

        status_counts = {status: 0 for status in valid_statuses}

        for player in players:
            status = player['status']
            assert status in valid_statuses, f"Invalid status: {status} for player {player['player_id']}"
            status_counts[status] += 1

        # Most players should be Active
        assert status_counts['Active'] > status_counts['Inactive'], "More players should be Active than Inactive"

    def test_jersey_number_validation(self):
        """Test that jersey_number field contains valid numbers when present."""
        players = get_players(season=2024)

        for player in players:
            if 'jersey_number' in player and player['jersey_number'] is not None:
                jersey_number = player['jersey_number']
                assert isinstance(jersey_number, int), f"jersey_number must be integer for {player['player_id']}"
                assert 0 <= jersey_number <= 99, f"jersey_number must be 0-99, got {jersey_number} for {player['player_id']}"

    def test_height_format_validation(self):
        """Test that height field follows expected format when present."""
        players = get_players(season=2024)

        height_pattern = r'^\d+-\d+$'  # Format like "6-2"
        import re

        for player in players:
            if 'height' in player and player['height'] is not None:
                height = player['height']
                assert isinstance(height, str), f"height must be string for {player['player_id']}"
                assert re.match(height_pattern, height), f"height must be in format 'X-Y', got {height} for {player['player_id']}"

    def test_name_fields_validation(self):
        """Test that name fields contain valid data."""
        players = get_players(season=2024, limit=10)

        for player in players:
            player_id = player['player_id']

            # full_name should be non-empty string
            full_name = player['full_name']
            assert isinstance(full_name, str), f"full_name must be string for {player_id}"
            assert len(full_name.strip()) > 0, f"full_name cannot be empty for {player_id}"

            # first_name should be non-empty string
            first_name = player['first_name']
            assert isinstance(first_name, str), f"first_name must be string for {player_id}"
            assert len(first_name.strip()) > 0, f"first_name cannot be empty for {player_id}"

            # last_name should be non-empty string
            last_name = player['last_name']
            assert isinstance(last_name, str), f"last_name must be string for {player_id}"
            assert len(last_name.strip()) > 0, f"last_name cannot be empty for {player_id}"

            # full_name should contain first_name and last_name
            assert first_name in full_name, f"full_name should contain first_name for {player_id}"
            assert last_name in full_name, f"full_name should contain last_name for {player_id}"

    def test_players_filtering_by_team(self):
        """Test filtering players by team ID."""
        # Get all 49ers players
        sf_players = get_players(season=2024, team_id='SF')

        assert len(sf_players) > 0, "Should return some 49ers players"

        # All returned players should be on the 49ers
        for player in sf_players:
            assert player['team_id'] == 'SF', f"Player {player['player_id']} should be on SF, got {player['team_id']}"

        # Should have reasonable number of players (45-90 including practice squad)
        assert 45 <= len(sf_players) <= 90, f"SF should have 45-90 players, got {len(sf_players)}"

    def test_players_filtering_by_position(self):
        """Test filtering players by position."""
        # Get all quarterbacks
        qbs = get_players(season=2024, position='QB')

        assert len(qbs) > 0, "Should return some quarterbacks"

        # All returned players should be QBs
        for player in qbs:
            assert player['position'] == 'QB', f"Player {player['player_id']} should be QB, got {player['position']}"
            assert player['position_group'] == 'QB', f"QB should have position_group QB"

        # Should have reasonable number of QBs (at least 32, probably 90-120)
        assert 32 <= len(qbs) <= 150, f"Should have 32-150 QBs, got {len(qbs)}"

    def test_get_player_by_id_contract(self):
        """Test individual player retrieval by ID."""
        # First get a valid player ID
        players = get_players(season=2024, limit=1)
        assert len(players) > 0, "Should have at least one player"

        player_id = players[0]['player_id']

        # Test individual player retrieval
        player = get_player_by_id(player_id)  # Will fail - function not implemented

        assert isinstance(player, dict), "Individual player response must be a dictionary"
        assert player['player_id'] == player_id, "Returned player should match requested ID"

    def test_get_player_by_id_invalid(self):
        """Test player retrieval with invalid ID."""
        with pytest.raises(ValueError):  # or appropriate exception
            get_player_by_id('INVALID_PLAYER_ID')  # Will fail - function not implemented

    def test_player_schema_validation(self):
        """Test that players response validates against Pandera schema."""
        players = get_players(season=2024, limit=10)

        # Convert to appropriate format for schema validation
        players_df = PlayerSchema.validate(players)  # Will fail - schema not implemented

        # Verify schema validation passed
        assert len(players_df) == len(players), "Schema validation should preserve all players"

    def test_players_endpoint_performance(self):
        """Test that players endpoint responds in reasonable time."""
        import time

        start_time = time.time()
        players = get_players(season=2024, limit=100)  # Limit for performance test
        end_time = time.time()

        response_time = end_time - start_time

        # Players endpoint should respond reasonably fast
        assert response_time < 5.0, f"Players endpoint too slow: {response_time:.2f}s"
        assert len(players) > 0, "Should return players data"

    def test_updated_at_field(self):
        """Test that updated_at field contains valid timestamps."""
        players = get_players(season=2024, limit=10)

        for player in players:
            updated_at = player['updated_at']
            assert updated_at is not None, f"updated_at cannot be None for {player['player_id']}"

            # Should be string (ISO format) or datetime object
            if isinstance(updated_at, str):
                # Try to parse ISO format
                from datetime import datetime
                try:
                    datetime.fromisoformat(updated_at.replace('Z', '+00:00'))
                except ValueError:
                    pytest.fail(f"updated_at not in valid ISO format: {updated_at}")

    def test_data_types_validation(self):
        """Test that all player fields have correct data types."""
        players = get_players(season=2024, limit=5)

        for player in players:
            player_id = player['player_id']

            # String fields
            assert isinstance(player['player_id'], str), f"player_id wrong type for {player_id}"
            assert isinstance(player['full_name'], str), f"full_name wrong type for {player_id}"
            assert isinstance(player['first_name'], str), f"first_name wrong type for {player_id}"
            assert isinstance(player['last_name'], str), f"last_name wrong type for {player_id}"
            assert isinstance(player['position'], str), f"position wrong type for {player_id}"
            assert isinstance(player['position_group'], str), f"position_group wrong type for {player_id}"
            assert isinstance(player['team_id'], str), f"team_id wrong type for {player_id}"
            assert isinstance(player['status'], str), f"status wrong type for {player_id}"

            # Optional integer fields
            if 'jersey_number' in player and player['jersey_number'] is not None:
                assert isinstance(player['jersey_number'], int), f"jersey_number wrong type for {player_id}"

            if 'weight' in player and player['weight'] is not None:
                assert isinstance(player['weight'], int), f"weight wrong type for {player_id}"
                assert 150 <= player['weight'] <= 400, f"weight out of range for {player_id}"

            if 'age' in player and player['age'] is not None:
                assert isinstance(player['age'], int), f"age wrong type for {player_id}"
                assert 18 <= player['age'] <= 45, f"age out of range for {player_id}"

            if 'years_exp' in player and player['years_exp'] is not None:
                assert isinstance(player['years_exp'], int), f"years_exp wrong type for {player_id}"
                assert 0 <= player['years_exp'] <= 25, f"years_exp out of range for {player_id}"

            if 'rookie_year' in player and player['rookie_year'] is not None:
                assert isinstance(player['rookie_year'], int), f"rookie_year wrong type for {player_id}"
                assert 1990 <= player['rookie_year'] <= 2024, f"rookie_year out of range for {player_id}"


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])