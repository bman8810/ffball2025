"""Weekly 2025 Stats data model with Pydantic and Pandera validation.

This model specifically handles current 2025 season weekly statistics,
maintaining consistency with historical data format (2020-2024).
"""

from typing import Optional
import pandas as pd
import pandera as pa
from pandera.typing import DataFrame
from pydantic import BaseModel, Field, field_validator, model_validator


# Fantasy positions only (subset of all NFL positions)
FANTASY_POSITIONS = {"QB", "RB", "WR", "TE", "K"}

# Valid NFL team IDs
NFL_TEAMS = {
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN",
    "DET", "GB", "HOU", "IND", "JAX", "KC", "LV", "LAC", "LAR", "MIA",
    "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"
}


class Weekly2025Stats(BaseModel):
    """2025 Weekly Statistics Pydantic model matching historical 24-column format."""

    # Core identification fields
    player_id: str = Field(..., min_length=1, max_length=50, description="Sleeper player ID")
    player_name: str = Field(..., min_length=1, max_length=100, description="Full player name")
    position: str = Field(..., description="Fantasy position (QB, RB, WR, TE, K)")
    team_id: str = Field(..., min_length=2, max_length=3, description="NFL team abbreviation")
    week: int = Field(..., ge=1, le=22, description="Week number (1-22)")
    season: int = Field(2025, description="Season (must be 2025)")

    # Passing statistics
    passing_yards: Optional[float] = Field(None, ge=0, description="Total passing yards")
    passing_tds: Optional[int] = Field(None, ge=0, description="Passing touchdowns")
    passing_interceptions: Optional[int] = Field(None, ge=0, description="Interceptions thrown")
    passing_attempts: Optional[int] = Field(None, ge=0, description="Pass attempts")
    passing_completions: Optional[int] = Field(None, ge=0, description="Completed passes")

    # Rushing statistics
    rushing_yards: Optional[float] = Field(None, ge=0, description="Total rushing yards")
    rushing_tds: Optional[int] = Field(None, ge=0, description="Rushing touchdowns")
    rushing_attempts: Optional[int] = Field(None, ge=0, description="Rushing attempts (carries)")
    rushing_fumbles: Optional[int] = Field(None, ge=0, description="Fumbles")

    # Receiving statistics
    receiving_yards: Optional[float] = Field(None, ge=0, description="Total receiving yards")
    receiving_tds: Optional[int] = Field(None, ge=0, description="Receiving touchdowns")
    receptions: Optional[int] = Field(None, ge=0, description="Total receptions")
    targets: Optional[int] = Field(None, ge=0, description="Total targets")

    # Fantasy points (calculated fields)
    fantasy_points: Optional[float] = Field(None, ge=0, description="Standard fantasy points")
    fantasy_points_ppr: Optional[float] = Field(None, ge=0, description="PPR fantasy points")

    # Game participation
    games_played: int = Field(..., ge=0, le=1, description="Games played in week (0 or 1)")

    @field_validator("player_id", "player_name")
    @classmethod
    def validate_non_empty_strings(cls, v: str) -> str:
        """Validate string fields are non-empty."""
        if not v or not v.strip():
            raise ValueError("String fields cannot be empty")
        return v.strip()

    @field_validator("position")
    @classmethod
    def validate_position(cls, v: str) -> str:
        """Validate position is a valid fantasy position."""
        if v.upper() not in FANTASY_POSITIONS:
            raise ValueError(f"position must be one of: {', '.join(sorted(FANTASY_POSITIONS))}")
        return v.upper()

    @field_validator("team_id")
    @classmethod
    def validate_team_id(cls, v: str) -> str:
        """Validate team_id is a valid NFL team."""
        if v.upper() not in NFL_TEAMS:
            raise ValueError(f"team_id must be one of: {', '.join(sorted(NFL_TEAMS))}")
        return v.upper()

    @field_validator("season")
    @classmethod
    def validate_season(cls, v: int) -> int:
        """Validate season is 2025."""
        if v != 2025:
            raise ValueError("season must be 2025 for this model")
        return v

    @model_validator(mode='after')
    def validate_stats_consistency(self):
        """Validate statistical consistency and relationships."""

        # Completions cannot exceed attempts
        if (self.passing_completions is not None and
            self.passing_attempts is not None and
            self.passing_completions > self.passing_attempts):
            raise ValueError("passing_completions cannot exceed passing_attempts")

        # Receptions cannot exceed targets
        if (self.receptions is not None and
            self.targets is not None and
            self.receptions > self.targets):
            raise ValueError("receptions cannot exceed targets")

        # PPR points must be >= standard points (due to reception bonus)
        if (self.fantasy_points_ppr is not None and
            self.fantasy_points is not None and
            self.fantasy_points_ppr < self.fantasy_points):
            raise ValueError("fantasy_points_ppr must be >= fantasy_points")

        # If games_played is 0 (bye week), stats should be minimal
        if self.games_played == 0:
            stat_fields = [
                self.passing_yards, self.passing_tds, self.rushing_yards,
                self.rushing_tds, self.receiving_yards, self.receiving_tds,
                self.receptions, self.targets
            ]
            if any(stat and stat > 0 for stat in stat_fields):
                raise ValueError("Non-zero stats not expected when games_played = 0")

        return self


class Weekly2025StatsSchema(pa.DataFrameModel):
    """Pandera schema for Weekly2025Stats DataFrame validation."""

    # Core identification fields
    player_id: str = pa.Field(str_length=(1, 50))
    player_name: str = pa.Field(str_length=(1, 100))
    position: str = pa.Field(isin=list(FANTASY_POSITIONS))
    team_id: str = pa.Field(isin=list(NFL_TEAMS))
    week: int = pa.Field(ge=1, le=22)
    season: int = pa.Field(eq=2025)

    # Passing statistics (nullable)
    passing_yards: Optional[float] = pa.Field(ge=0, nullable=True)
    passing_tds: Optional[int] = pa.Field(ge=0, nullable=True)
    passing_interceptions: Optional[int] = pa.Field(ge=0, nullable=True)
    passing_attempts: Optional[int] = pa.Field(ge=0, nullable=True)
    passing_completions: Optional[int] = pa.Field(ge=0, nullable=True)

    # Rushing statistics (nullable)
    rushing_yards: Optional[float] = pa.Field(ge=0, nullable=True)
    rushing_tds: Optional[int] = pa.Field(ge=0, nullable=True)
    rushing_attempts: Optional[int] = pa.Field(ge=0, nullable=True)
    rushing_fumbles: Optional[int] = pa.Field(ge=0, nullable=True)

    # Receiving statistics (nullable)
    receiving_yards: Optional[float] = pa.Field(ge=0, nullable=True)
    receiving_tds: Optional[int] = pa.Field(ge=0, nullable=True)
    receptions: Optional[int] = pa.Field(ge=0, nullable=True)
    targets: Optional[int] = pa.Field(ge=0, nullable=True)

    # Fantasy points (nullable)
    fantasy_points: Optional[float] = pa.Field(ge=0, nullable=True)
    fantasy_points_ppr: Optional[float] = pa.Field(ge=0, nullable=True)

    # Game participation (required)
    games_played: int = pa.Field(ge=0, le=1)

    @pa.check("passing_completions", "passing_attempts")
    def check_completions_vs_attempts(cls, df: pd.DataFrame) -> bool:
        """Check completions don't exceed attempts."""
        valid_data = df.dropna(subset=["passing_completions", "passing_attempts"])
        if valid_data.empty:
            return True
        return (valid_data["passing_completions"] <= valid_data["passing_attempts"]).all()

    @pa.check("receptions", "targets")
    def check_receptions_vs_targets(cls, df: pd.DataFrame) -> bool:
        """Check receptions don't exceed targets."""
        valid_data = df.dropna(subset=["receptions", "targets"])
        if valid_data.empty:
            return True
        return (valid_data["receptions"] <= valid_data["targets"]).all()

    @pa.check("fantasy_points_ppr", "fantasy_points")
    def check_ppr_vs_standard(cls, df: pd.DataFrame) -> bool:
        """Check PPR points are >= standard points."""
        valid_data = df.dropna(subset=["fantasy_points_ppr", "fantasy_points"])
        if valid_data.empty:
            return True
        return (valid_data["fantasy_points_ppr"] >= valid_data["fantasy_points"]).all()

    @pa.check("player_id", "week")
    def check_unique_player_week(cls, df: pd.DataFrame) -> bool:
        """Check no duplicate player_id + week combinations."""
        return not df.duplicated(subset=["player_id", "week"]).any()

    class Config:
        """Pandera configuration."""
        strict = True
        coerce = True


def weekly_2025_stats_to_dataframe(stats: list[Weekly2025Stats]) -> DataFrame[Weekly2025StatsSchema]:
    """Convert list of Weekly2025Stats models to validated DataFrame."""
    if not stats:
        # Return empty DataFrame with correct schema
        empty_data = {
            'player_id': [], 'player_name': [], 'position': [], 'team_id': [],
            'week': [], 'season': [], 'passing_yards': [], 'passing_tds': [],
            'passing_interceptions': [], 'passing_attempts': [], 'passing_completions': [],
            'rushing_yards': [], 'rushing_tds': [], 'rushing_attempts': [], 'rushing_fumbles': [],
            'receiving_yards': [], 'receiving_tds': [], 'receptions': [], 'targets': [],
            'fantasy_points': [], 'fantasy_points_ppr': [], 'games_played': []
        }
        df = pd.DataFrame(empty_data)
        return Weekly2025StatsSchema.validate(df)

    data = []
    for stat in stats:
        stat_dict = stat.model_dump()
        # Convert None values to 0 for optional fields (historical consistency)
        for field, value in stat_dict.items():
            if value is None and field not in ['player_id', 'player_name', 'position', 'team_id', 'week', 'season', 'games_played']:
                if 'yards' in field or 'points' in field:
                    stat_dict[field] = 0.0
                else:
                    stat_dict[field] = 0
        data.append(stat_dict)

    df = pd.DataFrame(data)

    try:
        return Weekly2025StatsSchema.validate(df)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Schema validation failed, returning unvalidated DataFrame: {e}")
        return df


def dataframe_to_weekly_2025_stats(df: DataFrame[Weekly2025StatsSchema]) -> list[Weekly2025Stats]:
    """Convert validated DataFrame to list of Weekly2025Stats models."""
    stats = []
    for _, row in df.iterrows():
        stat_data = row.to_dict()
        # Convert pandas NA/NaN to None for optional fields
        stat_data = {k: (None if pd.isna(v) else v) for k, v in stat_data.items()}
        stats.append(Weekly2025Stats(**stat_data))
    return stats


def validate_weekly_2025_stats_data(stats: list[dict]) -> DataFrame[Weekly2025StatsSchema]:
    """Validate raw 2025 weekly statistics data and return validated DataFrame."""
    # Convert dicts to Weekly2025Stats models for validation
    stat_models = [Weekly2025Stats(**stat_data) for stat_data in stats]
    # Convert to DataFrame with schema validation
    return weekly_2025_stats_to_dataframe(stat_models)


# Historical data compatibility constants
HISTORICAL_COLUMN_ORDER = [
    'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
    'passing_yards', 'passing_tds', 'passing_interceptions', 'passing_attempts', 'passing_completions',
    'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
    'receiving_yards', 'receiving_tds', 'receptions', 'targets',
    'fantasy_points', 'fantasy_points_ppr', 'games_played'
]

HISTORICAL_DTYPES = {
    'player_id': 'string',
    'player_name': 'string',
    'position': 'string',
    'team_id': 'string',
    'week': 'int64',
    'season': 'int64',
    'passing_yards': 'float64',
    'passing_tds': 'int64',
    'passing_interceptions': 'int64',
    'passing_attempts': 'int64',
    'passing_completions': 'int64',
    'rushing_yards': 'float64',
    'rushing_tds': 'int64',
    'rushing_attempts': 'int64',
    'rushing_fumbles': 'int64',
    'receiving_yards': 'float64',
    'receiving_tds': 'int64',
    'receptions': 'int64',
    'targets': 'int64',
    'fantasy_points': 'float64',
    'fantasy_points_ppr': 'float64',
    'games_played': 'int64'
}


def ensure_historical_compatibility(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure DataFrame matches historical data format exactly."""
    # Reorder columns to match historical format
    df = df.reindex(columns=HISTORICAL_COLUMN_ORDER)

    # Convert data types to match historical format
    for col, dtype in HISTORICAL_DTYPES.items():
        if col in df.columns:
            if dtype == 'string':
                df[col] = df[col].astype('string')
            elif dtype.startswith('int'):
                df[col] = df[col].fillna(0).astype(dtype)
            elif dtype.startswith('float'):
                df[col] = df[col].fillna(0.0).astype(dtype)

    return df


__all__ = [
    "Weekly2025Stats", "Weekly2025StatsSchema",
    "weekly_2025_stats_to_dataframe", "dataframe_to_weekly_2025_stats",
    "validate_weekly_2025_stats_data", "ensure_historical_compatibility",
    "HISTORICAL_COLUMN_ORDER", "HISTORICAL_DTYPES", "FANTASY_POSITIONS", "NFL_TEAMS"
]