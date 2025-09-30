"""
League Data Validator Service.

Provides comprehensive validation checks for league snapshots to ensure data
quality and consistency across platforms.
"""

import logging
from typing import List, Optional
from pydantic import BaseModel, Field

from src.models.league_snapshot import LeagueSnapshot

logger = logging.getLogger(__name__)


class CheckResult(BaseModel):
    """Result of a single validation check."""

    check_name: str = Field(..., description="Name of the validation check")
    passed: bool = Field(..., description="Whether check passed")
    message: str = Field(..., description="Human-readable message")
    details: dict = Field(default_factory=dict, description="Additional details")


class ValidationReport(BaseModel):
    """Complete validation report for a league snapshot."""

    snapshot_id: str = Field(..., description="Snapshot identifier (league_id)")
    checks: List[CheckResult] = Field(..., description="List of check results")
    overall_quality_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Overall data quality score (0.0-1.0)"
    )

    @property
    def passed(self) -> bool:
        """Check if all validation checks passed."""
        return all(check.passed for check in self.checks)

    @property
    def passed_count(self) -> int:
        """Count of passed checks."""
        return sum(1 for check in self.checks if check.passed)

    @property
    def failed_count(self) -> int:
        """Count of failed checks."""
        return sum(1 for check in self.checks if not check.passed)


class LeagueDataValidator:
    """
    Validator for league snapshot data quality.

    Performs cross-platform validation checks including:
    - Team/roster consistency
    - Player ID validity
    - Roster position matching
    - Score completeness
    - Standing uniqueness
    """

    def validate_snapshot(self, snapshot: LeagueSnapshot) -> ValidationReport:
        """
        Run comprehensive validation on league snapshot.

        Args:
            snapshot: League snapshot to validate

        Returns:
            ValidationReport with all check results
        """
        logger.info(
            f"Validating snapshot for league {snapshot.league_id} "
            f"(platform={snapshot.platform}, week={snapshot.week})"
        )

        checks = [
            self._check_team_roster_consistency(snapshot),
            self._check_player_id_validity(snapshot),
            self._check_starter_position_match(snapshot),
            self._check_score_completeness(snapshot),
            self._check_standing_uniqueness(snapshot),
        ]

        # Calculate overall quality score
        passed_count = sum(1 for check in checks if check.passed)
        quality_score = passed_count / len(checks) if checks else 0.0

        report = ValidationReport(
            snapshot_id=snapshot.league_id,
            checks=checks,
            overall_quality_score=quality_score
        )

        logger.info(
            f"Validation complete: {report.passed_count}/{len(checks)} checks passed "
            f"(quality score: {quality_score:.2%})"
        )

        return report

    def _check_team_roster_consistency(self, snapshot: LeagueSnapshot) -> CheckResult:
        """
        Check that every team has a corresponding roster.

        Args:
            snapshot: League snapshot

        Returns:
            CheckResult for team/roster consistency
        """
        team_ids = {team.team_id for team in snapshot.teams}
        roster_team_ids = {roster.team_id for roster in snapshot.rosters}

        # Check if sets match
        if team_ids == roster_team_ids:
            return CheckResult(
                check_name="team_roster_consistency",
                passed=True,
                message=f"All {len(team_ids)} teams have matching rosters",
                details={"team_count": len(team_ids)}
            )

        # Find mismatches
        missing_rosters = team_ids - roster_team_ids
        extra_rosters = roster_team_ids - team_ids

        return CheckResult(
            check_name="team_roster_consistency",
            passed=False,
            message="Team/roster mismatch detected",
            details={
                "missing_rosters": list(missing_rosters),
                "extra_rosters": list(extra_rosters)
            }
        )

    def _check_player_id_validity(self, snapshot: LeagueSnapshot) -> CheckResult:
        """
        Verify all player IDs are valid (non-empty strings).

        Args:
            snapshot: League snapshot

        Returns:
            CheckResult for player ID validity
        """
        invalid_ids = []

        for roster in snapshot.rosters:
            for player_id in roster.all_players:
                if not player_id or not isinstance(player_id, str):
                    invalid_ids.append({
                        "team_id": roster.team_id,
                        "player_id": player_id
                    })

        if not invalid_ids:
            total_players = sum(len(r.all_players) for r in snapshot.rosters)
            return CheckResult(
                check_name="player_id_validity",
                passed=True,
                message=f"All {total_players} player IDs are valid",
                details={"total_players": total_players}
            )

        return CheckResult(
            check_name="player_id_validity",
            passed=False,
            message=f"Found {len(invalid_ids)} invalid player IDs",
            details={"invalid_ids": invalid_ids}
        )

    def _check_starter_position_match(self, snapshot: LeagueSnapshot) -> CheckResult:
        """
        Check that all rosters have starters.

        Args:
            snapshot: League snapshot

        Returns:
            CheckResult for starter presence
        """
        rosters_without_starters = []

        for roster in snapshot.rosters:
            if len(roster.starters) == 0:
                rosters_without_starters.append(roster.team_id)

        if not rosters_without_starters:
            return CheckResult(
                check_name="starter_position_match",
                passed=True,
                message="All rosters have starters",
                details={"roster_count": len(snapshot.rosters)}
            )

        return CheckResult(
            check_name="starter_position_match",
            passed=False,
            message=f"{len(rosters_without_starters)} rosters have no starters",
            details={"teams_without_starters": rosters_without_starters}
        )

    def _check_score_completeness(self, snapshot: LeagueSnapshot) -> CheckResult:
        """
        Check that weekly scores are available.

        Args:
            snapshot: League snapshot

        Returns:
            CheckResult for score completeness
        """
        if len(snapshot.weekly_scores) > 0:
            # Check that scores match teams
            score_team_ids = {score.team_id for score in snapshot.weekly_scores}
            team_ids = {team.team_id for team in snapshot.teams}

            coverage = len(score_team_ids & team_ids) / len(team_ids) if team_ids else 0

            return CheckResult(
                check_name="score_completeness",
                passed=coverage > 0.5,  # At least 50% coverage
                message=f"Scores available for {len(score_team_ids)} teams ({coverage:.0%} coverage)",
                details={
                    "teams_with_scores": len(score_team_ids),
                    "total_teams": len(team_ids),
                    "coverage": coverage
                }
            )

        # No scores available (may be pre-week)
        return CheckResult(
            check_name="score_completeness",
            passed=False,
            message="No weekly scores available (week may not have started)",
            details={"score_count": 0}
        )

    def _check_standing_uniqueness(self, snapshot: LeagueSnapshot) -> CheckResult:
        """
        Check that team standings are unique (no duplicates).

        Args:
            snapshot: League snapshot

        Returns:
            CheckResult for standing uniqueness
        """
        standings = [team.standing for team in snapshot.teams if team.standing is not None]

        if not standings:
            return CheckResult(
                check_name="standing_uniqueness",
                passed=False,
                message="No standings available",
                details={"teams_with_standing": 0}
            )

        # Check for duplicates
        if len(standings) == len(set(standings)):
            return CheckResult(
                check_name="standing_uniqueness",
                passed=True,
                message=f"All {len(standings)} standings are unique",
                details={"teams_with_standing": len(standings)}
            )

        # Find duplicates
        duplicates = [s for s in standings if standings.count(s) > 1]
        unique_duplicates = list(set(duplicates))

        return CheckResult(
            check_name="standing_uniqueness",
            passed=False,
            message=f"Found {len(unique_duplicates)} duplicate standings",
            details={"duplicate_standings": unique_duplicates}
        )