"""Integration test for weekly data refresh workflow.

Tests the complete workflow from the quickstart guide: weekly refresh should
complete within 30 minutes and update all NFL data domains.
"""

import pytest
from datetime import datetime, timedelta

# These imports will fail until implemented (RED phase of TDD)
from dagster import materialize
from src.assets.teams_asset import nfl_teams_asset  # Will fail - not implemented yet
from src.assets.rosters_asset import current_rosters_asset  # Will fail - not implemented yet
from src.assets.schedule_asset import weekly_schedule_asset  # Will fail - not implemented yet
from src.assets.vegas_lines_asset import vegas_lines_asset  # Will fail - not implemented yet
from src.assets.injuries_asset import injury_reports_asset  # Will fail - not implemented yet
from src.lib.duckdb_analytics import DuckDBAnalytics  # Will fail - not implemented yet


@pytest.mark.integration
class TestWeeklyRefreshWorkflow:
    """Test weekly data refresh integration workflow."""

    def test_weekly_refresh_completes_within_30_minutes(self):
        """Test that weekly refresh completes within 30 minute requirement."""
        start_time = datetime.now()

        # Trigger weekly refresh (will fail - assets not implemented)
        result = materialize([
            nfl_teams_asset,
            current_rosters_asset,
            weekly_schedule_asset,
            vegas_lines_asset,
            injury_reports_asset
        ])

        end_time = datetime.now()
        duration = end_time - start_time

        # Verify materialization succeeded
        assert result.success, "Weekly refresh materialization should succeed"

        # Verify 30-minute requirement
        assert duration < timedelta(minutes=30), f"Weekly refresh took too long: {duration}"

    def test_data_freshness_after_refresh(self):
        """Test that all data domains have fresh data after refresh."""
        # Connect to analytics database
        analytics = DuckDBAnalytics()  # Will fail - not implemented yet

        # Check data freshness for each domain
        freshness_check = analytics.execute_query("""
            SELECT
                'teams' as domain,
                MAX(updated_at) as last_update
            FROM teams
            UNION ALL
            SELECT
                'players' as domain,
                MAX(updated_at) as last_update
            FROM players
            UNION ALL
            SELECT
                'injuries' as domain,
                MAX(report_date) as last_update
            FROM injury_reports
        """)

        current_time = datetime.now()

        for domain, last_update in freshness_check:
            hours_old = (current_time - last_update).total_seconds() / 3600
            assert hours_old < 1, f"{domain} data is {hours_old:.1f} hours old, should be < 1 hour"

    def test_data_consistency_across_domains(self):
        """Test that data is consistent across domains after refresh."""
        analytics = DuckDBAnalytics()

        # Verify all teams have players
        team_player_check = analytics.execute_query("""
            SELECT t.team_id, COUNT(p.player_id) as player_count
            FROM teams t
            LEFT JOIN players p ON t.team_id = p.team_id
            GROUP BY t.team_id
            HAVING COUNT(p.player_id) < 40
        """)

        assert len(team_player_check) == 0, "All teams should have at least 40 players"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])