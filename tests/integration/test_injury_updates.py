"""Integration test for injury update processing workflow.

Tests that injury updates are processed within 15 minutes and player statuses
are updated accordingly.
"""

import pytest
from datetime import datetime, timedelta

# These imports will fail until implemented (RED phase of TDD)
from dagster import materialize
from src.assets.injuries_asset import injury_reports_asset  # Will fail - not implemented yet
from src.lib.duckdb_analytics import DuckDBAnalytics  # Will fail - not implemented yet


@pytest.mark.integration
class TestInjuryUpdateWorkflow:
    """Test injury update processing integration workflow."""

    def test_injury_updates_within_15_minutes(self):
        """Test that injury updates complete within 15 minute requirement."""
        analytics = DuckDBAnalytics()

        # Record initial injury count
        initial_count = analytics.execute_query(
            "SELECT COUNT(*) FROM injury_reports WHERE report_date = CURRENT_DATE"
        )[0][0]

        start_time = datetime.now()

        # Trigger injury refresh
        result = materialize([injury_reports_asset])

        end_time = datetime.now()
        duration = end_time - start_time

        # Verify completion time and success
        assert result.success, "Injury update should succeed"
        assert duration < timedelta(minutes=15), f"Injury update took too long: {duration}"

        # Verify new data was processed
        updated_count = analytics.execute_query(
            "SELECT COUNT(*) FROM injury_reports WHERE report_date = CURRENT_DATE"
        )[0][0]

        # Should have same or more injury reports (new data)
        assert updated_count >= initial_count, "Should have processed injury data"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])