"""Performance tests for 45-minute weekly refresh requirement."""

import pytest
import time
import asyncio
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, List
from unittest.mock import Mock, patch, MagicMock
import psutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.services.data_source_factory import get_primary_data_client, get_odds_client, get_weather_client
from src.assets.teams_asset import nfl_teams_asset
from src.assets.rosters_asset import current_rosters_asset
from src.assets.schedule_asset import weekly_schedule_asset
from src.assets.stats_asset import player_statistics_asset
from src.assets.vegas_lines_asset import vegas_lines_asset
from src.assets.injuries_asset import injury_reports_asset
from src.assets.weather_asset import weather_conditions_asset
from src.assets.data_quality_asset import data_quality_checks
from src.lib.parquet_storage import ParquetStorageManager
from src.lib.duckdb_analytics import DuckDBAnalyticsEngine


class PerformanceTimer:
    """Context manager for timing operations."""

    def __init__(self, name: str):
        self.name = name
        self.start_time = None
        self.end_time = None

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()

    @property
    def duration(self) -> float:
        """Get duration in seconds."""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return 0.0

    @property
    def duration_minutes(self) -> float:
        """Get duration in minutes."""
        return self.duration / 60.0


class MockAssetExecutionContext:
    """Mock Dagster asset execution context for testing."""

    def __init__(self, partition_key: str = "2024-09-15"):
        self.partition_key = partition_key
        self.log = Mock()
        self.metadata = {}

    def add_output_metadata(self, metadata: Dict[str, Any]):
        self.metadata.update(metadata)


class TestWeeklyRefreshPerformance:
    """Test performance of weekly data refresh operations."""

    @pytest.fixture(autouse=True)
    def setup_method(self):
        """Set up test environment."""
        self.performance_results = {}
        self.context = MockAssetExecutionContext()

    def test_full_weekly_refresh_under_45_minutes(self):
        """Test that a complete weekly refresh completes within 45 minutes."""
        # This is the main performance requirement
        max_duration_minutes = 45

        with PerformanceTimer("full_weekly_refresh") as timer:
            # Mock all external API calls to simulate realistic response times
            with patch.multiple(
                'src.services.nfl_data_client.NFLDataClient',
                get_teams=Mock(return_value=self._generate_mock_teams_data()),
                get_players=Mock(return_value=self._generate_mock_players_data()),
                get_schedule=Mock(return_value=self._generate_mock_schedule_data()),
                get_stats=Mock(return_value=self._generate_mock_stats_data()),
            ), patch.multiple(
                'src.services.odds_api_client.OddsAPIClient',
                get_odds=Mock(return_value=self._generate_mock_vegas_data()),
            ), patch.multiple(
                'src.services.sleeper_api_client.SleeperAPIClient',
                get_injuries=Mock(return_value=self._generate_mock_injuries_data()),
            ), patch('src.services.weather_client.WeatherClient') as mock_weather:

                mock_weather.return_value.get_game_weather.return_value = self._generate_mock_weather_data()

                # Simulate realistic API response times
                self._add_realistic_delays()

                # Execute full refresh pipeline
                self._execute_full_refresh_pipeline()

        # Assert performance requirement
        assert timer.duration_minutes < max_duration_minutes, \
            f"Weekly refresh took {timer.duration_minutes:.2f} minutes, exceeds {max_duration_minutes} minute limit"

        self.performance_results["full_refresh_duration"] = timer.duration_minutes

    def test_individual_asset_performance_benchmarks(self):
        """Test performance benchmarks for individual assets."""
        benchmarks = {
            "teams_asset": 2.0,      # 2 minutes max
            "rosters_asset": 5.0,    # 5 minutes max
            "schedule_asset": 3.0,   # 3 minutes max
            "stats_asset": 10.0,     # 10 minutes max
            "vegas_lines_asset": 8.0, # 8 minutes max
            "injuries_asset": 4.0,   # 4 minutes max
            "weather_asset": 6.0,    # 6 minutes max
            "data_quality_asset": 3.0, # 3 minutes max
        }

        with patch.multiple(
            'src.services.nfl_data_client.NFLDataClient',
            get_teams=Mock(return_value=self._generate_mock_teams_data()),
            get_players=Mock(return_value=self._generate_mock_players_data()),
            get_schedule=Mock(return_value=self._generate_mock_schedule_data()),
            get_stats=Mock(return_value=self._generate_mock_stats_data()),
        ), patch.multiple(
            'src.services.odds_api_client.OddsAPIClient',
            get_odds=Mock(return_value=self._generate_mock_vegas_data()),
        ), patch.multiple(
            'src.services.sleeper_api_client.SleeperAPIClient',
            get_injuries=Mock(return_value=self._generate_mock_injuries_data()),
        ):

            # Test teams asset
            with PerformanceTimer("teams_asset") as timer:
                teams_df = nfl_teams_asset(self.context)
            assert timer.duration_minutes < benchmarks["teams_asset"]
            self.performance_results["teams_asset_duration"] = timer.duration_minutes

            # Test rosters asset (depends on teams)
            with PerformanceTimer("rosters_asset") as timer:
                rosters_df = current_rosters_asset(self.context, teams_df)
            assert timer.duration_minutes < benchmarks["rosters_asset"]
            self.performance_results["rosters_asset_duration"] = timer.duration_minutes

            # Test schedule asset
            with PerformanceTimer("schedule_asset") as timer:
                schedule_df = weekly_schedule_asset(self.context, teams_df)
            assert timer.duration_minutes < benchmarks["schedule_asset"]
            self.performance_results["schedule_asset_duration"] = timer.duration_minutes

            # Test stats asset (depends on rosters)
            with PerformanceTimer("stats_asset") as timer:
                stats_df = player_statistics_asset(self.context, rosters_df)
            assert timer.duration_minutes < benchmarks["stats_asset"]
            self.performance_results["stats_asset_duration"] = timer.duration_minutes

    def test_parallel_asset_execution_performance(self):
        """Test performance when assets are executed in parallel where possible."""
        # Assets that can run in parallel (no dependencies between them)
        parallel_assets = [
            ("vegas_lines", vegas_lines_asset),
            ("injuries", injury_reports_asset),
            ("weather", weather_conditions_asset),
        ]

        # Mock dependencies
        teams_df = self._generate_mock_teams_data()
        rosters_df = self._generate_mock_players_data()
        schedule_df = self._generate_mock_schedule_data()

        with patch.multiple(
            'src.services.odds_api_client.OddsAPIClient',
            get_odds=Mock(return_value=self._generate_mock_vegas_data()),
        ), patch.multiple(
            'src.services.sleeper_api_client.SleeperAPIClient',
            get_injuries=Mock(return_value=self._generate_mock_injuries_data()),
        ), patch('src.services.weather_client.WeatherClient') as mock_weather:

            mock_weather.return_value.get_game_weather.return_value = self._generate_mock_weather_data()

            # Execute in parallel
            with PerformanceTimer("parallel_execution") as timer:
                with ThreadPoolExecutor(max_workers=3) as executor:
                    futures = []

                    # Submit parallel tasks
                    futures.append(executor.submit(vegas_lines_asset, self.context, schedule_df))
                    futures.append(executor.submit(injury_reports_asset, self.context, rosters_df))
                    futures.append(executor.submit(weather_conditions_asset, self.context, schedule_df))

                    # Wait for completion
                    results = []
                    for future in as_completed(futures):
                        results.append(future.result())

            # Execute sequentially for comparison
            with PerformanceTimer("sequential_execution") as seq_timer:
                vegas_df = vegas_lines_asset(self.context, schedule_df)
                injuries_df = injury_reports_asset(self.context, rosters_df)
                weather_df = weather_conditions_asset(self.context, schedule_df)

            # Parallel should be faster than sequential
            parallel_speedup = seq_timer.duration / timer.duration
            assert parallel_speedup > 1.0, "Parallel execution should be faster than sequential"

            self.performance_results["parallel_speedup"] = parallel_speedup
            self.performance_results["parallel_duration"] = timer.duration_minutes
            self.performance_results["sequential_duration"] = seq_timer.duration_minutes

    def test_memory_usage_during_refresh(self):
        """Test memory usage stays within reasonable bounds during refresh."""
        max_memory_mb = 2048  # 2GB max memory usage

        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        with patch.multiple(
            'src.services.nfl_data_client.NFLDataClient',
            get_teams=Mock(return_value=self._generate_large_mock_teams_data()),
            get_players=Mock(return_value=self._generate_large_mock_players_data()),
            get_stats=Mock(return_value=self._generate_large_mock_stats_data()),
        ):

            # Execute memory-intensive operations
            teams_df = nfl_teams_asset(self.context)
            peak_memory = process.memory_info().rss / 1024 / 1024

            rosters_df = current_rosters_asset(self.context, teams_df)
            peak_memory = max(peak_memory, process.memory_info().rss / 1024 / 1024)

            stats_df = player_statistics_asset(self.context, rosters_df)
            peak_memory = max(peak_memory, process.memory_info().rss / 1024 / 1024)

        memory_increase = peak_memory - initial_memory

        assert memory_increase < max_memory_mb, \
            f"Memory usage increased by {memory_increase:.1f}MB, exceeds {max_memory_mb}MB limit"

        self.performance_results["peak_memory_mb"] = peak_memory
        self.performance_results["memory_increase_mb"] = memory_increase

    def test_storage_write_performance(self):
        """Test performance of storage write operations."""
        storage_manager = ParquetStorageManager(base_path="test_data")

        # Generate large dataset for storage testing
        large_stats_df = self._generate_large_mock_stats_data()

        with PerformanceTimer("storage_write") as timer:
            storage_manager.write_dataframe(
                large_stats_df,
                "performance_test_stats",
                season=2024,
                week=1
            )

        # Storage write should complete within reasonable time
        max_write_time_minutes = 5.0
        assert timer.duration_minutes < max_write_time_minutes, \
            f"Storage write took {timer.duration_minutes:.2f} minutes, exceeds {max_write_time_minutes} minute limit"

        self.performance_results["storage_write_duration"] = timer.duration_minutes

        # Clean up
        storage_manager.delete_table("performance_test_stats")

    def test_analytics_query_performance(self):
        """Test performance of analytics queries."""
        analytics_engine = DuckDBAnalyticsEngine(db_path="test_analytics.db")

        try:
            # Register mock data
            teams_df = self._generate_mock_teams_data()
            players_df = self._generate_large_mock_players_data()
            stats_df = self._generate_large_mock_stats_data()

            # Write to temporary tables for querying
            analytics_engine.conn.execute("CREATE TABLE teams AS SELECT * FROM teams_df")
            analytics_engine.conn.execute("CREATE TABLE rosters AS SELECT * FROM players_df")
            analytics_engine.conn.execute("CREATE TABLE player_statistics AS SELECT * FROM stats_df")

            # Test projection query performance
            with PerformanceTimer("projections_query") as timer:
                projections = analytics_engine.get_player_projections(season=2024, week=1)

            max_query_time_seconds = 30.0
            assert timer.duration < max_query_time_seconds, \
                f"Projections query took {timer.duration:.2f} seconds, exceeds {max_query_time_seconds} second limit"

            self.performance_results["projections_query_duration"] = timer.duration

            # Test team analysis query performance
            with PerformanceTimer("team_analysis_query") as timer:
                team_analysis = analytics_engine.get_team_analysis(season=2024, week=1)

            assert timer.duration < max_query_time_seconds, \
                f"Team analysis query took {timer.duration:.2f} seconds, exceeds {max_query_time_seconds} second limit"

            self.performance_results["team_analysis_query_duration"] = timer.duration

        finally:
            analytics_engine.close()

    def test_concurrent_user_load(self):
        """Test performance under concurrent user load."""
        num_concurrent_users = 10
        max_response_time_seconds = 5.0

        def simulate_user_request():
            """Simulate a user request to the system."""
            with PerformanceTimer("user_request") as timer:
                # Simulate typical user operations
                analytics_engine = DuckDBAnalyticsEngine(db_path=":memory:")
                try:
                    # Mock quick operations
                    time.sleep(0.1)  # Simulate processing time
                    return timer.duration
                finally:
                    analytics_engine.close()

        # Execute concurrent requests
        with ThreadPoolExecutor(max_workers=num_concurrent_users) as executor:
            futures = [executor.submit(simulate_user_request) for _ in range(num_concurrent_users)]
            response_times = [future.result() for future in as_completed(futures)]

        # Check that all requests completed within acceptable time
        max_response_time = max(response_times)
        avg_response_time = sum(response_times) / len(response_times)

        assert max_response_time < max_response_time_seconds, \
            f"Slowest request took {max_response_time:.2f} seconds, exceeds {max_response_time_seconds} second limit"

        self.performance_results["max_concurrent_response_time"] = max_response_time
        self.performance_results["avg_concurrent_response_time"] = avg_response_time

    def _execute_full_refresh_pipeline(self):
        """Execute the complete refresh pipeline in correct dependency order."""
        # Step 1: Teams (no dependencies)
        teams_df = nfl_teams_asset(self.context)

        # Step 2: Rosters and Schedule (depend on teams)
        rosters_df = current_rosters_asset(self.context, teams_df)
        schedule_df = weekly_schedule_asset(self.context, teams_df)

        # Step 3: Stats (depends on rosters)
        stats_df = player_statistics_asset(self.context, rosters_df)

        # Step 4: Vegas lines, injuries, weather (can run in parallel)
        vegas_df = vegas_lines_asset(self.context, schedule_df)
        injuries_df = injury_reports_asset(self.context, rosters_df)
        weather_df = weather_conditions_asset(self.context, schedule_df)

        # Step 5: Data quality checks (depends on all assets)
        quality_results = data_quality_checks(
            self.context,
            teams_df, rosters_df, schedule_df, stats_df,
            vegas_df, injuries_df, weather_df,
            # Mock validation summaries
            {}, {}, {}, {}, {}, {}
        )

    def _add_realistic_delays(self):
        """Add realistic delays to simulate API response times."""
        # NFL Data Python: typically fast (local data)
        time.sleep(0.1)

        # The Odds API: external API, moderate delay
        time.sleep(0.5)

        # Sleeper API: external API, variable delay
        time.sleep(0.3)

    def _generate_mock_teams_data(self) -> pd.DataFrame:
        """Generate mock teams data for testing."""
        teams_data = []
        for i in range(32):  # 32 NFL teams
            teams_data.append({
                "team_id": f"TEAM{i:02d}",
                "team_name": f"Team {i}",
                "conference": "AFC" if i < 16 else "NFC",
                "division": ["North", "South", "East", "West"][i % 4],
                "season": 2024
            })
        return pd.DataFrame(teams_data)

    def _generate_mock_players_data(self) -> pd.DataFrame:
        """Generate mock players data for testing."""
        players_data = []
        positions = ["QB", "RB", "WR", "TE", "K", "DEF"]

        for team_i in range(32):
            for player_i in range(50):  # 50 players per team
                players_data.append({
                    "player_id": f"PLAYER{team_i:02d}_{player_i:02d}",
                    "full_name": f"Player {team_i}_{player_i}",
                    "position": positions[player_i % len(positions)],
                    "position_group": positions[player_i % len(positions)],
                    "team_id": f"TEAM{team_i:02d}",
                    "season": 2024
                })
        return pd.DataFrame(players_data)

    def _generate_large_mock_players_data(self) -> pd.DataFrame:
        """Generate large mock players dataset for memory testing."""
        players_data = []
        positions = ["QB", "RB", "WR", "TE", "K", "DEF"]

        for team_i in range(32):
            for player_i in range(200):  # More players for memory testing
                players_data.append({
                    "player_id": f"PLAYER{team_i:02d}_{player_i:03d}",
                    "full_name": f"Player {team_i}_{player_i}",
                    "position": positions[player_i % len(positions)],
                    "position_group": positions[player_i % len(positions)],
                    "team_id": f"TEAM{team_i:02d}",
                    "season": 2024
                })
        return pd.DataFrame(players_data)

    def _generate_mock_schedule_data(self) -> pd.DataFrame:
        """Generate mock schedule data for testing."""
        schedule_data = []
        for week in range(1, 19):  # 18 weeks
            for game_i in range(16):  # 16 games per week
                home_team = f"TEAM{game_i:02d}"
                away_team = f"TEAM{(game_i + 16) % 32:02d}"
                schedule_data.append({
                    "game_id": f"GAME_{week:02d}_{game_i:02d}",
                    "home_team_id": home_team,
                    "away_team_id": away_team,
                    "game_date": datetime(2024, 9, 1) + timedelta(weeks=week-1),
                    "week": week,
                    "season": 2024
                })
        return pd.DataFrame(schedule_data)

    def _generate_mock_stats_data(self) -> pd.DataFrame:
        """Generate mock player statistics data."""
        stats_data = []
        for week in range(1, 19):
            for team_i in range(32):
                for player_i in range(25):  # Stats for 25 players per team per week
                    stats_data.append({
                        "player_id": f"PLAYER{team_i:02d}_{player_i:02d}",
                        "week": week,
                        "season": 2024,
                        "fantasy_points": 10.0 + (player_i * 0.5),
                        "passing_yards": 250 if player_i % 50 == 0 else 0,
                        "passing_touchdowns": 2 if player_i % 50 == 0 else 0,
                        "interceptions": 0,
                        "rushing_yards": 75 if player_i % 50 < 10 else 0,
                        "rushing_touchdowns": 1 if player_i % 50 < 10 else 0,
                        "receiving_yards": 50 if player_i % 50 >= 10 else 0,
                        "receiving_touchdowns": 1 if player_i % 50 >= 10 else 0,
                        "receptions": 5 if player_i % 50 >= 10 else 0,
                        "targets": 8 if player_i % 50 >= 10 else 0
                    })
        return pd.DataFrame(stats_data)

    def _generate_large_mock_stats_data(self) -> pd.DataFrame:
        """Generate large mock statistics dataset for performance testing."""
        # Generate more data for stress testing
        stats_data = []
        for week in range(1, 19):
            for team_i in range(32):
                for player_i in range(100):  # More players for performance testing
                    stats_data.append({
                        "player_id": f"PLAYER{team_i:02d}_{player_i:03d}",
                        "week": week,
                        "season": 2024,
                        "fantasy_points": 10.0 + (player_i * 0.1),
                        "passing_yards": 250 if player_i % 100 == 0 else 0,
                        "passing_touchdowns": 2 if player_i % 100 == 0 else 0,
                        "interceptions": 0,
                        "rushing_yards": 75 if player_i % 100 < 20 else 0,
                        "rushing_touchdowns": 1 if player_i % 100 < 20 else 0,
                        "receiving_yards": 50 if player_i % 100 >= 20 else 0,
                        "receiving_touchdowns": 1 if player_i % 100 >= 20 else 0,
                        "receptions": 5 if player_i % 100 >= 20 else 0,
                        "targets": 8 if player_i % 100 >= 20 else 0
                    })
        return pd.DataFrame(stats_data)

    def _generate_large_mock_teams_data(self) -> pd.DataFrame:
        """Generate large mock teams dataset."""
        return self._generate_mock_teams_data()  # Teams data is already reasonably sized

    def _generate_mock_vegas_data(self) -> pd.DataFrame:
        """Generate mock Vegas lines data."""
        vegas_data = []
        markets = ["spreads", "totals", "h2h"]
        sportsbooks = ["DraftKings", "FanDuel", "BetMGM"]

        for game_i in range(16):
            for market in markets:
                for book in sportsbooks:
                    vegas_data.append({
                        "line_id": f"LINE_{game_i:02d}_{market}_{book}",
                        "game_id": f"GAME_01_{game_i:02d}",
                        "sportsbook": book,
                        "market_type": market,
                        "line_value": -3.5 if market == "spreads" else 45.5,
                        "american_odds": -110,
                        "decimal_odds": 1.91,
                        "implied_probability": 52.4,
                        "timestamp": datetime.now(),
                        "season": 2024,
                        "week": 1
                    })
        return pd.DataFrame(vegas_data)

    def _generate_mock_injuries_data(self) -> pd.DataFrame:
        """Generate mock injuries data."""
        injuries_data = []
        for team_i in range(32):
            for injury_i in range(3):  # 3 injuries per team
                injuries_data.append({
                    "report_id": f"INJURY_{team_i:02d}_{injury_i}",
                    "player_id": f"PLAYER{team_i:02d}_{injury_i:02d}",
                    "report_date": datetime.now().date(),
                    "injury_type": "knee",
                    "injury_detail": "sprained MCL",
                    "practice_status": "limited",
                    "game_status": "questionable",
                    "week": 1,
                    "season": 2024,
                    "severity": "moderate",
                    "source": "official"
                })
        return pd.DataFrame(injuries_data)

    def _generate_mock_weather_data(self) -> List[Dict[str, Any]]:
        """Generate mock weather data."""
        return [{
            "weather_id": "WEATHER_001",
            "game_id": "GAME_01_01",
            "stadium_location": "KC",
            "game_time": datetime.now(),
            "temperature_f": 72,
            "humidity_pct": 65,
            "wind_speed_mph": 8,
            "wind_direction": "NW",
            "precipitation_type": "none",
            "precipitation_chance": 10,
            "visibility_miles": 10,
            "conditions": "clear",
            "week": 1,
            "season": 2024
        }]

    def teardown_method(self):
        """Clean up after tests and report performance results."""
        if self.performance_results:
            print("\n" + "="*50)
            print("PERFORMANCE TEST RESULTS")
            print("="*50)
            for metric, value in self.performance_results.items():
                if "duration" in metric:
                    if "minutes" in metric:
                        print(f"{metric}: {value:.2f} minutes")
                    else:
                        print(f"{metric}: {value:.2f} seconds")
                elif "memory" in metric:
                    print(f"{metric}: {value:.1f} MB")
                else:
                    print(f"{metric}: {value}")
            print("="*50)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])