"""Contract tests for teams API endpoint.

These tests validate that the teams endpoint returns the expected Team data model
as defined in our data-model.md specification.
"""

import pytest
from typing import List, Dict, Any

# These imports will fail until the API and models are implemented (RED phase of TDD)
from src.api.teams import get_teams, get_team_by_id  # Will fail - not implemented yet
from src.models.team import Team, TeamSchema  # Will fail - not implemented yet


class TestTeamsEndpointContract:
    """Test suite for GET /teams endpoint contract compliance."""

    def test_teams_endpoint_returns_all_nfl_teams(self):
        """Test that teams endpoint returns all 32 NFL teams."""
        response = get_teams(season=2024)

        # Must return exactly 32 NFL teams
        assert len(response) == 32, f"Expected 32 NFL teams, got {len(response)}"

        # Response should be a list
        assert isinstance(response, list), "Teams response must be a list"

    def test_team_model_structure(self):
        """Test that each team has the required fields from our data model."""
        teams = get_teams(season=2024)

        # Expected fields based on Team model in data-model.md
        required_fields = {
            'team_id',
            'full_name',
            'short_name',
            'conference',
            'division',
            'city',
            'stadium',
            'bye_week'
        }

        optional_fields = {
            'founded_year',
            'colors',
            'logo_url'
        }

        for team in teams:
            assert isinstance(team, dict), "Each team must be a dictionary"

            # Check all required fields are present
            team_fields = set(team.keys())
            missing_fields = required_fields - team_fields
            assert not missing_fields, f"Team {team.get('team_id', 'unknown')} missing required fields: {missing_fields}"

    def test_team_id_validation(self):
        """Test that team_id follows expected format."""
        teams = get_teams(season=2024)

        valid_team_ids = {
            # AFC East
            'BUF', 'MIA', 'NE', 'NYJ',
            # AFC North
            'BAL', 'CIN', 'CLE', 'PIT',
            # AFC South
            'HOU', 'IND', 'JAX', 'TEN',
            # AFC West
            'DEN', 'KC', 'LV', 'LAC',
            # NFC East
            'DAL', 'NYG', 'PHI', 'WAS',
            # NFC North
            'CHI', 'DET', 'GB', 'MIN',
            # NFC South
            'ATL', 'CAR', 'NO', 'TB',
            # NFC West
            'ARI', 'LAR', 'SF', 'SEA'
        }

        found_team_ids = {team['team_id'] for team in teams}

        # Check all expected teams are present
        missing_teams = valid_team_ids - found_team_ids
        assert not missing_teams, f"Missing NFL teams: {missing_teams}"

        # Check no unexpected teams
        extra_teams = found_team_ids - valid_team_ids
        assert not extra_teams, f"Unexpected team IDs: {extra_teams}"

        # Each team_id should be 2-3 uppercase letters
        for team in teams:
            team_id = team['team_id']
            assert isinstance(team_id, str), f"team_id must be string, got {type(team_id)}"
            assert team_id.isupper(), f"team_id must be uppercase: {team_id}"
            assert 2 <= len(team_id) <= 3, f"team_id must be 2-3 characters: {team_id}"

    def test_conference_validation(self):
        """Test that conference field contains only valid values."""
        teams = get_teams(season=2024)

        valid_conferences = {'AFC', 'NFC'}

        afc_count = 0
        nfc_count = 0

        for team in teams:
            conference = team['conference']
            assert conference in valid_conferences, f"Invalid conference: {conference} for team {team['team_id']}"

            if conference == 'AFC':
                afc_count += 1
            elif conference == 'NFC':
                nfc_count += 1

        # Should be exactly 16 teams in each conference
        assert afc_count == 16, f"Expected 16 AFC teams, got {afc_count}"
        assert nfc_count == 16, f"Expected 16 NFC teams, got {nfc_count}"

    def test_division_validation(self):
        """Test that division field contains only valid values."""
        teams = get_teams(season=2024)

        valid_divisions = {'North', 'South', 'East', 'West'}

        division_counts = {'North': 0, 'South': 0, 'East': 0, 'West': 0}

        for team in teams:
            division = team['division']
            assert division in valid_divisions, f"Invalid division: {division} for team {team['team_id']}"
            division_counts[division] += 1

        # Should be exactly 8 teams in each division (4 AFC + 4 NFC)
        for division, count in division_counts.items():
            assert count == 8, f"Expected 8 teams in {division} division, got {count}"

    def test_bye_week_validation(self):
        """Test that bye_week field contains valid week numbers."""
        teams = get_teams(season=2024)

        for team in teams:
            bye_week = team['bye_week']
            assert isinstance(bye_week, int), f"bye_week must be integer for team {team['team_id']}"
            assert 1 <= bye_week <= 18, f"bye_week must be 1-18, got {bye_week} for team {team['team_id']}"

        # Check bye week distribution is reasonable (not all teams on same week)
        bye_weeks = [team['bye_week'] for team in teams]
        unique_bye_weeks = set(bye_weeks)
        assert len(unique_bye_weeks) >= 4, f"Bye weeks should be distributed across multiple weeks, got {unique_bye_weeks}"

    def test_string_fields_validation(self):
        """Test that string fields contain valid data."""
        teams = get_teams(season=2024)

        for team in teams:
            team_id = team['team_id']

            # full_name should be non-empty string
            full_name = team['full_name']
            assert isinstance(full_name, str), f"full_name must be string for {team_id}"
            assert len(full_name.strip()) > 0, f"full_name cannot be empty for {team_id}"

            # short_name should be non-empty string
            short_name = team['short_name']
            assert isinstance(short_name, str), f"short_name must be string for {team_id}"
            assert len(short_name.strip()) > 0, f"short_name cannot be empty for {team_id}"

            # city should be non-empty string
            city = team['city']
            assert isinstance(city, str), f"city must be string for {team_id}"
            assert len(city.strip()) > 0, f"city cannot be empty for {team_id}"

            # stadium should be non-empty string
            stadium = team['stadium']
            assert isinstance(stadium, str), f"stadium must be string for {team_id}"
            assert len(stadium.strip()) > 0, f"stadium cannot be empty for {team_id}"

    def test_team_schema_validation(self):
        """Test that teams response validates against Pandera schema."""
        teams = get_teams(season=2024)

        # Convert to appropriate format for schema validation
        teams_df = TeamSchema.validate(teams)  # Will fail - schema not implemented

        # Verify schema validation passed
        assert len(teams_df) == 32, "Schema validation should preserve all teams"

    def test_get_team_by_id_contract(self):
        """Test individual team retrieval by ID."""
        # Test valid team ID
        team = get_team_by_id('SF')  # Will fail - function not implemented

        assert isinstance(team, dict), "Individual team response must be a dictionary"
        assert team['team_id'] == 'SF', "Returned team should match requested ID"
        assert team['full_name'] == 'San Francisco 49ers', "Full name should match expected value"
        assert team['conference'] == 'NFC', "49ers should be in NFC"
        assert team['division'] == 'West', "49ers should be in West division"

    def test_get_team_by_id_invalid(self):
        """Test team retrieval with invalid ID."""
        with pytest.raises(ValueError):  # or appropriate exception
            get_team_by_id('INVALID')  # Will fail - function not implemented

    def test_teams_seasonal_consistency(self):
        """Test that teams are consistent across seasons."""
        current_teams = get_teams(season=2024)
        previous_teams = get_teams(season=2023)

        # Team IDs should be the same (no team moves between seasons typically)
        current_ids = {team['team_id'] for team in current_teams}
        previous_ids = {team['team_id'] for team in previous_teams}

        assert current_ids == previous_ids, "Team IDs should be consistent across seasons"

    def test_teams_endpoint_performance(self):
        """Test that teams endpoint responds quickly."""
        import time

        start_time = time.time()
        teams = get_teams(season=2024)
        end_time = time.time()

        response_time = end_time - start_time

        # Teams endpoint should be fast (under 2 seconds)
        assert response_time < 2.0, f"Teams endpoint too slow: {response_time:.2f}s"
        assert len(teams) > 0, "Should return teams data"

    def test_teams_data_types(self):
        """Test that all team fields have correct data types."""
        teams = get_teams(season=2024)

        for team in teams:
            team_id = team['team_id']

            # String fields
            assert isinstance(team['team_id'], str), f"team_id wrong type for {team_id}"
            assert isinstance(team['full_name'], str), f"full_name wrong type for {team_id}"
            assert isinstance(team['short_name'], str), f"short_name wrong type for {team_id}"
            assert isinstance(team['conference'], str), f"conference wrong type for {team_id}"
            assert isinstance(team['division'], str), f"division wrong type for {team_id}"
            assert isinstance(team['city'], str), f"city wrong type for {team_id}"
            assert isinstance(team['stadium'], str), f"stadium wrong type for {team_id}"

            # Integer fields
            assert isinstance(team['bye_week'], int), f"bye_week wrong type for {team_id}"

            # Optional fields (if present)
            if 'founded_year' in team:
                assert isinstance(team['founded_year'], int), f"founded_year wrong type for {team_id}"
                assert 1900 <= team['founded_year'] <= 2024, f"founded_year out of range for {team_id}"

            if 'colors' in team:
                assert isinstance(team['colors'], list), f"colors wrong type for {team_id}"
                for color in team['colors']:
                    assert isinstance(color, str), f"color must be string for {team_id}"

            if 'logo_url' in team:
                assert isinstance(team['logo_url'], str), f"logo_url wrong type for {team_id}"


if __name__ == "__main__":
    # Run this test file directly to see failures
    pytest.main([__file__, "-v"])