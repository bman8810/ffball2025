#!/usr/bin/env python3
"""
Validation script to ensure the Python project is properly initialized.
"""

import sys
import os

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def validate_project_setup():
    """Validate all project components are properly set up."""

    print("🔍 Validating Fantasy Football 2025 Project Setup...")

    # Test main package import
    try:
        import ffball2025
        print(f"✅ Main package: ffball2025 v{ffball2025.__version__}")
    except ImportError as e:
        print(f"❌ Main package import failed: {e}")
        return False

    # Test submodule imports
    modules_to_test = [
        'ffball2025.data',
        'ffball2025.projections',
        'ffball2025.views',
        'ffball2025.config',
        'ffball2025.utils',
        'ffball2025.api'
    ]

    for module in modules_to_test:
        try:
            __import__(module)
            print(f"✅ Module: {module}")
        except ImportError as e:
            print(f"❌ Module import failed: {module} - {e}")
            return False

    # Test orchestration package
    try:
        import orchestration.fantasy_orchestrator
        print("✅ Orchestration: orchestration.fantasy_orchestrator")
    except ImportError as e:
        print(f"❌ Orchestration import failed: {e}")
        return False

    # Test configuration loading
    try:
        import yaml
        with open('config.yaml', 'r') as f:
            config = yaml.safe_load(f)

        required_sections = ['league', 'model', 'scheduling', 'data_sources', 'monitoring', 'database']
        for section in required_sections:
            if section not in config:
                print(f"❌ Missing config section: {section}")
                return False

        print("✅ Configuration: config.yaml loaded successfully")
    except Exception as e:
        print(f"❌ Configuration loading failed: {e}")
        return False

    # Check project files exist
    required_files = [
        'requirements.txt',
        'setup.py',
        'config.yaml',
        'docker-compose.yml',
        'Dockerfile',
        'workspace.yaml',
        'pytest.ini',
        'pyproject.toml',
        'Makefile',
        'README.md',
        '.gitignore'
    ]

    for file in required_files:
        if os.path.exists(file):
            print(f"✅ Project file: {file}")
        else:
            print(f"❌ Missing project file: {file}")
            return False

    print("\n🎉 Project setup validation successful!")
    print("📝 Next steps:")
    print("   1. Set up virtual environment: python -m venv venv && source venv/bin/activate")
    print("   2. Install dependencies: pip install -r requirements.txt")
    print("   3. Install in dev mode: pip install -e .")
    print("   4. Start development: make setup")

    return True

if __name__ == "__main__":
    success = validate_project_setup()
    sys.exit(0 if success else 1)