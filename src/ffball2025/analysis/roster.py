"""
Roster optimization engine for FFball2025.

Optimizes starting lineups and bench management based on:
- Player projections and uncertainty
- Positional constraints and flex spots
- Bye week management
- Injury risk and backup strategies
"""

from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc
from enum import Enum
import itertools

from ..data.models import (
    Player, Projection, WeeklyStats, League, RunMeta
)
from ..projections.scoring import ScoringEngine


class OptimizationObjective(Enum):
    """Different optimization objectives."""
    MAX_POINTS = "max_points"           # Maximize expected points
    MAX_CEILING = "max_ceiling"         # Maximize upside potential
    MIN_FLOOR = "min_floor"             # Maximize floor (reduce risk)
    BALANCED = "balanced"               # Balance ceiling and floor


@dataclass
class LineupSlot:
    """Represents a roster slot with position constraints."""
    slot_name: str
    eligible_positions: List[str]
    required: bool = True
    player_id: Optional[int] = None
    projected_points: float = 0.0


@dataclass
class RosterOptimization:
    """Results of roster optimization."""
    total_projected_points: float
    lineup_slots: List[LineupSlot]
    bench_players: List[Dict]  # [{'player_id': int, 'projected_points': float}]

    # Optimization metadata
    objective: OptimizationObjective
    confidence_score: float
    risk_assessment: Dict[str, float]  # {'injury_risk': 0.3, 'bye_risk': 0.1}

    # Alternative lineups
    alternatives: List[Dict]  # Top 3 alternative lineups

    # Recommendations
    recommendations: List[str]  # Strategic advice
    warnings: List[str]        # Potential issues


@dataclass
class ByeWeekStrategy:
    """Bye week management strategy."""
    affected_weeks: List[int]
    recommended_pickups: List[Dict]  # [{'player_id': int, 'position': str, 'priority': int}]
    tradeable_assets: List[Dict]     # Players that could be traded before bye weeks
    roster_moves: List[str]          # Strategic recommendations


class RosterOptimizer:
    """
    Roster optimization engine for lineup decisions and roster construction.

    Features:
    - Optimal starting lineup generation based on projections
    - Multiple optimization objectives (points, ceiling, floor)
    - Bye week planning and management
    - Injury risk assessment and backup strategies
    - Bench depth analysis and recommendations
    """

    def __init__(self, session: Session, run_id: str):
        self.session = session
        self.run_id = run_id
        self.scoring_engine = ScoringEngine()

    def optimize_lineup(
        self,
        league_id: int,
        available_players: List[int],  # Player IDs available to start
        season: int,
        week: int,
        objective: OptimizationObjective = OptimizationObjective.MAX_POINTS
    ) -> RosterOptimization:
        """
        Optimize starting lineup for a given week.

        Args:
            league_id: League ID for scoring rules
            available_players: List of player IDs available to start
            season: Season year
            week: Week number
            objective: Optimization objective

        Returns:
            RosterOptimization with optimal lineup and analysis
        """
        league = self.session.query(League).filter_by(id=league_id).first()
        if not league:
            raise ValueError(f"League {league_id} not found")

        # Get player projections
        player_projections = self._get_player_projections(
            available_players, league_id, season, week
        )

        # Get player information
        players = self._get_player_info(available_players)

        # Create lineup constraints from league settings
        lineup_slots = self._create_lineup_slots(league.roster_slots)

        # Generate optimal lineup
        optimal_lineup, bench_players = self._solve_lineup_optimization(
            lineup_slots, players, player_projections, objective
        )

        # Calculate total projected points
        total_points = sum(slot.projected_points for slot in optimal_lineup)

        # Generate alternative lineups
        alternatives = self._generate_alternatives(
            lineup_slots, players, player_projections, optimal_lineup, 3
        )

        # Risk assessment
        risk_assessment = self._assess_lineup_risk(
            optimal_lineup, season, week
        )

        # Generate recommendations and warnings
        recommendations = self._generate_lineup_recommendations(
            optimal_lineup, bench_players, risk_assessment
        )
        warnings = self._identify_lineup_warnings(
            optimal_lineup, season, week
        )

        # Calculate confidence
        confidence = self._calculate_optimization_confidence(
            optimal_lineup, player_projections, objective
        )

        return RosterOptimization(
            total_projected_points=total_points,
            lineup_slots=optimal_lineup,
            bench_players=bench_players,
            objective=objective,
            confidence_score=confidence,
            risk_assessment=risk_assessment,
            alternatives=alternatives,
            recommendations=recommendations,
            warnings=warnings
        )

    def plan_bye_weeks(
        self,
        league_id: int,
        roster_player_ids: List[int],
        season: int,
        current_week: int,
        weeks_ahead: int = 6
    ) -> ByeWeekStrategy:
        """
        Generate bye week management strategy.

        Args:
            league_id: League ID
            roster_player_ids: Current roster player IDs
            season: Season year
            current_week: Current week
            weeks_ahead: How many weeks to plan ahead

        Returns:
            ByeWeekStrategy with recommendations
        """
        # Get bye week information for roster players
        bye_weeks = self._get_bye_weeks(roster_player_ids, season)

        # Identify problematic bye weeks
        target_weeks = list(range(current_week + 1, current_week + weeks_ahead + 1))
        affected_weeks = []

        for week in target_weeks:
            players_on_bye = [pid for pid, bye_week in bye_weeks.items() if bye_week == week]
            if len(players_on_bye) >= 2:  # Multiple players on bye = problem week
                affected_weeks.append(week)

        # Generate pickup recommendations
        recommended_pickups = self._recommend_bye_week_pickups(
            affected_weeks, roster_player_ids, league_id, season
        )

        # Identify tradeable assets
        tradeable_assets = self._identify_tradeable_assets(
            roster_player_ids, bye_weeks, season, current_week
        )

        # Generate strategic moves
        roster_moves = self._generate_bye_week_moves(
            affected_weeks, bye_weeks, roster_player_ids
        )

        return ByeWeekStrategy(
            affected_weeks=affected_weeks,
            recommended_pickups=recommended_pickups,
            tradeable_assets=tradeable_assets,
            roster_moves=roster_moves
        )

    def analyze_bench_depth(
        self,
        league_id: int,
        roster_player_ids: List[int],
        season: int,
        week: int
    ) -> Dict[str, any]:
        """
        Analyze bench depth and identify strengths/weaknesses.

        Returns:
            Dict with depth analysis by position
        """
        players = self._get_player_info(roster_player_ids)
        projections = self._get_player_projections(
            roster_player_ids, league_id, season, week
        )

        # Group by position
        by_position = {}
        for player in players:
            pos = player['position']
            if pos not in by_position:
                by_position[pos] = []

            by_position[pos].append({
                'player_id': player['id'],
                'name': player['name'],
                'projected_points': projections.get(player['id'], 0),
                'team': player['team']
            })

        # Sort by projected points within each position
        for pos in by_position:
            by_position[pos].sort(key=lambda x: x['projected_points'], reverse=True)

        # Calculate depth scores
        depth_analysis = {}
        for position, players_list in by_position.items():
            if len(players_list) == 0:
                depth_score = 0.0
                starter_strength = 0.0
                bench_strength = 0.0
            elif len(players_list) == 1:
                depth_score = 0.3  # No backup
                starter_strength = players_list[0]['projected_points']
                bench_strength = 0.0
            else:
                # Depth based on starter vs bench gap
                starter_points = players_list[0]['projected_points']
                bench_points = players_list[1]['projected_points'] if len(players_list) > 1 else 0

                if starter_points > 0:
                    depth_ratio = bench_points / starter_points
                else:
                    depth_ratio = 0

                depth_score = min(depth_ratio * 1.5, 1.0)  # Scale to 0-1
                starter_strength = starter_points
                bench_strength = sum(p['projected_points'] for p in players_list[1:])

            depth_analysis[position] = {
                'players': players_list,
                'depth_score': depth_score,
                'starter_strength': starter_strength,
                'bench_strength': bench_strength,
                'player_count': len(players_list)
            }

        return depth_analysis

    def _get_player_projections(
        self, player_ids: List[int], league_id: int, season: int, week: int
    ) -> Dict[int, float]:
        """Get projections for players."""
        projections = {}

        for player_id in player_ids:
            projection = (
                self.session.query(Projection)
                .filter(
                    Projection.player_id == player_id,
                    Projection.league_id == league_id,
                    Projection.season == season,
                    Projection.week == week
                )
                .first()
            )

            if projection:
                projections[player_id] = projection.fantasy_points
            else:
                # Fallback to position default
                player = self.session.query(Player).filter_by(id=player_id).first()
                if player:
                    defaults = {'QB': 18, 'RB': 12, 'WR': 10, 'TE': 8, 'K': 8, 'DEF': 8}
                    projections[player_id] = defaults.get(player.position, 5)
                else:
                    projections[player_id] = 5

        return projections

    def _get_player_info(self, player_ids: List[int]) -> List[Dict]:
        """Get player information."""
        players = self.session.query(Player).filter(Player.id.in_(player_ids)).all()

        return [
            {
                'id': p.id,
                'name': p.name,
                'position': p.position,
                'team': p.team
            }
            for p in players
        ]

    def _create_lineup_slots(self, roster_slots: Dict[str, int]) -> List[LineupSlot]:
        """Create lineup slot constraints from league settings."""
        slots = []

        # Standard positions
        for position, count in roster_slots.items():
            if position in ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']:
                for i in range(count):
                    slots.append(LineupSlot(
                        slot_name=f"{position}{i+1}" if count > 1 else position,
                        eligible_positions=[position],
                        required=True
                    ))

        # Add common flex slots if not specified
        if 'FLEX' not in roster_slots and 'RB' in roster_slots and 'WR' in roster_slots:
            slots.append(LineupSlot(
                slot_name="FLEX",
                eligible_positions=['RB', 'WR', 'TE'],
                required=True
            ))

        return slots

    def _solve_lineup_optimization(
        self,
        lineup_slots: List[LineupSlot],
        players: List[Dict],
        projections: Dict[int, float],
        objective: OptimizationObjective
    ) -> Tuple[List[LineupSlot], List[Dict]]:
        """
        Solve the lineup optimization problem.

        This uses a greedy approach for simplicity. For production, could use
        integer linear programming or other optimization algorithms.
        """
        # Create a copy of slots to fill
        slots_to_fill = [
            LineupSlot(
                slot_name=slot.slot_name,
                eligible_positions=slot.eligible_positions.copy(),
                required=slot.required
            )
            for slot in lineup_slots
        ]

        # Group players by position
        players_by_position = {}
        for player in players:
            pos = player['position']
            if pos not in players_by_position:
                players_by_position[pos] = []
            players_by_position[pos].append(player)

        # Sort players by projection (descending)
        for pos in players_by_position:
            players_by_position[pos].sort(
                key=lambda p: projections.get(p['id'], 0),
                reverse=True
            )

        used_players = set()

        # Fill required slots first (greedy approach)
        for slot in slots_to_fill:
            best_player = None
            best_points = -1

            for eligible_pos in slot.eligible_positions:
                if eligible_pos in players_by_position:
                    for player in players_by_position[eligible_pos]:
                        if player['id'] not in used_players:
                            points = projections.get(player['id'], 0)
                            if points > best_points:
                                best_player = player
                                best_points = points

            if best_player:
                slot.player_id = best_player['id']
                slot.projected_points = best_points
                used_players.add(best_player['id'])

        # Create bench from remaining players
        bench_players = []
        for player in players:
            if player['id'] not in used_players:
                bench_players.append({
                    'player_id': player['id'],
                    'projected_points': projections.get(player['id'], 0),
                    'position': player['position'],
                    'name': player['name']
                })

        # Sort bench by projected points
        bench_players.sort(key=lambda x: x['projected_points'], reverse=True)

        return slots_to_fill, bench_players

    def _generate_alternatives(
        self,
        lineup_slots: List[LineupSlot],
        players: List[Dict],
        projections: Dict[int, float],
        optimal_lineup: List[LineupSlot],
        num_alternatives: int = 3
    ) -> List[Dict]:
        """Generate alternative lineup configurations."""
        alternatives = []

        # For simplicity, generate alternatives by swapping the lowest scoring starter
        # with the highest scoring bench player of eligible position
        used_players = {slot.player_id for slot in optimal_lineup if slot.player_id}
        bench_players = [p for p in players if p['id'] not in used_players]

        for i in range(min(num_alternatives, len(bench_players))):
            # Find slot with lowest points that could be swapped
            swappable_slots = [
                (idx, slot) for idx, slot in enumerate(optimal_lineup)
                if slot.player_id is not None
            ]

            if not swappable_slots:
                break

            # Sort by points (ascending)
            swappable_slots.sort(key=lambda x: x[1].projected_points)

            for slot_idx, slot in swappable_slots:
                # Find bench player that could fill this slot
                for bench_player in bench_players:
                    if (bench_player['position'] in slot.eligible_positions and
                        bench_player['id'] not in used_players):

                        alt_total = (
                            sum(s.projected_points for s in optimal_lineup) -
                            slot.projected_points +
                            projections.get(bench_player['id'], 0)
                        )

                        alternatives.append({
                            'total_points': alt_total,
                            'swap': {
                                'out': slot.player_id,
                                'in': bench_player['id'],
                                'position': slot.slot_name
                            },
                            'point_diff': alt_total - sum(s.projected_points for s in optimal_lineup)
                        })
                        break

                if len(alternatives) >= num_alternatives:
                    break

        # Sort by total points
        alternatives.sort(key=lambda x: x['total_points'], reverse=True)
        return alternatives[:num_alternatives]

    def _assess_lineup_risk(
        self, lineup: List[LineupSlot], season: int, week: int
    ) -> Dict[str, float]:
        """Assess risk factors for the lineup."""
        risk_assessment = {
            'injury_risk': 0.0,
            'bye_risk': 0.0,
            'variance_risk': 0.0,
            'correlation_risk': 0.0
        }

        # Mock risk calculation - in production would use injury reports, etc.
        player_count = len([s for s in lineup if s.player_id])

        # Simple injury risk based on player IDs (mock)
        injury_prone_count = sum(
            1 for slot in lineup
            if slot.player_id and slot.player_id % 7 == 0  # Mock: every 7th player injury-prone
        )
        risk_assessment['injury_risk'] = min(injury_prone_count / player_count, 1.0)

        # Bye week risk (players might be on bye)
        bye_risk_count = sum(
            1 for slot in lineup
            if slot.player_id and slot.player_id % 17 == week % 17  # Mock bye week logic
        )
        risk_assessment['bye_risk'] = min(bye_risk_count / player_count, 1.0)

        # Variance risk (high-ceiling, low-floor players)
        high_variance_count = sum(
            1 for slot in lineup
            if slot.player_id and slot.player_id % 11 == 0  # Mock: every 11th player high variance
        )
        risk_assessment['variance_risk'] = min(high_variance_count / player_count, 1.0)

        return risk_assessment

    def _generate_lineup_recommendations(
        self, lineup: List[LineupSlot], bench: List[Dict], risk_assessment: Dict[str, float]
    ) -> List[str]:
        """Generate strategic recommendations for the lineup."""
        recommendations = []

        # Check for obvious improvements
        if len(bench) > 0:
            best_bench = max(bench, key=lambda x: x['projected_points'])
            worst_starter = min(
                (slot for slot in lineup if slot.player_id),
                key=lambda x: x.projected_points,
                default=None
            )

            if (worst_starter and
                best_bench['projected_points'] > worst_starter.projected_points * 1.1):
                recommendations.append(
                    f"Consider starting {best_bench['name']} over current {worst_starter.slot_name}"
                )

        # Risk-based recommendations
        if risk_assessment['injury_risk'] > 0.3:
            recommendations.append("High injury risk lineup - ensure adequate bench depth")

        if risk_assessment['variance_risk'] > 0.4:
            recommendations.append("High variance lineup - consider more consistent plays for cash games")

        # Lineup construction recommendations
        rb_count = sum(1 for s in lineup if s.player_id and s.eligible_positions == ['RB'])
        wr_count = sum(1 for s in lineup if s.player_id and s.eligible_positions == ['WR'])

        if rb_count > wr_count + 1:
            recommendations.append("RB-heavy lineup - ensure RBs have favorable matchups")
        elif wr_count > rb_count + 1:
            recommendations.append("WR-heavy lineup - good for tournaments, riskier for cash")

        return recommendations

    def _identify_lineup_warnings(
        self, lineup: List[LineupSlot], season: int, week: int
    ) -> List[str]:
        """Identify potential issues with the lineup."""
        warnings = []

        # Check for unfilled slots
        empty_slots = [s for s in lineup if s.player_id is None]
        if empty_slots:
            warnings.append(f"Missing players for {len(empty_slots)} lineup slots")

        # Check for very low projections
        low_projection_slots = [
            s for s in lineup
            if s.player_id and s.projected_points < 5
        ]
        if low_projection_slots:
            warnings.append(f"{len(low_projection_slots)} players with very low projections")

        # Check for same-team stacking concerns (mock)
        team_counts = {}
        for slot in lineup:
            if slot.player_id:
                # Mock team extraction from player_id
                team = f"TEAM{slot.player_id % 8}"
                team_counts[team] = team_counts.get(team, 0) + 1

        for team, count in team_counts.items():
            if count >= 3:
                warnings.append(f"High concentration of {team} players ({count})")

        return warnings

    def _calculate_optimization_confidence(
        self, lineup: List[LineupSlot], projections: Dict[int, float],
        objective: OptimizationObjective
    ) -> float:
        """Calculate confidence in the optimization result."""
        base_confidence = 0.8

        # Reduce confidence if many players lack projections
        players_with_projections = sum(
            1 for slot in lineup
            if slot.player_id and slot.player_id in projections
        )
        total_players = len([s for s in lineup if s.player_id])

        if total_players > 0:
            projection_ratio = players_with_projections / total_players
            confidence = base_confidence * projection_ratio
        else:
            confidence = 0.0

        return max(0.1, min(confidence, 1.0))

    def _get_bye_weeks(self, player_ids: List[int], season: int) -> Dict[int, int]:
        """Get bye week information for players."""
        # Mock bye week data - in production would come from NFL schedule
        bye_weeks = {}

        for player_id in player_ids:
            # Simple pattern: player_id % 18 gives bye weeks 4-17, with some on week 18
            bye_week = 4 + (player_id % 14)  # Weeks 4-17
            bye_weeks[player_id] = bye_week

        return bye_weeks

    def _recommend_bye_week_pickups(
        self, affected_weeks: List[int], roster_players: List[int],
        league_id: int, season: int
    ) -> List[Dict]:
        """Recommend pickups for bye weeks."""
        recommendations = []

        # Mock pickup recommendations
        for week in affected_weeks:
            # Generate mock available players for the bye week
            mock_pickups = [
                {
                    'player_id': 9000 + week * 10 + i,
                    'position': ['QB', 'RB', 'WR', 'TE'][i % 4],
                    'projected_points': 8 + (i % 6),
                    'priority': 3 - i,  # Higher number = higher priority
                    'rationale': f"Bye week fill-in for week {week}"
                }
                for i in range(3)
            ]

            recommendations.extend(mock_pickups)

        # Sort by priority
        recommendations.sort(key=lambda x: x['priority'], reverse=True)
        return recommendations[:5]  # Top 5 recommendations

    def _identify_tradeable_assets(
        self, roster_players: List[int], bye_weeks: Dict[int, int],
        season: int, current_week: int
    ) -> List[Dict]:
        """Identify players that could be traded before bye weeks."""
        tradeable = []

        for player_id in roster_players:
            bye_week = bye_weeks.get(player_id, 0)

            # Players with bye weeks in next 2-4 weeks might be tradeable
            if current_week + 2 <= bye_week <= current_week + 4:
                # Mock trade value assessment
                trade_value = 50 + (player_id % 30)  # Mock trade value 50-79

                tradeable.append({
                    'player_id': player_id,
                    'bye_week': bye_week,
                    'trade_value': trade_value,
                    'rationale': f"Bye week {bye_week} - could trade before then"
                })

        # Sort by trade value
        tradeable.sort(key=lambda x: x['trade_value'], reverse=True)
        return tradeable[:3]  # Top 3 tradeable assets

    def _generate_bye_week_moves(
        self, affected_weeks: List[int], bye_weeks: Dict[int, int],
        roster_players: List[int]
    ) -> List[str]:
        """Generate strategic moves for bye week management."""
        moves = []

        for week in affected_weeks:
            players_on_bye = [
                pid for pid, bye_week in bye_weeks.items()
                if bye_week == week
            ]

            if len(players_on_bye) >= 3:
                moves.append(f"Week {week}: Consider trading 1-2 players to avoid bye week crunch")
            elif len(players_on_bye) == 2:
                moves.append(f"Week {week}: Plan waiver pickups for bye week fill-ins")

        if len(affected_weeks) > 2:
            moves.append("Consider spreading bye weeks through trades")

        return moves


def quick_lineup_optimization(
    session: Session, league_id: int, available_players: List[int],
    season: int = 2025, week: int = 6
) -> RosterOptimization:
    """
    Quick lineup optimization with default settings.

    Args:
        session: Database session
        league_id: League ID
        available_players: Available player IDs
        season: Season year
        week: Week number

    Returns:
        RosterOptimization result
    """
    optimizer = RosterOptimizer(session, f"quick_lineup_{week}")

    return optimizer.optimize_lineup(
        league_id, available_players, season, week
    )