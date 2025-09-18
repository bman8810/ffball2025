"""Contract tests for games API endpoint.

These tests validate that the games endpoint returns the expected Game data model
as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any
from datetime import datetime, date, time

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.games import get_games, get_game_by_id  # Will fail - not implemented yet
from src.models.game import Game, GameSchema  # Will fail - not implemented yet


class TestGamesEndpointContract:
    """Test suite for GET /games endpoint contract compliance."""

    def test_games_endpoint_returns_season_games(self):
        """Test that games endpoint returns appropriate number of games for a season."""
        response = get_games(season=2024)

        # NFL regular season: 32 teams * 17 games = 544 games / 2 = 272 games
        # Plus playoffs: ~13 games = ~285 total games per season
        assert 250 <= len(response) <= 300, f"Expected 250-300 games for full season, got {len(response)}"

        # Response should be a list
        assert isinstance(response, list), "Games response must be a list"

    def test_game_model_structure(self):
        """Test that each game has the required fields from our data model."""
        games = get_games(season=2024, week=1)  # Limit to week 1 for faster testing

        # Required fields based on Game model in data-model.md
        required_fields = {
            'game_id',
            'season',
            'week',
            'game_date',
            'home_team_id',
            'away_team_id',
            'game_status'
        }

        optional_fields = {
            'game_time',
            'stadium',
            'is_playoff',
            'weather_description',
            'temperature',
            'wind_speed',
            'humidity',
            'home_score',
            'away_score',
            'winner_id'
        }

        for game in games:
            assert isinstance(game, dict), "Each game must be a dictionary"

            # Check all required fields are present
            game_fields = set(game.keys())
            missing_fields = required_fields - game_fields
            assert not missing_fields, f"Game {game.get('game_id', 'unknown')} missing required fields: {missing_fields}"

    def test_game_id_format_validation(self):
        """Test that game_id follows expected format: season_week_away_home."""
        games = get_games(season=2024, week=1)

        game_id_pattern = r'^\d{4}_\d{1,2}_[A-Z]{2,3}_[A-Z]{2,3}$'
        import re

        game_ids = set()

        for game in games:
            game_id = game['game_id']
            assert isinstance(game_id, str), f"game_id must be string, got {type(game_id)}"
            assert re.match(game_id_pattern, game_id), f"game_id must match pattern 'season_week_away_home': {game_id}"

            # Game IDs should be unique
            assert game_id not in game_ids, f"Duplicate game_id: {game_id}"
            game_ids.add(game_id)

            # Extract components and validate
            parts = game_id.split('_')
            assert len(parts) == 4, f"game_id should have 4 parts: {game_id}"

            season_part, week_part, away_part, home_part = parts
            assert season_part == str(game['season']), f"Season in game_id should match season field: {game_id}"
            assert week_part == str(game['week']), f"Week in game_id should match week field: {game_id}"
            assert away_part == game['away_team_id'], f"Away team in game_id should match away_team_id: {game_id}"
            assert home_part == game['home_team_id'], f"Home team in game_id should match home_team_id: {game_id}"

    def test_season_validation(self):
        """Test that season field contains valid year."""
        games = get_games(season=2024)

        for game in games:
            season = game['season']
            assert isinstance(season, int), f"season must be integer for game {game['game_id']}"
            assert 2000 <= season <= 2030, f"season should be reasonable year, got {season} for game {game['game_id']}"

    def test_week_validation(self):
        """Test that week field contains valid week numbers."""
        games = get_games(season=2024)

        for game in games:
            week = game['week']
            assert isinstance(week, int), f"week must be integer for game {game['game_id']}"
            assert 1 <= week <= 22, f"week must be 1-22 (including playoffs), got {week} for game {game['game_id']}"

        # Check week distribution for regular season games
        regular_season_games = [g for g in games if g['week'] <= 18]
        week_counts = {}
        for game in regular_season_games:
            week = game['week']
            week_counts[week] = week_counts.get(week, 0) + 1

        # Each regular season week should have multiple games (typically 16 games per week)
        for week, count in week_counts.items():
            if week <= 18:  # Regular season weeks
                assert count >= 10, f"Week {week} should have at least 10 games, got {count}"

    def test_team_id_validation(self):
        """Test that home_team_id and away_team_id reference valid NFL teams."""
        games = get_games(season=2024, week=1)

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

        for game in games:
            home_team_id = game['home_team_id']
            away_team_id = game['away_team_id']

            assert home_team_id in valid_team_ids, f"Invalid home_team_id: {home_team_id} for game {game['game_id']}"
            assert away_team_id in valid_team_ids, f"Invalid away_team_id: {away_team_id} for game {game['game_id']}"
            assert home_team_id != away_team_id, f"Home and away teams cannot be the same: {game['game_id']}"

    def test_game_status_validation(self):
        """Test that game_status contains only valid values."""
        games = get_games(season=2024)

        valid_statuses = {'Scheduled', 'In Progress', 'Final', 'Cancelled'}

        status_counts = {status: 0 for status in valid_statuses}

        for game in games:
            game_status = game['game_status']
            assert game_status in valid_statuses, f"Invalid game_status: {game_status} for game {game['game_id']}"
            status_counts[game_status] += 1

        # Most games should be either Scheduled or Final
        assert status_counts['Scheduled'] + status_counts['Final'] > status_counts['In Progress'], "Most games should be Scheduled or Final"

    def test_game_date_validation(self):
        """Test that game_date contains valid dates."""
        games = get_games(season=2024, week=1)

        for game in games:
            game_date = game['game_date']

            # Should be date object or date string
            if isinstance(game_date, str):
                # Try to parse date string
                try:
                    parsed_date = datetime.strptime(game_date, '%Y-%m-%d').date()
                    game_date = parsed_date
                except ValueError:
                    pytest.fail(f"game_date not in valid format (YYYY-MM-DD): {game_date}")

            assert isinstance(game_date, date), f"game_date must be date object for game {game['game_id']}"

            # Game date should be reasonable (within the season year)
            season = game['season']
            assert season <= game_date.year <= season + 1, f"game_date year should be season year or next year for game {game['game_id']}"

    def test_score_validation_for_final_games(self):
        """Test that final games have valid scores."""
        # Get completed games
        games = get_games(season=2023)  # Use previous season to ensure some completed games
        final_games = [g for g in games if g['game_status'] == 'Final']

        if len(final_games) > 0:  # Only test if we have final games
            for game in final_games[:10]:  # Test first 10 final games
                game_id = game['game_id']

                # Final games must have scores
                assert 'home_score' in game, f"Final game missing home_score: {game_id}"
                assert 'away_score' in game, f"Final game missing away_score: {game_id}"
                assert game['home_score'] is not None, f"Final game home_score cannot be None: {game_id}"
                assert game['away_score'] is not None, f"Final game away_score cannot be None: {game_id}"

                home_score = game['home_score']
                away_score = game['away_score']

                # Scores should be non-negative integers
                assert isinstance(home_score, int), f"home_score must be integer for {game_id}"
                assert isinstance(away_score, int), f"away_score must be integer for {game_id}"
                assert home_score >= 0, f"home_score cannot be negative for {game_id}"
                assert away_score >= 0, f"away_score cannot be negative for {game_id}"

                # Scores should be reasonable (0-80 points)
                assert 0 <= home_score <= 80, f"home_score out of reasonable range for {game_id}"
                assert 0 <= away_score <= 80, f"away_score out of reasonable range for {game_id}"

                # Winner should be determined correctly
                if 'winner_id' in game and game['winner_id'] is not None:
                    winner_id = game['winner_id']
                    if home_score > away_score:
                        assert winner_id == game['home_team_id'], f"Winner should be home team for {game_id}"
                    elif away_score > home_score:
                        assert winner_id == game['away_team_id'], f"Winner should be away team for {game_id}"
                    # Note: NFL games cannot tie in regular season since overtime

    def test_playoff_game_validation(self):
        """Test that playoff games are properly marked."""
        games = get_games(season=2023)  # Use previous season
        playoff_games = [g for g in games if g.get('is_playoff', False)]

        if len(playoff_games) > 0:
            for game in playoff_games:
                # Playoff games should be in weeks 19-22
                assert 19 <= game['week'] <= 22, f"Playoff game should be in weeks 19-22: {game['game_id']}"

        # Regular season games should not be marked as playoffs
        regular_games = [g for g in games if g['week'] <= 18]
        for game in regular_games[:10]:  # Test first 10 regular season games
            if 'is_playoff' in game:
                assert not game['is_playoff'], f"Regular season game should not be marked as playoff: {game['game_id']}"

    def test_weather_data_validation(self):
        """Test weather data fields when present."""
        games = get_games(season=2024, week=1)

        for game in games[:5]:  # Test first 5 games
            game_id = game['game_id']

            # Temperature should be reasonable if present
            if 'temperature' in game and game['temperature'] is not None:
                temp = game['temperature']
                assert isinstance(temp, int), f"temperature must be integer for {game_id}"
                assert -20 <= temp <= 120, f"temperature out of reasonable range for {game_id}"

            # Wind speed should be non-negative if present
            if 'wind_speed' in game and game['wind_speed'] is not None:
                wind = game['wind_speed']
                assert isinstance(wind, int), f"wind_speed must be integer for {game_id}"
                assert 0 <= wind <= 100, f"wind_speed out of reasonable range for {game_id}"

            # Humidity should be 0-100 if present
            if 'humidity' in game and game['humidity'] is not None:
                humidity = game['humidity']
                assert isinstance(humidity, int), f"humidity must be integer for {game_id}"
                assert 0 <= humidity <= 100, f"humidity out of range 0-100 for {game_id}"

    def test_games_filtering_by_week(self):
        """Test filtering games by week."""
        week1_games = get_games(season=2024, week=1)

        assert len(week1_games) > 0, "Should return games for week 1"
        assert len(week1_games) <= 16, "Week 1 should have at most 16 games"

        # All returned games should be from week 1
        for game in week1_games:
            assert game['week'] == 1, f"Game should be from week 1: {game['game_id']}"

    def test_games_filtering_by_team(self):
        """Test filtering games by team."""
        sf_games = get_games(season=2024, team_id='SF')

        assert len(sf_games) > 0, "Should return games for 49ers"
        assert len(sf_games) <= 20, "49ers should have at most 20 games (17 regular + 3 playoff)"

        # All returned games should involve the 49ers
        for game in sf_games:
            assert game['home_team_id'] == 'SF' or game['away_team_id'] == 'SF', f"Game should involve SF: {game['game_id']}"

    def test_get_game_by_id_contract(self):
        """Test individual game retrieval by ID."""
        # First get a valid game ID
        games = get_games(season=2024, week=1)
        assert len(games) > 0, "Should have at least one game"

        game_id = games[0]['game_id']

        # Test individual game retrieval
        game = get_game_by_id(game_id)  # Will fail - function not implemented

        assert isinstance(game, dict), "Individual game response must be a dictionary"
        assert game['game_id'] == game_id, "Returned game should match requested ID"

    def test_get_game_by_id_invalid(self):
        """Test game retrieval with invalid ID."""
        with pytest.raises(ValueError):  # or appropriate exception
            get_game_by_id('INVALID_GAME_ID')  # Will fail - function not implemented

    def test_game_schema_validation(self):
        """Test that games response validates against Pandera schema."""
        games = get_games(season=2024, week=1)

        # Convert to appropriate format for schema validation
        games_df = GameSchema.validate(games)  # Will fail - schema not implemented

        # Verify schema validation passed
        assert len(games_df) == len(games), "Schema validation should preserve all games"

    def test_games_endpoint_performance(self):
        """Test that games endpoint responds in reasonable time."""
        import time

        start_time = time.time()
        games = get_games(season=2024, week=1)
        end_time = time.time()

        response_time = end_time - start_time

        # Games endpoint should respond reasonably fast
        assert response_time < 3.0, f"Games endpoint too slow: {response_time:.2f}s"
        assert len(games) > 0, "Should return games data"

    def test_data_types_validation(self):
        """Test that all game fields have correct data types."""
        games = get_games(season=2024, week=1)

        for game in games[:3]:  # Test first 3 games
            game_id = game['game_id']

            # String fields
            assert isinstance(game['game_id'], str), f"game_id wrong type for {game_id}"
            assert isinstance(game['home_team_id'], str), f"home_team_id wrong type for {game_id}"
            assert isinstance(game['away_team_id'], str), f"away_team_id wrong type for {game_id}"
            assert isinstance(game['game_status'], str), f"game_status wrong type for {game_id}"

            # Integer fields
            assert isinstance(game['season'], int), f"season wrong type for {game_id}"
            assert isinstance(game['week'], int), f"week wrong type for {game_id}"

            # Optional fields
            if 'is_playoff' in game:
                assert isinstance(game['is_playoff'], bool), f"is_playoff wrong type for {game_id}"

            if 'home_score' in game and game['home_score'] is not None:
                assert isinstance(game['home_score'], int), f"home_score wrong type for {game_id}"

            if 'away_score' in game and game['away_score'] is not None:
                assert isinstance(game['away_score'], int), f"away_score wrong type for {game_id}"


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])