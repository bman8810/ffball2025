"""
Views builder for creating and managing materialized views for UI consumption.

Creates optimized views for:
- Player projections with rankings
- Waiver wire recommendations
- Team matchup analysis
- Historical accuracy tracking
- Roster optimization
"""

import logging
from typing import Dict, List, Optional, Any
from sqlalchemy import text, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime

from ..utils.database import get_session, get_engine
from ..config import get_settings

logger = logging.getLogger(__name__)


class ViewsBuilder:
    """Manages materialized views for UI consumption."""

    def __init__(self, db_session: Optional[Session] = None):
        """Initialize views builder.

        Args:
            db_session: Database session. If None, creates new session.
        """
        self.db_session = db_session or get_session()
        self.engine = get_engine()
        self.settings = get_settings()

    def create_all_views(self) -> Dict[str, Any]:
        """Create all materialized views.

        Returns:
            Dict with creation results for each view
        """
        results = {}

        views = [
            ('vw_player_projections', self._create_player_projections_view),
            ('vw_weekly_rankings', self._create_weekly_rankings_view),
            ('vw_waiver_recommendations', self._create_waiver_recommendations_view),
            ('vw_team_matchups', self._create_team_matchups_view),
            ('vw_projection_accuracy', self._create_projection_accuracy_view),
            ('vw_roster_optimization', self._create_roster_optimization_view),
            ('vw_league_leaderboard', self._create_league_leaderboard_view),
        ]

        for view_name, create_func in views:
            try:
                logger.info(f"Creating view: {view_name}")
                create_func()
                results[view_name] = {
                    'status': 'created',
                    'created_at': datetime.now().isoformat()
                }
                logger.info(f"Successfully created view: {view_name}")
            except Exception as e:
                logger.error(f"Failed to create view {view_name}: {str(e)}")
                results[view_name] = {
                    'status': 'error',
                    'error': str(e)
                }

        return results

    def refresh_all_views(self) -> Dict[str, Any]:
        """Refresh all materialized views with latest data.

        Returns:
            Dict with refresh results for each view
        """
        results = {}

        # Drop and recreate views for SQLite compatibility
        # In PostgreSQL, would use REFRESH MATERIALIZED VIEW
        view_names = [
            'vw_player_projections',
            'vw_weekly_rankings',
            'vw_waiver_recommendations',
            'vw_team_matchups',
            'vw_projection_accuracy',
            'vw_roster_optimization',
            'vw_league_leaderboard'
        ]

        for view_name in view_names:
            try:
                # Drop existing view
                self.db_session.execute(text(f"DROP VIEW IF EXISTS {view_name}"))

                # Get row count before refresh
                row_count = 0

                # Recreate view based on name
                if view_name == 'vw_player_projections':
                    self._create_player_projections_view()
                elif view_name == 'vw_weekly_rankings':
                    self._create_weekly_rankings_view()
                elif view_name == 'vw_waiver_recommendations':
                    self._create_waiver_recommendations_view()
                elif view_name == 'vw_team_matchups':
                    self._create_team_matchups_view()
                elif view_name == 'vw_projection_accuracy':
                    self._create_projection_accuracy_view()
                elif view_name == 'vw_roster_optimization':
                    self._create_roster_optimization_view()
                elif view_name == 'vw_league_leaderboard':
                    self._create_league_leaderboard_view()

                # Count rows in refreshed view
                result = self.db_session.execute(text(f"SELECT COUNT(*) FROM {view_name}"))
                row_count = result.scalar() or 0

                results[view_name] = {
                    'status': 'refreshed',
                    'rows': row_count,
                    'refreshed_at': datetime.now().isoformat()
                }

            except Exception as e:
                logger.error(f"Failed to refresh view {view_name}: {str(e)}")
                results[view_name] = {
                    'status': 'error',
                    'error': str(e)
                }

        self.db_session.commit()
        return results

    def _create_player_projections_view(self):
        """Create player projections view with rankings and uncertainty."""
        sql = """
        CREATE VIEW vw_player_projections AS
        SELECT
            proj.id as projection_id,
            p.id as player_id,
            p.name as player_name,
            p.position,
            p.team,
            t.name as team_name,
            t.bye_week,
            proj.league_id,
            l.name as league_name,
            proj.season,
            proj.week,
            proj.run_id,

            -- Projected stats
            proj.fantasy_points,
            proj.p10 as floor_points,
            proj.p25 as q1_points,
            proj.p50 as median_points,
            proj.p75 as q3_points,
            proj.p90 as ceiling_points,

            -- Uncertainty metrics
            proj.uncertainty_band,
            proj.boom_probability,
            proj.bust_probability,

            -- Rankings
            RANK() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points DESC
            ) as position_rank,

            RANK() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week
                ORDER BY proj.fantasy_points DESC
            ) as overall_rank,

            -- Value metrics
            proj.fantasy_points - AVG(proj.fantasy_points) OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
            ) as points_above_position_average,

            -- Projected stats JSON (for detailed breakdowns)
            proj.projected_stats

        FROM projections proj
        JOIN players p ON proj.player_id = p.id
        JOIN leagues l ON proj.league_id = l.id
        LEFT JOIN teams t ON p.team = t.code
        WHERE p.active = 1
        ORDER BY proj.fantasy_points DESC
        """

        self.db_session.execute(text(sql))

    def _create_weekly_rankings_view(self):
        """Create weekly rankings view by position."""
        sql = """
        CREATE VIEW vw_weekly_rankings AS
        SELECT
            proj.league_id,
            proj.season,
            proj.week,
            p.position,
            p.id as player_id,
            p.name as player_name,
            p.team,
            proj.fantasy_points,
            proj.p50 as median_points,
            proj.p90 as ceiling_points,
            proj.p10 as floor_points,

            -- Position rankings
            ROW_NUMBER() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points DESC
            ) as position_rank,

            -- Percentiles within position
            PERCENT_RANK() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points
            ) * 100 as position_percentile,

            -- Tier analysis (grouping by similar fantasy points)
            NTILE(5) OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points DESC
            ) as tier,

            proj.run_id

        FROM projections proj
        JOIN players p ON proj.player_id = p.id
        WHERE p.active = 1
        ORDER BY p.position, proj.fantasy_points DESC
        """

        self.db_session.execute(text(sql))

    def _create_waiver_recommendations_view(self):
        """Create waiver wire recommendations view."""
        sql = """
        CREATE VIEW vw_waiver_recommendations AS
        SELECT
            p.id as player_id,
            p.name as player_name,
            p.position,
            p.team,
            t.name as team_name,
            proj.league_id,
            proj.season,
            proj.week,

            -- Projection metrics
            proj.fantasy_points as projected_points,
            proj.p90 as upside,
            proj.p10 as floor,

            -- Breakout score calculation
            CASE
                WHEN proj.p50 > 0 THEN
                    ROUND((proj.p90 - proj.p50) / proj.p50 * 100, 2)
                ELSE 0
            END as breakout_score,

            -- Recent performance
            ws.fantasy_points_ppr as last_week_points,

            -- Availability (simplified - would integrate with roster data)
            p.active as is_available,

            -- Opportunity metrics
            proj.boom_probability * 100 as boom_probability_pct,

            proj.run_id

        FROM players p
        JOIN projections proj ON p.id = proj.player_id
        LEFT JOIN teams t ON p.team = t.code
        LEFT JOIN weekly_stats ws ON p.id = ws.player_id
            AND ws.season = proj.season
            AND ws.week = proj.week - 1
        WHERE
            p.active = 1
            AND proj.fantasy_points > 5.0  -- Minimum threshold for recommendations
        ORDER BY breakout_score DESC, proj.fantasy_points DESC
        """

        self.db_session.execute(text(sql))

    def _create_team_matchups_view(self):
        """Create team matchup analysis view."""
        sql = """
        CREATE VIEW vw_team_matchups AS
        SELECT DISTINCT
            g.season,
            g.week,
            g.home_team as team_code,
            ht.name as team_name,
            g.away_team as opponent_code,
            at.name as opponent_name,
            'HOME' as home_away,

            -- Vegas lines
            vl.spread_home as spread,
            vl.total_points,
            vl.home_team_total as implied_points,
            vl.away_team_total as opponent_implied_points,

            -- Team projections aggregate
            AVG(CASE WHEN p.team = g.home_team THEN proj.fantasy_points END) as avg_team_projection,
            COUNT(CASE WHEN p.team = g.home_team THEN 1 END) as active_players,

            g.id as game_id

        FROM games g
        JOIN teams ht ON g.home_team = ht.code
        JOIN teams at ON g.away_team = at.code
        LEFT JOIN vegas_lines vl ON g.id = vl.game_id
        LEFT JOIN players p ON p.team IN (g.home_team, g.away_team)
        LEFT JOIN projections proj ON p.id = proj.player_id
            AND proj.season = g.season
            AND proj.week = g.week
        GROUP BY
            g.season, g.week, g.home_team, ht.name, g.away_team, at.name,
            vl.spread_home, vl.total_points, vl.home_team_total, vl.away_team_total, g.id

        UNION ALL

        SELECT DISTINCT
            g.season,
            g.week,
            g.away_team as team_code,
            at.name as team_name,
            g.home_team as opponent_code,
            ht.name as opponent_name,
            'AWAY' as home_away,

            -- Vegas lines (adjusted for away team)
            -vl.spread_home as spread,
            vl.total_points,
            vl.away_team_total as implied_points,
            vl.home_team_total as opponent_implied_points,

            -- Team projections aggregate
            AVG(CASE WHEN p.team = g.away_team THEN proj.fantasy_points END) as avg_team_projection,
            COUNT(CASE WHEN p.team = g.away_team THEN 1 END) as active_players,

            g.id as game_id

        FROM games g
        JOIN teams ht ON g.home_team = ht.code
        JOIN teams at ON g.away_team = at.code
        LEFT JOIN vegas_lines vl ON g.id = vl.game_id
        LEFT JOIN players p ON p.team IN (g.home_team, g.away_team)
        LEFT JOIN projections proj ON p.id = proj.player_id
            AND proj.season = g.season
            AND proj.week = g.week
        GROUP BY
            g.season, g.week, g.away_team, at.name, g.home_team, ht.name,
            vl.spread_home, vl.total_points, vl.away_team_total, vl.home_team_total, g.id

        ORDER BY season, week, team_code
        """

        self.db_session.execute(text(sql))

    def _create_projection_accuracy_view(self):
        """Create projection accuracy tracking view."""
        sql = """
        CREATE VIEW vw_projection_accuracy AS
        SELECT
            proj.season,
            proj.week,
            p.position,
            l.name as league_name,
            proj.league_id,

            -- Accuracy metrics
            COUNT(*) as num_projections,
            ROUND(AVG(ABS(proj.fantasy_points - ws.fantasy_points_ppr)), 2) as mean_absolute_error,
            ROUND(AVG(proj.fantasy_points - ws.fantasy_points_ppr), 2) as mean_bias,
            ROUND(STDEV(proj.fantasy_points - ws.fantasy_points_ppr), 2) as error_std_dev,

            -- Hit rate for uncertainty bands
            ROUND(
                SUM(CASE
                    WHEN ws.fantasy_points_ppr BETWEEN proj.p10 AND proj.p90
                    THEN 1 ELSE 0
                END) * 100.0 / COUNT(*), 2
            ) as hit_rate_80pct,

            ROUND(
                SUM(CASE
                    WHEN ws.fantasy_points_ppr BETWEEN proj.p25 AND proj.p75
                    THEN 1 ELSE 0
                END) * 100.0 / COUNT(*), 2
            ) as hit_rate_50pct,

            -- Performance vs baseline
            ROUND(AVG(proj.fantasy_points), 2) as avg_projection,
            ROUND(AVG(ws.fantasy_points_ppr), 2) as avg_actual,

            proj.run_id

        FROM projections proj
        JOIN players p ON proj.player_id = p.id
        JOIN leagues l ON proj.league_id = l.id
        JOIN weekly_stats ws ON proj.player_id = ws.player_id
            AND proj.season = ws.season
            AND proj.week = ws.week
        WHERE p.active = 1
        GROUP BY proj.season, proj.week, p.position, l.name, proj.league_id, proj.run_id
        ORDER BY proj.season DESC, proj.week DESC, mean_absolute_error ASC
        """

        self.db_session.execute(text(sql))

    def _create_roster_optimization_view(self):
        """Create roster optimization view (placeholder for roster slots integration)."""
        sql = """
        CREATE VIEW vw_roster_optimization AS
        SELECT
            proj.league_id,
            l.name as league_name,
            proj.season,
            proj.week,
            p.position,
            p.id as player_id,
            p.name as player_name,
            p.team,

            -- Projection data
            proj.fantasy_points as projected_points,
            proj.p90 as ceiling,
            proj.p10 as floor,

            -- Value metrics
            proj.fantasy_points as value_score,

            -- Position scarcity (how many good options at position)
            COUNT(*) OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
            ) as position_depth,

            RANK() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points DESC
            ) as position_rank,

            proj.run_id

        FROM projections proj
        JOIN players p ON proj.player_id = p.id
        JOIN leagues l ON proj.league_id = l.id
        WHERE p.active = 1
        ORDER BY proj.fantasy_points DESC
        """

        self.db_session.execute(text(sql))

    def _create_league_leaderboard_view(self):
        """Create league leaderboard view for top performers."""
        sql = """
        CREATE VIEW vw_league_leaderboard AS
        SELECT
            proj.league_id,
            l.name as league_name,
            proj.season,
            proj.week,
            p.id as player_id,
            p.name as player_name,
            p.position,
            p.team,
            t.name as team_name,

            -- Performance metrics
            proj.fantasy_points,
            proj.p90 as ceiling,
            proj.boom_probability,

            -- Rankings
            ROW_NUMBER() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week
                ORDER BY proj.fantasy_points DESC
            ) as overall_rank,

            ROW_NUMBER() OVER (
                PARTITION BY proj.league_id, proj.season, proj.week, p.position
                ORDER BY proj.fantasy_points DESC
            ) as position_rank,

            -- Value tiers
            CASE
                WHEN proj.fantasy_points >= 20 THEN 'Elite'
                WHEN proj.fantasy_points >= 15 THEN 'High-End'
                WHEN proj.fantasy_points >= 10 THEN 'Mid-Tier'
                WHEN proj.fantasy_points >= 5 THEN 'Low-End'
                ELSE 'Bench'
            END as tier,

            proj.run_id

        FROM projections proj
        JOIN players p ON proj.player_id = p.id
        JOIN leagues l ON proj.league_id = l.id
        LEFT JOIN teams t ON p.team = t.code
        WHERE p.active = 1
        ORDER BY proj.fantasy_points DESC
        LIMIT 100
        """

        self.db_session.execute(text(sql))

    def drop_all_views(self) -> Dict[str, Any]:
        """Drop all views."""
        results = {}

        view_names = [
            'vw_player_projections',
            'vw_weekly_rankings',
            'vw_waiver_recommendations',
            'vw_team_matchups',
            'vw_projection_accuracy',
            'vw_roster_optimization',
            'vw_league_leaderboard'
        ]

        for view_name in view_names:
            try:
                self.db_session.execute(text(f"DROP VIEW IF EXISTS {view_name}"))
                results[view_name] = {'status': 'dropped'}
            except Exception as e:
                results[view_name] = {'status': 'error', 'error': str(e)}

        self.db_session.commit()
        return results

    def get_view_info(self, view_name: str) -> Dict[str, Any]:
        """Get information about a specific view."""
        try:
            # Get row count
            result = self.db_session.execute(text(f"SELECT COUNT(*) FROM {view_name}"))
            row_count = result.scalar()

            # Get sample data
            sample_result = self.db_session.execute(text(f"SELECT * FROM {view_name} LIMIT 5"))
            sample_data = [dict(row._mapping) for row in sample_result]

            return {
                'view_name': view_name,
                'row_count': row_count,
                'sample_data': sample_data,
                'status': 'available'
            }
        except Exception as e:
            return {
                'view_name': view_name,
                'status': 'error',
                'error': str(e)
            }


def create_views() -> Dict[str, Any]:
    """Convenience function to create all views."""
    builder = ViewsBuilder()
    return builder.create_all_views()


def refresh_views() -> Dict[str, Any]:
    """Convenience function to refresh all views."""
    builder = ViewsBuilder()
    return builder.refresh_all_views()