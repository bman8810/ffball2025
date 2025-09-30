"""
League snapshot data model.

Represents a complete snapshot of a fantasy league at a specific point in time,
including teams, rosters, and weekly scores. Supports serialization to Parquet format.
"""

from datetime import datetime
from pathlib import Path
from typing import List, Literal, Optional
import pandas as pd
from pydantic import BaseModel, Field, field_validator

from src.models.fantasy_team import Team
from src.models.fantasy_roster import Roster


class WeeklyScore(BaseModel):
    """
    Weekly matchup score for a team.

    Represents a team's score for a specific week.
    """

    team_id: str = Field(..., description="Team identifier")
    week: int = Field(..., ge=1, le=18, description="NFL week number")
    points: float = Field(..., ge=0.0, description="Points scored this week")
    matchup_id: Optional[int] = Field(default=None, description="Matchup identifier (null for bye weeks)")
    opponent_team_id: Optional[str] = Field(default=None, description="Opponent team ID")

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "team_id": "1",
                "week": 4,
                "points": 132.45,
                "matchup_id": 2,
                "opponent_team_id": "5"
            }
        }


class LeagueSnapshot(BaseModel):
    """
    Complete league snapshot at a point in time.

    Contains all league data: metadata, teams, rosters, and weekly scores.
    Supports Parquet serialization for efficient storage and retrieval.
    """

    # Snapshot metadata
    snapshot_timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="When this snapshot was taken"
    )

    # League identity
    league_id: str = Field(..., description="League identifier")
    platform: Literal["sleeper", "espn"] = Field(..., description="League platform")
    season: int = Field(..., ge=2020, le=2030, description="Season year")
    week: int = Field(..., ge=1, le=18, description="NFL week this snapshot represents")

    # League data
    teams: List[Team] = Field(..., description="All teams in league")
    rosters: List[Roster] = Field(..., description="All team rosters")
    weekly_scores: List[WeeklyScore] = Field(
        default_factory=list,
        description="Weekly scores for this week"
    )

    # Data quality
    data_quality_score: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Data completeness score (0.0-1.0)"
    )

    @property
    def snapshot_date(self) -> str:
        """Get snapshot date in YYYY-MM-DD format."""
        return self.snapshot_timestamp.strftime("%Y-%m-%d")

    @property
    def team_count(self) -> int:
        """Get number of teams in snapshot."""
        return len(self.teams)

    @property
    def total_players(self) -> int:
        """Get total number of players across all rosters."""
        return sum(len(roster.all_players) for roster in self.rosters)

    @field_validator("teams")
    @classmethod
    def validate_teams_not_empty(cls, v: List[Team]) -> List[Team]:
        """Validate teams list is not empty."""
        if not v or len(v) == 0:
            raise ValueError("Snapshot must contain at least one team")
        return v

    @field_validator("rosters")
    @classmethod
    def validate_rosters_match_teams(cls, v: List[Roster], info) -> List[Roster]:
        """Validate each team has exactly one roster."""
        if "teams" in info.data:
            teams = info.data["teams"]
            team_ids = {team.team_id for team in teams}
            roster_team_ids = {roster.team_id for roster in v}

            if team_ids != roster_team_ids:
                missing_rosters = team_ids - roster_team_ids
                extra_rosters = roster_team_ids - team_ids
                msg_parts = []
                if missing_rosters:
                    msg_parts.append(f"Teams without rosters: {missing_rosters}")
                if extra_rosters:
                    msg_parts.append(f"Rosters without teams: {extra_rosters}")
                raise ValueError("Team-roster mismatch: " + "; ".join(msg_parts))

        return v

    def to_parquet(self, output_path: Path) -> None:
        """
        Serialize snapshot to Parquet file.

        Args:
            output_path: Path to output Parquet file

        The snapshot is converted to a DataFrame with nested structures flattened:
        - Teams become columns prefixed with 'team_'
        - Rosters become columns prefixed with 'roster_'
        - Weekly scores become columns prefixed with 'score_'
        """
        # Create output directory if needed
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert to dictionary for DataFrame
        snapshot_dict = {
            "snapshot_timestamp": [self.snapshot_timestamp],
            "league_id": [self.league_id],
            "platform": [self.platform],
            "season": [self.season],
            "week": [self.week],
            "team_count": [self.team_count],
            "total_players": [self.total_players],
            "data_quality_score": [self.data_quality_score],
            # Store complex data as JSON strings
            "teams_json": [pd.Series([t.model_dump() for t in self.teams]).to_json()],
            "rosters_json": [pd.Series([r.model_dump() for r in self.rosters]).to_json()],
            "scores_json": [pd.Series([s.model_dump() for s in self.weekly_scores]).to_json()]
        }

        # Create DataFrame and save
        df = pd.DataFrame(snapshot_dict)
        df.to_parquet(output_path, compression="snappy", index=False)

    @classmethod
    def from_parquet(cls, input_path: Path) -> "LeagueSnapshot":
        """
        Deserialize snapshot from Parquet file.

        Args:
            input_path: Path to input Parquet file

        Returns:
            LeagueSnapshot: Reconstructed snapshot object
        """
        # Load Parquet file
        df = pd.read_parquet(input_path)

        # Get first row (snapshot is single-row DataFrame)
        row = df.iloc[0]

        # Reconstruct teams
        teams_data = pd.read_json(row["teams_json"], typ="series").tolist()
        teams = [Team(**t) for t in teams_data]

        # Reconstruct rosters
        rosters_data = pd.read_json(row["rosters_json"], typ="series").tolist()
        rosters = [Roster(**r) for r in rosters_data]

        # Reconstruct scores
        scores_data = pd.read_json(row["scores_json"], typ="series").tolist()
        weekly_scores = [WeeklyScore(**s) for s in scores_data]

        # Reconstruct snapshot
        return cls(
            snapshot_timestamp=row["snapshot_timestamp"],
            league_id=row["league_id"],
            platform=row["platform"],
            season=row["season"],
            week=row["week"],
            teams=teams,
            rosters=rosters,
            weekly_scores=weekly_scores,
            data_quality_score=row["data_quality_score"]
        )

    class Config:
        """Pydantic model configuration."""
        json_schema_extra = {
            "example": {
                "snapshot_timestamp": "2025-09-29T14:30:00Z",
                "league_id": "987654321",
                "platform": "sleeper",
                "season": 2025,
                "week": 4,
                "teams": [
                    {
                        "team_id": "1",
                        "league_id": "987654321",
                        "platform": "sleeper",
                        "name": "Team A",
                        "owner_name": "John Doe",
                        "owner_id": "user_123",
                        "record": {"wins": 3, "losses": 0, "ties": 0},
                        "standing": 1,
                        "points_for": 456.78,
                        "points_against": 398.23
                    }
                ],
                "rosters": [
                    {
                        "team_id": "1",
                        "league_id": "987654321",
                        "platform": "sleeper",
                        "slots": [
                            {"player_id": "4881", "designation": "starter", "position": "QB"}
                        ]
                    }
                ],
                "weekly_scores": [
                    {
                        "team_id": "1",
                        "week": 4,
                        "points": 132.45,
                        "matchup_id": 2,
                        "opponent_team_id": "5"
                    }
                ],
                "data_quality_score": 0.95
            }
        }
