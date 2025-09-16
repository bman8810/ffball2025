#!/usr/bin/env python3
"""
Quick validation script for development tooling setup.
"""

import subprocess
import sys
import os
from pathlib import Path


def run_check(description: str, command: str) -> bool:
    """Run a validation check."""
    print(f"🔧 {description}...")
    try:
        result = subprocess.run(
            command, shell=True, check=True, capture_output=True, text=True
        )
        print(f"   ✅ Success")
        return True
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Failed: {e.stderr.strip() if e.stderr else str(e)}")
        return False


def main():
    """Validate tooling setup."""
    print("🔍 Validating Python tooling configuration...\n")

    checks = [
        ("Configuration files exist", "test -f .flake8 && test -f .isort.cfg && test -f mypy.ini && test -f pytest.ini"),
        ("Package imports work", "PYTHONPATH=src python3 -c 'import ffball2025; print(ffball2025.__version__)'"),
        ("Pytest configuration works", "python3 -m pytest tests/unit/test_basic.py -q"),
        ("Python syntax validation", "python3 -m py_compile src/ffball2025/__init__.py"),
    ]

    all_passed = True
    for description, command in checks:
        if not run_check(description, command):
            all_passed = False
        print()

    if all_passed:
        print("🎉 All tooling validation checks passed!")
        print("\n📋 Available development commands:")
        print("   make help            # Show all available commands")
        print("   make validate-dev    # Run comprehensive tooling validation")
        print("   make test            # Run test suite")
        print("   make lint            # Run code linting")
        print("   make format          # Format code")
        print("   make setup           # Complete project setup")
    else:
        print("❌ Some tooling validation checks failed.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())