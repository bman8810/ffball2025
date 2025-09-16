"""Basic tests to validate pytest configuration."""

import sys
import os

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))


def test_basic_functionality():
    """Test that basic testing works."""
    assert 1 + 1 == 2


def test_package_import():
    """Test that we can import our main package."""
    import ffball2025
    assert ffball2025.__version__ == "0.1.0"


def test_submodule_imports():
    """Test that submodules are importable."""
    import ffball2025.data
    import ffball2025.projections
    import ffball2025.config
    import ffball2025.utils
    import ffball2025.views
    import ffball2025.api

    # All imports successful
    assert True