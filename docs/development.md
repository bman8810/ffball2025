# Fantasy Football Projection System - Development Guide

## Overview

This guide provides comprehensive instructions for setting up, developing, and contributing to the Fantasy Football Projection System. It covers everything from initial environment setup to advanced development workflows.

**Technology Stack**:
- **Language**: Python 3.11+
- **Framework**: Dagster (orchestration), FastAPI (web API)
- **Database**: PostgreSQL 14+ with SQLAlchemy ORM
- **Cache**: Redis 7+
- **Testing**: pytest, factory-boy
- **Deployment**: Docker, AWS ECS

---

## Table of Contents

- [Quick Start](#quick-start)
- [Development Environment Setup](#development-environment-setup)
- [Project Structure](#project-structure)
- [Database Setup](#database-setup)
- [Running the System](#running-the-system)
- [Testing](#testing)
- [Development Workflows](#development-workflows)
- [Adding New Features](#adding-new-features)
- [Code Style and Standards](#code-style-and-standards)
- [Debugging](#debugging)
- [Performance Guidelines](#performance-guidelines)
- [Deployment](#deployment)
- [Contributing](#contributing)

---

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- Redis 7+
- Git
- Docker (optional, for containerized development)

### 1-Minute Setup

```bash
# Clone repository
git clone https://github.com/ffball2025/projection-system.git
cd projection-system

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Setup environment
cp .env.example .env
# Edit .env with your database credentials

# Initialize database
alembic upgrade head

# Run tests to verify setup
pytest tests/ -x

# Start development server
dagster dev
```

Navigate to `http://localhost:3000` to see the Dagster UI.

---

## Development Environment Setup

### System Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| Python | 3.11 | 3.11+ |
| RAM | 8GB | 16GB+ |
| Storage | 10GB | 50GB+ (for historical data) |
| PostgreSQL | 14.0 | 15.0+ |
| Redis | 7.0 | 7.2+ |

### Option 1: Local Installation

#### Python Environment

```bash
# Install Python 3.11+ (using pyenv recommended)
pyenv install 3.11.5
pyenv global 3.11.5

# Create project virtual environment
python -m venv ~/.virtualenvs/ffball2025
source ~/.virtualenvs/ffball2025/bin/activate

# Upgrade pip and install tools
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

#### Database Setup (PostgreSQL)

**macOS (Homebrew)**:
```bash
brew install postgresql@15
brew services start postgresql@15

# Create database and user
psql postgres
CREATE DATABASE ffball2025_dev;
CREATE USER ffball_dev WITH ENCRYPTED PASSWORD 'dev_password';
GRANT ALL PRIVILEGES ON DATABASE ffball2025_dev TO ffball_dev;
\q
```

**Ubuntu/Debian**:
```bash
sudo apt update
sudo apt install postgresql-15 postgresql-contrib

sudo -u postgres createdb ffball2025_dev
sudo -u postgres createuser --interactive ffball_dev
sudo -u postgres psql -c "ALTER USER ffball_dev PASSWORD 'dev_password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE ffball2025_dev TO ffball_dev;"
```

#### Redis Setup

**macOS (Homebrew)**:
```bash
brew install redis
brew services start redis
```

**Ubuntu/Debian**:
```bash
sudo apt install redis-server
sudo systemctl start redis-server
sudo systemctl enable redis-server
```

### Option 2: Docker Development

```bash
# Use Docker Compose for all services
docker-compose -f docker-compose.dev.yml up -d

# Install Python dependencies in your local environment
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Database will be available at localhost:5432
# Redis will be available at localhost:6379
```

### Environment Configuration

Create `.env` file in project root:

```bash
# .env
# Database
DATABASE_URL=postgresql://ffball_dev:dev_password@localhost:5432/ffball2025_dev

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=

# External APIs
EXTERNAL_API_KEY=your_dev_api_key_here
EXTERNAL_API_URL=https://api.external-provider.com

# Environment
DAGSTER_ENVIRONMENT=development
LOG_LEVEL=DEBUG

# Testing
TEST_DATABASE_URL=postgresql://ffball_dev:dev_password@localhost:5432/ffball2025_test
```

---

## Project Structure

```
ffball2025/
├── src/
│   └── ffball2025/
│       ├── data/               # Data models and ingestion
│       │   ├── models.py       # SQLAlchemy models
│       │   └── ingestion.py    # Data ingestion logic
│       ├── projections/        # Projection engines
│       │   ├── engine.py       # Main projection engine
│       │   └── scoring.py      # Fantasy scoring logic
│       ├── analysis/           # Analysis modules
│       │   ├── waiver.py       # Waiver wire analysis
│       │   ├── trade.py        # Trade analysis
│       │   └── roster.py       # Roster optimization
│       ├── views/              # Database views and UI data
│       │   └── build_views.py  # Materialized views builder
│       ├── api/                # REST API
│       │   ├── main.py         # FastAPI application
│       │   ├── routes/         # API route definitions
│       │   └── openapi_spec.yaml
│       ├── config/             # Configuration management
│       │   └── settings.py     # Pydantic settings
│       └── utils/              # Utility functions
│           └── database.py     # Database utilities
├── orchestration/
│   └── fantasy_orchestrator/   # Dagster orchestration
│       ├── defs.py            # Main definitions
│       ├── jobs.py            # Job definitions
│       ├── schedules.py       # Schedule definitions
│       ├── resources.py       # Resource definitions
│       ├── partitions.py      # Partition definitions
│       └── assets/            # Asset definitions
│           └── projections.py
├── tests/                     # Test suite
│   ├── unit/                 # Unit tests
│   ├── integration/          # Integration tests
│   └── backtesting/          # Backtesting tests
├── docs/                     # Documentation
├── migrations/               # Database migrations (Alembic)
├── scripts/                  # Utility scripts
├── docker/                   # Docker configurations
├── requirements.txt          # Production dependencies
├── requirements-dev.txt      # Development dependencies
├── pyproject.toml           # Python project configuration
├── pytest.ini              # Pytest configuration
├── alembic.ini             # Database migration configuration
└── README.md
```

---

## Database Setup

### Initial Migration

```bash
# Create initial migration (if not exists)
alembic revision --autogenerate -m "Initial migration"

# Apply migrations
alembic upgrade head

# Verify tables created
psql $DATABASE_URL -c "\dt"
```

### Adding New Models

1. **Define model in `src/ffball2025/data/models.py`**:
   ```python
   class NewModel(Base):
       __tablename__ = 'new_models'

       id = Column(Integer, primary_key=True)
       name = Column(String(100), nullable=False)
       created_at = Column(DateTime, default=datetime.utcnow)
   ```

2. **Create migration**:
   ```bash
   alembic revision --autogenerate -m "Add NewModel"
   ```

3. **Review and edit migration file** in `migrations/versions/`

4. **Apply migration**:
   ```bash
   alembic upgrade head
   ```

### Sample Data

```bash
# Load sample data for development
python scripts/load_sample_data.py

# Or use factories in tests
pytest tests/test_sample_data.py -v
```

---

## Running the System

### Development Mode

#### Start Dagster UI
```bash
# Terminal 1: Start Dagster daemon and UI
dagster dev

# Access at http://localhost:3000
```

#### Start API Server
```bash
# Terminal 2: Start FastAPI development server
uvicorn src.ffball2025.api.main:app --reload --port 8000

# Access at http://localhost:8000/docs for Swagger UI
```

#### Manual Asset Materialization
```bash
# Materialize specific asset
dagster asset materialize --select raw_player_data

# Materialize asset group
dagster asset materialize --select-group projections

# Run specific job
dagster job execute --job weekly_projections_job
```

### Production Simulation

```bash
# Use production-like configuration
DAGSTER_ENVIRONMENT=production dagster dev

# Or use Docker Compose
docker-compose -f docker-compose.prod.yml up
```

---

## Testing

### Test Categories

1. **Unit Tests**: Test individual functions and classes
2. **Integration Tests**: Test component interactions
3. **Backtesting Tests**: Test projection accuracy
4. **End-to-End Tests**: Test complete workflows

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src/ffball2025 --cov-report=html

# Run specific test category
pytest tests/unit/
pytest tests/integration/
pytest tests/backtesting/

# Run specific test file
pytest tests/unit/test_projection_engine.py -v

# Run specific test
pytest tests/unit/test_projection_engine.py::test_basic_projection_generation -v

# Run tests with different markers
pytest -m "not slow"  # Skip slow tests
pytest -m "integration"  # Run only integration tests
```

### Test Configuration

**pytest.ini**:
```ini
[tool:pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
markers =
    slow: marks tests as slow
    integration: marks tests as integration tests
    unit: marks tests as unit tests
    backtesting: marks tests as backtesting tests
addopts =
    --strict-markers
    --disable-warnings
    -ra
```

### Writing Tests

#### Unit Test Example

```python
# tests/unit/test_projection_engine.py
import pytest
from unittest.mock import Mock, patch

from src.ffball2025.projections.engine import ProjectionEngine

class TestProjectionEngine:

    @pytest.fixture
    def engine(self, db_session):
        return ProjectionEngine(
            db_session=db_session,
            run_id="test_run"
        )

    def test_basic_projection_generation(self, engine):
        # Mock data
        player_data = {
            'id': 1,
            'position': 'QB',
            'recent_stats': [
                {'pass_yards': 300, 'pass_touchdowns': 2}
            ]
        }

        # Test projection generation
        projections = engine.generate_projections([player_data])

        assert len(projections) == 1
        assert projections[0]['fantasy_points'] > 0
```

#### Integration Test Example

```python
# tests/integration/test_pipeline.py
def test_complete_projection_pipeline(db_session):
    """Test complete pipeline from ingestion to projections."""

    # Setup test data
    create_test_players(db_session)
    create_test_stats(db_session)

    # Run pipeline
    result = materialize_to_memory([
        raw_player_data,
        raw_stats_data,
        player_features,
        base_projections
    ])

    # Verify results
    assert result.success

    # Check database state
    projections = db_session.query(Projection).all()
    assert len(projections) > 0
```

### Test Data Management

```python
# tests/conftest.py
import pytest
from factory import Factory, Sequence, SubFactory

class PlayerFactory(Factory):
    class Meta:
        model = Player
        sqlalchemy_session = db_session

    name = Sequence(lambda n: f"Test Player {n}")
    position = "QB"
    team_id = SubFactory(TeamFactory)
    active = True

@pytest.fixture
def sample_player(db_session):
    return PlayerFactory()
```

---

## Development Workflows

### Feature Development

1. **Create Feature Branch**:
   ```bash
   git checkout -b feature/waiver-recommendations-v2
   ```

2. **Write Tests First** (TDD approach):
   ```bash
   # Create test file
   touch tests/unit/test_waiver_recommendations_v2.py

   # Write failing tests
   pytest tests/unit/test_waiver_recommendations_v2.py
   ```

3. **Implement Feature**:
   ```python
   # Implement minimum code to pass tests
   # Refactor and improve
   ```

4. **Run Full Test Suite**:
   ```bash
   pytest --cov=src/ffball2025
   ```

5. **Update Documentation**:
   ```bash
   # Update relevant docs
   # Add docstrings
   # Update API documentation if needed
   ```

### Bug Fix Workflow

1. **Reproduce Bug**:
   ```bash
   # Create test that reproduces the bug
   pytest tests/unit/test_bug_reproduction.py
   ```

2. **Fix Bug**:
   ```python
   # Make minimal fix to pass test
   ```

3. **Verify Fix**:
   ```bash
   # Run all related tests
   pytest tests/unit/test_projection_engine.py
   ```

4. **Regression Testing**:
   ```bash
   # Run full test suite
   pytest
   ```

### Code Review Process

1. **Self Review**:
   ```bash
   # Check code style
   black src/ tests/
   isort src/ tests/
   flake8 src/ tests/

   # Run tests
   pytest

   # Check typing
   mypy src/ffball2025/
   ```

2. **Create Pull Request**:
   - Include clear description
   - Link to related issues
   - Add screenshots for UI changes
   - Include test results

3. **Address Review Comments**:
   ```bash
   # Make requested changes
   git add .
   git commit -m "Address review comments"
   git push origin feature/branch-name
   ```

---

## Adding New Features

### Adding New Dagster Asset

1. **Define Asset**:
   ```python
   # orchestration/fantasy_orchestrator/assets/projections.py

   @asset(
       partitions_def=current_season_partitions.get_partition_keys(),
       group_name="analysis",
       compute_kind="python"
   )
   def new_analysis_asset(context, base_projections, database):
       """New analysis asset description."""

       with database.get_session() as session:
           # Implementation here
           pass

       return analysis_results
   ```

2. **Add to Definitions**:
   ```python
   # orchestration/fantasy_orchestrator/defs.py

   # Import new asset
   from .assets.projections import new_analysis_asset

   # Add to asset list
   all_assets = load_assets_from_modules([
       projection_assets,
       # new_analysis_asset will be included automatically
   ])
   ```

3. **Write Tests**:
   ```python
   # tests/unit/test_new_analysis_asset.py

   def test_new_analysis_asset(db_session, sample_projections):
       """Test new analysis asset."""

       # Test implementation
       pass
   ```

### Adding New API Endpoint

1. **Define Route**:
   ```python
   # src/ffball2025/api/routes/analysis.py

   from fastapi import APIRouter, Depends

   router = APIRouter(prefix="/analysis", tags=["analysis"])

   @router.get("/new-analysis")
   async def get_new_analysis(
       league_id: int,
       season: int,
       week: int,
       db: Session = Depends(get_db)
   ):
       """Get new analysis data."""

       # Implementation
       return {"data": analysis_results}
   ```

2. **Add to Main App**:
   ```python
   # src/ffball2025/api/main.py

   from .routes import analysis

   app.include_router(analysis.router, prefix="/v1")
   ```

3. **Update OpenAPI Spec**:
   ```yaml
   # src/ffball2025/api/openapi_spec.yaml

   paths:
     /analysis/new-analysis:
       get:
         summary: Get new analysis
         # Full specification
   ```

4. **Write Tests**:
   ```python
   # tests/unit/test_api_analysis.py

   def test_get_new_analysis(client, db_session):
       """Test new analysis endpoint."""

       response = client.get("/v1/analysis/new-analysis?league_id=1&season=2024&week=5")
       assert response.status_code == 200
   ```

### Adding New Data Model

1. **Define Model**:
   ```python
   # src/ffball2025/data/models.py

   class NewModel(Base):
       __tablename__ = 'new_models'

       id = Column(Integer, primary_key=True)
       # Other fields

       # Relationships
       player_id = Column(Integer, ForeignKey('players.id'))
       player = relationship("Player", back_populates="new_models")
   ```

2. **Update Related Models**:
   ```python
   # Add back_populates to related models
   class Player(Base):
       # ...
       new_models = relationship("NewModel", back_populates="player")
   ```

3. **Create Migration**:
   ```bash
   alembic revision --autogenerate -m "Add NewModel"
   alembic upgrade head
   ```

4. **Add Factory**:
   ```python
   # tests/factories.py

   class NewModelFactory(factory.Factory):
       class Meta:
           model = NewModel
           sqlalchemy_session = db_session

       # Field definitions
   ```

---

## Code Style and Standards

### Python Style Guide

We follow PEP 8 with some modifications:

- **Line length**: 100 characters (not 79)
- **String quotes**: Double quotes preferred
- **Import ordering**: isort configuration
- **Type hints**: Required for all public functions

### Code Formatting

```bash
# Format code with black
black src/ tests/

# Sort imports
isort src/ tests/

# Check style
flake8 src/ tests/

# Type checking
mypy src/ffball2025/
```

### Configuration Files

**pyproject.toml**:
```toml
[tool.black]
line-length = 100
target-version = ['py311']

[tool.isort]
profile = "black"
line_length = 100
multi_line_output = 3

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
```

### Documentation Standards

#### Docstrings

Use Google-style docstrings:

```python
def calculate_projections(
    player_data: Dict[str, Any],
    scoring_rules: Dict[str, float],
    uncertainty: bool = True
) -> List[Dict[str, Any]]:
    """Calculate fantasy football projections for players.

    Args:
        player_data: Dictionary containing player statistics and metadata
        scoring_rules: Mapping of stat categories to point values
        uncertainty: Whether to include uncertainty bands in projections

    Returns:
        List of projection dictionaries with fantasy points and metadata

    Raises:
        ValidationError: If player_data format is invalid

    Example:
        >>> player_data = {"id": 1, "position": "QB", "stats": {...}}
        >>> scoring_rules = {"pass_yards": 0.04, "pass_touchdowns": 4.0}
        >>> projections = calculate_projections(player_data, scoring_rules)
    """
```

#### Type Hints

```python
from typing import Dict, List, Optional, Union
from decimal import Decimal

def process_stats(
    stats: Dict[str, Union[int, float]],
    position: str,
    weeks: Optional[int] = None
) -> List[Decimal]:
    """Process player statistics."""
    pass
```

### Error Handling

```python
# Use specific exception types
from src.ffball2025.exceptions import ProjectionError, DataValidationError

def generate_projection(player_id: int) -> Dict[str, Any]:
    """Generate projection for player."""

    if not player_id:
        raise ValueError("Player ID cannot be empty")

    try:
        # Main logic
        pass
    except DatabaseError as e:
        raise ProjectionError(f"Failed to generate projection for player {player_id}") from e
    except ValidationError as e:
        raise DataValidationError(f"Invalid player data: {e}") from e
```

---

## Debugging

### Logging

```python
import logging

# Get logger for module
logger = logging.getLogger(__name__)

def some_function():
    logger.debug("Debug info")
    logger.info("Info message")
    logger.warning("Warning message")
    logger.error("Error occurred", exc_info=True)
```

### Dagster Debugging

```bash
# Check asset status
dagster asset list --job weekly_projections_job

# View asset details
dagster asset show raw_player_data

# Check recent runs
dagster run list --limit 10

# View run logs
dagster run logs <RUN_ID>

# Debug specific asset
dagster asset materialize --select raw_player_data --config debug_config.yaml
```

### Database Debugging

```python
# Enable SQL logging
import logging
logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)

# Or in development
engine = create_engine(DATABASE_URL, echo=True)
```

```bash
# Monitor database queries
psql $DATABASE_URL -c "
  SELECT query, calls, total_time, mean_time
  FROM pg_stat_statements
  ORDER BY total_time DESC
  LIMIT 10;"
```

### API Debugging

```python
# Enable debug mode in FastAPI
app = FastAPI(debug=True)

# Add request/response logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"Request: {request.method} {request.url}")
    response = await call_next(request)
    logger.info(f"Response: {response.status_code}")
    return response
```

### Common Issues

#### Import Errors
```bash
# Check Python path
python -c "import sys; print(sys.path)"

# Install package in development mode
pip install -e .
```

#### Database Connection Issues
```bash
# Test connection
psql $DATABASE_URL -c "SELECT 1;"

# Check connection pool
dagster resource test database
```

#### Performance Issues
```bash
# Profile Python code
python -m cProfile -s cumulative scripts/run_projections.py

# Memory profiling
pip install memory_profiler
python -m memory_profiler scripts/run_projections.py
```

---

## Performance Guidelines

### Database Optimization

#### Query Performance

```python
# Use select_related for foreign keys
players = session.query(Player).options(
    selectinload(Player.team),
    selectinload(Player.weekly_stats)
).all()

# Batch operations
session.bulk_insert_mappings(Projection, projection_data)
session.commit()

# Use raw SQL for complex queries
result = session.execute(text("""
    SELECT player_id, AVG(fantasy_points) as avg_points
    FROM projections
    WHERE season = :season
    GROUP BY player_id
"""), {"season": 2024})
```

#### Indexing Strategy

```sql
-- Covering indexes for common queries
CREATE INDEX idx_projections_weekly_lookup
ON projections (season, week, league_id)
INCLUDE (player_id, fantasy_points);

-- Partial indexes for active data
CREATE INDEX idx_active_players
ON players (position, team_id)
WHERE active = true;
```

### Caching Strategy

```python
from functools import lru_cache
import redis

# Function-level caching
@lru_cache(maxsize=1000)
def get_scoring_multiplier(position: str, stat: str) -> float:
    """Get scoring multiplier (cached)."""
    return SCORING_RULES.get(position, {}).get(stat, 0.0)

# Redis caching
def get_player_projections(player_id: int, season: int, week: int):
    cache_key = f"projection:{player_id}:{season}:{week}"

    # Try cache first
    cached = redis_client.get(cache_key)
    if cached:
        return json.loads(cached)

    # Generate and cache
    projection = generate_projection(player_id, season, week)
    redis_client.setex(cache_key, 3600, json.dumps(projection))
    return projection
```

### Memory Management

```python
# Use generators for large datasets
def process_projections_batched(season: int, batch_size: int = 1000):
    """Process projections in batches to manage memory."""

    offset = 0
    while True:
        batch = session.query(Player).offset(offset).limit(batch_size).all()
        if not batch:
            break

        for player in batch:
            yield generate_projection(player)

        offset += batch_size

        # Clear SQLAlchemy session periodically
        session.expunge_all()

# Use context managers
def process_large_dataset():
    with database.get_session() as session:
        # Process data
        pass
    # Session automatically closed and memory freed
```

---

## Deployment

### Local Development Deployment

```bash
# Using Docker Compose
docker-compose -f docker-compose.dev.yml up --build

# Using local services
./scripts/start_services.sh
```

### Staging Deployment

```bash
# Build and test
docker build -t ffball2025:staging .
docker run --env-file .env.staging ffball2025:staging pytest

# Deploy to staging
./deploy.sh staging
```

### Production Deployment

```bash
# Create release tag
git tag -a v1.2.3 -m "Release version 1.2.3"
git push origin v1.2.3

# Deploy to production (requires approval)
./deploy.sh production v1.2.3
```

### Environment Variables

#### Development
```bash
# .env.development
DATABASE_URL=postgresql://localhost:5432/ffball2025_dev
REDIS_HOST=localhost
LOG_LEVEL=DEBUG
DAGSTER_ENVIRONMENT=development
```

#### Production
```bash
# .env.production
DATABASE_URL=${PROD_DATABASE_URL}
REDIS_HOST=${PROD_REDIS_HOST}
LOG_LEVEL=INFO
DAGSTER_ENVIRONMENT=production
```

---

## Contributing

### Getting Started

1. **Fork Repository**:
   ```bash
   # Fork on GitHub, then clone your fork
   git clone https://github.com/yourusername/projection-system.git
   cd projection-system
   git remote add upstream https://github.com/ffball2025/projection-system.git
   ```

2. **Setup Development Environment**:
   ```bash
   # Follow setup instructions above
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```

3. **Create Feature Branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```

### Pull Request Process

1. **Before Submitting**:
   ```bash
   # Run full test suite
   pytest

   # Check code style
   black src/ tests/
   isort src/ tests/
   flake8 src/ tests/
   mypy src/ffball2025/

   # Update documentation if needed
   ```

2. **Pull Request Template**:
   ```markdown
   ## Description
   Brief description of changes

   ## Type of Change
   - [ ] Bug fix
   - [ ] New feature
   - [ ] Breaking change
   - [ ] Documentation update

   ## Testing
   - [ ] Unit tests pass
   - [ ] Integration tests pass
   - [ ] Manual testing completed

   ## Checklist
   - [ ] Code follows project style guidelines
   - [ ] Self-review completed
   - [ ] Documentation updated
   - [ ] No breaking changes (or marked as such)
   ```

### Code Review Guidelines

#### For Authors
- Keep PRs focused and reasonably sized
- Include clear description and context
- Add tests for new functionality
- Update documentation as needed
- Respond promptly to feedback

#### For Reviewers
- Focus on logic, design, and maintainability
- Suggest improvements, don't just point out problems
- Ask questions if something is unclear
- Approve when ready, even if minor suggestions remain

### Issue Reporting

#### Bug Reports
```markdown
## Bug Description
Clear description of the bug

## Steps to Reproduce
1. Step 1
2. Step 2
3. See error

## Expected Behavior
What should happen

## Actual Behavior
What actually happens

## Environment
- Python version:
- Database version:
- Operating system:

## Additional Context
Screenshots, logs, etc.
```

#### Feature Requests
```markdown
## Feature Description
Clear description of requested feature

## Use Case
Why is this feature needed?

## Proposed Solution
How might this be implemented?

## Alternatives Considered
Other approaches considered
```

---

## Resources

### Documentation
- **API Documentation**: `docs/api.md`
- **Operations Runbook**: `docs/runbook.md`
- **Architecture Overview**: `docs/architecture.md`

### External Resources
- **Dagster Documentation**: https://docs.dagster.io/
- **FastAPI Documentation**: https://fastapi.tiangolo.com/
- **SQLAlchemy Documentation**: https://docs.sqlalchemy.org/
- **pytest Documentation**: https://docs.pytest.org/

### Development Tools
- **VS Code Extensions**:
  - Python
  - Python Docstring Generator
  - GitLens
  - Docker
- **IDE Configuration**: See `.vscode/settings.json`

### Community
- **Team Slack**: `#ffball2025-dev`
- **Weekly Dev Meeting**: Fridays 2:00 PM EST
- **Code Review Meeting**: Wednesdays 10:00 AM EST

---

## FAQ

### Common Questions

**Q: How do I add a new stat field?**
A: 1) Add field to `WeeklyStats` model, 2) Create migration, 3) Update projection engine, 4) Add tests

**Q: How do I debug a failing Dagster job?**
A: Use `dagster run logs <RUN_ID>` to view logs, check asset dependencies, verify resource configuration

**Q: How do I run projections for a custom league?**
A: Create league in database, configure scoring rules, run `weekly_projections_job` with league_id parameter

**Q: How do I add a new position?**
A: Update `VALID_POSITIONS` in `models.py`, add position-specific logic to projection engine, update tests

**Q: How do I optimize slow queries?**
A: Use `EXPLAIN ANALYZE`, add appropriate indexes, consider query restructuring, check connection pooling

### Troubleshooting

**Issue: Tests failing with import errors**
```bash
# Solution: Install package in development mode
pip install -e .
```

**Issue: Database connection timeout**
```bash
# Check database status
pg_isready -h localhost -p 5432

# Check connection pool configuration
dagster resource test database
```

**Issue: Redis connection errors**
```bash
# Test Redis connection
redis-cli ping

# Check Redis configuration
redis-cli config get "*"
```

---

**Last Updated**: September 16, 2024
**Next Review**: December 16, 2024
**Document Owner**: Development Team