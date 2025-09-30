"""
Integration test for snapshot lifecycle management.

Tests the complete lifecycle:
1. Snapshot creation (from API)
2. Serialization to Parquet
3. Deserialization from Parquet
4. Data integrity validation
5. Cleanup of old snapshots (7-day retention)
"""

import pytest
import shutil
from pathlib import Path
from datetime import datetime, timedelta

from src.models.league_snapshot import LeagueSnapshot, WeeklyScore
from src.models.fantasy_team import Team, TeamRecord
from src.models.fantasy_roster import Roster, RosterSlot


@pytest.fixture
def sample_snapshot():
    """Fixture providing a sample LeagueSnapshot for testing."""
    # Create sample teams
    teams = [
        Team(
            team_id="1",
            league_id="test_league_123",
            platform="sleeper",
            name="Team Alpha",
            owner_name="Owner A",
            owner_id="owner_1",
            record=TeamRecord(wins=3, losses=1, ties=0),
            standing=1,
            points_for=450.5,
            points_against=380.2
        ),
        Team(
            team_id="2",
            league_id="test_league_123",
            platform="sleeper",
            name="Team Beta",
            owner_name="Owner B",
            owner_id="owner_2",
            record=TeamRecord(wins=2, losses=2, ties=0),
            standing=2,
            points_for=410.3,
            points_against=420.1
        ),
    ]

    # Create sample rosters
    rosters = [
        Roster(
            team_id="1",
            league_id="test_league_123",
            platform="sleeper",
            slots=[
                RosterSlot(player_id="4881", designation="starter", position="QB"),
                RosterSlot(player_id="4983", designation="starter", position="RB"),
                RosterSlot(player_id="7547", designation="bench", position="WR"),
            ]
        ),
        Roster(
            team_id="2",
            league_id="test_league_123",
            platform="sleeper",
            slots=[
                RosterSlot(player_id="4034", designation="starter", position="QB"),
                RosterSlot(player_id="6790", designation="bench", position="RB"),
            ]
        ),
    ]

    # Create sample weekly scores
    weekly_scores = [
        WeeklyScore(team_id="1", week=4, points=125.4, matchup_id=1),
        WeeklyScore(team_id="2", week=4, points=98.7, matchup_id=1),
    ]

    # Create snapshot
    snapshot = LeagueSnapshot(
        league_id="test_league_123",
        platform="sleeper",
        season=2025,
        week=4,
        teams=teams,
        rosters=rosters,
        weekly_scores=weekly_scores,
        data_quality_score=0.95
    )

    return snapshot


@pytest.fixture
def temp_snapshot_dir(tmp_path):
    """Fixture providing temporary directory for snapshot storage."""
    snapshot_dir = tmp_path / "data" / "leagues" / "sleeper" / "test_league_123"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    return snapshot_dir


@pytest.mark.integration
class TestSnapshotLifecycleIntegration:
    """Integration tests for snapshot lifecycle management."""

    def test_snapshot_creation_and_load(self, sample_snapshot, temp_snapshot_dir):
        """
        Test creating and loading a snapshot.

        Validates:
        - Snapshot serializes to Parquet
        - File created with correct structure
        - Snapshot deserializes correctly
        - All data preserved through round-trip
        """
        # Save snapshot
        output_path = temp_snapshot_dir / "2025-09-29" / "snapshot.parquet"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        sample_snapshot.to_parquet(output_path)

        # Verify file created
        assert output_path.exists(), "Snapshot file should be created"
        assert output_path.stat().st_size > 0, "Snapshot file should not be empty"

        # Load snapshot
        loaded_snapshot = LeagueSnapshot.from_parquet(output_path)

        # Validate metadata preserved
        assert loaded_snapshot.league_id == sample_snapshot.league_id
        assert loaded_snapshot.platform == sample_snapshot.platform
        assert loaded_snapshot.season == sample_snapshot.season
        assert loaded_snapshot.week == sample_snapshot.week
        assert abs(loaded_snapshot.data_quality_score - sample_snapshot.data_quality_score) < 0.01

        # Validate teams preserved
        assert len(loaded_snapshot.teams) == len(sample_snapshot.teams)
        for orig, loaded in zip(sample_snapshot.teams, loaded_snapshot.teams):
            assert loaded.team_id == orig.team_id
            assert loaded.name == orig.name
            assert loaded.owner_name == orig.owner_name
            assert loaded.record.wins == orig.record.wins
            assert loaded.record.losses == orig.record.losses
            assert abs(loaded.points_for - orig.points_for) < 0.01

        # Validate rosters preserved
        assert len(loaded_snapshot.rosters) == len(sample_snapshot.rosters)
        for orig, loaded in zip(sample_snapshot.rosters, loaded_snapshot.rosters):
            assert loaded.team_id == orig.team_id
            assert set(loaded.all_players) == set(orig.all_players)
            assert set(loaded.starters) == set(orig.starters)
            assert set(loaded.bench) == set(orig.bench)

        # Validate weekly scores preserved
        assert len(loaded_snapshot.weekly_scores) == len(sample_snapshot.weekly_scores)

    def test_7day_retention_cleanup(self, sample_snapshot, temp_snapshot_dir):
        """
        Test 7-day retention policy for snapshots.

        Validates:
        - Old snapshots (>7 days) are identified correctly
        - Current snapshots (<7 days) are preserved
        - Cleanup logic works as expected
        """
        # Create snapshots at different dates
        today = datetime.now()

        # Recent snapshot (3 days ago) - should be kept
        recent_date = today - timedelta(days=3)
        recent_dir = temp_snapshot_dir / recent_date.strftime("%Y-%m-%d")
        recent_dir.mkdir(parents=True, exist_ok=True)
        recent_path = recent_dir / "snapshot.parquet"
        sample_snapshot.to_parquet(recent_path)

        # Old snapshot (8 days ago) - should be deleted
        old_date = today - timedelta(days=8)
        old_dir = temp_snapshot_dir / old_date.strftime("%Y-%m-%d")
        old_dir.mkdir(parents=True, exist_ok=True)
        old_path = old_dir / "snapshot.parquet"
        sample_snapshot.to_parquet(old_path)

        # Very old snapshot (15 days ago) - should be deleted
        very_old_date = today - timedelta(days=15)
        very_old_dir = temp_snapshot_dir / very_old_date.strftime("%Y-%m-%d")
        very_old_dir.mkdir(parents=True, exist_ok=True)
        very_old_path = very_old_dir / "snapshot.parquet"
        sample_snapshot.to_parquet(very_old_path)

        # Verify all created
        assert recent_path.exists()
        assert old_path.exists()
        assert very_old_path.exists()

        # Simulate cleanup (7-day cutoff)
        cutoff_date = today - timedelta(days=7)

        for date_dir in temp_snapshot_dir.iterdir():
            if not date_dir.is_dir():
                continue

            try:
                snapshot_date = datetime.strptime(date_dir.name, "%Y-%m-%d")
                if snapshot_date < cutoff_date:
                    # Delete old snapshot
                    shutil.rmtree(date_dir)
            except ValueError:
                # Not a date directory, skip
                continue

        # Verify cleanup results
        assert recent_path.exists(), "Recent snapshot (3 days old) should be preserved"
        assert not old_path.exists(), "Old snapshot (8 days old) should be deleted"
        assert not very_old_path.exists(), "Very old snapshot (15 days old) should be deleted"

    def test_snapshot_date_property(self, sample_snapshot):
        """
        Test snapshot_date property for file naming.

        Validates:
        - snapshot_date returns YYYY-MM-DD format
        - Date is consistent with snapshot_timestamp
        """
        snapshot_date = sample_snapshot.snapshot_date

        # Should be YYYY-MM-DD format
        assert len(snapshot_date) == 10, "Date should be YYYY-MM-DD (10 chars)"
        assert snapshot_date[4] == '-', "Year-month separator should be '-'"
        assert snapshot_date[7] == '-', "Month-day separator should be '-'"

        # Should match snapshot_timestamp
        expected_date = sample_snapshot.snapshot_timestamp.strftime("%Y-%m-%d")
        assert snapshot_date == expected_date, "snapshot_date should match timestamp date"

    def test_snapshot_computed_properties(self, sample_snapshot):
        """
        Test computed properties on snapshot.

        Validates:
        - team_count reflects actual team count
        - total_players counts all unique players across rosters
        """
        assert sample_snapshot.team_count == 2, "Should have 2 teams"

        # Count unique players across all rosters
        all_players = set()
        for roster in sample_snapshot.rosters:
            all_players.update(roster.all_players)

        assert sample_snapshot.total_players == len(all_players), \
            f"total_players should be {len(all_players)}, got {sample_snapshot.total_players}"

    def test_multiple_snapshot_versions(self, sample_snapshot, temp_snapshot_dir):
        """
        Test storing multiple snapshots for same league (different dates).

        Validates:
        - Multiple snapshots can coexist
        - Each snapshot maintains independence
        - No data corruption between versions
        """
        # Create snapshots for 3 consecutive days
        base_date = datetime(2025, 9, 27)

        for day_offset in range(3):
            date = base_date + timedelta(days=day_offset)
            date_str = date.strftime("%Y-%m-%d")

            output_dir = temp_snapshot_dir / date_str
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / "snapshot.parquet"

            sample_snapshot.to_parquet(output_path)

        # Verify all snapshots exist
        date1_path = temp_snapshot_dir / "2025-09-27" / "snapshot.parquet"
        date2_path = temp_snapshot_dir / "2025-09-28" / "snapshot.parquet"
        date3_path = temp_snapshot_dir / "2025-09-29" / "snapshot.parquet"

        assert date1_path.exists()
        assert date2_path.exists()
        assert date3_path.exists()

        # Load and verify independence
        snapshot1 = LeagueSnapshot.from_parquet(date1_path)
        snapshot2 = LeagueSnapshot.from_parquet(date2_path)
        snapshot3 = LeagueSnapshot.from_parquet(date3_path)

        # All should have same league_id but can have different data
        assert snapshot1.league_id == sample_snapshot.league_id
        assert snapshot2.league_id == sample_snapshot.league_id
        assert snapshot3.league_id == sample_snapshot.league_id