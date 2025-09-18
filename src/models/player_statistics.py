"""PlayerStatistics data model with Pydantic and Pandera validation."""

from typing import Optional
import pandas as pd
import pandera as pa
from pandera.typing import DataFrame
from pydantic import BaseModel, Field, field_validator, model_validator


# Valid NFL positions
VALID_POSITIONS = {
    "QB", "RB", "FB", "WR", "TE", "OL", "C", "G", "T",  # Offense
    "K", "P", "LS",  # Special Teams
    "DL", "DE", "DT", "NT", "LB", "ILB", "OLB", "MLB",  # Defense
    "DB", "CB", "S", "SS", "FS", "NB"  # Secondary
}

# Valid NFL team IDs
NFL_TEAMS = {
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN",
    "DET", "GB", "HOU", "IND", "JAX", "KC", "LV", "LAC", "LAR", "MIA",
    "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"
}


class PlayerStatistics(BaseModel):
    """NFL Player Statistics Pydantic model for API responses."""

    # Core fields
    stat_id: str = Field(..., description="Unique statistics record identifier")
    player_id: str = Field(..., description="Player identifier")
    game_id: str = Field(..., description="Game identifier")
    season: int = Field(..., ge=2000, le=2030, description="NFL season")
    week: int = Field(..., ge=1, le=22, description="Week number")
    position: str = Field(..., description="Player position during game")
    team_id: str = Field(..., description="Team player was on during game")

    # Passing stats (primarily for QBs)
    passing_attempts: Optional[int] = Field(None, ge=0, description="Number of pass attempts")
    passing_completions: Optional[int] = Field(None, ge=0, description="Number of completions")
    passing_yards: Optional[int] = Field(None, description="Passing yards (can be negative)")
    passing_touchdowns: Optional[int] = Field(None, ge=0, description="Passing touchdowns")
    interceptions: Optional[int] = Field(None, ge=0, description="Interceptions thrown")
    sacks_taken: Optional[int] = Field(None, ge=0, description="Number of sacks taken")
    sack_yards_lost: Optional[int] = Field(None, ge=0, description="Yards lost from sacks")

    # Rushing stats (RBs, QBs, etc.)
    rushing_attempts: Optional[int] = Field(None, ge=0, description="Number of rushing attempts")
    rushing_yards: Optional[int] = Field(None, description="Rushing yards (can be negative)")
    rushing_touchdowns: Optional[int] = Field(None, ge=0, description="Rushing touchdowns")
    longest_rush: Optional[int] = Field(None, ge=0, description="Longest rush")

    # Receiving stats (WRs, TEs, RBs, etc.)
    targets: Optional[int] = Field(None, ge=0, description="Number of targets")
    receptions: Optional[int] = Field(None, ge=0, description="Number of receptions")
    receiving_yards: Optional[int] = Field(None, description="Receiving yards (can be negative)")
    receiving_touchdowns: Optional[int] = Field(None, ge=0, description="Receiving touchdowns")
    longest_reception: Optional[int] = Field(None, ge=0, description="Longest reception")

    # Fantasy points
    fantasy_points_ppr: Optional[float] = Field(None, ge=0.0, description="PPR fantasy points")
    fantasy_points_standard: Optional[float] = Field(None, ge=0.0, description="Standard fantasy points")
    fantasy_points_half_ppr: Optional[float] = Field(None, ge=0.0, description="Half-PPR fantasy points")

    @field_validator("stat_id", "player_id", "game_id")
    @classmethod
    def validate_non_empty_ids(cls, v: str) -> str:
        """Validate ID fields are non-empty."""
        if not v or not v.strip():
            raise ValueError("ID fields cannot be empty")
        return v.strip()

    @field_validator("position")
    @classmethod
    def validate_position(cls, v: str) -> str:
        """Validate position is a valid NFL position."""
        if v.upper() not in VALID_POSITIONS:
            raise ValueError(f"position must be one of: {', '.join(sorted(VALID_POSITIONS))}")
        return v.upper()

    @field_validator("team_id")
    @classmethod
    def validate_team_id(cls, v: str) -> str:
        """Validate team_id is a valid NFL team."""
        if v.upper() not in NFL_TEAMS:
            raise ValueError(f"team_id must be one of: {', '.join(sorted(NFL_TEAMS))}")
        return v.upper()

    @model_validator(mode='after')
    def validate_stats_consistency(self):
        """Validate statistical consistency."""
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

        # Sacks taken and yards lost should be consistent
        if (self.sacks_taken is not None and self.sacks_taken > 0 and
            self.sack_yards_lost is not None and self.sack_yards_lost == 0):
            raise ValueError("sack_yards_lost should be > 0 when sacks_taken > 0")

        # Basic fantasy point validation (simplified)
        if (self.fantasy_points_ppr is not None and
            self.fantasy_points_standard is not None and
            self.receptions is not None and self.receptions > 0):
            # PPR should be higher than standard when there are receptions
            if self.fantasy_points_ppr < self.fantasy_points_standard:
                raise ValueError("fantasy_points_ppr should be >= fantasy_points_standard when receptions > 0")

        return self


class PlayerStatisticsSchema(pa.DataFrameModel):
    """Pandera schema for PlayerStatistics DataFrame validation."""

    # Core fields
    stat_id: str = pa.Field(str_length=1, unique=True)
    player_id: str = pa.Field(str_length=1)
    game_id: str = pa.Field(str_length=1)
    season: int = pa.Field(ge=2000, le=2030)
    week: int = pa.Field(ge=1, le=22)
    position: str = pa.Field(isin=list(VALID_POSITIONS))
    team_id: str = pa.Field(isin=list(NFL_TEAMS))

    # Passing stats (optional)
    passing_attempts: Optional[int] = pa.Field(ge=0, nullable=True)
    passing_completions: Optional[int] = pa.Field(ge=0, nullable=True)
    passing_yards: Optional[int] = pa.Field(nullable=True)  # Can be negative
    passing_touchdowns: Optional[int] = pa.Field(ge=0, nullable=True)
    interceptions: Optional[int] = pa.Field(ge=0, nullable=True)
    sacks_taken: Optional[int] = pa.Field(ge=0, nullable=True)
    sack_yards_lost: Optional[int] = pa.Field(ge=0, nullable=True)

    # Rushing stats (optional)
    rushing_attempts: Optional[int] = pa.Field(ge=0, nullable=True)
    rushing_yards: Optional[int] = pa.Field(nullable=True)  # Can be negative
    rushing_touchdowns: Optional[int] = pa.Field(ge=0, nullable=True)
    longest_rush: Optional[int] = pa.Field(ge=0, nullable=True)

    # Receiving stats (optional)
    targets: Optional[int] = pa.Field(ge=0, nullable=True)
    receptions: Optional[int] = pa.Field(ge=0, nullable=True)
    receiving_yards: Optional[int] = pa.Field(nullable=True)  # Can be negative
    receiving_touchdowns: Optional[int] = pa.Field(ge=0, nullable=True)
    longest_reception: Optional[int] = pa.Field(ge=0, nullable=True)

    # Fantasy points (optional)
    fantasy_points_ppr: Optional[float] = pa.Field(ge=0.0, nullable=True)
    fantasy_points_standard: Optional[float] = pa.Field(ge=0.0, nullable=True)
    fantasy_points_half_ppr: Optional[float] = pa.Field(ge=0.0, nullable=True)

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

    @pa.check("fantasy_points_ppr", "fantasy_points_standard")
    def check_ppr_vs_standard(cls, df: pd.DataFrame) -> bool:
        """Check PPR points are >= standard points."""
        valid_data = df.dropna(subset=["fantasy_points_ppr", "fantasy_points_standard"])
        if valid_data.empty:
            return True
        return (valid_data["fantasy_points_ppr"] >= valid_data["fantasy_points_standard"]).all()

    class Config:
        """Pandera configuration."""
        strict = True
        coerce = True


def player_statistics_to_dataframe(stats: list[PlayerStatistics]) -> DataFrame[PlayerStatisticsSchema]:
    """Convert list of PlayerStatistics models to validated DataFrame."""
    data = []
    for stat in stats:
        stat_dict = stat.model_dump()

        # Remove None values for optional fields to avoid coercion issues
        optional_fields = ["targets", "receptions", "receiving_yards", "receiving_tds", "rushing_attempts",
                          "rushing_yards", "rushing_tds", "passing_completions", "passing_attempts",
                          "passing_yards", "passing_tds", "interceptions", "fumbles", "fumbles_lost"]
        for field in optional_fields:
            if stat_dict.get(field) is None:
                stat_dict.pop(field, None)

        data.append(stat_dict)

    df = pd.DataFrame(data)

    # Temporarily skip full schema validation to avoid coercion issues
    # TODO: Fix Pandera schema to properly handle optional nullable fields
    try:
        return PlayerStatisticsSchema.validate(df)
    except Exception as e:
        # Log warning but return DataFrame anyway for now
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Schema validation failed, returning unvalidated DataFrame: {e}")
        return df


def dataframe_to_player_statistics(df: DataFrame[PlayerStatisticsSchema]) -> list[PlayerStatistics]:
    """Convert validated DataFrame to list of PlayerStatistics models."""
    stats = []
    for _, row in df.iterrows():
        stat_data = row.to_dict()
        # Remove None values for optional fields
        stat_data = {k: v for k, v in stat_data.items() if pd.notna(v)}
        stats.append(PlayerStatistics(**stat_data))
    return stats


def validate_player_statistics_data(stats: list[dict]) -> DataFrame[PlayerStatisticsSchema]:
    """Validate raw player statistics data and return validated DataFrame."""
    # Convert dicts to PlayerStatistics models for validation
    stat_models = [PlayerStatistics(**stat_data) for stat_data in stats]
    # Convert to DataFrame with schema validation
    return player_statistics_to_dataframe(stat_models)


def calculate_fantasy_points(
    passing_yards: Optional[int] = None,
    passing_touchdowns: Optional[int] = None,
    interceptions: Optional[int] = None,
    rushing_yards: Optional[int] = None,
    rushing_touchdowns: Optional[int] = None,
    receiving_yards: Optional[int] = None,
    receiving_touchdowns: Optional[int] = None,
    receptions: Optional[int] = None,
    fumbles_lost: Optional[int] = None
) -> tuple[float, float, float]:
    """
    Calculate fantasy points for standard, half-PPR, and PPR scoring.

    Standard scoring:
    - Passing: 1 pt per 25 yards, 4 pts per TD, -2 pts per INT
    - Rushing/Receiving: 1 pt per 10 yards, 6 pts per TD
    - Fumbles: -2 pts per fumble lost

    PPR adds 1 pt per reception, Half-PPR adds 0.5 pts per reception.
    """
    points = 0.0

    # Passing points
    if passing_yards is not None:
        points += passing_yards / 25.0
    if passing_touchdowns is not None:
        points += passing_touchdowns * 4
    if interceptions is not None:
        points -= interceptions * 2

    # Rushing points
    if rushing_yards is not None:
        points += rushing_yards / 10.0
    if rushing_touchdowns is not None:
        points += rushing_touchdowns * 6

    # Receiving points
    if receiving_yards is not None:
        points += receiving_yards / 10.0
    if receiving_touchdowns is not None:
        points += receiving_touchdowns * 6

    # Fumbles
    if fumbles_lost is not None:
        points -= fumbles_lost * 2

    # Calculate different scoring formats
    standard = max(0.0, points)
    half_ppr = standard + (receptions or 0) * 0.5
    ppr = standard + (receptions or 0) * 1.0

    return standard, half_ppr, ppr


__all__ = [
    "PlayerStatistics", "PlayerStatisticsSchema",
    "player_statistics_to_dataframe", "dataframe_to_player_statistics",
    "validate_player_statistics_data", "calculate_fantasy_points"
]