"""Projection engine with consistent stat naming and league-aware scoring."""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import and_, desc

from ..data.models import Player, WeeklyStats, League, Projection, RunMeta
from ..config import get_settings
from .scoring import ScoringEngine

logger = logging.getLogger(__name__)


@dataclass
class ProjectionMetadata:
    """Metadata about a projection calculation."""
    player_id: int
    player_name: str
    position: str
    team: str
    weeks_of_data: int
    confidence_score: float
    rationale: List[str]
    created_at: datetime


class ProjectionEngine:
    """Core projection logic with consistent stat naming and league awareness."""

    def __init__(self, db_session: Session, run_id: str):
        """Initialize projection engine.

        Args:
            db_session: Database session for data access
            run_id: Run identifier for tracking projections
        """
        self.db_session = db_session
        self.run_id = run_id
        self.settings = get_settings()
        self.scoring_engine = ScoringEngine()

        # Model configuration from settings
        self.recency_weights = self.settings.model.recency_weights
        self.variance_window = self.settings.model.variance_window
        self.matchup_influence = self.settings.model.matchup_influence

    def generate_projections(self, league_id: int, season: int, week: int) -> Dict:
        """Generate weekly projections for all active players.

        Args:
            league_id: League ID for scoring rules
            season: NFL season
            week: Week number to project

        Returns:
            Dictionary mapping player_id to projection data
        """
        logger.info(f"Generating projections for {season} Week {week} (league_id={league_id}, run_id={self.run_id})")

        # Get league for scoring rules
        league = self.db_session.query(League).filter_by(id=league_id).first()
        if not league:
            raise ValueError(f"League {league_id} not found")

        projections = {}
        players_processed = 0

        # Get all active players
        active_players = (
            self.db_session.query(Player)
            .filter(Player.active == True)
            .all()
        )

        logger.info(f"Projecting {len(active_players)} active players")

        for player in active_players:
            try:
                projection_data = self._project_single_player(
                    player, league, season, week
                )

                if projection_data:
                    projections[player.id] = projection_data
                    players_processed += 1

                    # Persist projection to database
                    self._save_projection(
                        player.id, league_id, season, week,
                        projection_data['projected_stats'],
                        projection_data['fantasy_points'],
                        projection_data['metadata']
                    )

                if players_processed % 50 == 0:
                    logger.info(f"Processed {players_processed} players...")

            except Exception as e:
                logger.error(f"Error projecting player {player.name} (ID: {player.id}): {e}")
                continue

        logger.info(f"Generated projections for {players_processed} players")
        return projections

    def _project_single_player(self,
                              player: Player,
                              league: League,
                              season: int,
                              week: int) -> Optional[Dict]:
        """Project statistics for a single player.

        Args:
            player: Player object
            league: League object with scoring rules
            season: Season year
            week: Week to project

        Returns:
            Projection data dictionary or None if insufficient data
        """
        # Get recent performance data
        recent_stats = self._get_recent_stats(player.id, season, week)

        if not recent_stats:
            logger.debug(f"No recent stats for {player.name}, using position baseline")
            projected_stats = self._get_position_baseline(player.position)
            confidence_score = 0.3  # Low confidence for baseline projections
            weeks_of_data = 0
            rationale = ["No recent performance data available", "Using position baseline"]
        else:
            # Calculate weighted projection based on recent performance
            projected_stats = self._calculate_weighted_projection(recent_stats)
            confidence_score = self._calculate_confidence_score(recent_stats, player.position)
            weeks_of_data = len(recent_stats)
            rationale = self._generate_rationale(player, projected_stats, recent_stats)

        # Apply matchup adjustments if available
        projected_stats = self._apply_matchup_adjustments(
            projected_stats, player, season, week
        )

        # Calculate fantasy points using league-specific scoring
        # league.scoring_rules is already a dict when loaded from JSON field
        scoring_rules_dict = league.scoring_rules
        fantasy_points = self.scoring_engine.calculate_points(
            projected_stats, scoring_rules_dict
        )

        # Create metadata
        metadata = ProjectionMetadata(
            player_id=player.id,
            player_name=player.name,
            position=player.position,
            team=player.team,
            weeks_of_data=weeks_of_data,
            confidence_score=confidence_score,
            rationale=rationale,
            created_at=datetime.utcnow()
        )

        return {
            'player_id': player.id,
            'projected_stats': projected_stats,
            'fantasy_points': fantasy_points,
            'metadata': metadata
        }

    def _get_recent_stats(self, player_id: int, season: int, week: int) -> List[WeeklyStats]:
        """Get recent performance data for a player.

        Args:
            player_id: Player ID
            season: Current season
            week: Current week (to exclude future weeks)

        Returns:
            List of recent WeeklyStats ordered by recency
        """
        # Get stats from current season and previous weeks
        recent_stats = (
            self.db_session.query(WeeklyStats)
            .filter(
                and_(
                    WeeklyStats.player_id == player_id,
                    WeeklyStats.season == season,
                    WeeklyStats.week < week
                )
            )
            .order_by(desc(WeeklyStats.week))
            .limit(len(self.recency_weights))  # Get as many weeks as we have weights
            .all()
        )

        return recent_stats

    def _calculate_weighted_projection(self, recent_stats: List[WeeklyStats]) -> Dict:
        """Calculate weighted projection based on recent performance.

        Args:
            recent_stats: List of recent WeeklyStats (ordered by recency)

        Returns:
            Dictionary of projected stats with proper field names
        """
        if not recent_stats:
            return {}

        # Stat fields to project (matching WeeklyStats model exactly)
        stat_fields = [
            # Usage metrics
            'snaps', 'routes', 'targets', 'air_yards', 'rz_touches',

            # Passing stats (proper names for scoring)
            'pass_att', 'pass_cmp', 'pass_yards', 'pass_touchdowns', 'interceptions',

            # Rushing stats (proper names for scoring)
            'rush_att', 'rush_yards', 'rush_touchdowns',

            # Receiving stats (proper names for scoring)
            'receptions', 'rec_yards', 'rec_touchdowns',

            # General stats
            'fumbles'
        ]

        projected_stats = {}
        weights = self.recency_weights[:len(recent_stats)]  # Use only available weights

        # Normalize weights to sum to 1
        if sum(weights) > 0:
            weights = [w / sum(weights) for w in weights]
        else:
            weights = [1.0 / len(recent_stats)] * len(recent_stats)

        for stat_field in stat_fields:
            # Get values from recent games (None becomes 0)
            values = [getattr(stat_record, stat_field) or 0.0 for stat_record in recent_stats]

            if values:
                # Calculate weighted average
                weighted_value = sum(v * w for v, w in zip(values, weights))
                projected_stats[stat_field] = round(weighted_value, 2)
            else:
                projected_stats[stat_field] = 0.0

        return projected_stats

    def _get_position_baseline(self, position: str) -> Dict:
        """Get baseline projections for players without recent data.

        Args:
            position: Player position

        Returns:
            Dictionary of baseline projected stats
        """
        baselines = {
            'QB': {
                'snaps': 70, 'pass_att': 35, 'pass_cmp': 22,
                'pass_yards': 250.0, 'pass_touchdowns': 1.5, 'interceptions': 0.8,
                'rush_att': 3, 'rush_yards': 15.0, 'rush_touchdowns': 0.2,
                'receptions': 0, 'rec_yards': 0.0, 'rec_touchdowns': 0.0,
                'fumbles': 0.3
            },
            'RB': {
                'snaps': 45, 'rz_touches': 2,
                'rush_att': 15, 'rush_yards': 70.0, 'rush_touchdowns': 0.8,
                'targets': 4, 'receptions': 3, 'rec_yards': 25.0, 'rec_touchdowns': 0.2,
                'pass_att': 0, 'pass_cmp': 0, 'pass_yards': 0.0, 'pass_touchdowns': 0.0,
                'interceptions': 0.0, 'fumbles': 0.2
            },
            'WR': {
                'snaps': 50, 'routes': 25, 'air_yards': 80.0,
                'targets': 6, 'receptions': 4, 'rec_yards': 60.0, 'rec_touchdowns': 0.5,
                'rush_att': 0.2, 'rush_yards': 1.0, 'rush_touchdowns': 0.0,
                'pass_att': 0, 'pass_cmp': 0, 'pass_yards': 0.0, 'pass_touchdowns': 0.0,
                'interceptions': 0.0, 'fumbles': 0.1
            },
            'TE': {
                'snaps': 40, 'routes': 20, 'air_yards': 45.0,
                'targets': 4, 'receptions': 3, 'rec_yards': 40.0, 'rec_touchdowns': 0.4,
                'rush_att': 0, 'rush_yards': 0.0, 'rush_touchdowns': 0.0,
                'pass_att': 0, 'pass_cmp': 0, 'pass_yards': 0.0, 'pass_touchdowns': 0.0,
                'interceptions': 0.0, 'fumbles': 0.1
            }
        }

        # Return baseline for position, defaulting to WR if unknown
        baseline = baselines.get(position, baselines['WR']).copy()

        # Ensure all required stat fields exist
        all_stat_fields = [
            'snaps', 'routes', 'targets', 'air_yards', 'rz_touches',
            'pass_att', 'pass_cmp', 'pass_yards', 'pass_touchdowns', 'interceptions',
            'rush_att', 'rush_yards', 'rush_touchdowns',
            'receptions', 'rec_yards', 'rec_touchdowns',
            'fumbles'
        ]

        for field in all_stat_fields:
            if field not in baseline:
                baseline[field] = 0.0

        return baseline

    def _apply_matchup_adjustments(self,
                                  projected_stats: Dict,
                                  player: Player,
                                  season: int,
                                  week: int) -> Dict:
        """Apply matchup-based adjustments to projections.

        Args:
            projected_stats: Base projected stats
            player: Player object
            season: Season
            week: Week

        Returns:
            Adjusted projected stats
        """
        # For now, return stats unchanged
        # TODO: Implement matchup adjustments based on:
        # - Opponent defensive rankings
        # - Pace of play
        # - Vegas game totals
        # - Weather conditions

        # Apply minimal random variation to simulate matchup effects
        if self.matchup_influence > 0:
            for stat_field in ['pass_yards', 'rush_yards', 'rec_yards']:
                if stat_field in projected_stats and projected_stats[stat_field] > 0:
                    # Apply small random adjustment (±10%)
                    adjustment_factor = 1.0 + np.random.normal(0, 0.05) * self.matchup_influence
                    projected_stats[stat_field] *= max(0.5, min(1.5, adjustment_factor))
                    projected_stats[stat_field] = round(projected_stats[stat_field], 2)

        return projected_stats

    def _calculate_confidence_score(self, recent_stats: List[WeeklyStats], position: str) -> float:
        """Calculate confidence score for projection (0-1).

        Args:
            recent_stats: Recent performance data
            position: Player position

        Returns:
            Confidence score between 0 and 1
        """
        if not recent_stats:
            return 0.3

        confidence = 0.5  # Base confidence

        # More data = higher confidence
        data_bonus = min(0.3, len(recent_stats) * 0.1)
        confidence += data_bonus

        # Consistency bonus (lower variance = higher confidence)
        if len(recent_stats) >= 3:
            # Calculate coefficient of variation for key stat by position
            if position == 'QB':
                values = [s.pass_yards or 0 for s in recent_stats]
            elif position == 'RB':
                values = [(s.rush_yards or 0) + (s.rec_yards or 0) for s in recent_stats]
            else:  # WR, TE
                values = [s.rec_yards or 0 for s in recent_stats]

            if values and np.mean(values) > 0:
                cv = np.std(values) / np.mean(values)
                consistency_bonus = max(0, 0.2 - cv * 0.5)
                confidence += consistency_bonus

        return min(1.0, confidence)

    def _generate_rationale(self,
                          player: Player,
                          projected_stats: Dict,
                          recent_stats: List[WeeklyStats]) -> List[str]:
        """Generate human-readable rationale for projection.

        Args:
            player: Player object
            projected_stats: Projected statistics
            recent_stats: Recent performance data

        Returns:
            List of rationale strings
        """
        rationale = []

        # Data availability
        if len(recent_stats) >= 4:
            rationale.append(f"Based on {len(recent_stats)} recent games")
        elif len(recent_stats) >= 2:
            rationale.append(f"Limited data ({len(recent_stats)} games)")
        else:
            rationale.append("Insufficient recent data")

        # Volume indicators
        if projected_stats.get('targets', 0) > 8:
            rationale.append("High target volume expected")
        elif projected_stats.get('targets', 0) > 5:
            rationale.append("Moderate target volume")

        if projected_stats.get('rush_att', 0) > 18:
            rationale.append("Workhorse rushing role")
        elif projected_stats.get('rush_att', 0) > 10:
            rationale.append("Significant rushing work expected")

        if projected_stats.get('snaps', 0) > 60:
            rationale.append("High snap count projection")

        # Efficiency indicators
        if projected_stats.get('air_yards', 0) > 80:
            rationale.append("Deep target profile")

        if projected_stats.get('rz_touches', 0) > 2:
            rationale.append("Red zone usage expected")

        # Trend analysis
        if len(recent_stats) >= 2:
            latest_game = recent_stats[0]
            previous_game = recent_stats[1]

            # Check for trending up in key stats
            latest_yards = (latest_game.rec_yards or 0) + (latest_game.rush_yards or 0)
            previous_yards = (previous_game.rec_yards or 0) + (previous_game.rush_yards or 0)

            if latest_yards > previous_yards * 1.2:
                rationale.append("Recent upward trend")

        # Limit to most important rationale
        return rationale[:4]

    def _save_projection(self,
                        player_id: int,
                        league_id: int,
                        season: int,
                        week: int,
                        projected_stats: Dict,
                        fantasy_points: float,
                        metadata: ProjectionMetadata) -> None:
        """Save projection to database.

        Args:
            player_id: Player ID
            league_id: League ID
            season: Season
            week: Week
            projected_stats: Projected statistics
            fantasy_points: Calculated fantasy points
            metadata: Projection metadata
        """
        try:
            projection = Projection(
                player_id=player_id,
                league_id=league_id,
                season=season,
                week=week,
                run_id=self.run_id,
                projected_stats=projected_stats,
                fantasy_points=fantasy_points,
                rationale=metadata.rationale,
                created_at=metadata.created_at
            )

            self.db_session.add(projection)
            self.db_session.commit()

        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Failed to save projection for player {player_id}: {e}")
            raise

    def update_run_metadata_projections(self, projections_count: int) -> None:
        """Update run metadata with projection count.

        Args:
            projections_count: Number of projections generated
        """
        try:
            run_meta = self.db_session.query(RunMeta).filter_by(run_id=self.run_id).first()
            if run_meta:
                run_meta.projections_generated = projections_count
                self.db_session.commit()
                logger.info(f"Updated run metadata: {projections_count} projections generated")
        except Exception as e:
            logger.error(f"Failed to update run metadata: {e}")

    def get_projection_summary(self, league_id: int, season: int, week: int) -> Dict:
        """Get summary statistics for generated projections.

        Args:
            league_id: League ID
            season: Season
            week: Week

        Returns:
            Summary statistics dictionary
        """
        projections = (
            self.db_session.query(Projection)
            .join(Player)
            .filter(
                Projection.league_id == league_id,
                Projection.season == season,
                Projection.week == week,
                Projection.run_id == self.run_id
            )
            .all()
        )

        if not projections:
            return {"total_projections": 0}

        fantasy_points = [p.fantasy_points for p in projections]

        summary = {
            "total_projections": len(projections),
            "avg_fantasy_points": np.mean(fantasy_points),
            "median_fantasy_points": np.median(fantasy_points),
            "min_fantasy_points": np.min(fantasy_points),
            "max_fantasy_points": np.max(fantasy_points),
            "by_position": {}
        }

        # Position breakdown
        position_groups = {}
        for proj in projections:
            pos = proj.player.position
            if pos not in position_groups:
                position_groups[pos] = []
            position_groups[pos].append(proj.fantasy_points)

        for position, points in position_groups.items():
            summary["by_position"][position] = {
                "count": len(points),
                "avg_points": np.mean(points),
                "max_points": np.max(points)
            }

        return summary