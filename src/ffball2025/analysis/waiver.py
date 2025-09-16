"""
Waiver wire recommendation engine for FFball2025.

Identifies pickup opportunities based on:
- Projected performance vs current roster
- Player availability (injury, bye weeks)
- Opportunity changes (snap share, target share)
- Upcoming matchup strength
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc, func

from ..data.models import (
    Player, Projection, WeeklyStats, League, RunMeta,
    WaiverRecommendation as WaiverRecommendationModel
)
from ..projections.scoring import ScoringEngine
from ..projections.engine import ProjectionEngine


@dataclass
class WaiverCriteria:
    """Configuration for waiver wire analysis."""
    min_ownership_threshold: float = 50.0  # Only recommend players owned by <50%
    min_projection_threshold: Dict[str, float] = None  # Min projected points by position
    max_recommendations: int = 10  # Max recommendations to return
    lookout_weeks: int = 4  # How many weeks ahead to consider
    injury_opportunity_weight: float = 0.3  # Weight for injury opportunity
    matchup_strength_weight: float = 0.2  # Weight for matchup analysis
    trend_weight: float = 0.3  # Weight for recent performance trend
    projection_weight: float = 0.2  # Weight for raw projection

    def __post_init__(self):
        if self.min_projection_threshold is None:
            self.min_projection_threshold = {
                'QB': 15.0, 'RB': 10.0, 'WR': 8.0, 'TE': 6.0
            }


@dataclass
class WaiverRecommendation:
    """A waiver wire pickup recommendation."""
    player_id: int
    player_name: str
    position: str
    team: str
    projected_points: float
    confidence_score: float
    recommendation_score: float  # Overall recommendation strength
    rationale: List[str]  # Human-readable reasons
    opportunity_type: str  # 'injury', 'breakout', 'matchup', 'trend'
    risk_factors: List[str]  # Potential downsides
    weeks_relevant: List[int]  # Which weeks this pickup helps


class WaiverEngine:
    """
    Waiver wire recommendation engine.

    Analyzes available players and recommends pickups based on:
    - Projection improvements over current roster
    - Opportunity changes (injuries, role changes)
    - Upcoming schedule strength
    - Recent performance trends
    """

    def __init__(self, session: Session, run_id: str):
        self.session = session
        self.run_id = run_id
        self.scoring_engine = ScoringEngine()
        self.projection_engine = ProjectionEngine(session, run_id)

    def generate_waiver_recommendations(
        self,
        league_id: int,
        season: int,
        current_week: int,
        criteria: Optional[WaiverCriteria] = None
    ) -> List[WaiverRecommendation]:
        """
        Generate waiver wire recommendations for a league.

        Args:
            league_id: Target league
            season: Current season
            current_week: Current week number
            criteria: Analysis criteria (uses defaults if None)

        Returns:
            List of waiver recommendations sorted by recommendation score
        """
        if criteria is None:
            criteria = WaiverCriteria()

        # Get league info for scoring rules
        league = self.session.query(League).filter_by(id=league_id).first()
        if not league:
            raise ValueError(f"League {league_id} not found")

        # Get available players (low ownership)
        available_players = self._get_available_players(
            season, current_week, criteria.min_ownership_threshold
        )

        recommendations = []

        for player in available_players:
            # Get projections for upcoming weeks
            upcoming_projections = self._get_upcoming_projections(
                player.id, season, current_week, criteria.lookout_weeks
            )

            if not upcoming_projections:
                continue

            # Calculate average projected points over lookout period
            avg_projection = sum(p.fantasy_points for p in upcoming_projections) / len(upcoming_projections)

            # Skip if below position threshold
            if avg_projection < criteria.min_projection_threshold.get(player.position, 0):
                continue

            # Analyze opportunity factors
            opportunity_analysis = self._analyze_opportunity(
                player, season, current_week, criteria.lookout_weeks
            )

            # Analyze recent trends
            trend_analysis = self._analyze_trend(player, season, current_week)

            # Analyze upcoming matchups
            matchup_analysis = self._analyze_matchups(
                player, season, current_week, criteria.lookout_weeks
            )

            # Calculate composite recommendation score
            recommendation_score = self._calculate_recommendation_score(
                avg_projection, opportunity_analysis, trend_analysis,
                matchup_analysis, criteria
            )

            # Generate rationale
            rationale = self._generate_rationale(
                player, avg_projection, opportunity_analysis,
                trend_analysis, matchup_analysis
            )

            # Identify risk factors
            risk_factors = self._identify_risk_factors(
                player, opportunity_analysis, trend_analysis, matchup_analysis
            )

            # Determine weeks this pickup is relevant
            relevant_weeks = list(range(current_week + 1, current_week + criteria.lookout_weeks + 1))

            recommendation = WaiverRecommendation(
                player_id=player.id,
                player_name=player.name,
                position=player.position,
                team=player.team,
                projected_points=avg_projection,
                confidence_score=self._calculate_confidence_score(upcoming_projections[0]) if upcoming_projections else 0.5,
                recommendation_score=recommendation_score,
                rationale=rationale,
                opportunity_type=opportunity_analysis['type'],
                risk_factors=risk_factors,
                weeks_relevant=relevant_weeks
            )

            recommendations.append(recommendation)

        # Sort by recommendation score and limit results
        recommendations.sort(key=lambda x: x.recommendation_score, reverse=True)
        top_recommendations = recommendations[:criteria.max_recommendations]

        # Save to database
        self._save_recommendations(league_id, season, current_week, top_recommendations)

        return top_recommendations

    def _get_available_players(
        self, season: int, current_week: int, ownership_threshold: float
    ) -> List[Player]:
        """Get players available on waiver wire (low ownership)."""
        # For now, mock ownership data - in production this would come from league APIs
        available_players = (
            self.session.query(Player)
            .filter(
                Player.active == True,
                Player.position.in_(['QB', 'RB', 'WR', 'TE'])
            )
            .limit(50)  # Mock: assume first 50 players have high ownership, rest are available
            .offset(50)
            .all()
        )

        return available_players

    def _get_upcoming_projections(
        self, player_id: int, season: int, current_week: int, lookout_weeks: int
    ) -> List[Projection]:
        """Get projections for upcoming weeks."""
        upcoming_weeks = [current_week + i for i in range(1, lookout_weeks + 1)]

        projections = (
            self.session.query(Projection)
            .filter(
                Projection.player_id == player_id,
                Projection.season == season,
                Projection.week.in_(upcoming_weeks)
            )
            .order_by(Projection.week)
            .all()
        )

        return projections

    def _analyze_opportunity(
        self, player: Player, season: int, current_week: int, lookout_weeks: int
    ) -> Dict:
        """Analyze opportunity factors (injuries, role changes, etc)."""
        # Mock opportunity analysis - in production would use injury reports, depth charts
        opportunity_types = ['injury', 'breakout', 'matchup', 'trend']

        # Simple heuristic: newer players more likely to have opportunity
        if player.id % 4 == 0:  # Mock: every 4th player has injury opportunity
            return {
                'type': 'injury',
                'score': 0.8,
                'description': 'Starter injured, increased opportunity'
            }
        elif player.id % 5 == 0:  # Mock: every 5th player trending up
            return {
                'type': 'breakout',
                'score': 0.6,
                'description': 'Increasing target/carry share'
            }
        else:
            return {
                'type': 'matchup',
                'score': 0.3,
                'description': 'Standard opportunity level'
            }

    def _analyze_trend(self, player: Player, season: int, current_week: int) -> Dict:
        """Analyze recent performance trends."""
        # Get last 3 weeks of stats
        recent_stats = (
            self.session.query(WeeklyStats)
            .filter(
                WeeklyStats.player_id == player.id,
                WeeklyStats.season == season,
                WeeklyStats.week >= current_week - 3,
                WeeklyStats.week < current_week
            )
            .order_by(WeeklyStats.week.desc())
            .all()
        )

        if len(recent_stats) < 2:
            return {'score': 0.5, 'direction': 'stable', 'description': 'Limited recent data'}

        # Calculate trend in fantasy points
        scores = []
        for stats in recent_stats:
            # Calculate fantasy points using standard PPR scoring
            standard_rules = {
                'pass_yards': 0.04, 'pass_td': 4, 'interceptions': -2,
                'rush_yards': 0.1, 'rush_td': 6, 'fumbles': -2,
                'rec_yards': 0.1, 'rec_td': 6, 'receptions': 1.0
            }

            stat_dict = {
                'pass_yards': stats.pass_yards or 0,
                'pass_touchdowns': stats.pass_touchdowns or 0,
                'rush_yards': stats.rush_yards or 0,
                'rush_touchdowns': stats.rush_touchdowns or 0,
                'rec_yards': stats.rec_yards or 0,
                'rec_touchdowns': stats.rec_touchdowns or 0,
                'receptions': stats.receptions or 0,
                'interceptions': stats.interceptions or 0,
                'fumbles': stats.fumbles or 0
            }

            points = self.scoring_engine.calculate_points(stat_dict, standard_rules)
            scores.append(points)

        # Simple trend analysis
        if len(scores) >= 3:
            recent_avg = sum(scores[:2]) / 2  # Last 2 weeks
            older_avg = sum(scores[2:]) / len(scores[2:])  # Earlier weeks

            if recent_avg > older_avg * 1.2:
                return {'score': 0.8, 'direction': 'up', 'description': 'Strong upward trend'}
            elif recent_avg > older_avg * 1.05:
                return {'score': 0.6, 'direction': 'up', 'description': 'Moderate upward trend'}
            elif recent_avg < older_avg * 0.8:
                return {'score': 0.2, 'direction': 'down', 'description': 'Declining performance'}
            else:
                return {'score': 0.5, 'direction': 'stable', 'description': 'Stable performance'}
        else:
            return {'score': 0.5, 'direction': 'stable', 'description': 'Limited trend data'}

    def _analyze_matchups(
        self, player: Player, season: int, current_week: int, lookout_weeks: int
    ) -> Dict:
        """Analyze upcoming matchup difficulty."""
        # Mock matchup analysis - in production would use defensive rankings, pace, etc.
        matchup_score = (player.id % 10) / 10.0  # Mock: score based on player ID

        if matchup_score > 0.7:
            return {'score': 0.8, 'description': 'Favorable upcoming matchups'}
        elif matchup_score < 0.3:
            return {'score': 0.2, 'description': 'Difficult upcoming matchups'}
        else:
            return {'score': 0.5, 'description': 'Average upcoming matchups'}

    def _calculate_recommendation_score(
        self, avg_projection: float, opportunity: Dict, trend: Dict,
        matchup: Dict, criteria: WaiverCriteria
    ) -> float:
        """Calculate composite recommendation score."""
        # Normalize projection to 0-1 scale (assume max projection ~30 points)
        projection_score = min(avg_projection / 30.0, 1.0)

        # Weight all factors according to criteria
        composite_score = (
            criteria.projection_weight * projection_score +
            criteria.injury_opportunity_weight * opportunity['score'] +
            criteria.trend_weight * trend['score'] +
            criteria.matchup_strength_weight * matchup['score']
        )

        return min(composite_score, 1.0)

    def _calculate_confidence_score(self, projection: Projection) -> float:
        """Calculate confidence score based on projection uncertainty metrics."""
        if projection.uncertainty_band is not None and projection.p50 is not None and projection.p50 > 0:
            # Lower uncertainty band relative to median = higher confidence
            relative_uncertainty = projection.uncertainty_band / projection.p50
            confidence = max(0.1, min(0.9, 1.0 - (relative_uncertainty / 2.0)))
            return confidence
        else:
            # Default moderate confidence if no uncertainty data
            return 0.6

    def _generate_rationale(
        self, player: Player, avg_projection: float, opportunity: Dict,
        trend: Dict, matchup: Dict
    ) -> List[str]:
        """Generate human-readable rationale for recommendation."""
        rationale = []

        rationale.append(f"Projected {avg_projection:.1f} fantasy points over next 4 weeks")

        if opportunity['score'] > 0.6:
            rationale.append(opportunity['description'])

        if trend['score'] > 0.6:
            rationale.append(f"Recent performance trending {trend['direction']}: {trend['description']}")

        if matchup['score'] > 0.6:
            rationale.append(matchup['description'])

        return rationale

    def _identify_risk_factors(
        self, player: Player, opportunity: Dict, trend: Dict, matchup: Dict
    ) -> List[str]:
        """Identify potential risk factors."""
        risks = []

        if opportunity['score'] < 0.4:
            risks.append("Limited opportunity in current role")

        if trend['score'] < 0.4:
            risks.append("Recent performance declining")

        if matchup['score'] < 0.4:
            risks.append("Challenging upcoming schedule")

        # Position-specific risks
        if player.position == 'RB':
            risks.append("RB injury risk higher than other positions")
        elif player.position == 'TE':
            risks.append("TE position typically lower scoring ceiling")

        return risks

    def _save_recommendations(
        self, league_id: int, season: int, week: int,
        recommendations: List[WaiverRecommendation]
    ) -> None:
        """Save recommendations to database."""
        # Update run metadata
        run_meta = self.session.query(RunMeta).filter_by(run_id=self.run_id).first()
        if run_meta:
            run_meta.waiver_recommendations_count = len(recommendations)

        # Save individual recommendations
        for rec in recommendations:
            waiver_rec = WaiverRecommendationModel(
                league_id=league_id,
                player_id=rec.player_id,
                season=season,
                week=week,
                breakout_score=rec.recommendation_score,  # Map to breakout_score field
                rationale=rec.rationale,
                run_id=self.run_id
            )
            self.session.add(waiver_rec)

        self.session.commit()


def quick_waiver_analysis(
    session: Session, league_id: int, season: int, current_week: int,
    max_recommendations: int = 5
) -> List[WaiverRecommendation]:
    """
    Quick waiver analysis with default settings.

    Args:
        session: Database session
        league_id: Target league ID
        season: Current season
        current_week: Current week
        max_recommendations: Max recommendations to return

    Returns:
        List of top waiver recommendations
    """
    criteria = WaiverCriteria(max_recommendations=max_recommendations)
    engine = WaiverEngine(session, f"quick_waiver_{current_week}")

    return engine.generate_waiver_recommendations(
        league_id, season, current_week, criteria
    )