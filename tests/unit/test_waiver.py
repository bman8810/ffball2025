"""Tests for waiver wire recommendation engine."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from ffball2025.data.models import (
    create_all_tables, League, Player, WeeklyStats, Projection, RunMeta
)
from ffball2025.analysis.waiver import (
    WaiverEngine, WaiverCriteria, WaiverRecommendation, quick_waiver_analysis
)
from ffball2025.projections.engine import ProjectionMetadata


@pytest.fixture
def session():
    """Create in-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")
    create_all_tables(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Create test data
    league = League(
        id=1,
        name="Test League",
        scoring_rules={
            'pass_yards': 0.04, 'pass_td': 4, 'interceptions': -2,
            'rush_yards': 0.1, 'rush_td': 6, 'fumbles': -2,
            'rec_yards': 0.1, 'rec_td': 6, 'receptions': 1.0
        },
        roster_slots={'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1}
    )

    # Create test players (simulate first 50 are highly owned, rest available)
    test_players = []
    for i in range(1, 101):
        player = Player(
            id=i,
            name=f"Player {i}",
            position=['QB', 'RB', 'WR', 'TE'][i % 4],
            team=f"TEAM{i % 8}",
            active=True
        )
        test_players.append(player)

    session.add(league)
    session.add_all(test_players)

    # Add some historical stats for trend analysis
    for player_id in [51, 52, 53, 54, 55]:  # Available players
        for week in [2, 3, 4]:  # Recent weeks
            stats = WeeklyStats(
                player_id=player_id,
                season=2025,
                week=week,
                pass_yards=200.0 + (week * 10) if player_id % 4 == 0 else 0,  # QB stats
                pass_touchdowns=1.0 + (week * 0.2) if player_id % 4 == 0 else 0,
                rush_yards=50.0 + (week * 5) if player_id % 4 == 1 else 0,  # RB stats
                rush_touchdowns=0.5 + (week * 0.1) if player_id % 4 == 1 else 0,
                rec_yards=60.0 + (week * 8) if player_id % 4 == 2 else 0,  # WR stats
                rec_touchdowns=0.3 + (week * 0.1) if player_id % 4 == 2 else 0,
                receptions=4.0 + (week * 0.5) if player_id % 4 == 2 else 0,
                interceptions=0.2 if player_id % 4 == 0 else 0,
                fumbles=0.1
            )
            session.add(stats)

    # Add projections for upcoming weeks
    for player_id in [51, 52, 53, 54, 55]:
        for week in [6, 7, 8, 9]:  # Upcoming weeks
            position = ['QB', 'RB', 'WR', 'TE'][player_id % 4]
            base_points = {'QB': 18, 'RB': 12, 'WR': 10, 'TE': 8}[position]

            # Create projected stats JSON
            projected_stats = {
                'pass_yards': 220.0 if position == 'QB' else 0,
                'pass_touchdowns': 1.8 if position == 'QB' else 0,
                'rush_yards': 60.0 if position == 'RB' else 0,
                'rush_touchdowns': 0.8 if position == 'RB' else 0,
                'rec_yards': 70.0 if position in ['WR', 'TE'] else 0,
                'rec_touchdowns': 0.6 if position in ['WR', 'TE'] else 0,
                'receptions': 5.0 if position in ['WR', 'TE'] else 0,
                'interceptions': 0.3 if position == 'QB' else 0,
                'fumbles': 0.1,
            }

            projection = Projection(
                player_id=player_id,
                league_id=1,  # Add required league_id
                season=2025,
                week=week,
                projected_stats=projected_stats,
                fantasy_points=base_points + (player_id % 5),  # Vary by player
                run_id="test_projections"
            )
            session.add(projection)

    session.commit()
    yield session
    session.close()


def test_waiver_criteria_defaults():
    """Test WaiverCriteria default values."""
    criteria = WaiverCriteria()

    assert criteria.min_ownership_threshold == 50.0
    assert criteria.max_recommendations == 10
    assert criteria.lookout_weeks == 4
    assert criteria.min_projection_threshold['QB'] == 15.0
    assert criteria.min_projection_threshold['RB'] == 10.0


def test_waiver_engine_initialization(session):
    """Test WaiverEngine initialization."""
    engine = WaiverEngine(session, "test_run")

    assert engine.session == session
    assert engine.run_id == "test_run"
    assert engine.scoring_engine is not None
    assert engine.projection_engine is not None


def test_get_available_players(session):
    """Test getting available players (low ownership)."""
    engine = WaiverEngine(session, "test_run")

    available = engine._get_available_players(2025, 5, 50.0)

    # Should get players 51-100 (mocking that first 50 are highly owned)
    assert len(available) == 50
    assert all(p.id > 50 for p in available)
    assert all(p.active for p in available)


def test_get_upcoming_projections(session):
    """Test getting projections for upcoming weeks."""
    engine = WaiverEngine(session, "test_run")

    projections = engine._get_upcoming_projections(51, 2025, 5, 4)

    # Should get projections for weeks 6-9
    assert len(projections) == 4
    assert all(p.week in [6, 7, 8, 9] for p in projections)
    assert all(p.player_id == 51 for p in projections)


def test_analyze_opportunity(session):
    """Test opportunity analysis."""
    engine = WaiverEngine(session, "test_run")
    player = session.query(Player).filter_by(id=52).first()  # Player 52 (RB, 52 % 4 == 0)

    opportunity = engine._analyze_opportunity(player, 2025, 5, 4)

    # Player 52 should have injury opportunity (52 % 4 == 0)
    assert opportunity['type'] == 'injury'
    assert opportunity['score'] > 0.5


def test_analyze_trend(session):
    """Test trend analysis."""
    engine = WaiverEngine(session, "test_run")
    player = session.query(Player).filter_by(id=51).first()  # QB with increasing stats

    trend = engine._analyze_trend(player, 2025, 5)

    assert 'score' in trend
    assert 'direction' in trend
    assert 'description' in trend
    assert 0 <= trend['score'] <= 1


def test_analyze_matchups(session):
    """Test matchup analysis."""
    engine = WaiverEngine(session, "test_run")
    player = session.query(Player).filter_by(id=51).first()

    matchup = engine._analyze_matchups(player, 2025, 5, 4)

    assert 'score' in matchup
    assert 'description' in matchup
    assert 0 <= matchup['score'] <= 1


def test_calculate_recommendation_score(session):
    """Test composite recommendation score calculation."""
    engine = WaiverEngine(session, "test_run")
    criteria = WaiverCriteria()

    score = engine._calculate_recommendation_score(
        avg_projection=15.0,
        opportunity={'score': 0.8},
        trend={'score': 0.6},
        matchup={'score': 0.7},
        criteria=criteria
    )

    assert 0 <= score <= 1
    # Should be weighted combination of factors


def test_generate_rationale(session):
    """Test rationale generation."""
    engine = WaiverEngine(session, "test_run")
    player = session.query(Player).filter_by(id=51).first()

    rationale = engine._generate_rationale(
        player,
        avg_projection=15.5,
        opportunity={'score': 0.8, 'description': 'Starter injured'},
        trend={'score': 0.7, 'direction': 'up', 'description': 'Trending up'},
        matchup={'score': 0.6, 'description': 'Good matchups'}
    )

    assert len(rationale) >= 1
    assert "15.5 fantasy points" in rationale[0]
    assert any("Starter injured" in r for r in rationale)


def test_identify_risk_factors(session):
    """Test risk factor identification."""
    engine = WaiverEngine(session, "test_run")
    player = session.query(Player).filter_by(id=53).first()  # RB

    risks = engine._identify_risk_factors(
        player,
        opportunity={'score': 0.2},
        trend={'score': 0.3},
        matchup={'score': 0.2}
    )

    assert len(risks) > 0
    assert any("RB injury risk" in r for r in risks)  # Position-specific risk


def test_generate_waiver_recommendations(session):
    """Test full waiver recommendation generation."""
    engine = WaiverEngine(session, "test_run")
    criteria = WaiverCriteria(max_recommendations=3, lookout_weeks=4)

    recommendations = engine.generate_waiver_recommendations(
        league_id=1, season=2025, current_week=5, criteria=criteria
    )

    # Should get recommendations
    assert len(recommendations) <= 3
    assert all(isinstance(r, WaiverRecommendation) for r in recommendations)

    # Check recommendation structure
    for rec in recommendations:
        assert rec.player_id > 0
        assert rec.player_name
        assert rec.position in ['QB', 'RB', 'WR', 'TE']
        assert rec.projected_points > 0
        assert 0 <= rec.confidence_score <= 1
        assert 0 <= rec.recommendation_score <= 1
        assert len(rec.rationale) > 0
        assert rec.opportunity_type in ['injury', 'breakout', 'matchup', 'trend']

    # Should be sorted by recommendation score (highest first)
    scores = [r.recommendation_score for r in recommendations]
    assert scores == sorted(scores, reverse=True)


def test_save_recommendations(session):
    """Test saving recommendations to database."""
    from ffball2025.data.models import WaiverRecommendation as WaiverRecommendationModel

    engine = WaiverEngine(session, "test_save_run")

    # Create run metadata first
    run_meta = RunMeta(
        run_id="test_save_run",
        season=2025,
        week=5,
        status="running"
    )
    session.add(run_meta)
    session.commit()

    # Create test recommendations
    test_recs = [
        WaiverRecommendation(
            player_id=51, player_name="Test Player", position="QB",
            team="TEST", projected_points=18.5, confidence_score=0.75,
            recommendation_score=0.85, rationale=["Good projection"],
            opportunity_type="breakout", risk_factors=["Limited data"],
            weeks_relevant=[6, 7, 8, 9]
        )
    ]

    engine._save_recommendations(1, 2025, 5, test_recs)

    # Check database
    saved_recs = session.query(WaiverRecommendationModel).filter_by(run_id="test_save_run").all()
    assert len(saved_recs) == 1
    assert saved_recs[0].player_id == 51
    assert saved_recs[0].breakout_score == 0.85

    # Check run metadata updated
    updated_run = session.query(RunMeta).filter_by(run_id="test_save_run").first()
    assert updated_run.waiver_recommendations_count == 1


def test_quick_waiver_analysis(session):
    """Test quick waiver analysis function."""
    recommendations = quick_waiver_analysis(
        session, league_id=1, season=2025, current_week=5, max_recommendations=2
    )

    assert len(recommendations) <= 2
    assert all(isinstance(r, WaiverRecommendation) for r in recommendations)
    # Should use default criteria with specified max_recommendations


def test_waiver_recommendation_filtering(session):
    """Test that recommendations properly filter by thresholds."""
    criteria = WaiverCriteria(
        min_projection_threshold={'QB': 25.0, 'RB': 20.0, 'WR': 15.0, 'TE': 10.0},  # Very high
        max_recommendations=10
    )

    engine = WaiverEngine(session, "test_filter_run")
    recommendations = engine.generate_waiver_recommendations(
        league_id=1, season=2025, current_week=5, criteria=criteria
    )

    # With very high thresholds, should get fewer recommendations
    # (Our test data has modest projections)
    assert len(recommendations) <= 2  # Expect very few to meet high thresholds