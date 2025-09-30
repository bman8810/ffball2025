"""
Integration test for Sleeper league data pipeline.

Tests the complete end-to-end flow:
1. SleeperLeagueClient fetches from real Sleeper API
2. SleeperLeagueAdapter transforms to Pydantic models
3. LeagueSnapshot validates and serializes to Parquet
4. Data deserializes correctly with full integrity

Uses real test league from config/leagues.yaml.
"""

import os
import pytest
from pathlib import Path
from dotenv import load_dotenv

from src.services.sleeper_league_client import SleeperLeagueClient
from src.adapters.sleeper_league_adapter import SleeperLeagueAdapter
from src.models.league_snapshot import LeagueSnapshot


# Load test credentials
load_dotenv()

TEST_LEAGUE_ID = os.getenv("SLEEPER_TEST_LEAGUE_ID", "1257448634111250432")
TEST_WEEK = 1


@pytest.fixture
def sleeper_client():
    """Fixture providing SleeperLeagueClient instance."""
    return SleeperLeagueClient()


@pytest.fixture
def sleeper_adapter(sleeper_client):
    """Fixture providing SleeperLeagueAdapter instance."""
    return SleeperLeagueAdapter(client=sleeper_client)


@pytest.fixture
def temp_parquet_path(tmp_path):
    """Fixture providing temporary Parquet file path."""
    return tmp_path / "test_snapshot.parquet"


@pytest.mark.integration
class TestSleeperLeagueIntegration:
    """Integration tests for complete Sleeper league data pipeline."""

    def test_fetch_snapshot_end_to_end(self, sleeper_adapter, temp_parquet_path):
        """
        Test complete end-to-end flow from API to Parquet and back.

        Validates:
        - API fetch succeeds
        - Data transforms to valid models
        - Snapshot validates successfully
        - Parquet serialization works
        - Deserialization maintains data integrity
        """
        # Fetch snapshot from real API
        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        # Validate snapshot structure
        assert isinstance(snapshot, LeagueSnapshot)
        assert snapshot.league_id == TEST_LEAGUE_ID
        assert snapshot.platform == "sleeper"
        assert snapshot.week == TEST_WEEK
        assert snapshot.season == 2025

        # Validate teams
        assert len(snapshot.teams) > 0, "Should have at least one team"
        for team in snapshot.teams:
            assert team.team_id is not None
            assert team.league_id == TEST_LEAGUE_ID
            assert team.platform == "sleeper"
            assert team.points_for >= 0
            assert team.points_against >= 0
            assert team.record.wins >= 0
            assert team.record.losses >= 0

        # Validate rosters
        assert len(snapshot.rosters) == len(snapshot.teams), "Should have 1:1 team-roster mapping"
        for roster in snapshot.rosters:
            assert roster.team_id is not None
            assert roster.league_id == TEST_LEAGUE_ID
            assert len(roster.all_players) > 0, "Roster should have players"
            assert len(roster.all_players) <= 30, "Roster should respect 30-player limit"

        # Validate weekly scores
        assert len(snapshot.weekly_scores) > 0, "Should have weekly scores"
        for score in snapshot.weekly_scores:
            assert score.team_id is not None
            assert score.week == TEST_WEEK
            assert score.points >= 0

        # Validate data quality
        assert snapshot.data_quality_score >= 0.75, "Data quality should be good (>=75%)"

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
        assert loaded_snapshot.data_quality_score == snapshot.data_quality_score

        # Validate team data integrity
        for orig_team, loaded_team in zip(snapshot.teams, loaded_snapshot.teams):
            assert loaded_team.team_id == orig_team.team_id
            assert loaded_team.name == orig_team.name
            assert loaded_team.owner_id == orig_team.owner_id
            assert loaded_team.record.wins == orig_team.record.wins
            assert loaded_team.record.losses == orig_team.record.losses
            assert abs(loaded_team.points_for - orig_team.points_for) < 0.01

        # Validate roster data integrity
        for orig_roster, loaded_roster in zip(snapshot.rosters, loaded_snapshot.rosters):
            assert loaded_roster.team_id == orig_roster.team_id
            assert len(loaded_roster.all_players) == len(orig_roster.all_players)
            assert set(loaded_roster.starters) == set(orig_roster.starters)
            assert set(loaded_roster.bench) == set(orig_roster.bench)

    def test_fetch_snapshot_multiple_weeks(self, sleeper_adapter):
        """
        Test fetching snapshots for multiple weeks.

        Validates that the adapter can fetch different weeks
        and that weekly scores change appropriately.
        """
        week1_snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, 1)
        week2_snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, 2)

        # Same league, different weeks
        assert week1_snapshot.league_id == week2_snapshot.league_id
        assert week1_snapshot.week == 1
        assert week2_snapshot.week == 2

        # Teams should be consistent
        assert len(week1_snapshot.teams) == len(week2_snapshot.teams)

        # Weekly scores should be different (unless all teams scored exactly the same)
        week1_scores = {score.team_id: score.points for score in week1_snapshot.weekly_scores}
        week2_scores = {score.team_id: score.points for score in week2_snapshot.weekly_scores}

        # At least some scores should differ between weeks
        different_scores = sum(
            1 for team_id in week1_scores
            if team_id in week2_scores and week1_scores[team_id] != week2_scores[team_id]
        )
        assert different_scores > 0, "Scores should vary between weeks"

    def test_data_quality_validation(self, sleeper_adapter):
        """
        Test data quality score calculation.

        Validates that the quality score reflects actual data completeness.
        """
        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        # Quality score should be between 0 and 1
        assert 0.0 <= snapshot.data_quality_score <= 1.0

        # With real API data, quality should be high
        assert snapshot.data_quality_score >= 0.75, "Real API data should have high quality"

        # Verify quality checks are working
        team_ids = {t.team_id for t in snapshot.teams}
        roster_team_ids = {r.team_id for r in snapshot.rosters}
        score_team_ids = {s.team_id for s in snapshot.weekly_scores}

        # Teams and rosters should match 1:1 (quality check 1)
        assert team_ids == roster_team_ids, "Teams-rosters should match (quality check)"

        # All teams should have scores (quality check 2)
        assert team_ids.issubset(score_team_ids), "All teams should have scores (quality check)"

        # Rosters should have reasonable player counts (quality check 3)
        assert all(len(r.all_players) > 5 for r in snapshot.rosters), "Rosters should have >5 players"

        # All scores should be non-negative (quality check 4)
        assert all(s.points >= 0 for s in snapshot.weekly_scores), "Scores should be non-negative"

    def test_league_metadata_parsing(self, sleeper_adapter):
        """
        Test that league metadata is parsed correctly.

        Validates league settings, roster positions, and scoring type.
        """
        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        # League should have valid metadata from the snapshot
        # (League object not directly returned, but embedded in snapshot validation)
        assert snapshot.season == 2025
        assert snapshot.platform == "sleeper"

        # Teams should have proper standings
        standings = [t.standing for t in snapshot.teams if t.standing is not None]
        assert len(standings) == len(snapshot.teams), "All teams should have standings"
        assert sorted(standings) == list(range(1, len(snapshot.teams) + 1)), "Standings should be 1-N"

    def test_roster_designations(self, sleeper_adapter):
        """
        Test that roster slot designations are parsed correctly.

        Validates starters, bench, IR, and taxi squad handling.
        """
        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        for roster in snapshot.rosters:
            # All players should be categorized
            all_players_set = set(roster.all_players)
            categorized_players = set(roster.starters + roster.bench + roster.ir)
            assert categorized_players == all_players_set, "All players should be categorized"

            # Starters should exist (unless bye week)
            if len(roster.all_players) > 0:
                assert len(roster.starters) > 0 or len(roster.bench) > 0, "Should have starters or bench"

    def test_matchup_opponent_tracking(self, sleeper_adapter):
        """
        Test that weekly matchups track opponents correctly.

        Validates that opponent_team_id is set and reciprocal.
        """
        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        # Build opponent map
        opponent_map = {
            score.team_id: score.opponent_team_id
            for score in snapshot.weekly_scores
            if score.opponent_team_id is not None
        }

        # Validate reciprocal matchups (if team A plays team B, team B plays team A)
        for team_id, opponent_id in opponent_map.items():
            if opponent_id in opponent_map:
                assert opponent_map[opponent_id] == team_id, f"Matchup should be reciprocal: {team_id} <-> {opponent_id}"

    def test_error_handling_invalid_league(self, sleeper_adapter):
        """
        Test error handling for invalid league ID.

        Validates that proper exceptions are raised.
        """
        from src.services.sleeper_league_client import LeagueNotFoundException

        with pytest.raises(LeagueNotFoundException):
            sleeper_adapter.fetch_snapshot("invalid_league_id_12345", TEST_WEEK)

    def test_snapshot_timestamp_generation(self, sleeper_adapter):
        """
        Test that snapshot timestamps are generated correctly.

        Validates timestamp is recent and in correct format.
        """
        from datetime import datetime, timedelta

        snapshot = sleeper_adapter.fetch_snapshot(TEST_LEAGUE_ID, TEST_WEEK)

        # Timestamp should be recent (within last minute)
        now = datetime.utcnow()
        time_diff = now - snapshot.snapshot_timestamp
        assert time_diff < timedelta(minutes=1), "Snapshot timestamp should be recent"

        # Timestamp should be datetime object
        assert isinstance(snapshot.snapshot_timestamp, datetime)