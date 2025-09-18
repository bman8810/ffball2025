# NFL Data Pipeline API Usage Examples

This document provides comprehensive examples of how to use the NFL Data Pipeline system for various use cases.

## Table of Contents

1. [Basic Data Ingestion](#basic-data-ingestion)
2. [Dagster Asset Operations](#dagster-asset-operations)
3. [Storage and Analytics](#storage-and-analytics)
4. [Data Validation](#data-validation)
5. [Excel Reporting](#excel-reporting)
6. [Data Freshness Monitoring](#data-freshness-monitoring)
7. [Performance Testing](#performance-testing)
8. [Error Handling and Failover](#error-handling-and-failover)

## Basic Data Ingestion

### Fetching NFL Teams Data

```python
from src.services.data_source_factory import get_primary_data_client

# Get the primary data client (with automatic failover)
client = get_primary_data_client()

# Fetch current NFL teams
teams_df = client.get_teams(season=2024)
print(f"Found {len(teams_df)} NFL teams")

# Display team information
print(teams_df[["team_id", "team_name", "conference", "division"]].head())
```

### Fetching Player Data

```python
# Fetch current rosters
players_df = client.get_players(season=2024)
print(f"Found {len(players_df)} players")

# Filter by position group
qb_players = players_df[players_df["position_group"] == "QB"]
print(f"Found {len(qb_players)} quarterbacks")

# Display QB information
print(qb_players[["full_name", "team_id", "position"]].head())
```

### Fetching Game Statistics

```python
# Fetch player statistics for a specific week
stats_df = client.get_stats(season=2024, week=1)
print(f"Found statistics for {len(stats_df)} player-game combinations")

# Find top performers by fantasy points
top_performers = stats_df.nlargest(10, "fantasy_points")
print("Top 10 Fantasy Performers:")
print(top_performers[["player_id", "fantasy_points", "position_group"]])
```

### Fetching Vegas Lines

```python
from src.services.data_source_factory import get_odds_client
from datetime import date

# Get odds API client
odds_client = get_odds_client()

# Fetch current Vegas lines
vegas_lines_df = odds_client.get_odds(
    sport="americanfootball_nfl",
    markets=["spreads", "totals", "h2h"],
    date_from=date.today()
)

print(f"Found {len(vegas_lines_df)} betting lines")

# Display spread information
spreads = vegas_lines_df[vegas_lines_df["market_type"] == "spreads"]
print("Current Spreads:")
print(spreads[["game_id", "sportsbook", "line_value", "american_odds"]])
```

## Dagster Asset Operations

### Running Individual Assets

```python
from dagster import build_asset_context
from src.assets.teams_asset import nfl_teams_asset
from src.assets.rosters_asset import current_rosters_asset

# Create asset context
context = build_asset_context()

# Execute teams asset
teams_df = nfl_teams_asset(context)
print(f"Teams asset returned {len(teams_df)} teams")

# Execute rosters asset (depends on teams)
rosters_df = current_rosters_asset(context, teams_df)
print(f"Rosters asset returned {len(rosters_df)} players")
```

### Materializing Assets with Dagster

```python
from dagster import materialize
from src.assets.teams_asset import nfl_teams_asset
from src.assets.rosters_asset import current_rosters_asset

# Materialize multiple assets
result = materialize([nfl_teams_asset, current_rosters_asset])

# Check if materialization was successful
if result.success:
    print("Assets materialized successfully")
else:
    print("Asset materialization failed")
```

### Working with Partitioned Assets

```python
from dagster import build_asset_context
from src.assets.stats_asset import player_statistics_asset

# Create context for specific week
context = build_asset_context(partition_key="2024-09-15")  # Week 1 of 2024

# Execute stats asset for that week
stats_df = player_statistics_asset(context, rosters_df)
print(f"Stats for week: {len(stats_df)} records")
```

## Storage and Analytics

### Using Parquet Storage Manager

```python
from src.lib.parquet_storage import ParquetStorageManager
from datetime import date

# Initialize storage manager
storage = ParquetStorageManager(base_path="data")

# Store teams data
teams_path = storage.write_dataframe(
    df=teams_df,
    table_name="teams",
    season=2024
)
print(f"Teams data stored at: {teams_path}")

# Store player statistics with partitioning
stats_path = storage.write_dataframe(
    df=stats_df,
    table_name="player_statistics",
    season=2024,
    week=1
)
print(f"Stats data stored at: {stats_path}")

# Read data back with filtering
week1_stats = storage.read_dataframe(
    table_name="player_statistics",
    season=2024,
    week=1
)
print(f"Retrieved {len(week1_stats)} week 1 statistics")

# Get table information
table_info = storage.get_table_info("player_statistics")
print(f"Table has {table_info['total_rows']} rows across {table_info['file_count']} files")
```

### Using DuckDB Analytics Engine

```python
from src.lib.duckdb_analytics import DuckDBAnalyticsEngine

# Initialize analytics engine
analytics = DuckDBAnalyticsEngine(
    db_path="data/nfl_analytics.db",
    parquet_base_path="data"
)

# Register Parquet tables
registration_results = analytics.register_all_nfl_tables()
print("Table registration results:", registration_results)

# Get player projections
projections = analytics.get_player_projections(
    season=2024,
    week=1,
    position_group="QB",
    min_games=1
)
print(f"Generated projections for {len(projections)} quarterbacks")

# Display top projected QBs
print("Top 5 Projected QBs:")
print(projections.head()[["full_name", "team_id", "projected_fantasy_points", "consistency_score"]])

# Get team analysis
team_analysis = analytics.get_team_analysis(season=2024, week=1)
print(f"Analyzed {len(team_analysis)} teams")

# Display top teams by fantasy points
print("Top 5 Fantasy Teams:")
print(team_analysis.head()[["team_name", "total_team_fantasy_points", "fantasy_rank"]])

# Create dashboard views
view_results = analytics.create_fantasy_dashboard_views()
print("Dashboard views created:", view_results)

# Close connection
analytics.close()
```

### Advanced Analytics Queries

```python
# Custom SQL query through DuckDB
custom_query = """
SELECT
    position_group,
    COUNT(*) as player_count,
    AVG(projected_fantasy_points) as avg_projection,
    MAX(projected_fantasy_points) as max_projection
FROM weekly_top_performers
WHERE week = 1 AND season = 2024
GROUP BY position_group
ORDER BY avg_projection DESC
"""

position_analysis = analytics.execute_query(custom_query)
print("Position Group Analysis:")
print(position_analysis)
```

## Data Validation

### Basic Data Validation

```python
from src.lib.data_validator import DataValidationPipeline, quick_validate

# Quick validation check
is_valid = quick_validate(teams_df, "teams")
print(f"Teams data is valid: {is_valid}")

# Detailed validation
validator = DataValidationPipeline()
is_valid, validation_result = validator.validate_dataframe(teams_df, "teams")

print(f"Validation status: {validation_result['is_valid']}")
print(f"Row count: {validation_result['row_count']}")
print(f"Validation errors: {len(validation_result['errors'])}")

if validation_result["warnings"]:
    print("Warnings:")
    for warning in validation_result["warnings"]:
        print(f"  - {warning['message']}")
```

### Cross-Dataset Validation

```python
from src.lib.data_validator import validate_nfl_dataset

# Validate complete NFL dataset with cross-validation
validation_results = validate_nfl_dataset(
    teams_df=teams_df,
    players_df=rosters_df,
    stats_df=stats_df,
    games_df=schedule_df
)

print(f"Overall validation status: {validation_results['overall_status']}")
print(f"Datasets validated: {validation_results['datasets_validated']}")
print(f"Total errors: {validation_results['summary_metrics']['total_errors']}")
print(f"Success rate: {validation_results['summary_metrics']['validation_success_rate']:.1f}%")

# Check cross-validation results
cross_val = validation_results['cross_validation_results']
if cross_val['failed_checks']:
    print("Cross-validation failures:")
    for failure in cross_val['failed_checks']:
        print(f"  - {failure['check']}: {failure['details']}")
```

## Excel Reporting

### Creating Weekly Reports

```python
from src.lib.excel_exporter import ExcelExporter

# Initialize exporter
exporter = ExcelExporter(output_dir="reports")

# Generate comprehensive weekly report
report_path = exporter.create_weekly_report(
    player_projections=projections,
    team_analysis=team_analysis,
    injury_impact=injury_analysis,
    vegas_insights=vegas_insights,
    weather_impact=weather_analysis,
    week=1,
    season=2024
)

print(f"Weekly report created: {report_path}")
```

### Creating Fantasy Dashboard

```python
# Get dashboard data from analytics engine
weekly_performers = analytics.execute_query("SELECT * FROM weekly_top_performers WHERE week = 1")
team_rankings = analytics.execute_query("SELECT * FROM team_strength_rankings")
injury_alerts = analytics.execute_query("SELECT * FROM injury_alerts")
matchups = analytics.execute_query("SELECT * FROM matchup_analysis")

# Create fantasy dashboard
dashboard_path = exporter.create_fantasy_dashboard(
    weekly_top_performers=weekly_performers,
    team_strength_rankings=team_rankings,
    injury_alerts=injury_alerts,
    matchup_analysis=matchups,
    week=1,
    season=2024
)

print(f"Fantasy dashboard created: {dashboard_path}")
```

### Simple CSV Export

```python
# Export simple CSV for external analysis
csv_path = exporter.export_simple_csv(
    df=projections,
    filename="week1_player_projections"
)
print(f"CSV exported: {csv_path}")
```

## Data Freshness Monitoring

### Basic Freshness Monitoring

```python
from src.lib.freshness_monitor import (
    DataFreshnessMonitor,
    monitor_nfl_data_freshness,
    setup_email_alerts
)

# Quick freshness check for all NFL data
freshness_results = monitor_nfl_data_freshness(
    parquet_base_path="data",
    send_alerts=False  # Don't send alerts for this check
)

# Display results
for data_type, result in freshness_results.items():
    print(f"{data_type}: {result.status.value} ({result.message})")
```

### Advanced Freshness Monitoring with Alerts

```python
# Set up freshness monitor with custom rules
monitor = DataFreshnessMonitor()

# Add custom freshness rule
from src.lib.freshness_monitor import FreshnessRule
custom_rule = FreshnessRule(
    data_type="custom_data",
    max_age_hours=2.0,
    critical_age_hours=6.0,
    business_hours_only=True
)
monitor.add_freshness_rule(custom_rule)

# Set up email alerts
email_channel = setup_email_alerts(
    smtp_server="smtp.gmail.com",
    username="your-email@gmail.com",
    password="your-app-password",
    to_emails=["admin@company.com", "data-team@company.com"]
)
monitor.add_alert_channel(email_channel)

# Check freshness with alerts enabled
data_sources = {
    "teams": "data/teams",
    "rosters": "data/rosters",
    "player_statistics": "data/player_statistics"
}

freshness_results = monitor.check_data_freshness(
    data_sources,
    send_alerts=True
)

# Get monitoring summary
summary = monitor.get_freshness_summary()
print(f"Alert frequency: {summary['alert_frequency']:.1f}%")
print(f"Status breakdown: {summary['status_breakdown']}")
```

### Exporting Freshness Reports

```python
# Export detailed freshness report
report_path = monitor.export_freshness_report("reports/freshness_report.json")
print(f"Freshness report exported: {report_path}")
```

## Performance Testing

### Running Performance Tests

```python
# Note: Performance tests are typically run with pytest
# Here's how to run them programmatically

import subprocess
import sys

# Run full performance test suite
result = subprocess.run([
    sys.executable, "-m", "pytest",
    "tests/performance/test_refresh_performance.py",
    "-v", "--tb=short"
], capture_output=True, text=True)

print("Performance test output:")
print(result.stdout)

if result.returncode != 0:
    print("Performance test errors:")
    print(result.stderr)
```

### Manual Performance Measurement

```python
import time
from src.lib.parquet_storage import ParquetStorageManager

# Time a storage operation
storage = ParquetStorageManager()

start_time = time.time()
storage.write_dataframe(stats_df, "performance_test", season=2024, week=1)
write_duration = time.time() - start_time

print(f"Storage write took {write_duration:.2f} seconds")

# Performance threshold check
max_write_time = 30.0  # 30 seconds max
if write_duration > max_write_time:
    print(f"⚠️ Storage write exceeded {max_write_time}s threshold")
else:
    print("✅ Storage write within acceptable time")

# Cleanup
storage.delete_table("performance_test")
```

## Error Handling and Failover

### Handling API Client Errors

```python
import requests
from src.services.failover_manager import FailoverManager

# Initialize failover manager
failover = FailoverManager()

try:
    # This will automatically try primary source, then failover on error
    teams_data = failover.get_teams(season=2024)
    print(f"Successfully fetched {len(teams_data)} teams")

except requests.exceptions.ConnectionError:
    print("❌ All data sources unavailable - connection error")

except requests.exceptions.Timeout:
    print("❌ All data sources timed out")

except Exception as e:
    print(f"❌ Unexpected error: {e}")
```

### Checking Client Health

```python
# Check health of individual clients
nfl_health = failover._check_client_health('nfl_data_client')
sleeper_health = failover._check_client_health('sleeper_client')

print(f"NFL Data Python client healthy: {nfl_health}")
print(f"Sleeper API client healthy: {sleeper_health}")

# Get failure statistics
failure_counts = getattr(failover, 'failure_counts', {})
print("Client failure counts:", failure_counts)
```

### Graceful Degradation Example

```python
def get_comprehensive_data(season: int, week: int):
    """Get comprehensive NFL data with graceful degradation."""
    data = {}
    errors = []

    try:
        data['teams'] = failover.get_teams(season=season)
        print("✅ Teams data retrieved")
    except Exception as e:
        errors.append(f"Teams: {e}")
        print("❌ Teams data failed")

    try:
        data['players'] = failover.get_players(season=season)
        print("✅ Players data retrieved")
    except Exception as e:
        errors.append(f"Players: {e}")
        print("❌ Players data failed")

    try:
        data['stats'] = failover.get_stats(season=season, week=week)
        print("✅ Statistics data retrieved")
    except Exception as e:
        errors.append(f"Statistics: {e}")
        print("❌ Statistics data failed")

    # Continue with available data
    available_datasets = len(data)
    total_datasets = 3

    print(f"Data retrieval: {available_datasets}/{total_datasets} successful")

    if errors:
        print("Errors encountered:")
        for error in errors:
            print(f"  - {error}")

    return data, errors

# Example usage
comprehensive_data, data_errors = get_comprehensive_data(2024, 1)
```

## Advanced Usage Patterns

### Combining Multiple Systems

```python
def create_complete_weekly_analysis(season: int, week: int):
    """Create complete weekly analysis combining all systems."""

    # 1. Data Ingestion with failover
    failover = FailoverManager()

    teams_df = failover.get_teams(season=season)
    players_df = failover.get_players(season=season)
    stats_df = failover.get_stats(season=season, week=week)

    # 2. Data Validation
    validation_results = validate_nfl_dataset(
        teams_df=teams_df,
        players_df=players_df,
        stats_df=stats_df
    )

    if validation_results['overall_status'] != 'passed':
        print("⚠️ Data validation issues detected")

    # 3. Storage
    storage = ParquetStorageManager()
    storage.write_dataframe(teams_df, "teams", season=season)
    storage.write_dataframe(players_df, "rosters", season=season)
    storage.write_dataframe(stats_df, "player_statistics", season=season, week=week)

    # 4. Analytics
    analytics = DuckDBAnalyticsEngine()
    analytics.register_all_nfl_tables()

    projections = analytics.get_player_projections(season=season, week=week)
    team_analysis = analytics.get_team_analysis(season=season, week=week)

    # 5. Reporting
    exporter = ExcelExporter()
    report_path = exporter.create_weekly_report(
        player_projections=projections,
        team_analysis=team_analysis,
        injury_impact=pd.DataFrame(),  # Empty for this example
        vegas_insights=pd.DataFrame(),
        week=week,
        season=season
    )

    # 6. Freshness Monitoring
    freshness_results = monitor_nfl_data_freshness()

    analytics.close()

    return {
        'validation': validation_results,
        'analytics': {'projections': projections, 'team_analysis': team_analysis},
        'report_path': report_path,
        'freshness': freshness_results
    }

# Example usage
weekly_analysis = create_complete_weekly_analysis(2024, 1)
print(f"Analysis complete. Report: {weekly_analysis['report_path']}")
```

## Configuration Examples

### Environment Configuration

```python
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure API clients with environment variables
odds_api_key = os.getenv('ODDS_API_KEY')
smtp_server = os.getenv('SMTP_SERVER', 'localhost')
smtp_username = os.getenv('SMTP_USERNAME')
smtp_password = os.getenv('SMTP_PASSWORD')

# Example .env file:
"""
ODDS_API_KEY=your_odds_api_key_here
SMTP_SERVER=smtp.gmail.com
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK
"""
```

### Logging Configuration

```python
import logging

# Configure logging for the NFL pipeline
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('nfl_pipeline.log'),
        logging.StreamHandler()
    ]
)

# Get logger for specific module
logger = logging.getLogger('src.services.nfl_data_client')
logger.info("Starting NFL data ingestion")
```

This comprehensive guide covers the main usage patterns for the NFL Data Pipeline system. For more specific use cases or troubleshooting, refer to the individual module documentation and test files.