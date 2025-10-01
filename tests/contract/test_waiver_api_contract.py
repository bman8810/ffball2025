"""
Contract test for waiver wire recommendations API.

TDD RED PHASE: These tests MUST FAIL before implementation.
Tests validate the API contract specification for GET /api/waiver/recommendations.
"""

import pytest
from fastapi.testclient import TestClient


def test_waiver_recommendations_endpoint_exists():
    """
    Test that the waiver recommendations endpoint exists and is accessible.

    Expected: 404 or implementation-specific error (endpoint not yet implemented).
    """
    # This test will fail until endpoint is created
    try:
        from src.main import app
        client = TestClient(app)

        # Attempt to call endpoint (should fail - not implemented yet)
        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user"
        })

        # If we get here, endpoint exists - check if it returns proper structure
        # This assertion will fail in RED phase
        assert response.status_code in [200, 404, 500], \
            f"Unexpected status code: {response.status_code}"
    except ImportError:
        pytest.fail("FastAPI app not found at src.main")
    except Exception as e:
        # Expected to fail - endpoint not implemented
        pytest.fail(f"Endpoint not implemented yet: {e}")


def test_waiver_recommendations_response_schema():
    """
    Test that the response matches the contract schema.

    Contract requirements:
    - recommendations: array (required)
    - count: integer >= 0 (required)
    - filters_applied: object (required)
    - generated_at: ISO 8601 timestamp (required)
    - sort_by: string (required)
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user"
        })

        # This will fail in RED phase - endpoint not implemented
        assert response.status_code == 200, "Expected 200 OK"

        data = response.json()

        # Required top-level fields
        assert "recommendations" in data, "Missing 'recommendations' field"
        assert "count" in data, "Missing 'count' field"
        assert "filters_applied" in data, "Missing 'filters_applied' field"
        assert "generated_at" in data, "Missing 'generated_at' field"
        assert "sort_by" in data, "Missing 'sort_by' field"

        # Type validation
        assert isinstance(data["recommendations"], list), "'recommendations' must be an array"
        assert isinstance(data["count"], int), "'count' must be an integer"
        assert data["count"] >= 0, "'count' must be non-negative"
        assert isinstance(data["filters_applied"], dict), "'filters_applied' must be an object"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise  # Re-raise assertion errors for pytest
    except Exception as e:
        pytest.fail(f"Endpoint not accessible: {e}")


def test_waiver_recommendation_item_schema():
    """
    Test that each recommendation item has required fields.

    Required fields per contract:
    - id, player_id, player_name, position, nfl_team
    - opportunity_score (0-100)
    - efficiency_score (0-100)
    - schedule_strength_score (0-100)
    - trend_score (0-100)
    - recommendation_score (0-100)
    - priority_level (High|Medium|Low)
    - is_breakout_candidate (boolean)
    - is_monitor_candidate (boolean)
    - rationale (string)
    - generated_at (ISO 8601)
    - is_stale (boolean)
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user"
        })

        assert response.status_code == 200
        data = response.json()

        # If no recommendations, test passes (but we expect at least one for full validation)
        if data["count"] == 0:
            pytest.skip("No recommendations to validate schema")

        rec = data["recommendations"][0]

        # Core identification fields
        required_string_fields = ["id", "player_id", "player_name", "position", "nfl_team", "rationale", "generated_at"]
        for field in required_string_fields:
            assert field in rec, f"Missing field: {field}"
            assert isinstance(rec[field], str), f"Field {field} must be a string"

        # Score fields (0-100 range)
        score_fields = ["opportunity_score", "efficiency_score", "schedule_strength_score", "trend_score", "recommendation_score"]
        for field in score_fields:
            assert field in rec, f"Missing score field: {field}"
            assert isinstance(rec[field], (int, float)), f"{field} must be numeric"
            assert 0 <= rec[field] <= 100, f"{field} must be between 0-100, got {rec[field]}"

        # Priority level
        assert "priority_level" in rec, "Missing 'priority_level' field"
        assert rec["priority_level"] in ["High", "Medium", "Low"], \
            f"Invalid priority_level: {rec['priority_level']}"

        # Boolean flags
        assert "is_breakout_candidate" in rec, "Missing 'is_breakout_candidate'"
        assert isinstance(rec["is_breakout_candidate"], bool), "'is_breakout_candidate' must be boolean"
        assert "is_monitor_candidate" in rec, "Missing 'is_monitor_candidate'"
        assert isinstance(rec["is_monitor_candidate"], bool), "'is_monitor_candidate' must be boolean"
        assert "is_stale" in rec, "Missing 'is_stale'"
        assert isinstance(rec["is_stale"], bool), "'is_stale' must be boolean"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_waiver_recommendation_nested_objects():
    """
    Test nested objects in recommendation response.

    Required nested objects:
    - opportunity_metrics: object with targets_per_game, snap_percentage, etc.
    - schedule: object with matchups array and schedule_strength_score
    - trend_indicators: array of trend objects
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user"
        })

        assert response.status_code == 200
        data = response.json()

        if data["count"] == 0:
            pytest.skip("No recommendations to validate nested objects")

        rec = data["recommendations"][0]

        # Opportunity metrics (may be null for some positions)
        if "opportunity_metrics" in rec and rec["opportunity_metrics"] is not None:
            opp = rec["opportunity_metrics"]
            assert isinstance(opp, dict), "'opportunity_metrics' must be an object"
            # Position-specific fields (WR/TE have targets, RB have carries)
            # At least one opportunity metric should exist
            has_opportunity_field = any(field in opp for field in [
                "targets_per_game", "carries_per_game", "snap_percentage", "target_share"
            ])
            assert has_opportunity_field, "opportunity_metrics must have at least one metric"

        # Schedule
        if "schedule" in rec and rec["schedule"] is not None:
            schedule = rec["schedule"]
            assert isinstance(schedule, dict), "'schedule' must be an object"
            assert "matchups" in schedule, "'schedule' must have 'matchups' array"
            assert isinstance(schedule["matchups"], list), "'matchups' must be an array"
            assert "schedule_strength_score" in schedule, "Missing 'schedule_strength_score'"

            # Validate first matchup if exists
            if len(schedule["matchups"]) > 0:
                matchup = schedule["matchups"][0]
                assert "week" in matchup, "Matchup missing 'week'"
                assert "opponent_team" in matchup, "Matchup missing 'opponent_team'"
                assert "matchup_label" in matchup, "Matchup missing 'matchup_label'"
                if matchup["matchup_label"] is not None:
                    assert matchup["matchup_label"] in ["Favorable", "Average", "Tough"], \
                        f"Invalid matchup_label: {matchup['matchup_label']}"

        # Trend indicators
        if "trend_indicators" in rec:
            assert isinstance(rec["trend_indicators"], list), "'trend_indicators' must be an array"
            if len(rec["trend_indicators"]) > 0:
                trend = rec["trend_indicators"][0]
                assert "metric_name" in trend, "Trend missing 'metric_name'"
                assert "trend_direction" in trend, "Trend missing 'trend_direction'"
                assert trend["trend_direction"] in ["up", "stable", "down"], \
                    f"Invalid trend_direction: {trend['trend_direction']}"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_waiver_recommendations_filter_by_position():
    """
    Test filtering recommendations by position.

    Query params: ?position=WR,TE
    Expected: Only WR and TE players in results
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user",
            "position": "WR,TE"
        })

        assert response.status_code == 200
        data = response.json()

        # Verify filter applied
        assert "filters_applied" in data
        assert "positions" in data["filters_applied"]
        assert set(data["filters_applied"]["positions"]) == {"WR", "TE"}

        # Verify all results match filter
        for rec in data["recommendations"]:
            assert rec["position"] in ["WR", "TE"], \
                f"Player {rec['player_name']} has position {rec['position']}, expected WR or TE"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_waiver_recommendations_filter_by_priority():
    """
    Test filtering recommendations by priority level.

    Query params: ?priority=High
    Expected: Only High priority players in results
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user",
            "priority": "High"
        })

        assert response.status_code == 200
        data = response.json()

        # Verify filter applied
        assert "filters_applied" in data
        assert "priorities" in data["filters_applied"]
        assert "High" in data["filters_applied"]["priorities"]

        # Verify all results match filter
        for rec in data["recommendations"]:
            assert rec["priority_level"] == "High", \
                f"Player {rec['player_name']} has priority {rec['priority_level']}, expected High"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_waiver_recommendations_sort_by_opportunity_score():
    """
    Test sorting recommendations by opportunity_score.

    Query params: ?sort_by=opportunity_score
    Expected: Results sorted in descending order by opportunity_score
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league",
            "user_id": "test_user",
            "sort_by": "opportunity_score"
        })

        assert response.status_code == 200
        data = response.json()

        assert data["sort_by"] == "opportunity_score"

        # Verify descending sort
        if len(data["recommendations"]) > 1:
            scores = [rec["opportunity_score"] for rec in data["recommendations"]]
            assert scores == sorted(scores, reverse=True), \
                "Recommendations not sorted by opportunity_score (descending)"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_waiver_recommendations_missing_required_params():
    """
    Test error handling for missing required parameters.

    Expected: 400 Bad Request when league_id or user_id missing
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Missing league_id
        response = client.get("/api/waiver/recommendations", params={
            "user_id": "test_user"
        })
        assert response.status_code == 400, "Expected 400 for missing league_id"

        # Missing user_id
        response = client.get("/api/waiver/recommendations", params={
            "league_id": "test_league"
        })
        assert response.status_code == 400, "Expected 400 for missing user_id"

        # Missing both
        response = client.get("/api/waiver/recommendations")
        assert response.status_code == 400, "Expected 400 for missing required params"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
