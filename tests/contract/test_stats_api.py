"""Contract tests for player statistics API endpoint.

These tests validate that the stats endpoint returns the expected PlayerStatistics
data model as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.stats import get_player_stats, get_stats_by_game  # Will fail - not implemented yet
from src.models.player_statistics import PlayerStatistics, PlayerStatisticsSchema  # Will fail - not implemented yet


class TestStatsEndpointContract:
    """Test suite for GET /stats/players/{player_id} endpoint contract compliance."""

    def test_player_stats_structure(self):
        """Test that player stats have the required fields from our data model."""
        # Use a known player ID (will fail since function doesn't exist)
        stats = get_player_stats('sample_player_id', season=2024)

        # Required fields based on PlayerStatistics model in data-model.md
        required_fields = {
            'stat_id',
            'player_id',
            'game_id',
            'season',
            'week',
            'position',
            'team_id'
        }

        # Fantasy points fields (always present)
        fantasy_fields = {
            'fantasy_points_ppr',
            'fantasy_points_standard',
            'fantasy_points_half_ppr'
        }

        for stat in stats:
            assert isinstance(stat, dict), "Each stat record must be a dictionary"

            # Check all required fields are present
            stat_fields = set(stat.keys())
            missing_fields = required_fields.union(fantasy_fields) - stat_fields
            assert not missing_fields, f"Stat record missing required fields: {missing_fields}"

    def test_stat_id_uniqueness(self):
        """Test that stat_id is unique across all records."""
        stats = get_player_stats('sample_player_id', season=2024)

        stat_ids = [stat['stat_id'] for stat in stats]

        # All stat IDs should be unique
        assert len(stat_ids) == len(set(stat_ids)), "Stat IDs must be unique"

        # Stat IDs should be non-empty strings
        for stat in stats:
            stat_id = stat['stat_id']
            assert isinstance(stat_id, str), f"stat_id must be string, got {type(stat_id)}"
            assert len(stat_id.strip()) > 0, "stat_id cannot be empty"

    def test_passing_stats_validation(self):
        """Test passing statistics fields when present."""
        # Get QB stats specifically
        qb_stats = get_player_stats('sample_qb_id', season=2024, position='QB')

        passing_fields = {
            'passing_attempts',
            'passing_completions',
            'passing_yards',
            'passing_touchdowns',
            'interceptions',
            'sacks_taken',
            'sack_yards_lost'
        }

        for stat in qb_stats:
            if any(field in stat for field in passing_fields):
                # If any passing stats are present, validate them
                if 'passing_attempts' in stat and stat['passing_attempts'] is not None:
                    attempts = stat['passing_attempts']
                    assert isinstance(attempts, int), "passing_attempts must be integer"
                    assert attempts >= 0, "passing_attempts cannot be negative"

                if 'passing_completions' in stat and stat['passing_completions'] is not None:
                    completions = stat['passing_completions']
                    assert isinstance(completions, int), "passing_completions must be integer"
                    assert completions >= 0, "passing_completions cannot be negative"

                    # Completions should not exceed attempts
                    if 'passing_attempts' in stat and stat['passing_attempts'] is not None:
                        assert completions <= stat['passing_attempts'], "completions cannot exceed attempts"

                if 'passing_yards' in stat and stat['passing_yards'] is not None:
                    yards = stat['passing_yards']
                    assert isinstance(yards, int), "passing_yards must be integer"
                    assert -100 <= yards <= 600, "passing_yards out of reasonable range"

                if 'passing_touchdowns' in stat and stat['passing_touchdowns'] is not None:
                    tds = stat['passing_touchdowns']
                    assert isinstance(tds, int), "passing_touchdowns must be integer"
                    assert 0 <= tds <= 10, "passing_touchdowns out of reasonable range"

                if 'interceptions' in stat and stat['interceptions'] is not None:
                    ints = stat['interceptions']
                    assert isinstance(ints, int), "interceptions must be integer"
                    assert 0 <= ints <= 8, "interceptions out of reasonable range"

    def test_rushing_stats_validation(self):
        """Test rushing statistics fields when present."""
        # Get RB stats specifically
        rb_stats = get_player_stats('sample_rb_id', season=2024, position='RB')

        rushing_fields = {
            'rushing_attempts',
            'rushing_yards',
            'rushing_touchdowns',
            'longest_rush'
        }

        for stat in rb_stats:
            if any(field in stat for field in rushing_fields):
                if 'rushing_attempts' in stat and stat['rushing_attempts'] is not None:
                    attempts = stat['rushing_attempts']
                    assert isinstance(attempts, int), "rushing_attempts must be integer"
                    assert 0 <= attempts <= 50, "rushing_attempts out of reasonable range"

                if 'rushing_yards' in stat and stat['rushing_yards'] is not None:
                    yards = stat['rushing_yards']
                    assert isinstance(yards, int), "rushing_yards must be integer"
                    assert -50 <= yards <= 300, "rushing_yards out of reasonable range"

                if 'rushing_touchdowns' in stat and stat['rushing_touchdowns'] is not None:
                    tds = stat['rushing_touchdowns']
                    assert isinstance(tds, int), "rushing_touchdowns must be integer"
                    assert 0 <= tds <= 6, "rushing_touchdowns out of reasonable range"

                if 'longest_rush' in stat and stat['longest_rush'] is not None:
                    longest = stat['longest_rush']
                    assert isinstance(longest, int), "longest_rush must be integer"
                    assert 0 <= longest <= 99, "longest_rush out of reasonable range"

    def test_receiving_stats_validation(self):
        """Test receiving statistics fields when present."""
        # Get WR stats specifically
        wr_stats = get_player_stats('sample_wr_id', season=2024, position='WR')

        receiving_fields = {
            'targets',
            'receptions',
            'receiving_yards',
            'receiving_touchdowns',
            'longest_reception'
        }

        for stat in wr_stats:
            if any(field in stat for field in receiving_fields):
                if 'targets' in stat and stat['targets'] is not None:
                    targets = stat['targets']
                    assert isinstance(targets, int), "targets must be integer"
                    assert 0 <= targets <= 25, "targets out of reasonable range"

                if 'receptions' in stat and stat['receptions'] is not None:
                    receptions = stat['receptions']
                    assert isinstance(receptions, int), "receptions must be integer"
                    assert 0 <= receptions <= 20, "receptions out of reasonable range"

                    # Receptions should not exceed targets
                    if 'targets' in stat and stat['targets'] is not None:
                        assert receptions <= stat['targets'], "receptions cannot exceed targets"

                if 'receiving_yards' in stat and stat['receiving_yards'] is not None:
                    yards = stat['receiving_yards']
                    assert isinstance(yards, int), "receiving_yards must be integer"
                    assert -20 <= yards <= 300, "receiving_yards out of reasonable range"

                if 'receiving_touchdowns' in stat and stat['receiving_touchdowns'] is not None:
                    tds = stat['receiving_touchdowns']
                    assert isinstance(tds, int), "receiving_touchdowns must be integer"
                    assert 0 <= tds <= 5, "receiving_touchdowns out of reasonable range"

    def test_fantasy_points_validation(self):
        """Test that fantasy points are calculated correctly."""
        stats = get_player_stats('sample_player_id', season=2024)

        for stat in stats:
            stat_id = stat['stat_id']

            # Fantasy points should be numeric (float or int)
            ppr_points = stat['fantasy_points_ppr']
            standard_points = stat['fantasy_points_standard']
            half_ppr_points = stat['fantasy_points_half_ppr']

            assert isinstance(ppr_points, (int, float)), f"fantasy_points_ppr wrong type for {stat_id}"
            assert isinstance(standard_points, (int, float)), f"fantasy_points_standard wrong type for {stat_id}"
            assert isinstance(half_ppr_points, (int, float)), f"fantasy_points_half_ppr wrong type for {stat_id}"

            # Fantasy points should be reasonable (-5 to 50 points per game)
            assert -5 <= ppr_points <= 50, f"fantasy_points_ppr out of range for {stat_id}"
            assert -5 <= standard_points <= 50, f"fantasy_points_standard out of range for {stat_id}"
            assert -5 <= half_ppr_points <= 50, f"fantasy_points_half_ppr out of range for {stat_id}"

            # PPR should be >= Half PPR >= Standard (due to reception points)
            assert ppr_points >= half_ppr_points, f"PPR should be >= Half PPR for {stat_id}"
            assert half_ppr_points >= standard_points, f"Half PPR should be >= Standard for {stat_id}"

    def test_game_reference_validation(self):
        """Test that player_id and game_id reference valid entities."""
        stats = get_player_stats('sample_player_id', season=2024)

        for stat in stats:
            stat_id = stat['stat_id']

            # player_id should match the requested player
            assert stat['player_id'] == 'sample_player_id', f"player_id mismatch for {stat_id}"

            # game_id should follow expected format
            game_id = stat['game_id']
            assert isinstance(game_id, str), f"game_id must be string for {stat_id}"

            # Game ID should match pattern: season_week_away_home
            import re
            game_id_pattern = r'^\d{4}_\d{1,2}_[A-Z]{2,3}_[A-Z]{2,3}$'
            assert re.match(game_id_pattern, game_id), f"game_id format invalid for {stat_id}: {game_id}"

            # Season and week should match game_id
            season = stat['season']
            week = stat['week']
            game_parts = game_id.split('_')
            assert str(season) == game_parts[0], f"season mismatch with game_id for {stat_id}"
            assert str(week) == game_parts[1], f"week mismatch with game_id for {stat_id}"

    def test_position_and_team_validation(self):
        """Test position and team_id fields."""
        stats = get_player_stats('sample_player_id', season=2024)

        valid_positions = {'QB', 'RB', 'WR', 'TE', 'K', 'DEF'}
        valid_teams = {
            'BUF', 'MIA', 'NE', 'NYJ', 'BAL', 'CIN', 'CLE', 'PIT',
            'HOU', 'IND', 'JAX', 'TEN', 'DEN', 'KC', 'LV', 'LAC',
            'DAL', 'NYG', 'PHI', 'WAS', 'CHI', 'DET', 'GB', 'MIN',
            'ATL', 'CAR', 'NO', 'TB', 'ARI', 'LAR', 'SF', 'SEA'
        }

        for stat in stats:
            stat_id = stat['stat_id']

            position = stat['position']
            assert position in valid_positions, f"Invalid position for {stat_id}: {position}"

            team_id = stat['team_id']
            assert team_id in valid_teams, f"Invalid team_id for {stat_id}: {team_id}"

    def test_season_and_week_validation(self):
        """Test season and week fields."""
        stats = get_player_stats('sample_player_id', season=2024)

        for stat in stats:
            stat_id = stat['stat_id']

            season = stat['season']
            assert isinstance(season, int), f"season wrong type for {stat_id}"
            assert 2020 <= season <= 2030, f"season out of range for {stat_id}"

            week = stat['week']
            assert isinstance(week, int), f"week wrong type for {stat_id}"
            assert 1 <= week <= 22, f"week out of range for {stat_id}"

    def test_stats_filtering_by_week(self):
        """Test filtering stats by specific week."""
        week1_stats = get_player_stats('sample_player_id', season=2024, week=1)

        # All stats should be from week 1
        for stat in week1_stats:
            assert stat['week'] == 1, f"Stat should be from week 1: {stat['stat_id']}"

    def test_stats_by_game_endpoint(self):
        """Test getting stats for all players in a specific game."""
        game_stats = get_stats_by_game('2024_1_BUF_KC')  # Will fail - function not implemented

        assert len(game_stats) > 0, "Should return stats for players in the game"

        # All stats should be from the same game
        for stat in game_stats:
            assert stat['game_id'] == '2024_1_BUF_KC', f"Stat should be from specified game: {stat['stat_id']}"

        # Should have stats for both teams
        teams_found = set()
        for stat in game_stats:
            teams_found.add(stat['team_id'])

        assert 'BUF' in teams_found, "Should have stats for Buffalo"
        assert 'KC' in teams_found, "Should have stats for Kansas City"

    def test_player_stats_schema_validation(self):
        """Test that stats response validates against Pandera schema."""
        stats = get_player_stats('sample_player_id', season=2024)

        # Convert to appropriate format for schema validation
        stats_df = PlayerStatisticsSchema.validate(stats)  # Will fail - schema not implemented

        # Verify schema validation passed
        assert len(stats_df) == len(stats), "Schema validation should preserve all stats"

    def test_stats_endpoint_performance(self):
        """Test that stats endpoint responds in reasonable time."""
        import time

        start_time = time.time()
        stats = get_player_stats('sample_player_id', season=2024)
        end_time = time.time()

        response_time = end_time - start_time

        # Stats endpoint should respond reasonably fast
        assert response_time < 2.0, f"Stats endpoint too slow: {response_time:.2f}s"

    def test_empty_stats_handling(self):
        """Test handling of players with no stats."""
        # Test with a player who might not have played
        stats = get_player_stats('inactive_player_id', season=2024)

        # Should return empty list, not error
        assert isinstance(stats, list), "Should return list even if empty"
        # Length could be 0 for inactive players

    def test_invalid_player_id_handling(self):
        """Test handling of invalid player ID."""
        with pytest.raises(ValueError):  # or appropriate exception
            get_player_stats('INVALID_PLAYER_ID', season=2024)


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])