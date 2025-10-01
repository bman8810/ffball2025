"""
Contract test for scoring configuration API.

TDD RED PHASE: These tests MUST FAIL before implementation.
Tests validate the API contract specification for scoring weight configuration endpoints.
"""

import pytest
from fastapi.testclient import TestClient


def test_get_scoring_weights_endpoint_exists():
    """
    Test that the GET scoring weights endpoint exists.

    Expected: 404 or implementation-specific error (endpoint not yet implemented).
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Attempt to call endpoint (should fail - not implemented yet)
        response = client.get("/api/config/scoring-weights/test_user")

        # If we get here, endpoint exists - check response
        assert response.status_code in [200, 404, 500], \
            f"Unexpected status code: {response.status_code}"
    except ImportError:
        pytest.fail("FastAPI app not found at src.main")
    except Exception as e:
        pytest.fail(f"Endpoint not implemented yet: {e}")


def test_get_scoring_weights_response_schema():
    """
    Test GET /api/config/scoring-weights/{user_id} response schema.

    Contract requirements:
    - user_id: string (required)
    - league_id: string or null (required)
    - opportunity_weight_pct: float 0-100 (required)
    - efficiency_weight_pct: float 0-100 (required)
    - schedule_weight_pct: float 0-100 (required)
    - trend_weight_pct: float 0-100 (required)
    - positional_need_weight_pct: float 0-100 (required)
    - is_custom: boolean (required)
    - updated_at: ISO 8601 timestamp or null (required)
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/config/scoring-weights/test_user")

        assert response.status_code == 200, "Expected 200 OK"
        data = response.json()

        # Required fields
        required_fields = [
            "user_id", "league_id", "opportunity_weight_pct", "efficiency_weight_pct",
            "schedule_weight_pct", "trend_weight_pct", "positional_need_weight_pct",
            "is_custom", "updated_at"
        ]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"

        # Type validation
        assert isinstance(data["user_id"], str), "'user_id' must be a string"
        assert data["league_id"] is None or isinstance(data["league_id"], str), \
            "'league_id' must be string or null"
        assert isinstance(data["is_custom"], bool), "'is_custom' must be boolean"

        # Weight validation (0-100 range)
        weight_fields = [
            "opportunity_weight_pct", "efficiency_weight_pct", "schedule_weight_pct",
            "trend_weight_pct", "positional_need_weight_pct"
        ]
        for field in weight_fields:
            assert isinstance(data[field], (int, float)), f"{field} must be numeric"
            assert 0 <= data[field] <= 100, \
                f"{field} must be 0-100, got {data[field]}"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_get_scoring_weights_default_values():
    """
    Test that default scoring weights are returned for first-time users.

    Default weights: 35/25/20/15/5
    is_custom: false
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Request for a new user (should return defaults)
        response = client.get("/api/config/scoring-weights/new_user_123")

        assert response.status_code == 200
        data = response.json()

        # Check default values
        assert data["opportunity_weight_pct"] == 35.0, "Default opportunity weight should be 35%"
        assert data["efficiency_weight_pct"] == 25.0, "Default efficiency weight should be 25%"
        assert data["schedule_weight_pct"] == 20.0, "Default schedule weight should be 20%"
        assert data["trend_weight_pct"] == 15.0, "Default trend weight should be 15%"
        assert data["positional_need_weight_pct"] == 5.0, "Default positional need weight should be 5%"
        assert data["is_custom"] is False, "Default config should have is_custom=false"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_get_scoring_weights_sum_validation():
    """
    Test that weights sum to 100%.

    Validation: sum of all weight percentages must equal 100.0 (±0.01 tolerance)
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/config/scoring-weights/test_user")

        assert response.status_code == 200
        data = response.json()

        # Calculate sum
        total = (
            data["opportunity_weight_pct"] +
            data["efficiency_weight_pct"] +
            data["schedule_weight_pct"] +
            data["trend_weight_pct"] +
            data["positional_need_weight_pct"]
        )

        # Validate sum equals 100% (with tolerance for floating-point precision)
        assert abs(total - 100.0) < 0.01, \
            f"Weights must sum to 100%, got {total}%"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_put_scoring_weights_endpoint():
    """
    Test PUT /api/config/scoring-weights/{user_id} endpoint.

    Expected: Update scoring weights and return updated configuration.
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Update weights
        custom_weights = {
            "league_id": None,
            "opportunity_weight_pct": 40.0,
            "efficiency_weight_pct": 30.0,
            "schedule_weight_pct": 15.0,
            "trend_weight_pct": 10.0,
            "positional_need_weight_pct": 5.0
        }

        response = client.put("/api/config/scoring-weights/test_user", json=custom_weights)

        assert response.status_code == 200, "Expected 200 OK"
        data = response.json()

        # Verify updated values
        assert data["user_id"] == "test_user"
        assert data["opportunity_weight_pct"] == 40.0
        assert data["efficiency_weight_pct"] == 30.0
        assert data["schedule_weight_pct"] == 15.0
        assert data["trend_weight_pct"] == 10.0
        assert data["positional_need_weight_pct"] == 5.0
        assert data["is_custom"] is True, "Custom weights should set is_custom=true"
        assert "updated_at" in data, "Missing updated_at timestamp"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_put_scoring_weights_validation_sum_not_100():
    """
    Test PUT validation: weights must sum to 100%.

    Expected: 400 Bad Request when weights don't sum to 100%
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Invalid weights (sum = 95%)
        invalid_weights = {
            "league_id": None,
            "opportunity_weight_pct": 40.0,
            "efficiency_weight_pct": 30.0,
            "schedule_weight_pct": 15.0,
            "trend_weight_pct": 10.0,
            "positional_need_weight_pct": 0.0  # Sum = 95%
        }

        response = client.put("/api/config/scoring-weights/test_user", json=invalid_weights)

        assert response.status_code == 400, "Expected 400 Bad Request for invalid weights"
        error_data = response.json()
        assert "error" in error_data, "Error response should have 'error' field"
        assert "100" in error_data["error"], "Error message should mention 100%"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_put_scoring_weights_validation_negative_weight():
    """
    Test PUT validation: weights must be non-negative.

    Expected: 400 Bad Request when any weight is negative
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Invalid weights (negative value)
        invalid_weights = {
            "league_id": None,
            "opportunity_weight_pct": 40.0,
            "efficiency_weight_pct": 30.0,
            "schedule_weight_pct": 20.0,
            "trend_weight_pct": 15.0,
            "positional_need_weight_pct": -5.0  # Invalid: negative
        }

        response = client.put("/api/config/scoring-weights/test_user", json=invalid_weights)

        assert response.status_code in [400, 422], \
            "Expected 400/422 for negative weight"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_put_scoring_weights_validation_over_100():
    """
    Test PUT validation: individual weights must not exceed 100%.

    Expected: 400/422 when any weight exceeds 100%
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Invalid weights (one exceeds 100%)
        invalid_weights = {
            "league_id": None,
            "opportunity_weight_pct": 150.0,  # Invalid: >100
            "efficiency_weight_pct": -20.0,
            "schedule_weight_pct": -20.0,
            "trend_weight_pct": -10.0,
            "positional_need_weight_pct": 0.0
        }

        response = client.put("/api/config/scoring-weights/test_user", json=invalid_weights)

        assert response.status_code in [400, 422], \
            "Expected 400/422 for weight >100%"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_post_reset_scoring_weights_endpoint():
    """
    Test POST /api/config/scoring-weights/{user_id}/reset endpoint.

    Expected: Reset weights to defaults (35/25/20/15/5), set is_custom=false
    """
    try:
        from src.main import app
        client = TestClient(app)

        # First, set custom weights
        custom_weights = {
            "league_id": None,
            "opportunity_weight_pct": 40.0,
            "efficiency_weight_pct": 30.0,
            "schedule_weight_pct": 15.0,
            "trend_weight_pct": 10.0,
            "positional_need_weight_pct": 5.0
        }
        client.put("/api/config/scoring-weights/test_user_reset", json=custom_weights)

        # Now reset
        response = client.post("/api/config/scoring-weights/test_user_reset/reset")

        assert response.status_code == 200, "Expected 200 OK"
        data = response.json()

        # Verify reset to defaults
        assert data["user_id"] == "test_user_reset"
        assert data["opportunity_weight_pct"] == 35.0, "Should reset to default 35%"
        assert data["efficiency_weight_pct"] == 25.0, "Should reset to default 25%"
        assert data["schedule_weight_pct"] == 20.0, "Should reset to default 20%"
        assert data["trend_weight_pct"] == 15.0, "Should reset to default 15%"
        assert data["positional_need_weight_pct"] == 5.0, "Should reset to default 5%"
        assert data["is_custom"] is False, "Reset should set is_custom=false"
        assert "updated_at" in data, "Missing updated_at timestamp"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_get_scoring_weights_with_league_id():
    """
    Test GET with league_id query parameter for league-specific config.

    Expected: Return league-specific config if exists, otherwise default
    """
    try:
        from src.main import app
        client = TestClient(app)

        response = client.get("/api/config/scoring-weights/test_user", params={
            "league_id": "league_123"
        })

        assert response.status_code == 200
        data = response.json()

        # Should return config (default or league-specific)
        assert data["user_id"] == "test_user"
        # league_id may be None (global) or "league_123" (league-specific)

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


def test_is_custom_flag_auto_calculated():
    """
    Test that is_custom flag is automatically set based on weight comparison to defaults.

    Expected:
    - is_custom=false when weights match defaults (35/25/20/15/5)
    - is_custom=true when weights differ from defaults
    """
    try:
        from src.main import app
        client = TestClient(app)

        # Set weights to exactly match defaults
        default_weights = {
            "league_id": None,
            "opportunity_weight_pct": 35.0,
            "efficiency_weight_pct": 25.0,
            "schedule_weight_pct": 20.0,
            "trend_weight_pct": 15.0,
            "positional_need_weight_pct": 5.0
        }

        response = client.put("/api/config/scoring-weights/test_user_custom", json=default_weights)
        assert response.status_code == 200
        data = response.json()
        assert data["is_custom"] is False, "Matching defaults should set is_custom=false"

        # Now set custom weights
        custom_weights = {
            "league_id": None,
            "opportunity_weight_pct": 40.0,
            "efficiency_weight_pct": 25.0,
            "schedule_weight_pct": 20.0,
            "trend_weight_pct": 10.0,
            "positional_need_weight_pct": 5.0
        }

        response = client.put("/api/config/scoring-weights/test_user_custom", json=custom_weights)
        assert response.status_code == 200
        data = response.json()
        assert data["is_custom"] is True, "Non-default weights should set is_custom=true"

    except ImportError:
        pytest.fail("FastAPI app not found")
    except AssertionError:
        raise
    except Exception as e:
        pytest.fail(f"Test failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
