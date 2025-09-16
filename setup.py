from setuptools import setup, find_packages

setup(
    name="ffball2025",
    version="0.1.0",
    description="League-aware fantasy football projection system",
    author="Fantasy Football Analytics",
    author_email="admin@ffball2025.com",
    url="https://github.com/ffball2025/ffball2025",
    packages=find_packages(include=["ffball2025*", "orchestration*"]),
    python_requires=">=3.9",
    install_requires=[
        "pandas>=2.0.0",
        "numpy>=1.24.0",
        "scipy>=1.10.0",
        "sqlalchemy>=2.0.0",
        "psycopg2-binary>=2.9.0",
        "alembic>=1.11.0",
        "dagster>=1.4.0",
        "dagster-webserver>=1.4.0",
        "dagster-postgres>=0.20.0",
        "pydantic>=2.0.0",
        "pyyaml>=6.0",
        "python-dotenv>=1.0.0",
        "requests>=2.31.0",
        "pytz>=2023.3",
        "scikit-learn>=1.3.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "memory-profiler>=0.60.0",
            "black>=23.0.0",
            "isort>=5.12.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
        ],
        "duckdb": [
            "duckdb>=0.8.0",
        ],
    },
)