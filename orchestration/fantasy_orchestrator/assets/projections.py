"""
Dagster assets for fantasy football projection pipeline.

Core assets for:
- Raw data ingestion and validation
- Player feature engineering
- Projection generation with uncertainty
- Waiver wire analysis
- View materialization
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import json
import pandas as pd

from dagster import (
    asset,
    AssetIn,
    AssetOut,
    Output,
    MaterializeResult,
    MetadataValue,
    multi_asset,
    Config
)

from ..partitions import (
    current_season_partitions,
    get_partition_config_for_asset,
    NFLWeeklyPartitions,
    get_upstream_partitions
)
from ..resources import (
    DatabaseResource,
    CacheResource,
    FileSystemResource,
    SettingsResource,
    ProjectionEngineResource
)

from ....data.models import (
    Player, Team, WeeklyStats, Projection, RunMeta, League
)
from ....projections.engine import ProjectionEngine
from ....projections.scoring import ScoringEngine
from ....analysis.waiver import WaiverEngine
from ....views.build_views import ViewsBuilder


class ProjectionConfig(Config):
    """Configuration for projection generation."""
    season: int
    week: int
    league_id: int = 1
    method: str = "weighted_average"
    lookback_weeks: int = 5
    generate_uncertainty: bool = True


# ============================================================================
# T032: Core Assets - Raw data ingestion
# ============================================================================

@asset(
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="ingestion",
    compute_kind="python"
)
def raw_player_data(
    context,
    database: DatabaseResource,
    filesystem: FileSystemResource
) -> MaterializeResult:
    """Ingest and validate raw player data."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    with database.get_session() as session:
        # Query active players
        players = session.query(Player).filter(
            Player.active == True
        ).all()

        # Convert to serializable format
        player_data = []
        for player in players:
            player_data.append({
                'id': player.id,
                'name': player.name,
                'position': player.position,
                'team': player.team,
                'active': player.active,
                'created_at': player.created_at.isoformat() if player.created_at else None
            })

        # Save to filesystem for downstream processing
        output_path = filesystem.get_data_path(f"players_{season}_w{week}.json")
        filesystem.write_json(player_data, output_path)

        # Log statistics
        context.log.info(f"Processed {len(player_data)} active players for {season} Week {week}")

        # Position breakdown
        position_counts = {}
        for player in player_data:
            pos = player['position']
            position_counts[pos] = position_counts.get(pos, 0) + 1

        return MaterializeResult(
            metadata={
                "total_players": len(player_data),
                "positions": MetadataValue.json(position_counts),
                "output_path": str(output_path),
                "partition": context.partition_key
            }
        )


@asset(
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="ingestion",
    compute_kind="python"
)
def raw_stats_data(
    context,
    database: DatabaseResource,
    filesystem: FileSystemResource
) -> MaterializeResult:
    """Ingest historical weekly stats data."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    with database.get_session() as session:
        # Get upstream weeks for this partition
        upstream_partitions = get_upstream_partitions(context.partition_key, lookback_weeks=8)

        all_stats = []
        weeks_processed = []

        for upstream_key in upstream_partitions:
            up_season, up_week = NFLWeeklyPartitions.parse_partition_key(upstream_key)

            # Query weekly stats
            stats = session.query(WeeklyStats).filter(
                WeeklyStats.season == up_season,
                WeeklyStats.week == up_week
            ).all()

            for stat in stats:
                stat_dict = {
                    'player_id': stat.player_id,
                    'season': stat.season,
                    'week': stat.week,
                    'team': stat.team,
                    'opp_team': stat.opp_team,
                    # Passing stats
                    'pass_yards': stat.pass_yards,
                    'pass_touchdowns': stat.pass_touchdowns,
                    'interceptions': stat.interceptions,
                    'pass_att': stat.pass_att,
                    'pass_cmp': stat.pass_cmp,
                    # Rushing stats
                    'rush_yards': stat.rush_yards,
                    'rush_touchdowns': stat.rush_touchdowns,
                    'rush_att': stat.rush_att,
                    # Receiving stats
                    'receptions': stat.receptions,
                    'rec_yards': stat.rec_yards,
                    'rec_touchdowns': stat.rec_touchdowns,
                    'targets': stat.targets,
                    # Other
                    'fumbles': stat.fumbles,
                    'fantasy_points_ppr': stat.fantasy_points_ppr
                }
                all_stats.append(stat_dict)

            weeks_processed.append(up_week)

        # Save aggregated stats
        output_path = filesystem.get_data_path(f"stats_{season}_w{week}.json")
        filesystem.write_json(all_stats, output_path)

        context.log.info(
            f"Processed {len(all_stats)} stat records across {len(weeks_processed)} weeks for {season} Week {week}"
        )

        return MaterializeResult(
            metadata={
                "total_records": len(all_stats),
                "weeks_processed": weeks_processed,
                "output_path": str(output_path),
                "partition": context.partition_key
            }
        )


@asset(
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="ingestion",
    compute_kind="python"
)
def run_metadata(
    context,
    database: DatabaseResource,
    settings: SettingsResource
) -> MaterializeResult:
    """Create run metadata for tracking projection runs."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # Generate unique run ID
    run_id = f"dagster_{season}_w{week}_{int(datetime.now().timestamp())}"

    with database.get_session() as session:
        # Create run metadata record
        run_meta = RunMeta(
            run_id=run_id,
            season=season,
            week=week,
            started_at=datetime.now(),
            status='running',
            notes=f"Dagster pipeline run for {season} Week {week}"
        )

        session.add(run_meta)
        session.commit()

        context.log.info(f"Created run metadata: {run_id}")

        return MaterializeResult(
            metadata={
                "run_id": run_id,
                "season": season,
                "week": week,
                "status": "running",
                "partition": context.partition_key
            }
        )


# ============================================================================
# T033: Feature Assets - Player feature engineering
# ============================================================================

@asset(
    ins={
        "players": AssetIn("raw_player_data"),
        "stats": AssetIn("raw_stats_data")
    },
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="features",
    compute_kind="pandas"
)
def player_features(
    context,
    players: Dict[str, Any],
    stats: Dict[str, Any],
    filesystem: FileSystemResource
) -> MaterializeResult:
    """Generate engineered features for player projections."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    # Load data
    players_path = filesystem.get_data_path(f"players_{season}_w{week}.json")
    stats_path = filesystem.get_data_path(f"stats_{season}_w{week}.json")

    players_df = pd.DataFrame(filesystem.read_json(players_path))
    stats_df = pd.DataFrame(filesystem.read_json(stats_path))

    if stats_df.empty:
        context.log.warning(f"No stats data available for feature engineering: {season} Week {week}")
        return MaterializeResult(
            metadata={"total_features": 0, "partition": context.partition_key}
        )

    # Feature engineering
    features_list = []

    for _, player in players_df.iterrows():
        player_stats = stats_df[stats_df['player_id'] == player['id']].copy()

        if player_stats.empty:
            continue

        # Sort by week descending for recent performance weighting
        player_stats = player_stats.sort_values('week', ascending=False).reset_index(drop=True)

        # Basic aggregations
        recent_3 = player_stats.head(3)
        recent_5 = player_stats.head(5)
        all_stats = player_stats

        features = {
            'player_id': player['id'],
            'position': player['position'],
            'team': player['team'],
            'season': season,
            'week': week,

            # Recent performance (last 3 games)
            'recent_3_avg_points': recent_3['fantasy_points_ppr'].mean(),
            'recent_3_std_points': recent_3['fantasy_points_ppr'].std(),
            'recent_3_trend': _calculate_trend(recent_3['fantasy_points_ppr'].tolist()),

            # Medium term (last 5 games)
            'recent_5_avg_points': recent_5['fantasy_points_ppr'].mean(),
            'recent_5_std_points': recent_5['fantasy_points_ppr'].std(),

            # Season long
            'season_avg_points': all_stats['fantasy_points_ppr'].mean(),
            'season_std_points': all_stats['fantasy_points_ppr'].std(),
            'season_max_points': all_stats['fantasy_points_ppr'].max(),
            'season_min_points': all_stats['fantasy_points_ppr'].min(),

            # Games played
            'games_played': len(player_stats),

            # Position-specific features
            'passing_volume': all_stats['pass_att'].mean() if player['position'] == 'QB' else 0,
            'rushing_volume': all_stats['rush_att'].mean() if player['position'] in ['QB', 'RB'] else 0,
            'target_share': all_stats['targets'].mean() if player['position'] in ['WR', 'TE', 'RB'] else 0,

            # Consistency metrics
            'cv_points': all_stats['fantasy_points_ppr'].std() / all_stats['fantasy_points_ppr'].mean() if all_stats['fantasy_points_ppr'].mean() > 0 else 0,

            # Recent vs season comparison
            'recent_vs_season_ratio': (recent_3['fantasy_points_ppr'].mean() / all_stats['fantasy_points_ppr'].mean()) if all_stats['fantasy_points_ppr'].mean() > 0 else 1.0,
        }

        features_list.append(features)

    # Save features
    output_path = filesystem.get_data_path(f"features_{season}_w{week}.json")
    filesystem.write_json(features_list, output_path)

    context.log.info(f"Generated features for {len(features_list)} players for {season} Week {week}")

    return MaterializeResult(
        metadata={
            "total_features": len(features_list),
            "output_path": str(output_path),
            "avg_games_played": sum(f['games_played'] for f in features_list) / len(features_list) if features_list else 0,
            "partition": context.partition_key
        }
    )


def _calculate_trend(points_list: List[float]) -> float:
    """Calculate simple trend from recent performances."""
    if len(points_list) < 2:
        return 0.0

    # Simple linear trend (positive = improving, negative = declining)
    x = list(range(len(points_list)))
    y = points_list

    n = len(x)
    sum_x = sum(x)
    sum_y = sum(y)
    sum_xy = sum(x[i] * y[i] for i in range(n))
    sum_x2 = sum(x[i] ** 2 for i in range(n))

    if n * sum_x2 - sum_x ** 2 == 0:
        return 0.0

    slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
    return slope


# ============================================================================
# T034: Projection Assets - Base and uncertainty projections
# ============================================================================

@asset(
    ins={
        "features": AssetIn("player_features"),
        "run_meta": AssetIn("run_metadata")
    },
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="projections",
    compute_kind="python"
)
def base_projections(
    context,
    features: Dict[str, Any],
    run_meta: Dict[str, Any],
    database: DatabaseResource,
    filesystem: FileSystemResource,
    projection_engine: ProjectionEngineResource,
    settings: SettingsResource
) -> MaterializeResult:
    """Generate base projections for all players."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)
    run_id = run_meta['run_id']

    # Load features
    features_path = filesystem.get_data_path(f"features_{season}_w{week}.json")
    features_data = filesystem.read_json(features_path)

    if not features_data:
        context.log.warning(f"No features data available for projections: {season} Week {week}")
        return MaterializeResult(
            metadata={"projections_generated": 0, "partition": context.partition_key}
        )

    projections_created = 0

    with database.get_session() as session:
        # Get default league for projections
        league = session.query(League).first()
        if not league:
            context.log.error("No league found for projections")
            return MaterializeResult(
                metadata={"projections_generated": 0, "error": "No league found"}
            )

        # Create projection engine
        engine = projection_engine.create_engine(session, run_id)

        # Generate projections for all players with features
        for feature_data in features_data:
            player_id = feature_data['player_id']
            position = feature_data['position']

            try:
                # Generate projection using features
                projection = _generate_projection_from_features(feature_data, league.scoring_rules)

                if projection['fantasy_points'] > 0:  # Only save meaningful projections
                    # Create projection record
                    proj_record = Projection(
                        player_id=player_id,
                        league_id=league.id,
                        season=season,
                        week=week,
                        run_id=run_id,
                        projected_stats=projection,
                        fantasy_points=projection['fantasy_points'],
                        # Basic uncertainty (will be enhanced in uncertainty_projections)
                        p50=projection['fantasy_points']
                    )

                    session.add(proj_record)
                    projections_created += 1

            except Exception as e:
                context.log.warning(f"Failed to generate projection for player {player_id}: {str(e)}")

        session.commit()

        # Update run metadata
        run_record = session.query(RunMeta).filter_by(run_id=run_id).first()
        if run_record:
            run_record.status = 'completed'
            run_record.completed_at = datetime.now()
            run_record.notes = f"Generated {projections_created} base projections"
            session.commit()

    context.log.info(f"Generated {projections_created} base projections for {season} Week {week}")

    return MaterializeResult(
        metadata={
            "projections_generated": projections_created,
            "run_id": run_id,
            "league_id": league.id,
            "partition": context.partition_key
        }
    )


def _generate_projection_from_features(features: Dict[str, Any], scoring_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Generate projection from engineered features."""
    position = features['position']

    # Position-specific projection logic
    if position == 'QB':
        return _project_qb_stats(features, scoring_rules)
    elif position == 'RB':
        return _project_rb_stats(features, scoring_rules)
    elif position == 'WR':
        return _project_wr_stats(features, scoring_rules)
    elif position == 'TE':
        return _project_te_stats(features, scoring_rules)
    else:
        # Default minimal projection
        return {
            'fantasy_points': features.get('recent_3_avg_points', 0),
            'projected_stats': {}
        }


def _project_qb_stats(features: Dict[str, Any], scoring_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Project QB-specific stats."""
    base_points = features.get('recent_5_avg_points', 0)

    # Simple projection - would be enhanced with more sophisticated modeling
    projected_stats = {
        'pass_yards': max(0, base_points * 10),  # Rough approximation
        'pass_touchdowns': max(0, base_points * 0.15),
        'interceptions': max(0, base_points * 0.08),
        'rush_yards': max(0, features.get('rushing_volume', 0) * 4),
        'rush_touchdowns': max(0, features.get('rushing_volume', 0) * 0.1),
        'fumbles': max(0, base_points * 0.05)
    }

    # Calculate fantasy points using scoring rules
    fantasy_points = 0
    if 'pass_yards' in scoring_rules:
        fantasy_points += projected_stats['pass_yards'] * scoring_rules['pass_yards']
    if 'pass_td' in scoring_rules:
        fantasy_points += projected_stats['pass_touchdowns'] * scoring_rules['pass_td']
    if 'rush_yards' in scoring_rules:
        fantasy_points += projected_stats['rush_yards'] * scoring_rules['rush_yards']
    if 'rush_td' in scoring_rules:
        fantasy_points += projected_stats['rush_touchdowns'] * scoring_rules['rush_td']
    if 'interceptions' in scoring_rules:
        fantasy_points += projected_stats['interceptions'] * scoring_rules['interceptions']
    if 'fumbles' in scoring_rules:
        fantasy_points += projected_stats['fumbles'] * scoring_rules['fumbles']

    return {
        'fantasy_points': max(0, fantasy_points),
        'projected_stats': projected_stats
    }


def _project_rb_stats(features: Dict[str, Any], scoring_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Project RB-specific stats."""
    base_points = features.get('recent_5_avg_points', 0)

    projected_stats = {
        'rush_yards': max(0, base_points * 5),
        'rush_touchdowns': max(0, base_points * 0.08),
        'receptions': max(0, features.get('target_share', 0) * 0.7),
        'rec_yards': max(0, features.get('target_share', 0) * 8),
        'rec_touchdowns': max(0, features.get('target_share', 0) * 0.05),
        'fumbles': max(0, base_points * 0.03)
    }

    # Calculate fantasy points
    fantasy_points = 0
    if 'rush_yards' in scoring_rules:
        fantasy_points += projected_stats['rush_yards'] * scoring_rules['rush_yards']
    if 'rush_td' in scoring_rules:
        fantasy_points += projected_stats['rush_touchdowns'] * scoring_rules['rush_td']
    if 'rec_yards' in scoring_rules:
        fantasy_points += projected_stats['rec_yards'] * scoring_rules['rec_yards']
    if 'rec_td' in scoring_rules:
        fantasy_points += projected_stats['rec_touchdowns'] * scoring_rules['rec_td']
    if 'receptions' in scoring_rules:
        fantasy_points += projected_stats['receptions'] * scoring_rules['receptions']
    if 'fumbles' in scoring_rules:
        fantasy_points += projected_stats['fumbles'] * scoring_rules['fumbles']

    return {
        'fantasy_points': max(0, fantasy_points),
        'projected_stats': projected_stats
    }


def _project_wr_stats(features: Dict[str, Any], scoring_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Project WR-specific stats."""
    base_points = features.get('recent_5_avg_points', 0)
    target_share = features.get('target_share', 0)

    projected_stats = {
        'receptions': max(0, target_share * 0.6),
        'rec_yards': max(0, base_points * 6),
        'rec_touchdowns': max(0, base_points * 0.07),
        'rush_yards': max(0, base_points * 0.5),  # Some WRs get carries
        'rush_touchdowns': max(0, base_points * 0.01),
        'fumbles': max(0, base_points * 0.02)
    }

    # Calculate fantasy points
    fantasy_points = 0
    if 'rec_yards' in scoring_rules:
        fantasy_points += projected_stats['rec_yards'] * scoring_rules['rec_yards']
    if 'rec_td' in scoring_rules:
        fantasy_points += projected_stats['rec_touchdowns'] * scoring_rules['rec_td']
    if 'receptions' in scoring_rules:
        fantasy_points += projected_stats['receptions'] * scoring_rules['receptions']
    if 'rush_yards' in scoring_rules:
        fantasy_points += projected_stats['rush_yards'] * scoring_rules['rush_yards']
    if 'rush_td' in scoring_rules:
        fantasy_points += projected_stats['rush_touchdowns'] * scoring_rules['rush_td']
    if 'fumbles' in scoring_rules:
        fantasy_points += projected_stats['fumbles'] * scoring_rules['fumbles']

    return {
        'fantasy_points': max(0, fantasy_points),
        'projected_stats': projected_stats
    }


def _project_te_stats(features: Dict[str, Any], scoring_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Project TE-specific stats."""
    base_points = features.get('recent_5_avg_points', 0)
    target_share = features.get('target_share', 0)

    projected_stats = {
        'receptions': max(0, target_share * 0.65),
        'rec_yards': max(0, base_points * 5),
        'rec_touchdowns': max(0, base_points * 0.08),
        'fumbles': max(0, base_points * 0.02)
    }

    # Calculate fantasy points
    fantasy_points = 0
    if 'rec_yards' in scoring_rules:
        fantasy_points += projected_stats['rec_yards'] * scoring_rules['rec_yards']
    if 'rec_td' in scoring_rules:
        fantasy_points += projected_stats['rec_touchdowns'] * scoring_rules['rec_td']
    if 'receptions' in scoring_rules:
        fantasy_points += projected_stats['receptions'] * scoring_rules['receptions']
    if 'fumbles' in scoring_rules:
        fantasy_points += projected_stats['fumbles'] * scoring_rules['fumbles']

    return {
        'fantasy_points': max(0, fantasy_points),
        'projected_stats': projected_stats
    }


@asset(
    ins={
        "base_proj": AssetIn("base_projections"),
        "features": AssetIn("player_features")
    },
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="projections",
    compute_kind="python"
)
def uncertainty_projections(
    context,
    base_proj: Dict[str, Any],
    features: Dict[str, Any],
    database: DatabaseResource,
    filesystem: FileSystemResource
) -> MaterializeResult:
    """Add uncertainty bands to base projections."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)
    run_id = base_proj['run_id']

    updated_projections = 0

    with database.get_session() as session:
        # Load features for uncertainty calculation
        features_path = filesystem.get_data_path(f"features_{season}_w{week}.json")
        features_data = {f['player_id']: f for f in filesystem.read_json(features_path)}

        # Update projections with uncertainty
        projections = session.query(Projection).filter_by(
            season=season,
            week=week,
            run_id=run_id
        ).all()

        for proj in projections:
            player_features = features_data.get(proj.player_id)
            if not player_features:
                continue

            # Calculate uncertainty based on historical volatility
            base_points = proj.fantasy_points
            cv = player_features.get('cv_points', 0.3)  # Coefficient of variation
            std_dev = base_points * cv

            # Generate percentiles
            proj.p10 = max(0, base_points - (1.28 * std_dev))  # 10th percentile
            proj.p25 = max(0, base_points - (0.67 * std_dev))  # 25th percentile
            proj.p50 = base_points                              # 50th percentile (median)
            proj.p75 = base_points + (0.67 * std_dev)          # 75th percentile
            proj.p90 = base_points + (1.28 * std_dev)          # 90th percentile

            # Calculate boom/bust probabilities
            proj.boom_probability = min(0.4, max(0.05, cv))    # Higher volatility = higher boom chance
            proj.bust_probability = min(0.3, max(0.05, cv * 0.8))

            # Uncertainty band
            proj.uncertainty_band = proj.p90 - proj.p10

            updated_projections += 1

        session.commit()

    context.log.info(f"Added uncertainty to {updated_projections} projections for {season} Week {week}")

    return MaterializeResult(
        metadata={
            "projections_updated": updated_projections,
            "run_id": run_id,
            "partition": context.partition_key
        }
    )


# ============================================================================
# T035: Waiver Assets - Waiver recommendations
# ============================================================================

@asset(
    ins={
        "projections": AssetIn("uncertainty_projections")
    },
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="analysis",
    compute_kind="python"
)
def waiver_recommendations(
    context,
    projections: Dict[str, Any],
    database: DatabaseResource,
    filesystem: FileSystemResource
) -> MaterializeResult:
    """Generate waiver wire recommendations."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    recommendations_generated = 0

    with database.get_session() as session:
        # Get league for waiver analysis
        league = session.query(League).first()
        if not league:
            return MaterializeResult(
                metadata={"recommendations_generated": 0, "error": "No league found"}
            )

        # Create waiver engine
        waiver_engine = WaiverEngine(db_session=session)

        # Generate recommendations
        try:
            recommendations = waiver_engine.get_waiver_recommendations(
                league_id=league.id,
                season=season,
                week=week,
                limit=20
            )

            if recommendations and 'recommendations' in recommendations:
                rec_list = recommendations['recommendations']
                recommendations_generated = len(rec_list)

                # Save recommendations to filesystem
                output_path = filesystem.get_data_path(f"waivers_{season}_w{week}.json")
                filesystem.write_json(recommendations, output_path)

                context.log.info(f"Generated {recommendations_generated} waiver recommendations for {season} Week {week}")

                return MaterializeResult(
                    metadata={
                        "recommendations_generated": recommendations_generated,
                        "output_path": str(output_path),
                        "league_id": league.id,
                        "partition": context.partition_key
                    }
                )

        except Exception as e:
            context.log.error(f"Failed to generate waiver recommendations: {str(e)}")
            return MaterializeResult(
                metadata={
                    "recommendations_generated": 0,
                    "error": str(e),
                    "partition": context.partition_key
                }
            )

    return MaterializeResult(
        metadata={
            "recommendations_generated": 0,
            "partition": context.partition_key
        }
    )


# ============================================================================
# View Materialization Assets
# ============================================================================

@asset(
    ins={
        "projections": AssetIn("uncertainty_projections"),
        "waivers": AssetIn("waiver_recommendations")
    },
    partitions_def=current_season_partitions.get_partition_keys(),
    group_name="views",
    compute_kind="sql"
)
def materialized_views(
    context,
    projections: Dict[str, Any],
    waivers: Dict[str, Any],
    database: DatabaseResource
) -> MaterializeResult:
    """Create and refresh all materialized views."""
    season, week = NFLWeeklyPartitions.parse_partition_key(context.partition_key)

    with database.get_session() as session:
        views_builder = ViewsBuilder(db_session=session)

        # Refresh all views
        refresh_results = views_builder.refresh_all_views()

        views_refreshed = sum(1 for result in refresh_results.values() if result.get('status') == 'refreshed')
        total_rows = sum(result.get('rows', 0) for result in refresh_results.values())

        context.log.info(f"Refreshed {views_refreshed} views with {total_rows} total rows for {season} Week {week}")

        return MaterializeResult(
            metadata={
                "views_refreshed": views_refreshed,
                "total_rows": total_rows,
                "refresh_results": MetadataValue.json(refresh_results),
                "partition": context.partition_key
            }
        )


# Export all assets
__all__ = [
    "raw_player_data",
    "raw_stats_data",
    "run_metadata",
    "player_features",
    "base_projections",
    "uncertainty_projections",
    "waiver_recommendations",
    "materialized_views"
]