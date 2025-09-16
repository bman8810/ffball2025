"""
Dagster partitions for the fantasy football projection system.

Defines weekly partitions for NFL seasons, handling:
- Regular season weeks (1-18)
- Playoff weeks (19-22)
- Season boundaries and week validation
- Backfill capabilities for historical data
"""

from dagster import WeeklyPartitionsDefinition, StaticPartitionsDefinition
from datetime import datetime, timedelta
import calendar


def get_nfl_season_start(season: int) -> datetime:
    """Get the start date of the NFL season.

    NFL season typically starts first Thursday after Labor Day.
    For simplicity, we'll use the first Tuesday of September as partition start.

    Args:
        season: NFL season year (e.g., 2024)

    Returns:
        datetime: Start of the NFL season
    """
    # First Tuesday of September
    sept_first = datetime(season, 9, 1)
    days_after_monday = (1 - sept_first.weekday()) % 7
    first_tuesday = sept_first + timedelta(days=days_after_monday)

    return first_tuesday


def get_nfl_season_end(season: int) -> datetime:
    """Get the end date of the NFL season including playoffs.

    Args:
        season: NFL season year

    Returns:
        datetime: End of the NFL season (late February/early March)
    """
    # Super Bowl is typically first Sunday in February of following year
    # Add buffer for playoff weeks
    return datetime(season + 1, 3, 1)


# Weekly partitions for current NFL season
current_season = datetime.now().year
if datetime.now().month < 6:  # If it's early in the year, likely previous season
    current_season -= 1

nfl_weekly_partitions = WeeklyPartitionsDefinition(
    start_date=get_nfl_season_start(current_season),
    end_date=get_nfl_season_end(current_season),
    timezone="America/New_York",
    fmt="%Y-W%U"  # Format: 2024-W36
)

# Season partitions for multi-year analysis
nfl_seasons = [str(year) for year in range(2020, current_season + 2)]
nfl_season_partitions = StaticPartitionsDefinition(nfl_seasons)

# Week partitions for regular season
regular_season_weeks = [str(week) for week in range(1, 19)]  # Weeks 1-18
regular_season_partitions = StaticPartitionsDefinition(regular_season_weeks)

# Position partitions for position-specific analysis
nfl_positions = ["QB", "RB", "WR", "TE", "DST", "K"]
position_partitions = StaticPartitionsDefinition(nfl_positions)

# League type partitions for different scoring systems
league_types = ["standard", "ppr", "half_ppr", "superflex"]
league_type_partitions = StaticPartitionsDefinition(league_types)


class NFLWeeklyPartitions:
    """Helper class for NFL weekly partition operations."""

    @staticmethod
    def get_current_week() -> int:
        """Get current NFL week based on date."""
        now = datetime.now()
        season_start = get_nfl_season_start(current_season)

        if now < season_start:
            return 1  # Preseason

        # Calculate weeks since season start
        weeks_elapsed = (now - season_start).days // 7 + 1

        # Cap at 22 (end of playoffs)
        return min(weeks_elapsed, 22)

    @staticmethod
    def is_regular_season(week: int) -> bool:
        """Check if week is regular season."""
        return 1 <= week <= 18

    @staticmethod
    def is_playoffs(week: int) -> bool:
        """Check if week is playoffs."""
        return 19 <= week <= 22

    @staticmethod
    def get_season_weeks(include_playoffs: bool = False) -> list[int]:
        """Get list of all season weeks."""
        if include_playoffs:
            return list(range(1, 23))  # Weeks 1-22
        else:
            return list(range(1, 19))   # Weeks 1-18

    @staticmethod
    def validate_week(week: int) -> bool:
        """Validate NFL week number."""
        return 1 <= week <= 22

    @staticmethod
    def get_week_date_range(season: int, week: int) -> tuple[datetime, datetime]:
        """Get date range for a specific NFL week.

        Args:
            season: NFL season year
            week: NFL week number

        Returns:
            tuple: (start_date, end_date) for the week
        """
        season_start = get_nfl_season_start(season)

        # Each week starts on Tuesday (for data processing)
        week_start = season_start + timedelta(weeks=week-1)
        week_end = week_start + timedelta(days=6)  # Monday end

        return week_start, week_end

    @staticmethod
    def get_partition_key(season: int, week: int) -> str:
        """Generate partition key for season/week combination."""
        return f"{season}_W{week:02d}"

    @staticmethod
    def parse_partition_key(partition_key: str) -> tuple[int, int]:
        """Parse partition key into season and week.

        Args:
            partition_key: Key in format "2024_W10"

        Returns:
            tuple: (season, week)
        """
        parts = partition_key.split('_W')
        if len(parts) != 2:
            raise ValueError(f"Invalid partition key format: {partition_key}")

        season = int(parts[0])
        week = int(parts[1])

        return season, week


# Custom multi-dimensional partition for season/week combinations
class SeasonWeekPartitions:
    """Multi-dimensional partitions for season and week combinations."""

    def __init__(self, seasons: list[int], weeks: list[int]):
        """Initialize season/week partitions.

        Args:
            seasons: List of NFL seasons
            weeks: List of NFL weeks
        """
        self.seasons = seasons
        self.weeks = weeks

        # Generate all combinations
        self.partition_keys = []
        for season in seasons:
            for week in weeks:
                self.partition_keys.append(f"{season}_W{week:02d}")

    def get_partition_keys(self) -> list[str]:
        """Get all partition keys."""
        return self.partition_keys

    def get_keys_for_season(self, season: int) -> list[str]:
        """Get partition keys for a specific season."""
        return [key for key in self.partition_keys if key.startswith(f"{season}_")]

    def get_keys_for_week(self, week: int) -> list[str]:
        """Get partition keys for a specific week across all seasons."""
        week_suffix = f"_W{week:02d}"
        return [key for key in self.partition_keys if key.endswith(week_suffix)]

    def get_recent_keys(self, n: int = 5) -> list[str]:
        """Get the most recent n partition keys."""
        # Sort by season and week
        sorted_keys = sorted(self.partition_keys, key=lambda x: NFLWeeklyPartitions.parse_partition_key(x))
        return sorted_keys[-n:]


# Pre-configured partition definitions for common use cases

# Current season with all weeks
current_season_partitions = SeasonWeekPartitions(
    seasons=[current_season],
    weeks=list(range(1, 19))  # Regular season only
)

# Historical analysis partitions (last 3 seasons)
historical_partitions = SeasonWeekPartitions(
    seasons=list(range(current_season - 2, current_season + 1)),
    weeks=list(range(1, 19))
)

# Backfill partitions for data pipeline setup
backfill_partitions = SeasonWeekPartitions(
    seasons=list(range(2020, current_season + 1)),
    weeks=list(range(1, 19))
)


def get_partition_config_for_asset(asset_type: str) -> dict:
    """Get appropriate partition configuration for different asset types.

    Args:
        asset_type: Type of asset ('projections', 'stats', 'analysis', etc.)

    Returns:
        dict: Partition configuration
    """
    if asset_type == "projections":
        # Projections need current season focus
        return {
            "partitions_def": StaticPartitionsDefinition(
                current_season_partitions.get_partition_keys()
            ),
            "partition_expr": "season_week"
        }

    elif asset_type == "historical_analysis":
        # Historical analysis needs multiple seasons
        return {
            "partitions_def": StaticPartitionsDefinition(
                historical_partitions.get_partition_keys()
            ),
            "partition_expr": "season_week"
        }

    elif asset_type == "backfill":
        # Backfill needs all available data
        return {
            "partitions_def": StaticPartitionsDefinition(
                backfill_partitions.get_partition_keys()
            ),
            "partition_expr": "season_week"
        }

    elif asset_type == "weekly":
        # Simple weekly partitioning
        return {
            "partitions_def": nfl_weekly_partitions,
            "partition_expr": "week"
        }

    else:
        # Default to current season
        return {
            "partitions_def": StaticPartitionsDefinition(
                current_season_partitions.get_partition_keys()
            ),
            "partition_expr": "season_week"
        }


def get_upstream_partitions(partition_key: str, lookback_weeks: int = 5) -> list[str]:
    """Get upstream partition keys for dependency calculations.

    Args:
        partition_key: Current partition key (e.g., "2024_W10")
        lookback_weeks: Number of previous weeks to include

    Returns:
        list: Upstream partition keys
    """
    season, week = NFLWeeklyPartitions.parse_partition_key(partition_key)

    upstream_keys = []

    # Get previous weeks in same season
    for w in range(max(1, week - lookback_weeks), week):
        upstream_keys.append(f"{season}_W{w:02d}")

    # If we need more weeks and it's early in season, get from previous season
    if len(upstream_keys) < lookback_weeks and week <= lookback_weeks:
        prev_season = season - 1
        remaining_weeks = lookback_weeks - len(upstream_keys)

        for w in range(18 - remaining_weeks + 1, 19):  # Last weeks of previous season
            upstream_keys.insert(0, f"{prev_season}_W{w:02d}")

    return upstream_keys


# Export commonly used partitions
__all__ = [
    "nfl_weekly_partitions",
    "nfl_season_partitions",
    "regular_season_partitions",
    "position_partitions",
    "league_type_partitions",
    "NFLWeeklyPartitions",
    "SeasonWeekPartitions",
    "current_season_partitions",
    "historical_partitions",
    "backfill_partitions",
    "get_partition_config_for_asset",
    "get_upstream_partitions"
]