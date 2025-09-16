"""
Trade analysis engine for FFball2025.

Analyzes trade opportunities based on:
- Positional needs and depth
- Player value and projections
- Team schedules and bye weeks
- Risk tolerance and trade fairness
"""

from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, func
from enum import Enum

from ..data.models import (
    Player, Projection, WeeklyStats, League, Team, RunMeta
)
from ..projections.scoring import ScoringEngine


class TradeDirection(Enum):
    """Trade direction from perspective of team 1."""
    GIVE = "give"
    GET = "get"


@dataclass
class TradeAnalysis:
    """Analysis of a potential trade."""
    team1_id: int
    team2_id: int
    team1_gives: List[int]  # player IDs
    team1_gets: List[int]   # player IDs

    # Fair value analysis
    team1_value_given: float
    team1_value_received: float
    team2_value_given: float
    team2_value_received: float
    fairness_score: float  # 0-1, 1 = perfectly fair

    # Team fit analysis
    team1_need_score: float  # How much team1 needs what they get
    team2_need_score: float  # How much team2 needs what they get
    team1_depth_score: float # How much team1 can spare what they give
    team2_depth_score: float # How much team2 can spare what they give

    # Overall recommendation
    recommendation_score: float  # 0-1, higher = better trade for team1
    rationale: List[str]        # Human-readable explanations
    risk_factors: List[str]     # Potential concerns
    confidence: float           # 0-1, confidence in analysis


@dataclass
class TeamRoster:
    """Simplified representation of a team's roster."""
    team_id: int
    players_by_position: Dict[str, List[Dict]]  # position -> [{'player_id': int, 'projection': float}]
    positional_needs: Dict[str, float]  # position -> need score (0-1)
    positional_depth: Dict[str, float]  # position -> depth score (0-1)


class TradeEngine:
    """
    Trade analysis engine for evaluating trade opportunities.

    Features:
    - Fair value assessment using projections and recent performance
    - Team fit analysis based on positional needs and depth
    - Risk assessment for injury-prone players
    - Schedule considerations (bye weeks, playoff schedule)
    """

    def __init__(self, session: Session, run_id: str):
        self.session = session
        self.run_id = run_id
        self.scoring_engine = ScoringEngine()

    def analyze_trade(
        self,
        league_id: int,
        team1_id: int,
        team2_id: int,
        team1_gives: List[int],
        team1_gets: List[int],
        season: int,
        current_week: int
    ) -> TradeAnalysis:
        """
        Analyze a potential trade between two teams.

        Args:
            league_id: League ID
            team1_id: ID of first team (perspective for analysis)
            team2_id: ID of second team
            team1_gives: List of player IDs team1 would trade away
            team1_gets: List of player IDs team1 would receive
            season: Current season
            current_week: Current week

        Returns:
            TradeAnalysis with detailed evaluation
        """
        league = self.session.query(League).filter_by(id=league_id).first()
        if not league:
            raise ValueError(f"League {league_id} not found")

        # Get player projections for value calculation
        all_player_ids = team1_gives + team1_gets
        player_projections = self._get_player_projections(
            all_player_ids, season, current_week, league_id
        )

        # Calculate fair values
        team1_value_given = sum(
            player_projections.get(pid, 0) for pid in team1_gives
        )
        team1_value_received = sum(
            player_projections.get(pid, 0) for pid in team1_gets
        )
        team2_value_given = team1_value_received  # What team2 gives = what team1 gets
        team2_value_received = team1_value_given  # What team2 gets = what team1 gives

        fairness_score = self._calculate_fairness_score(
            team1_value_given, team1_value_received
        )

        # Get team rosters for fit analysis
        team1_roster = self._get_team_roster(team1_id, league_id, season, current_week)
        team2_roster = self._get_team_roster(team2_id, league_id, season, current_week)

        # Analyze team fit
        team1_need_score = self._calculate_need_score(
            team1_roster, team1_gets, player_projections
        )
        team2_need_score = self._calculate_need_score(
            team2_roster, team1_gives, player_projections
        )

        team1_depth_score = self._calculate_depth_score(
            team1_roster, team1_gives, player_projections
        )
        team2_depth_score = self._calculate_depth_score(
            team2_roster, team1_gets, player_projections
        )

        # Calculate overall recommendation score
        recommendation_score = self._calculate_recommendation_score(
            fairness_score, team1_need_score, team1_depth_score,
            team1_value_given, team1_value_received
        )

        # Generate rationale and risk factors
        rationale = self._generate_trade_rationale(
            team1_gives, team1_gets, player_projections,
            fairness_score, team1_need_score, team1_depth_score
        )

        risk_factors = self._identify_trade_risks(
            team1_gives, team1_gets, season, current_week
        )

        # Calculate confidence based on data quality
        confidence = self._calculate_confidence(
            all_player_ids, season, current_week
        )

        return TradeAnalysis(
            team1_id=team1_id,
            team2_id=team2_id,
            team1_gives=team1_gives,
            team1_gets=team1_gets,
            team1_value_given=team1_value_given,
            team1_value_received=team1_value_received,
            team2_value_given=team2_value_given,
            team2_value_received=team2_value_received,
            fairness_score=fairness_score,
            team1_need_score=team1_need_score,
            team2_need_score=team2_need_score,
            team1_depth_score=team1_depth_score,
            team2_depth_score=team2_depth_score,
            recommendation_score=recommendation_score,
            rationale=rationale,
            risk_factors=risk_factors,
            confidence=confidence
        )

    def find_trade_opportunities(
        self,
        league_id: int,
        team_id: int,
        season: int,
        current_week: int,
        max_suggestions: int = 5
    ) -> List[TradeAnalysis]:
        """
        Find potential trade opportunities for a team.

        Args:
            league_id: League ID
            team_id: Team looking for trades
            season: Current season
            current_week: Current week
            max_suggestions: Maximum trade suggestions to return

        Returns:
            List of recommended trades, sorted by recommendation score
        """
        # Get all teams in league (excluding the requesting team)
        other_teams = self._get_other_teams(league_id, team_id)

        # Get current team roster for needs analysis
        requesting_roster = self._get_team_roster(team_id, league_id, season, current_week)

        # Identify team's biggest needs
        top_needs = self._identify_top_needs(requesting_roster)

        # Find tradeable assets from other teams that fill needs
        trade_opportunities = []

        for other_team_id in other_teams:
            other_roster = self._get_team_roster(other_team_id, league_id, season, current_week)

            # Find players that could help requesting team
            potential_targets = self._find_potential_targets(
                other_roster, top_needs, requesting_roster
            )

            # For each target, find fair return packages
            for target_players in potential_targets[:3]:  # Top 3 targets per team
                trade_packages = self._generate_trade_packages(
                    requesting_roster, other_roster, target_players, season, current_week
                )

                # Analyze each package
                for package in trade_packages[:2]:  # Top 2 packages per target
                    if len(package['give']) > 0 and len(package['get']) > 0:
                        analysis = self.analyze_trade(
                            league_id, team_id, other_team_id,
                            package['give'], package['get'],
                            season, current_week
                        )
                        trade_opportunities.append(analysis)

        # Sort by recommendation score and return top suggestions
        trade_opportunities.sort(key=lambda x: x.recommendation_score, reverse=True)
        return trade_opportunities[:max_suggestions]

    def _get_player_projections(
        self, player_ids: List[int], season: int, current_week: int, league_id: int
    ) -> Dict[int, float]:
        """Get average projected fantasy points for players over next 4 weeks."""
        projections = {}

        upcoming_weeks = [current_week + i for i in range(1, 5)]  # Next 4 weeks

        for player_id in player_ids:
            player_projections = (
                self.session.query(Projection)
                .filter(
                    Projection.player_id == player_id,
                    Projection.league_id == league_id,
                    Projection.season == season,
                    Projection.week.in_(upcoming_weeks)
                )
                .all()
            )

            if player_projections:
                avg_projection = sum(p.fantasy_points for p in player_projections) / len(player_projections)
                projections[player_id] = avg_projection
            else:
                # Fallback to position-based default
                player = self.session.query(Player).filter_by(id=player_id).first()
                if player:
                    defaults = {'QB': 18, 'RB': 12, 'WR': 10, 'TE': 8, 'K': 8, 'DEF': 8}
                    projections[player_id] = defaults.get(player.position, 5)
                else:
                    projections[player_id] = 5  # Very low default

        return projections

    def _get_team_roster(
        self, team_id: int, league_id: int, season: int, current_week: int
    ) -> TeamRoster:
        """Get simplified team roster with projections."""
        # Mock roster data - in production this would come from league APIs
        # Generate mock roster based on team_id
        positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
        players_by_position = {}

        for pos in positions:
            # Mock: each team has 2-4 players per position
            num_players = 2 + (team_id % 3)  # 2-4 players
            position_players = []

            for i in range(num_players):
                # Mock player ID: team_id * 100 + position_index * 10 + player_index
                position_index = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF'].index(pos)
                mock_player_id = (team_id * 1000) + (position_index * 100) + i
                mock_projection = self._get_mock_projection(pos, i)  # Better players have higher index

                position_players.append({
                    'player_id': mock_player_id,
                    'projection': mock_projection
                })

            players_by_position[pos] = position_players

        # Calculate positional needs and depth
        positional_needs = self._calculate_positional_needs(players_by_position)
        positional_depth = self._calculate_positional_depth(players_by_position)

        return TeamRoster(
            team_id=team_id,
            players_by_position=players_by_position,
            positional_needs=positional_needs,
            positional_depth=positional_depth
        )

    def _get_mock_projection(self, position: str, player_index: int) -> float:
        """Generate mock projections for roster analysis."""
        base_points = {'QB': 18, 'RB': 12, 'WR': 10, 'TE': 8, 'K': 8, 'DEF': 8}
        base = base_points.get(position, 5)

        # Higher index players are better (starters vs bench)
        multiplier = 1.0 + (player_index * 0.3)  # 0th player = base, 1st = 1.3x, etc.
        return base * multiplier

    def _calculate_fairness_score(
        self, value_given: float, value_received: float
    ) -> float:
        """Calculate how fair a trade is (0-1, 1 = perfectly fair)."""
        if value_given == 0 and value_received == 0:
            return 1.0

        if value_given == 0 or value_received == 0:
            return 0.0

        # Calculate ratio, with 1.0 being perfectly fair
        ratio = min(value_given, value_received) / max(value_given, value_received)

        # Convert to 0-1 scale where 1 is perfectly fair
        return ratio

    def _calculate_need_score(
        self, roster: TeamRoster, incoming_players: List[int], projections: Dict[int, float]
    ) -> float:
        """Calculate how much a team needs the incoming players."""
        if not incoming_players:
            return 0.0

        total_need = 0.0
        for player_id in incoming_players:
            # Mock: determine position based on player_id pattern
            position = self._get_player_position_from_id(player_id)
            position_need = roster.positional_needs.get(position, 0.5)
            player_value = projections.get(player_id, 5)

            # Higher value players filling bigger needs = higher score
            total_need += position_need * (player_value / 20.0)  # Normalize to ~0-1 range

        return min(total_need / len(incoming_players), 1.0)

    def _calculate_depth_score(
        self, roster: TeamRoster, outgoing_players: List[int], projections: Dict[int, float]
    ) -> float:
        """Calculate how easily a team can spare the outgoing players."""
        if not outgoing_players:
            return 1.0

        total_depth = 0.0
        for player_id in outgoing_players:
            position = self._get_player_position_from_id(player_id)
            position_depth = roster.positional_depth.get(position, 0.5)

            # Higher depth = easier to trade away
            total_depth += position_depth

        return min(total_depth / len(outgoing_players), 1.0)

    def _get_player_position_from_id(self, player_id: int) -> str:
        """Extract position from mock player ID pattern."""
        # Simplified pattern: use modulo 6 to map to positions
        position_index = player_id % 6
        positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
        return positions[position_index]

    def _calculate_positional_needs(
        self, players_by_position: Dict[str, List[Dict]]
    ) -> Dict[str, float]:
        """Calculate positional needs (0-1, 1 = high need)."""
        needs = {}
        for position, players in players_by_position.items():
            if not players:
                needs[position] = 1.0  # No players = high need
            else:
                # Need is inversely related to top player strength
                top_projection = max(p['projection'] for p in players)
                position_max = {'QB': 25, 'RB': 18, 'WR': 15, 'TE': 12, 'K': 12, 'DEF': 12}
                expected_max = position_max.get(position, 15)

                # If top player is below average, need is higher
                strength_ratio = top_projection / expected_max
                needs[position] = max(0.0, min(1.0, 1.0 - strength_ratio))

        return needs

    def _calculate_positional_depth(
        self, players_by_position: Dict[str, List[Dict]]
    ) -> Dict[str, float]:
        """Calculate positional depth (0-1, 1 = high depth)."""
        depth = {}
        for position, players in players_by_position.items():
            if len(players) <= 1:
                depth[position] = 0.0  # No depth with only 1 player
            else:
                # Depth based on number of viable players
                viable_players = sum(1 for p in players if p['projection'] > 8)
                max_viable = 4  # Assume 4+ viable players = max depth
                depth[position] = min(viable_players / max_viable, 1.0)

        return depth

    def _calculate_recommendation_score(
        self, fairness: float, need: float, depth: float,
        value_given: float, value_received: float
    ) -> float:
        """Calculate overall recommendation score for a trade."""
        # Weight the factors
        fairness_weight = 0.3
        need_weight = 0.3
        depth_weight = 0.2
        value_improvement_weight = 0.2

        # Value improvement (positive if receiving more than giving)
        if value_given > 0:
            value_improvement = max(0, (value_received - value_given) / value_given)
            value_improvement = min(value_improvement, 1.0)  # Cap at 100% improvement
        else:
            value_improvement = 1.0 if value_received > 0 else 0.0

        score = (
            fairness_weight * fairness +
            need_weight * need +
            depth_weight * depth +
            value_improvement_weight * value_improvement
        )

        return min(score, 1.0)

    def _generate_trade_rationale(
        self, gives: List[int], gets: List[int], projections: Dict[int, float],
        fairness: float, need: float, depth: float
    ) -> List[str]:
        """Generate human-readable trade rationale."""
        rationale = []

        # Value comparison
        total_given = sum(projections.get(pid, 0) for pid in gives)
        total_received = sum(projections.get(pid, 0) for pid in gets)

        if total_received > total_given:
            diff = total_received - total_given
            rationale.append(f"Receiving {diff:.1f} more projected fantasy points")
        elif total_given > total_received:
            diff = total_given - total_received
            rationale.append(f"Giving up {diff:.1f} projected fantasy points")
        else:
            rationale.append("Even trade in projected fantasy points")

        # Fairness assessment
        if fairness > 0.9:
            rationale.append("Trade values are very balanced")
        elif fairness > 0.7:
            rationale.append("Trade values are reasonably balanced")
        else:
            rationale.append("Trade has significant value imbalance")

        # Need assessment
        if need > 0.7:
            rationale.append("Addresses significant positional needs")
        elif need > 0.4:
            rationale.append("Provides moderate positional improvement")
        else:
            rationale.append("Limited positional benefit")

        # Depth assessment
        if depth > 0.7:
            rationale.append("Can easily spare the players being traded")
        elif depth > 0.4:
            rationale.append("Has adequate depth to make this trade")
        else:
            rationale.append("Would significantly impact positional depth")

        return rationale

    def _identify_trade_risks(
        self, gives: List[int], gets: List[int], season: int, current_week: int
    ) -> List[str]:
        """Identify potential risks in the trade."""
        risks = []

        # Mock risk analysis - in production would use injury data, age, etc.
        all_players = gives + gets

        # Simple risk factors based on player ID patterns
        for player_id in gets:  # Risks of players coming in
            if player_id % 7 == 0:  # Mock: every 7th player is injury-prone
                risks.append("Injury risk with incoming player")
            if player_id % 11 == 0:  # Mock: every 11th player is inconsistent
                risks.append("High variance player being acquired")

        # Roster construction risks
        if len(gives) > len(gets):
            risks.append("Trading multiple players for fewer - roster spot concerns")

        # Timing risks
        if current_week > 10:
            risks.append("Late-season trade - limited time to assess fit")

        return risks[:3]  # Limit to top 3 risks

    def _calculate_confidence(
        self, player_ids: List[int], season: int, current_week: int
    ) -> float:
        """Calculate confidence in the trade analysis."""
        # Mock confidence calculation - in production would consider:
        # - Projection accuracy history
        # - Sample size of recent games
        # - Injury status uncertainty

        base_confidence = 0.75

        # Reduce confidence for more complex trades
        if len(player_ids) > 4:
            base_confidence -= 0.1

        # Reduce confidence late in season (less time for projections to play out)
        if current_week > 12:
            base_confidence -= 0.1

        return max(0.5, base_confidence)

    def _get_other_teams(self, league_id: int, exclude_team_id: int) -> List[int]:
        """Get list of other team IDs in the league."""
        # Mock: assume 12 teams per league
        all_teams = list(range(1, 13))
        return [tid for tid in all_teams if tid != exclude_team_id]

    def _identify_top_needs(self, roster: TeamRoster) -> List[str]:
        """Identify team's top positional needs."""
        needs_sorted = sorted(
            roster.positional_needs.items(),
            key=lambda x: x[1],
            reverse=True
        )

        # Return top 2-3 needs
        return [pos for pos, need in needs_sorted[:3] if need > 0.3]

    def _find_potential_targets(
        self, other_roster: TeamRoster, top_needs: List[str], requesting_roster: TeamRoster
    ) -> List[List[int]]:
        """Find potential trade targets from another team."""
        targets = []

        for need_position in top_needs:
            if need_position in other_roster.players_by_position:
                # Get players at this position, sorted by projection
                position_players = sorted(
                    other_roster.players_by_position[need_position],
                    key=lambda x: x['projection'],
                    reverse=True
                )

                # Only consider players that are better than requesting team's best
                requesting_best = 0
                if need_position in requesting_roster.players_by_position:
                    requesting_best = max(
                        p['projection'] for p in requesting_roster.players_by_position[need_position]
                    )

                # Target players significantly better than current roster
                viable_targets = [
                    [p['player_id']] for p in position_players
                    if p['projection'] > requesting_best * 1.1  # At least 10% better
                ]

                targets.extend(viable_targets[:2])  # Top 2 targets per position

        return targets

    def _generate_trade_packages(
        self, requesting_roster: TeamRoster, other_roster: TeamRoster,
        target_players: List[int], season: int, current_week: int
    ) -> List[Dict[str, List[int]]]:
        """Generate trade packages for target players."""
        packages = []

        # Get target value for fair trade calculation
        target_projections = self._get_player_projections(target_players, season, current_week, 1)
        target_value = sum(target_projections.values())

        # Find players from requesting team that could be fair return
        potential_assets = []
        for position, players in requesting_roster.players_by_position.items():
            for player in players:
                # Only consider players with decent projections
                if player['projection'] > 8:
                    potential_assets.append(player['player_id'])

        # Generate simple 1-for-1 and 2-for-1 packages
        if potential_assets:
            # 1-for-1 trades
            for asset in potential_assets[:3]:  # Consider top 3 assets
                asset_projections = self._get_player_projections([asset], season, current_week, 1)
                if abs(asset_projections.get(asset, 0) - target_value) < target_value * 0.3:  # Within 30%
                    packages.append({
                        'give': [asset],
                        'get': target_players
                    })

            # 2-for-1 trades (if target is valuable enough)
            if target_value > 15 and len(potential_assets) >= 2:
                for i, asset1 in enumerate(potential_assets[:2]):
                    for asset2 in potential_assets[i+1:3]:
                        combined_projections = self._get_player_projections(
                            [asset1, asset2], season, current_week, 1
                        )
                        combined_value = sum(combined_projections.values())

                        if abs(combined_value - target_value) < target_value * 0.2:  # Within 20%
                            packages.append({
                                'give': [asset1, asset2],
                                'get': target_players
                            })
                            break  # Only one 2-for-1 per target

        return packages[:3]  # Limit to 3 packages per target


def quick_trade_analysis(
    session: Session, league_id: int, team1_id: int, team2_id: int,
    team1_gives: List[int], team1_gets: List[int],
    season: int = 2025, current_week: int = 5
) -> TradeAnalysis:
    """
    Quick trade analysis with default settings.

    Args:
        session: Database session
        league_id: League ID
        team1_id: First team ID
        team2_id: Second team ID
        team1_gives: Player IDs team1 trades away
        team1_gets: Player IDs team1 receives
        season: Season year
        current_week: Current week

    Returns:
        TradeAnalysis object
    """
    engine = TradeEngine(session, f"quick_trade_{current_week}")

    return engine.analyze_trade(
        league_id, team1_id, team2_id, team1_gives, team1_gets, season, current_week
    )