"""Tests for trade analysis engine."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ffball2025.data.models import create_all_tables, League, Player, Projection
from ffball2025.analysis.trade import (
    TradeEngine, TradeAnalysis, TeamRoster, TradeDirection,
    quick_trade_analysis
)


@pytest.fixture
def session():
    """Create in-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")
    create_all_tables(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Create test league
    league = League(
        id=1,
        name="Test Trade League",
        scoring_rules={
            'pass_yards': 0.04, 'pass_td': 4, 'interceptions': -2,
            'rush_yards': 0.1, 'rush_td': 6, 'fumbles': -2,
            'rec_yards': 0.1, 'rec_td': 6, 'receptions': 1.0
        },
        roster_slots={'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1}
    )

    # Create test players
    test_players = []
    positions = ['QB', 'RB', 'WR', 'TE']
    for i in range(1, 21):  # 20 test players
        player = Player(
            id=i,
            name=f"Player {i}",
            position=positions[i % 4],
            team=f"TEAM{i % 8}",
            active=True
        )
        test_players.append(player)

    session.add(league)
    session.add_all(test_players)

    # Add some projections for testing
    for player_id in [1, 2, 5, 6, 9, 10]:  # Sample players
        for week in [6, 7, 8, 9]:  # Upcoming weeks
            position = positions[(player_id - 1) % 4]
            base_points = {'QB': 20, 'RB': 15, 'WR': 12, 'TE': 10}[position]

            # Create projected stats JSON
            projected_stats = {
                'pass_yards': 250.0 if position == 'QB' else 0,
                'pass_touchdowns': 2.0 if position == 'QB' else 0,
                'rush_yards': 80.0 if position == 'RB' else 0,
                'rush_touchdowns': 1.0 if position == 'RB' else 0,
                'rec_yards': 70.0 if position in ['WR', 'TE'] else 0,
                'rec_touchdowns': 0.8 if position in ['WR', 'TE'] else 0,
                'receptions': 5.0 if position in ['WR', 'TE'] else 0,
            }

            projection = Projection(
                player_id=player_id,
                league_id=1,
                season=2025,
                week=week,
                projected_stats=projected_stats,
                fantasy_points=base_points + (player_id % 3),  # Add some variance
                run_id="test_trade_projections"
            )
            session.add(projection)

    session.commit()
    yield session
    session.close()


def test_trade_engine_initialization(session):
    """Test TradeEngine initialization."""
    engine = TradeEngine(session, "test_trade_run")

    assert engine.session == session
    assert engine.run_id == "test_trade_run"
    assert engine.scoring_engine is not None


def test_get_player_projections(session):
    """Test getting player projections for trade analysis."""
    engine = TradeEngine(session, "test_trade_run")

    projections = engine._get_player_projections([1, 2, 5], 2025, 5, 1)

    assert len(projections) == 3
    assert all(pid in projections for pid in [1, 2, 5])
    assert all(proj > 0 for proj in projections.values())


def test_get_team_roster(session):
    """Test getting team roster information."""
    engine = TradeEngine(session, "test_trade_run")

    roster = engine._get_team_roster(1, 1, 2025, 5)

    assert isinstance(roster, TeamRoster)
    assert roster.team_id == 1
    assert len(roster.players_by_position) > 0
    assert 'QB' in roster.players_by_position
    assert 'RB' in roster.players_by_position
    assert len(roster.positional_needs) > 0
    assert len(roster.positional_depth) > 0


def test_calculate_fairness_score(session):
    """Test trade fairness calculation."""
    engine = TradeEngine(session, "test_trade_run")

    # Perfectly fair trade
    fair_score = engine._calculate_fairness_score(20.0, 20.0)
    assert fair_score == 1.0

    # Moderately unfair trade
    unfair_score = engine._calculate_fairness_score(20.0, 15.0)
    assert 0.5 < unfair_score < 1.0

    # Very unfair trade
    very_unfair_score = engine._calculate_fairness_score(20.0, 5.0)
    assert very_unfair_score < 0.5

    # Edge cases
    assert engine._calculate_fairness_score(0.0, 0.0) == 1.0
    assert engine._calculate_fairness_score(0.0, 10.0) == 0.0


def test_calculate_need_score(session):
    """Test calculation of how much a team needs incoming players."""
    engine = TradeEngine(session, "test_trade_run")
    roster = engine._get_team_roster(1, 1, 2025, 5)

    # Mock projections
    projections = {101: 20.0, 102: 15.0}

    need_score = engine._calculate_need_score(roster, [101, 102], projections)

    assert 0.0 <= need_score <= 1.0


def test_calculate_depth_score(session):
    """Test calculation of how easily a team can spare outgoing players."""
    engine = TradeEngine(session, "test_trade_run")
    roster = engine._get_team_roster(1, 1, 2025, 5)

    # Mock projections
    projections = {101: 20.0, 102: 15.0}

    depth_score = engine._calculate_depth_score(roster, [101, 102], projections)

    assert 0.0 <= depth_score <= 1.0


def test_get_player_position_from_id(session):
    """Test extracting position from mock player ID."""
    engine = TradeEngine(session, "test_trade_run")

    # Pattern: player_id % 6 maps to positions ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
    qb_id = 0   # 0 % 6 = 0 -> 'QB'
    rb_id = 1   # 1 % 6 = 1 -> 'RB'
    wr_id = 2   # 2 % 6 = 2 -> 'WR'

    qb_position = engine._get_player_position_from_id(qb_id)
    rb_position = engine._get_player_position_from_id(rb_id)
    wr_position = engine._get_player_position_from_id(wr_id)

    assert qb_position == 'QB'
    assert rb_position == 'RB'
    assert wr_position == 'WR'


def test_calculate_positional_needs(session):
    """Test positional needs calculation."""
    engine = TradeEngine(session, "test_trade_run")

    # Mock roster with varying strength
    mock_roster = {
        'QB': [{'player_id': 1, 'projection': 25.0}],  # Strong QB
        'RB': [{'player_id': 2, 'projection': 8.0}],   # Weak RB
        'WR': []  # No WRs
    }

    needs = engine._calculate_positional_needs(mock_roster)

    assert 'QB' in needs
    assert 'RB' in needs
    assert 'WR' in needs

    # Strong QB should have lower need
    assert needs['QB'] < needs['RB']
    # No WRs should have highest need
    assert needs['WR'] == 1.0


def test_calculate_positional_depth(session):
    """Test positional depth calculation."""
    engine = TradeEngine(session, "test_trade_run")

    # Mock roster with varying depth
    mock_roster = {
        'QB': [
            {'player_id': 1, 'projection': 20.0},
            {'player_id': 2, 'projection': 15.0},
            {'player_id': 3, 'projection': 12.0}
        ],  # Good depth
        'RB': [{'player_id': 4, 'projection': 15.0}],  # No depth
    }

    depth = engine._calculate_positional_depth(mock_roster)

    assert depth['QB'] > depth['RB']
    assert depth['RB'] == 0.0  # Only 1 player = no depth


def test_calculate_recommendation_score(session):
    """Test overall recommendation score calculation."""
    engine = TradeEngine(session, "test_trade_run")

    score = engine._calculate_recommendation_score(
        fairness=0.8,
        need=0.7,
        depth=0.6,
        value_given=15.0,
        value_received=18.0
    )

    assert 0.0 <= score <= 1.0


def test_generate_trade_rationale(session):
    """Test trade rationale generation."""
    engine = TradeEngine(session, "test_trade_run")

    rationale = engine._generate_trade_rationale(
        gives=[1, 2], gets=[5, 6],
        projections={1: 15.0, 2: 12.0, 5: 18.0, 6: 10.0},
        fairness=0.8, need=0.7, depth=0.6
    )

    assert len(rationale) > 0
    assert any("fantasy points" in r.lower() for r in rationale)


def test_identify_trade_risks(session):
    """Test trade risk identification."""
    engine = TradeEngine(session, "test_trade_run")

    risks = engine._identify_trade_risks([1, 2], [5, 6], 2025, 5)

    assert isinstance(risks, list)
    assert len(risks) <= 3  # Should limit to top 3 risks


def test_calculate_confidence(session):
    """Test confidence calculation."""
    engine = TradeEngine(session, "test_trade_run")

    # Simple trade
    simple_confidence = engine._calculate_confidence([1, 2], 2025, 5)
    assert 0.5 <= simple_confidence <= 1.0

    # Complex trade
    complex_confidence = engine._calculate_confidence([1, 2, 3, 4, 5, 6], 2025, 5)
    assert complex_confidence <= simple_confidence

    # Late season trade
    late_confidence = engine._calculate_confidence([1, 2], 2025, 15)
    assert late_confidence <= simple_confidence


def test_analyze_trade(session):
    """Test full trade analysis."""
    engine = TradeEngine(session, "test_trade_run")

    analysis = engine.analyze_trade(
        league_id=1,
        team1_id=1,
        team2_id=2,
        team1_gives=[1, 2],
        team1_gets=[5, 6],
        season=2025,
        current_week=5
    )

    assert isinstance(analysis, TradeAnalysis)
    assert analysis.team1_id == 1
    assert analysis.team2_id == 2
    assert analysis.team1_gives == [1, 2]
    assert analysis.team1_gets == [5, 6]

    assert 0.0 <= analysis.fairness_score <= 1.0
    assert 0.0 <= analysis.team1_need_score <= 1.0
    assert 0.0 <= analysis.team1_depth_score <= 1.0
    assert 0.0 <= analysis.recommendation_score <= 1.0
    assert 0.0 <= analysis.confidence <= 1.0

    assert len(analysis.rationale) > 0
    assert isinstance(analysis.risk_factors, list)


def test_find_trade_opportunities(session):
    """Test finding trade opportunities for a team."""
    engine = TradeEngine(session, "test_trade_run")

    opportunities = engine.find_trade_opportunities(
        league_id=1,
        team_id=1,
        season=2025,
        current_week=5,
        max_suggestions=3
    )

    assert isinstance(opportunities, list)
    assert len(opportunities) <= 3
    assert all(isinstance(opp, TradeAnalysis) for opp in opportunities)

    # Should be sorted by recommendation score
    if len(opportunities) > 1:
        scores = [opp.recommendation_score for opp in opportunities]
        assert scores == sorted(scores, reverse=True)


def test_get_other_teams(session):
    """Test getting other teams in league."""
    engine = TradeEngine(session, "test_trade_run")

    other_teams = engine._get_other_teams(1, 5)

    assert 5 not in other_teams  # Excluded team should not be in list
    assert len(other_teams) == 11  # Should be 11 other teams (12 total - 1 excluded)


def test_identify_top_needs(session):
    """Test identifying team's top needs."""
    engine = TradeEngine(session, "test_trade_run")
    roster = engine._get_team_roster(1, 1, 2025, 5)

    top_needs = engine._identify_top_needs(roster)

    assert isinstance(top_needs, list)
    assert len(top_needs) <= 3
    assert all(need in ['QB', 'RB', 'WR', 'TE', 'K', 'DEF'] for need in top_needs)


def test_quick_trade_analysis(session):
    """Test quick trade analysis function."""
    analysis = quick_trade_analysis(
        session=session,
        league_id=1,
        team1_id=1,
        team2_id=2,
        team1_gives=[1],
        team1_gets=[5]
    )

    assert isinstance(analysis, TradeAnalysis)
    assert analysis.team1_id == 1
    assert analysis.team2_id == 2


def test_trade_analysis_edge_cases(session):
    """Test edge cases in trade analysis."""
    engine = TradeEngine(session, "test_trade_run")

    # Empty trade (should work but have zero values)
    empty_analysis = engine.analyze_trade(1, 1, 2, [], [], 2025, 5)
    assert empty_analysis.team1_value_given == 0.0
    assert empty_analysis.team1_value_received == 0.0
    assert empty_analysis.fairness_score == 1.0  # No value = perfectly fair

    # Non-existent league
    with pytest.raises(ValueError):
        engine.analyze_trade(999, 1, 2, [1], [2], 2025, 5)


def test_team_roster_positions(session):
    """Test that team rosters have expected positions."""
    engine = TradeEngine(session, "test_trade_run")
    roster = engine._get_team_roster(1, 1, 2025, 5)

    expected_positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
    assert all(pos in roster.players_by_position for pos in expected_positions)
    assert all(pos in roster.positional_needs for pos in expected_positions)
    assert all(pos in roster.positional_depth for pos in expected_positions)


def test_mock_projection_scaling(session):
    """Test that mock projections scale appropriately by position and player index."""
    engine = TradeEngine(session, "test_trade_run")

    qb_starter = engine._get_mock_projection('QB', 2)  # Better player
    qb_backup = engine._get_mock_projection('QB', 0)   # Worse player

    assert qb_starter > qb_backup

    rb_projection = engine._get_mock_projection('RB', 1)
    te_projection = engine._get_mock_projection('TE', 1)

    assert rb_projection > te_projection  # RBs typically score more than TEs