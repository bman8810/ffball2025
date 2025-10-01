"""Trade analysis service for generating trade recommendations."""

import uuid
from typing import List, Literal

from src.lib.recommendation_scorer import (
    calculate_trade_fairness,
    calculate_trade_score,
    positional_need_score,
)
from src.models.trade_recommendation import (
    TradePlayer,
    TradeRecommendation,
)


class TradeAnalyzer:
    """Analyzes user roster vs other league teams to generate trade recommendations."""

    def __init__(self, max_recommendations: int = 5):
        """
        Initialize trade analyzer.

        Args:
            max_recommendations: Maximum number of trade recommendations to return
        """
        self.max_recommendations = max_recommendations

    def analyze(
        self,
        league_id: str,
        user_id: str,
        platform: str,
        user_team_id: str,
        user_roster: List[dict],
        league_teams: List[dict],
        player_stats: List[dict],
    ) -> List[TradeRecommendation]:
        """
        Generate trade recommendations between user and other league teams.

        Args:
            league_id: League identifier
            user_id: User identifier
            platform: League platform (sleeper/espn)
            user_team_id: User's team ID
            user_roster: User's current roster
            league_teams: All teams in league (including user)
            player_stats: Player statistics from Feature 003

        Returns:
            List of TradeRecommendation objects ranked by score
        """
        # Calculate user's positional needs
        user_positions = self._count_roster_positions(user_roster)
        starter_requirements = self._get_starter_requirements()

        # Create stats lookup
        stats_by_player = {stat["player_id"]: stat for stat in player_stats}

        recommendations = []

        # Analyze trades with each other team
        for team in league_teams:
            team_id = team.get("team_id") or team.get("roster_id")

            # Skip user's own team
            if team_id == user_team_id:
                continue

            team_roster = team.get("roster", [])
            team_positions = self._count_roster_positions(team_roster)

            # Find mutually beneficial trades
            trades = self._find_trade_opportunities(
                user_roster=user_roster,
                user_positions=user_positions,
                partner_roster=team_roster,
                partner_positions=team_positions,
                starter_requirements=starter_requirements,
                stats_lookup=stats_by_player,
            )

            for trade in trades:
                # Calculate fairness score
                fairness = calculate_trade_fairness(
                    user_value=trade["user_value"],
                    partner_value=trade["partner_value"],
                )

                # Must meet minimum fairness threshold
                if fairness < 0.6:
                    continue

                # Calculate value gains
                user_gain = trade["user_value"] - trade["partner_value"]
                partner_gain = trade["partner_value"] - trade["user_value"]

                # Calculate positional fit for user
                user_pos_fit = self._calculate_positional_fit(
                    trade["players_in"], user_positions, starter_requirements
                )

                # Schedule optimization (placeholder - could check bye weeks)
                schedule_opt = 0.75

                # Calculate overall trade score
                overall_score = calculate_trade_score(
                    fairness_score=fairness,
                    positional_fit=user_pos_fit,
                    schedule_optimization=schedule_opt,
                    user_value_gain=user_gain,
                )

                # Determine trade type
                trade_type = self._determine_trade_type(user_gain, partner_gain)

                # Generate benefits explanations
                user_benefit = self._generate_benefit(
                    trade["players_in"],
                    user_positions,
                    user_gain,
                    is_user=True,
                )
                partner_benefit = self._generate_benefit(
                    trade["players_out"],
                    team_positions,
                    partner_gain,
                    is_user=False,
                )

                # Create recommendation with deterministic ID to prevent duplicates
                # ID based on league, user, partner, and players involved
                player_ids = "_".join(sorted([p.player_id for p in trade["players_out"] + trade["players_in"]]))
                recommendation = TradeRecommendation(
                    id=f"trade_{league_id}_{user_id}_{team_id}_{player_ids[:40]}",
                    league_id=league_id,
                    user_id=user_id,
                    platform=platform,
                    user_team_id=user_team_id,
                    partner_team_id=team_id,
                    partner_team_name=team.get("team_name", "Unknown Team"),
                    players_out=trade["players_out"],
                    players_in=trade["players_in"],
                    fairness_score=fairness,
                    user_value_gain=user_gain,
                    partner_value_gain=partner_gain,
                    positional_fit_score=user_pos_fit,
                    schedule_optimization_score=schedule_opt,
                    user_benefit=user_benefit,
                    partner_benefit=partner_benefit,
                    trade_type=trade_type,
                )

                recommendations.append(recommendation)

        # Sort by overall score (user value gain)
        recommendations.sort(key=lambda x: x.user_value_gain, reverse=True)

        return recommendations[: self.max_recommendations]

    def _find_trade_opportunities(
        self,
        user_roster: List[dict],
        user_positions: dict[str, int],
        partner_roster: List[dict],
        partner_positions: dict[str, int],
        starter_requirements: dict[str, int],
        stats_lookup: dict,
    ) -> List[dict]:
        """
        Find mutually beneficial 1-for-1 trade opportunities.

        Returns list of trade dicts with players_out, players_in, values.
        """
        trades = []

        # Identify user's surplus positions (depth > required)
        user_surplus = self._identify_surplus(user_positions, starter_requirements)

        # Identify partner's surplus positions
        partner_surplus = self._identify_surplus(partner_positions, starter_requirements)

        # Find 1-for-1 trades where each team gets a surplus position
        for user_player in user_roster:
            if user_player.get("position") not in user_surplus:
                continue

            for partner_player in partner_roster:
                if partner_player.get("position") not in partner_surplus:
                    continue

                # Different positions (e.g., RB for WR)
                if user_player.get("position") == partner_player.get("position"):
                    continue

                # Calculate player values
                user_value = self._get_player_value(
                    user_player.get("player_id"), stats_lookup
                )
                partner_value = self._get_player_value(
                    partner_player.get("player_id"), stats_lookup
                )

                if user_value == 0 or partner_value == 0:
                    continue

                # Create trade
                trades.append(
                    {
                        "players_out": [
                            TradePlayer(
                                player_id=user_player.get("player_id"),
                                player_name=user_player.get("full_name", "Unknown"),
                                position=user_player.get("position", "UNK"),
                                projected_points_ros=user_value,
                            )
                        ],
                        "players_in": [
                            TradePlayer(
                                player_id=partner_player.get("player_id"),
                                player_name=partner_player.get("full_name", "Unknown"),
                                position=partner_player.get("position", "UNK"),
                                projected_points_ros=partner_value,
                            )
                        ],
                        "user_value": partner_value,  # What user receives
                        "partner_value": user_value,  # What partner receives
                    }
                )

        return trades

    def _count_roster_positions(self, roster: List[dict]) -> dict[str, int]:
        """Count players by position on roster."""
        position_counts = {}
        for player in roster:
            position = player.get("position", "UNKNOWN")
            position_counts[position] = position_counts.get(position, 0) + 1
        return position_counts

    def _get_starter_requirements(self) -> dict[str, int]:
        """Get typical starter requirements."""
        return {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1, "DEF": 1}

    def _identify_surplus(
        self, positions: dict[str, int], requirements: dict[str, int]
    ) -> List[str]:
        """Identify positions with surplus depth."""
        surplus = []
        for position, count in positions.items():
            required = requirements.get(position, 1)
            if count > required + 1:  # At least 2+ depth beyond starters
                surplus.append(position)
        return surplus

    def _get_player_value(self, player_id: str, stats_lookup: dict) -> float:
        """Get player's rest-of-season projected value."""
        stats = stats_lookup.get(player_id, {})
        # Use fantasy_points_ppr * remaining weeks (assume 10 weeks remaining)
        ppg = stats.get("fantasy_points_ppr", 0.0)
        return ppg * 10

    def _calculate_positional_fit(
        self,
        players_in: List[TradePlayer],
        current_positions: dict[str, int],
        requirements: dict[str, int],
    ) -> float:
        """Calculate how well incoming players fill positional needs."""
        if not players_in:
            return 0.0

        fit_scores = []
        for player in players_in:
            pos_fit = positional_need_score(
                player.position, current_positions, requirements
            )
            fit_scores.append(pos_fit)

        return sum(fit_scores) / len(fit_scores)

    def _determine_trade_type(
        self, user_gain: float, partner_gain: float
    ) -> Literal["win_now", "sell_high", "buy_low", "balanced"]:
        """Determine trade strategy type."""
        if abs(user_gain - partner_gain) < 5:
            return "balanced"
        elif user_gain > partner_gain:
            return "buy_low"
        else:
            return "sell_high"

    def _generate_benefit(
        self,
        players: List[TradePlayer],
        positions: dict[str, int],
        value_gain: float,
        is_user: bool,
    ) -> str:
        """Generate benefit explanation for trade."""
        if not players:
            return "No clear benefit."

        position = players[0].position
        current_count = positions.get(position, 0)

        reasons = []

        if value_gain > 10:
            reasons.append(f"Gains {value_gain:.1f} projected points")

        if current_count < 2:
            reasons.append(f"Fills critical {position} need")
        elif current_count < 3:
            reasons.append(f"Adds {position} depth")

        if not reasons:
            reasons.append(f"Acquires {position}")

        return ". ".join(reasons) + "."
