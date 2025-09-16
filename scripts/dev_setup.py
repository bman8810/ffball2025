#!/usr/bin/env python3
"""
Development setup and validation script.
"""

import subprocess
import sys
import os
from pathlib import Path


def run_command(cmd: str, description: str) -> bool:
    """Run a command and return success status."""
    print(f"🔧 {description}...")
    try:
        result = subprocess.run(
            cmd, shell=True, check=True, capture_output=True, text=True
        )
        if result.stdout.strip():
            print(f"   {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"   ❌ Error: {e.stderr.strip() if e.stderr else str(e)}")
        return False


def check_tool_availability() -> bool:
    """Check if all development tools are available."""
    tools = {
        "python3": "Python interpreter",
        "pytest": "Testing framework",
        "black": "Code formatter",
        "isort": "Import sorter",
        "flake8": "Code linter",
        "mypy": "Type checker"
    }

    print("🔍 Checking tool availability...")
    all_available = True

    for tool, description in tools.items():
        if run_command(f"which {tool}", f"Checking {description}"):
            print(f"   ✅ {tool}")
        else:
            print(f"   ❌ {tool} not found")
            all_available = False

    return all_available


def validate_configuration_files() -> bool:
    """Validate that all configuration files are present and valid."""
    config_files = [
        ".flake8",
        ".isort.cfg",
        "mypy.ini",
        "pytest.ini",
        "pyproject.toml",
        ".pre-commit-config.yaml"
    ]

    print("📋 Validating configuration files...")
    all_valid = True

    for config_file in config_files:
        if Path(config_file).exists():
            print(f"   ✅ {config_file}")
        else:
            print(f"   ❌ Missing: {config_file}")
            all_valid = False

    return all_valid


def test_code_formatting() -> bool:
    """Test code formatting tools."""
    print("🎨 Testing code formatting...")

    # Create a simple test file
    test_file = "temp_test_format.py"
    test_content = '''# Test file for formatting
import os,sys
import pandas
def test_function(x,y):
    result=x+y
    return result
'''

    try:
        with open(test_file, 'w') as f:
            f.write(test_content)

        # Test black
        if not run_command(f"black --check {test_file}", "Testing black formatter"):
            # Format and check again
            run_command(f"black {test_file}", "Formatting with black")

        # Test isort
        run_command(f"isort --check-only {test_file}", "Testing isort")

        # Test flake8 (may have warnings, that's ok)
        run_command(f"flake8 {test_file}", "Testing flake8 linter")

        return True

    finally:
        # Clean up
        if os.path.exists(test_file):
            os.remove(test_file)


def test_pytest_configuration() -> bool:
    """Test pytest configuration."""
    print("🧪 Testing pytest configuration...")

    # Create a simple test
    os.makedirs("tests/unit", exist_ok=True)
    test_file = "tests/unit/test_dev_setup.py"
    test_content = '''
def test_basic_functionality():
    """Test that basic testing works."""
    assert 1 + 1 == 2


def test_imports():
    """Test that we can import our main package."""
    import sys
    sys.path.insert(0, "src")
    import ffball2025
    assert ffball2025.__version__ == "0.1.0"
'''

    try:
        with open(test_file, 'w') as f:
            f.write(test_content)

        # Run pytest with our configuration
        return run_command("python3 -m pytest tests/unit/test_dev_setup.py -v", "Running test suite")

    finally:
        # Clean up
        if os.path.exists(test_file):
            os.remove(test_file)


def main():
    """Main development setup validation."""
    print("🚀 Fantasy Football 2025 - Development Tooling Validation\n")

    all_checks_passed = True

    # Check tool availability
    if not check_tool_availability():
        print("\n❌ Some development tools are missing. Install with:")
        print("   pip install -r requirements.txt")
        all_checks_passed = False

    print()

    # Validate configuration files
    if not validate_configuration_files():
        all_checks_passed = False

    print()

    # Test formatting tools
    if not test_code_formatting():
        all_checks_passed = False

    print()

    # Test pytest
    if not test_pytest_configuration():
        all_checks_passed = False

    print("\n" + "="*60)
    if all_checks_passed:
        print("🎉 All development tooling validated successfully!")
        print("\n📝 Available development commands:")
        print("   make format          # Format code with black and isort")
        print("   make lint            # Run linting with flake8 and mypy")
        print("   make test            # Run test suite")
        print("   make format-check    # Check formatting without changes")
        print("   make dev             # Start development environment")
    else:
        print("❌ Some validation checks failed. Please fix the issues above.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())