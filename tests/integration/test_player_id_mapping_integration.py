"""
Integration test for cross-platform player ID mapping.

Tests that ESPN player IDs are correctly mapped to Sleeper canonical IDs,
enabling cross-platform player identification and analytics.
"""

import pytest
from src.ffball2025.utils.player_id_mapper import PlayerIDMapper


@pytest.fixture
def mapper():
    """Fixture providing PlayerIDMapper instance."""
    return PlayerIDMapper()


@pytest.mark.integration
class TestPlayerIDMappingIntegration:
    """Integration tests for ESPN ↔ Sleeper player ID mapping."""

    def test_espn_to_sleeper_mapping(self, mapper):
        """
        Test ESPN → Sleeper player ID mapping for known players.

        Validates:
        - Built-in mappings work correctly
        - ESPN numeric IDs map to Sleeper string IDs
        """
        # Test Patrick Mahomes (well-known mapping)
        espn_mahomes = 3139477
        sleeper_mahomes = mapper.espn_to_sleeper(espn_mahomes)

        assert sleeper_mahomes is not None, "Mahomes should have mapping"
        assert sleeper_mahomes == '4881', f"Expected Sleeper ID '4881', got '{sleeper_mahomes}'"
        assert isinstance(sleeper_mahomes, str), "Sleeper IDs should be strings"

    def test_sleeper_to_espn_reverse_mapping(self, mapper):
        """
        Test Sleeper → ESPN reverse mapping (bidirectional).

        Validates:
        - Reverse mappings work
        - Round-trip conversion preserves IDs
        """
        # Test Patrick Mahomes reverse mapping
        sleeper_mahomes = '4881'
        espn_mahomes = mapper.sleeper_to_espn(sleeper_mahomes)

        assert espn_mahomes is not None, "Mahomes should have reverse mapping"
        assert espn_mahomes == 3139477, f"Expected ESPN ID 3139477, got {espn_mahomes}"
        assert isinstance(espn_mahomes, int), "ESPN IDs should be integers"

    def test_round_trip_mapping(self, mapper):
        """
        Test round-trip conversion: ESPN → Sleeper → ESPN.

        Validates:
        - Bidirectional mapping is consistent
        - No data loss in conversion
        """
        # Start with ESPN ID
        original_espn_id = 3139477

        # Convert to Sleeper
        sleeper_id = mapper.espn_to_sleeper(original_espn_id)
        assert sleeper_id is not None

        # Convert back to ESPN
        converted_espn_id = mapper.sleeper_to_espn(sleeper_id)
        assert converted_espn_id is not None

        # Should match original
        assert converted_espn_id == original_espn_id, \
            f"Round-trip failed: {original_espn_id} → {sleeper_id} → {converted_espn_id}"

    def test_unmapped_player_handling(self, mapper):
        """
        Test handling of unmapped players.

        Validates:
        - Unmapped ESPN IDs return None (non-blocking)
        - Unmapped Sleeper IDs return None (non-blocking)
        - No exceptions raised for missing mappings
        """
        # Test with fake ESPN ID
        fake_espn_id = 99999999
        result = mapper.espn_to_sleeper(fake_espn_id)
        assert result is None, "Unmapped ESPN ID should return None"

        # Test with fake Sleeper ID
        fake_sleeper_id = '99999999'
        result = mapper.sleeper_to_espn(fake_sleeper_id)
        assert result is None, "Unmapped Sleeper ID should return None"

    def test_mapping_stats(self, mapper):
        """
        Test that mapping statistics are available.

        Validates:
        - Mapper reports mapping counts
        - Both directions have mappings loaded
        """
        stats = mapper.get_mapping_stats()

        assert 'espn_to_sleeper_count' in stats
        assert 'sleeper_to_espn_count' in stats

        # Should have some mappings loaded
        assert stats['espn_to_sleeper_count'] > 0, "Should have ESPN→Sleeper mappings"
        assert stats['sleeper_to_espn_count'] > 0, "Should have Sleeper→ESPN mappings"

        # Bidirectional counts should match
        assert stats['espn_to_sleeper_count'] == stats['sleeper_to_espn_count'], \
            "Bidirectional mapping counts should be equal"

    def test_multiple_player_mappings(self, mapper):
        """
        Test mapping for multiple well-known players.

        Validates:
        - Multiple built-in mappings exist
        - Different players map to different IDs
        """
        # Test multiple QBs (using built-in mappings from player_id_mapper.py)
        test_players = [
            (3139477, '4881'),   # Patrick Mahomes
            (2577417, '4034'),   # Josh Allen
            (4040715, '6797'),   # Lamar Jackson
        ]

        for espn_id, expected_sleeper_id in test_players:
            sleeper_id = mapper.espn_to_sleeper(espn_id)
            assert sleeper_id is not None, f"ESPN {espn_id} should have mapping"
            assert sleeper_id == expected_sleeper_id, \
                f"ESPN {espn_id} should map to Sleeper '{expected_sleeper_id}', got '{sleeper_id}'"

    def test_mapping_type_safety(self, mapper):
        """
        Test type safety of mapping functions.

        Validates:
        - ESPN IDs must be integers
        - Sleeper IDs must be strings
        - Type conversions handled correctly
        """
        # ESPN IDs should be int
        espn_id = 3139477
        assert isinstance(espn_id, int), "ESPN IDs are integers"

        sleeper_id = mapper.espn_to_sleeper(espn_id)
        if sleeper_id:
            assert isinstance(sleeper_id, str), "Sleeper IDs should be strings"

        # Sleeper IDs should be str
        sleeper_id = '4881'
        assert isinstance(sleeper_id, str), "Sleeper IDs are strings"

        espn_id = mapper.sleeper_to_espn(sleeper_id)
        if espn_id:
            assert isinstance(espn_id, int), "ESPN IDs should be integers"