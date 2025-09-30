# Fantasy Football 2025 Projection System

League-aware fantasy football projection system with uncertainty modeling, waiver wire analysis, and automated weekly workflows orchestrated by Dagster.

## Features

- **League-Aware Projections**: Custom scoring rules (PPR, standard, custom)
- **Uncertainty Modeling**: Percentiles (p10/p50/p90) and boom/bust probabilities
- **Waiver Wire Analysis**: "Breakout Score" methodology with availability filtering
- **Automated Workflows**: Dagster orchestration with weekly partitions
- **Data Persistence**: Complete audit trail for future UI/API development

## Quick Start

1. **Setup Environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials
   ```

2. **Install Dependencies**:
   ```bash

   # Create Python virtual environment
   python3.12 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate

   pip install -r requirements.txt
   pip install -e .
   ```

3. **Start Database**:
   ```bash
   docker-compose up postgres -d
   ```

4. **Run Dagster UI**:
   ```bash
   dagster dev
   ```

5. **Access Dagster UI**: http://localhost:3000

## Project Structure

```
ffball2025/
├── src/
│   ├── data/           # Data models and ingestion
│   ├── projections/    # Projection engines
│   ├── views/          # Materialized views for UI
│   ├── config/         # Configuration management
│   ├── utils/          # Shared utilities
│   └── api/            # API specifications
├── orchestration/      # Dagster orchestration
├── tests/              # Test suite
├── docs/               # Documentation
└── config.yaml         # Main configuration
```

## Development

See [Development Guide](docs/development.md) for detailed setup instructions.

## Operations

See [Runbook](docs/runbook.md) for operational procedures.