"""Integration test for Vegas lines market update workflow.

Tests that betting lines are updated within 1 hour and reflect current market consensus.
"""

import pytest
from datetime import datetime, timedelta

# These imports will fail until implemented (RED phase of TDD)
from dagster import materialize
from src.assets.vegas_lines_asset import vegas_lines_asset  # Will fail - not implemented yet
from src.lib.duckdb_analytics import DuckDBAnalytics  # Will fail - not implemented yet


@pytest.mark.integration
class TestVegasUpdateWorkflow:
    """Test Vegas lines market update integration workflow."""

    def test_vegas_lines_update_within_1_hour(self):
        """Test that Vegas lines update within 1 hour requirement."""
        start_time = datetime.now()

        # Trigger vegas lines refresh
        result = materialize([vegas_lines_asset])

        end_time = datetime.now()
        duration = end_time - start_time

        # Verify completion and timing
        assert result.success, "Vegas lines update should succeed"
        assert duration < timedelta(hours=1), f"Vegas lines update took too long: {duration}"

    def test_line_coverage_after_update(self):
        """Test that upcoming games have adequate line coverage."""
        analytics = DuckDBAnalytics()

        # Check line coverage for upcoming games
        coverage = analytics.execute_query("""
            SELECT
                g.game_id,
                COUNT(DISTINCT vl.sportsbook) as sportsbook_count,
                COUNT(DISTINCT vl.line_type) as line_types
            FROM games g
            LEFT JOIN vegas_lines vl ON g.game_id = vl.game_id
            WHERE g.game_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
              AND g.game_status = 'Scheduled'
            GROUP BY g.game_id
        """)

        for game_id, sportsbook_count, line_types in coverage:
            assert sportsbook_count >= 1, f"No lines found for {game_id}"
            assert line_types >= 2, f"Insufficient line types for {game_id}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])