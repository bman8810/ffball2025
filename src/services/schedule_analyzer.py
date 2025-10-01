"""Schedule analyzer service for matchup favorability and defensive rankings."""

from typing import Dict, List, Literal, Optional
from src.models.defensive_ranking import DefensiveRanking
from src.models.schedule import Schedule, ScheduleMatchup


class ScheduleAnalyzer:
    """
    Analyze schedule strength and defensive matchups.

    Calculates defensive rankings from player stats and evaluates
    upcoming matchups for waiver wire decision-making.
    """

    # NFL teams (for validation)
    NFL_TEAMS = [
        "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN",
        "DET", "GB", "HOU", "IND", "JAX", "KC", "LAC", "LAR", "LV", "MIA",
        "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB",
        "TEN", "WAS"
    ]

    def get_defensive_rankings(
        self,
        season: int,
        week_end: int,
        stats_data: Optional[List[Dict]] = None
    ) -> List[DefensiveRanking]:
        """
        Calculate defensive rankings from player statistics.

        Args:
            season: NFL season year
            week_end: Last week to include in ranking
            stats_data: Player stats data (from Feature 003 Parquet)

        Returns:
            List of DefensiveRanking objects (one per position per team)
        """
        if stats_data is None:
            # Return estimated rankings if no data available
            return self._get_estimated_rankings(season, week_end)

        rankings = []

        # Calculate for each position
        for position in ["QB", "RB", "WR", "TE"]:
            # Aggregate fantasy points allowed by each defense
            defense_points = {}

            for team in self.NFL_TEAMS:
                # Filter stats for this defense and position
                # (In real implementation, would query from stats_data)
                # For now, create placeholder with league average
                defense_points[team] = {
                    "points_allowed": 15.0,  # League average placeholder
                    "games": 4
                }

            # Rank defenses (higher points allowed = easier matchup = higher rank)
            sorted_defenses = sorted(
                defense_points.items(),
                key=lambda x: x[1]["points_allowed"],
                reverse=False  # Lower points = tougher defense = lower rank number
            )

            # Create DefensiveRanking objects
            for rank, (team, data) in enumerate(sorted_defenses, start=1):
                matchup_label = self._get_matchup_label(rank)

                rankings.append(DefensiveRanking(
                    defense_team=team,
                    position=position,
                    season=season,
                    week_end=week_end,
                    rank=rank,
                    points_allowed_avg=data["points_allowed"],
                    games_analyzed=data["games"],
                    matchup_label=matchup_label
                ))

        return rankings

    def calculate_matchup_favorability(self, defensive_rank: int) -> float:
        """
        Calculate matchup favorability score from defensive rank.

        Args:
            defensive_rank: Defense rank (1-32, where 1=toughest)

        Returns:
            Favorability score (0-100, where 100=most favorable)
        """
        # Linear scale: rank 1 = 0 points, rank 32 = 100 points
        return ((defensive_rank - 1) / 31.0) * 100.0

    def get_player_schedule(
        self,
        player_team: str,
        current_week: int,
        season: int = 2025,
        weeks_ahead: int = 4,
        nfl_schedule: Optional[Dict] = None,
        defensive_rankings: Optional[List[DefensiveRanking]] = None,
        position: str = "WR"
    ) -> Schedule:
        """
        Get upcoming schedule for a player's team.

        Args:
            player_team: Player's NFL team abbreviation
            current_week: Current NFL week
            season: NFL season
            weeks_ahead: Number of weeks to look ahead (default: 4)
            nfl_schedule: NFL schedule data
            defensive_rankings: Pre-calculated defensive rankings
            position: Player position (for ranking lookup)

        Returns:
            Schedule object with matchups and strength score
        """
        matchups = []

        # Generate matchups for next N weeks
        for week_offset in range(1, weeks_ahead + 1):
            week = current_week + week_offset

            if week > 18:
                break  # Don't go past end of season

            # Get opponent from schedule (placeholder logic)
            opponent = self._get_opponent(player_team, week, nfl_schedule)

            if opponent is None:
                # Bye week
                matchups.append(ScheduleMatchup(
                    week=week,
                    opponent_team=None,
                    is_bye_week=True,
                    defensive_ranking=None,
                    matchup_label=None,
                    is_estimated=False
                ))
            else:
                # Regular game - get defensive ranking
                ranking = self._get_defense_rank(
                    opponent, position, defensive_rankings
                )

                matchup_label = self._get_matchup_label(ranking) if ranking else None

                matchups.append(ScheduleMatchup(
                    week=week,
                    opponent_team=opponent,
                    is_bye_week=False,
                    defensive_ranking=ranking,
                    matchup_label=matchup_label,
                    is_estimated=defensive_rankings is None
                ))

        # Calculate overall schedule strength
        strength_score = self.calculate_schedule_strength(matchups)

        # Create placeholder player_id (would come from caller)
        return Schedule(
            player_id="",  # Caller should set this
            player_team=player_team,
            position=position,
            matchups=matchups,
            schedule_strength_score=strength_score
        )

    def calculate_schedule_strength(self, matchups: List[ScheduleMatchup]) -> float:
        """
        Calculate aggregate schedule strength score.

        Args:
            matchups: List of upcoming matchups

        Returns:
            Schedule strength score (0-100, higher = easier)
        """
        favorability_scores = []

        for matchup in matchups:
            if matchup.is_bye_week:
                continue  # Skip bye weeks

            if matchup.defensive_ranking is not None:
                score = self.calculate_matchup_favorability(matchup.defensive_ranking)
                favorability_scores.append(score)

        if not favorability_scores:
            return 50.0  # Neutral if no data

        # Average favorability across all matchups
        return sum(favorability_scores) / len(favorability_scores)

    @staticmethod
    def _get_matchup_label(rank: int) -> Literal["Favorable", "Average", "Tough"]:
        """
        Get matchup label from defensive rank.

        Args:
            rank: Defensive rank (1-32)

        Returns:
            Matchup difficulty label
        """
        if rank <= 9:
            return "Tough"
        elif rank <= 19:
            return "Average"
        else:
            return "Favorable"

    def _get_opponent(
        self,
        team: str,
        week: int,
        nfl_schedule: Optional[Dict]
    ) -> Optional[str]:
        """
        Get opponent for a team in a given week.

        Args:
            team: Team abbreviation
            week: NFL week number
            nfl_schedule: NFL schedule data (optional)

        Returns:
            Opponent team abbreviation, or None if bye week
        """
        # Placeholder: Would query actual NFL schedule
        # For now, return a placeholder opponent or None for bye
        if week % 9 == 0:  # Simulate bye weeks
            return None

        # Return first different team as placeholder
        for opponent in self.NFL_TEAMS:
            if opponent != team:
                return opponent

        return None

    def _get_defense_rank(
        self,
        defense_team: str,
        position: str,
        defensive_rankings: Optional[List[DefensiveRanking]]
    ) -> Optional[int]:
        """
        Get defensive rank for a team/position combination.

        Args:
            defense_team: Defense team abbreviation
            position: Position (QB/RB/WR/TE)
            defensive_rankings: Pre-calculated rankings

        Returns:
            Defensive rank (1-32), or None if not found
        """
        if defensive_rankings is None:
            # Return middle-of-pack estimate
            return 16

        for ranking in defensive_rankings:
            if (ranking.defense_team == defense_team and
                ranking.position == position):
                return ranking.rank

        return None

    def _get_estimated_rankings(
        self,
        season: int,
        week_end: int
    ) -> List[DefensiveRanking]:
        """
        Generate estimated defensive rankings when data unavailable.

        Args:
            season: NFL season
            week_end: End week

        Returns:
            List of estimated DefensiveRanking objects
        """
        rankings = []

        for position in ["QB", "RB", "WR", "TE"]:
            for rank, team in enumerate(self.NFL_TEAMS, start=1):
                matchup_label = self._get_matchup_label(rank)

                rankings.append(DefensiveRanking(
                    defense_team=team,
                    position=position,
                    season=season,
                    week_end=week_end,
                    rank=rank,
                    points_allowed_avg=15.0,  # League average
                    games_analyzed=4,
                    matchup_label=matchup_label
                ))

        return rankings
