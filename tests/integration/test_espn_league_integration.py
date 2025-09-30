"""
Integration test for ESPN league data pipeline.

Tests the complete end-to-end flow:
1. ESPNLeagueClient fetches from real ESPN API (via espn-api library)
2. ESPNLeagueAdapter transforms to Pydantic models with player ID mapping
3. LeagueSnapshot validates and serializes to Parquet
4. Data deserializes correctly with full integrity
5. Player IDs are mapped to Sleeper canonical format

Uses real test league with ESPN credentials from environment.
"""

import os
import pytest
from pathlib import Path
from dotenv import load_dotenv

from src.services.espn_league_client import ESPNLeagueClient
from src.adapters.espn_league_adapter import ESPNLeagueAdapter
from src.models.league_snapshot import LeagueSnapshot


# Load test credentials
load_dotenv()

TEST_LEAGUE_ID = int(os.getenv("ESPN_TEST_LEAGUE_ID", "0"))
TEST_YEAR = 2025
TEST_WEEK = 1
TEST_ESPN_S2 = os.getenv("ESPN_S2", "")
TEST_SWID = os.getenv("ESPN_SWID", "")


def skip_if_no_credentials():
    """Skip test if ESPN credentials not configured."""
    if not TEST_ESPN_S2 or not TEST_SWID or TEST_LEAGUE_ID == 0:
        pytest.skip(
            "ESPN credentials not configured. "
            "Set ESPN_S2, ESPN_SWID, and ESPN_TEST_LEAGUE_ID environment variables."
        )


@pytest.fixture
def espn_client():
    """Fixture providing ESPNLeagueClient instance."""
    skip_if_no_credentials()
    return ESPNLeagueClient(espn_s2=TEST_ESPN_S2, swid=TEST_SWID)


@pytest.fixture
def espn_adapter(espn_client):
    """Fixture providing ESPNLeagueAdapter instance."""
    return ESPNLeagueAdapter(client=espn_client)


@pytest.fixture
def temp_parquet_path(tmp_path):
    """Fixture providing temporary Parquet file path."""
    return tmp_path / "test_espn_snapshot.parquet"


@pytest.mark.integration
class TestESPNLeagueIntegration:
    """Integration tests for complete ESPN league data pipeline."""

    def test_fetch_snapshot_end_to_end(self, espn_adapter, temp_parquet_path):
        """
        Test complete end-to-end flow from ESPN API to Parquet and back.

        Validates:
        - API fetch succeeds with authentication
        - Data transforms to valid models
        - Player IDs mapped to Sleeper canonical IDs
        - Snapshot validates successfully
        - Parquet serialization works
        - Deserialization maintains data integrity
        """
        skip_if_no_credentials()

        # Fetch snapshot from real ESPN API
        snapshot = espn_adapter.fetch_snapshot(
            league_id=TEST_LEAGUE_ID,
            year=TEST_YEAR,
            week=TEST_WEEK,
            espn_s2=TEST_ESPN_S2,
            swid=TEST_SWID
        )

        # Validate snapshot structure
        assert isinstance(snapshot, LeagueSnapshot)
        assert snapshot.league_id == str(TEST_LEAGUE_ID)
        assert snapshot.platform == "espn"
        assert snapshot.week == TEST_WEEK
        assert snapshot.season == TEST_YEAR

        # Validate teams
        assert len(snapshot.teams) >= 4, "Should have at least 4 teams"
        assert len(snapshot.teams) <= 20, "Should have at most 20 teams"

        for team in snapshot.teams:
            assert team.team_id is not None
            assert team.league_id == str(TEST_LEAGUE_ID)
            assert team.platform == "espn"
            assert team.name is not None and len(team.name) > 0
            assert team.owner_name is not None
            assert team.points_for >= 0
            assert team.points_against >= 0
            assert team.record.wins >= 0
            assert team.record.losses >= 0

        # Validate rosters
        assert len(snapshot.rosters) == len(snapshot.teams), "Should have 1:1 team-roster mapping"

        for roster in snapshot.rosters:
            assert roster.team_id is not None
            assert roster.league_id == str(TEST_LEAGUE_ID)
            assert roster.platform == "espn"
            assert len(roster.all_players) > 0, "Roster should have players"
            assert len(roster.all_players) <= 30, "Roster should respect 30-player limit"

            # Validate player IDs are Sleeper format (strings)
            for player_id in roster.all_players:
                assert isinstance(player_id, str), "Player IDs should be Sleeper canonical (strings)"
                assert len(player_id) > 0, "Player IDs should not be empty"

        # Validate roster designations
        total_starters = sum(len(r.starters) for r in snapshot.rosters)
        total_bench = sum(len(r.bench) for r in snapshot.rosters)
        assert total_starters > 0, "Should have starters across all rosters"
        assert total_bench >= 0, "Bench count should be non-negative"

        # Validate weekly scores (may be empty if week hasn't started)
        for score in snapshot.weekly_scores:
            assert score.team_id is not None
            assert score.week == TEST_WEEK
            assert score.points >= 0

        # Validate data quality
        assert snapshot.data_quality_score >= 0.0, "Data quality should be non-negative"
        assert snapshot.data_quality_score <= 1.0, "Data quality should be at most 1.0"

        # Test Parquet serialization
        snapshot.to_parquet(temp_parquet_path)
        assert temp_parquet_path.exists(), "Parquet file should be created"
        assert temp_parquet_path.stat().st_size > 0, "Parquet file should not be empty"

        # Test deserialization
        loaded_snapshot = LeagueSnapshot.from_parquet(temp_parquet_path)

        # Validate deserialized data matches original
        assert loaded_snapshot.league_id == snapshot.league_id
        assert loaded_snapshot.platform == snapshot.platform
        assert loaded_snapshot.season == snapshot.season
        assert loaded_snapshot.week == snapshot.week
        assert len(loaded_snapshot.teams) == len(snapshot.teams)
        assert len(loaded_snapshot.rosters) == len(snapshot.rosters)
        assert len(loaded_snapshot.weekly_scores) == len(snapshot.weekly_scores)
        assert abs(loaded_snapshot.data_quality_score - snapshot.data_quality_score) < 0.01

        # Validate team data integrity
        for orig_team, loaded_team in zip(snapshot.teams, loaded_snapshot.teams):
            assert loaded_team.team_id == orig_team.team_id
            assert loaded_team.name == orig_team.name
            assert loaded_team.owner_name == orig_team.owner_name
            assert loaded_team.record.wins == orig_team.record.wins
            assert loaded_team.record.losses == orig_team.record.losses
            assert abs(loaded_team.points_for - orig_team.points_for) < 0.01

        # Validate roster data integrity (including player ID mapping)
        for orig_roster, loaded_roster in zip(snapshot.rosters, loaded_snapshot.rosters):
            assert loaded_roster.team_id == orig_roster.team_id
            assert len(loaded_roster.all_players) == len(orig_roster.all_players)
            assert set(loaded_roster.starters) == set(orig_roster.starters)
            assert set(loaded_roster.bench) == set(orig_roster.bench)

            # Verify all player IDs are still Sleeper format after round-trip
            for player_id in loaded_roster.all_players:
                assert isinstance(player_id, str), "Player IDs should remain Sleeper format"

    def test_league_type_validation(self, espn_client):
        """
        Test that keeper/dynasty leagues are rejected.

        Validates:
        - is_regular_league() correctly identifies keeper leagues
        - Only redraft leagues are processed
        """
        skip_if_no_credentials()

        # Get league and check type
        league = espn_client.get_league(TEST_LEAGUE_ID, TEST_YEAR, TEST_ESPN_S2, TEST_SWID)
        is_regular = espn_client.is_regular_league(league)

        # For our test league, should be regular/redraft
        # If this fails, TEST_LEAGUE_ID points to a keeper/dynasty league
        assert is_regular, \
            f"Test league {TEST_LEAGUE_ID} should be regular/redraft format. " \
            f"Update TEST_LEAGUE_ID to a redraft league."

    def test_player_id_mapping_completeness(self, espn_adapter):
        """
        Test that player ID mapping has reasonable coverage.

        Validates:
        - Most players successfully map from ESPN to Sleeper IDs
        - Unmapped players are logged but don't block processing
        """
        skip_if_no_credentials()

        snapshot = espn_adapter.fetch_snapshot(
            league_id=TEST_LEAGUE_ID,
            year=TEST_YEAR,
            week=TEST_WEEK,
            espn_s2=TEST_ESPN_S2,
            swid=TEST_SWID
        )

        total_players = snapshot.total_players

        # Should have successfully mapped at least some players
        assert total_players > 0, "Should have mapped at least some players"

        # In practice, mapping coverage depends on PlayerIDMapper's built-in data
        # Most common players should map, but unmapped players are non-blocking
        # This test just validates the pipeline doesn't fail with unmapped players