"""Waiver wire analysis service for generating player recommendations."""

import uuid
from typing import List, Optional

from src.lib.recommendation_scorer import (
    calculate_schedule_strength,
    calculate_injury_risk_score,
    calculate_recent_trend_score,
    calculate_waiver_score,
    positional_need_score,
)
from src.models.waiver_recommendation import WaiverRecommendation


class WaiverAnalyzer:
    """Analyzes user roster vs available players to generate waiver recommendations."""

    def __init__(self, max_recommendations: int = 10):
        """
        Initialize waiver analyzer.

        Args:
            max_recommendations: Maximum number of recommendations to return
        """
        self.max_recommendations = max_recommendations

    def analyze(
        self,
        league_id: str,
        user_id: str,
        platform: str,
        user_roster: List[dict],
        available_players: List[dict],
        player_stats: List[dict],
        position_filter: Optional[List[str]] = None,
    ) -> List[WaiverRecommendation]:
        """
        Generate waiver wire recommendations.

        Args:
            league_id: League identifier
            user_id: User identifier
            platform: League platform (sleeper/espn)
            user_roster: User's current roster (list of player dicts)
            available_players: Available waiver wire players
            player_stats: Player statistics from Feature 003
            position_filter: Optional position filter (e.g., ['QB', 'RB'])

        Returns:
            List of WaiverRecommendation objects ranked by score
        """
        # Calculate positional needs from user roster
        roster_positions = self._count_roster_positions(user_roster)
        starter_positions = self._get_starter_requirements()

        # Create stats lookup for quick access
        stats_by_player = {stat["player_id"]: stat for stat in player_stats}

        recommendations = []

        for player in available_players:
            player_id = player.get("player_id")
            position = player.get("position")

            # Apply position filter if provided
            if position_filter and position not in position_filter:
                continue

            # Get player stats
            player_stat = stats_by_player.get(player_id, {})

            if not player_stat:
                continue  # Skip players without stats

            # Calculate individual scoring factors
            pos_need = positional_need_score(
                position, roster_positions, starter_positions
            )

            # Get projected points (4-week average)
            projected_4wk = self._calculate_projected_4wk(player_stat)

            # Schedule strength (opponent defensive ranks)
            schedule_score = calculate_schedule_strength(
                player_stat.get("opponent_ranks", []), league_size=12
            )

            # Injury risk
            injury_score = calculate_injury_risk_score(
                player_stat.get("injury_history", []),
                player_stat.get("injury_status", "Healthy"),
            )

            # Recent trend
            trend_score = calculate_recent_trend_score(
                player_stat.get("recent_points", [])
            )

            # Calculate overall recommendation score
            overall_score = calculate_waiver_score(
                projected_points_4wk=projected_4wk,
                positional_need=pos_need,
                schedule_strength=schedule_score,
                injury_risk=injury_score,
                recent_trend=trend_score,
            )

            # Generate rationale
            rationale = self._generate_rationale(
                player_name=player.get("full_name", "Unknown"),
                position=position,
                pos_need=pos_need,
                projected_4wk=projected_4wk,
                schedule_score=schedule_score,
            )

            # Create recommendation with deterministic ID to prevent duplicates
            recommendation = WaiverRecommendation(
                id=f"waiver_{league_id}_{user_id}_{player_id}",
                league_id=league_id,
                user_id=user_id,
                platform=platform,
                player_id=player_id,
                player_name=player.get("full_name", "Unknown"),
                position=position,
                nfl_team=player.get("team", "UNK"),
                recommendation_score=overall_score,
                projected_points_4wk=projected_4wk,
                positional_need_score=pos_need,
                schedule_strength_score=schedule_score,
                injury_risk_score=injury_score,
                recent_trend_score=trend_score,
                rationale=rationale,
                available_on_waiver=True,
            )

            recommendations.append(recommendation)

        # Sort by recommendation score (descending)
        recommendations.sort(key=lambda x: x.recommendation_score, reverse=True)

        # Return top N recommendations
        return recommendations[: self.max_recommendations]

    def _count_roster_positions(self, roster: List[dict]) -> dict[str, int]:
        """Count players by position on roster."""
        position_counts = {}
        for player in roster:
            position = player.get("position", "UNKNOWN")
            position_counts[position] = position_counts.get(position, 0) + 1
        return position_counts

    def _get_starter_requirements(self) -> dict[str, int]:
        """Get typical starter requirements (can be customized per league)."""
        return {
            "QB": 1,
            "RB": 2,
            "WR": 2,
            "TE": 1,
            "FLEX": 1,  # RB/WR/TE
            "K": 1,
            "DEF": 1,
        }

    def _calculate_projected_4wk(self, player_stat: dict) -> float:
        """
        Calculate 4-week projected points.

        Uses recent performance and season average.
        """
        # Use fantasy_points_ppr if available (Feature 003 field)
        season_avg = player_stat.get("fantasy_points_ppr", 0.0)
        recent_points = player_stat.get("recent_points", [])

        if recent_points and len(recent_points) >= 3:
            # Weight recent performance more heavily
            recent_avg = sum(recent_points[-3:]) / len(recent_points[-3:])
            projected_per_game = 0.6 * recent_avg + 0.4 * season_avg
        else:
            projected_per_game = season_avg

        # Project over 4 weeks
        return projected_per_game * 4

    def _generate_rationale(
        self,
        player_name: str,
        position: str,
        pos_need: float,
        projected_4wk: float,
        schedule_score: float,
    ) -> str:
        """Generate human-readable rationale for recommendation."""
        reasons = [f"{player_name} ({position})"]

        # Projected points
        if projected_4wk > 80:
            reasons.append(f"high projection ({projected_4wk:.1f} pts/4wk)")
        elif projected_4wk > 50:
            reasons.append(f"solid projection ({projected_4wk:.1f} pts/4wk)")

        # Positional need
        if pos_need >= 0.8:
            reasons.append(f"fills critical {position} need")
        elif pos_need >= 0.6:
            reasons.append(f"adds {position} depth")

        # Schedule
        if schedule_score >= 0.7:
            reasons.append("favorable upcoming schedule")
        elif schedule_score <= 0.3:
            reasons.append("tough schedule ahead")

        return ". ".join(reasons) + "."
