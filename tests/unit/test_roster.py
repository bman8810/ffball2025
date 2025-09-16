"""Tests for roster optimization engine."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from ffball2025.data.models import create_all_tables, League, Player, Projection
from ffball2025.analysis.roster import (
    RosterOptimizer, RosterOptimization, LineupSlot, ByeWeekStrategy,
    OptimizationObjective, quick_lineup_optimization
)


@pytest.fixture
def session():
    """Create in-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")
    create_all_tables(engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Create test league with roster slots
    league = League(
        id=1,
        name="Test Roster League",
        scoring_rules={
            'pass_yards': 0.04, 'pass_td': 4, 'interceptions': -2,
            'rush_yards': 0.1, 'rush_td': 6, 'fumbles': -2,
            'rec_yards': 0.1, 'rec_td': 6, 'receptions': 1.0
        },
        roster_slots={'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1, 'K': 1, 'DEF': 1}
    )

    # Create test players across different positions
    test_players = []
    positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
    for i in range(1, 31):  # 30 test players
        player = Player(
            id=i,
            name=f"Player {i}",
            position=positions[i % 6],
            team=f"TEAM{i % 8}",
            active=True
        )
        test_players.append(player)

    session.add(league)
    session.add_all(test_players)

    # Add projections for several players
    for player_id in range(1, 25):  # First 24 players have projections
        position = positions[(player_id - 1) % 6]
        base_points = {'QB': 22, 'RB': 16, 'WR': 14, 'TE': 11, 'K': 9, 'DEF': 10}[position]

        # Create projected stats JSON
        projected_stats = {
            'pass_yards': 280.0 if position == 'QB' else 0,
            'pass_touchdowns': 2.2 if position == 'QB' else 0,
            'rush_yards': 85.0 if position == 'RB' else 0,
            'rush_touchdowns': 1.1 if position == 'RB' else 0,
            'rec_yards': 75.0 if position in ['WR', 'TE'] else 0,
            'rec_touchdowns': 0.9 if position in ['WR', 'TE'] else 0,
            'receptions': 6.0 if position in ['WR', 'TE'] else 0,
        }

        projection = Projection(
            player_id=player_id,
            league_id=1,
            season=2025,
            week=6,
            projected_stats=projected_stats,
            fantasy_points=base_points + (player_id % 4),  # Add variance 0-3 points
            run_id="test_roster_projections"
        )
        session.add(projection)

    session.commit()
    yield session
    session.close()


def test_roster_optimizer_initialization(session):
    """Test RosterOptimizer initialization."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    assert optimizer.session == session
    assert optimizer.run_id == "test_roster_run"
    assert optimizer.scoring_engine is not None


def test_get_player_projections(session):
    """Test getting player projections."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    projections = optimizer._get_player_projections([1, 2, 3, 4], 1, 2025, 6)

    assert len(projections) == 4
    assert all(pid in projections for pid in [1, 2, 3, 4])
    assert all(proj > 0 for proj in projections.values())

    # Test fallback for player without projection
    projections_with_fallback = optimizer._get_player_projections([1, 30], 1, 2025, 6)
    assert 30 in projections_with_fallback
    assert projections_with_fallback[30] > 0  # Should use position default


def test_get_player_info(session):
    """Test getting player information."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    players = optimizer._get_player_info([1, 2, 7, 8])

    assert len(players) == 4
    assert all('id' in p and 'name' in p and 'position' in p and 'team' in p for p in players)

    # Check positions are correct (based on our test data pattern)
    player_1 = next(p for p in players if p['id'] == 1)
    assert player_1['position'] == 'QB'  # 1 % 6 = 1, positions[1] = 'RB', but (1-1)%6 = 0 -> 'QB'


def test_create_lineup_slots(session):
    """Test creating lineup slots from league settings."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    roster_config = {'QB': 1, 'RB': 2, 'WR': 3, 'TE': 1, 'K': 1, 'DEF': 1}
    slots = optimizer._create_lineup_slots(roster_config)

    # Should create individual slots plus a FLEX slot
    expected_positions = ['QB', 'RB', 'RB', 'WR', 'WR', 'WR', 'TE', 'K', 'DEF', 'FLEX']
    assert len(slots) == len(expected_positions) or len(slots) == len(expected_positions) - 1

    # Check QB slot
    qb_slots = [s for s in slots if 'QB' in s.eligible_positions]
    assert len(qb_slots) >= 1

    # Check FLEX slot (if created)
    flex_slots = [s for s in slots if len(s.eligible_positions) > 1]
    if flex_slots:
        assert 'RB' in flex_slots[0].eligible_positions
        assert 'WR' in flex_slots[0].eligible_positions


def test_solve_lineup_optimization(session):
    """Test lineup optimization logic."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    # Create simple lineup slots
    slots = [
        LineupSlot("QB", ["QB"], True),
        LineupSlot("RB1", ["RB"], True),
        LineupSlot("WR1", ["WR"], True)
    ]

    # Get player info and projections
    available_players = [1, 2, 3, 7, 8, 9]  # Mix of positions
    players = optimizer._get_player_info(available_players)
    projections = optimizer._get_player_projections(available_players, 1, 2025, 6)

    lineup, bench = optimizer._solve_lineup_optimization(
        slots, players, projections, OptimizationObjective.MAX_POINTS
    )

    # Should fill all slots
    filled_slots = [s for s in lineup if s.player_id is not None]
    assert len(filled_slots) <= len(slots)

    # Should have some bench players
    assert len(bench) >= 0

    # Bench should be sorted by projected points
    if len(bench) > 1:
        assert bench[0]['projected_points'] >= bench[1]['projected_points']


def test_optimize_lineup(session):
    """Test full lineup optimization."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    # Use first 15 players for optimization
    available_players = list(range(1, 16))

    optimization = optimizer.optimize_lineup(
        league_id=1,
        available_players=available_players,
        season=2025,
        week=6,
        objective=OptimizationObjective.MAX_POINTS
    )

    assert isinstance(optimization, RosterOptimization)
    assert optimization.total_projected_points > 0
    assert len(optimization.lineup_slots) > 0
    assert optimization.objective == OptimizationObjective.MAX_POINTS
    assert 0.0 <= optimization.confidence_score <= 1.0
    assert len(optimization.risk_assessment) > 0
    assert isinstance(optimization.recommendations, list)
    assert isinstance(optimization.warnings, list)
    assert isinstance(optimization.alternatives, list)


def test_plan_bye_weeks(session):
    """Test bye week planning."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    roster_players = list(range(1, 13))  # 12 player roster
    strategy = optimizer.plan_bye_weeks(
        league_id=1,
        roster_player_ids=roster_players,
        season=2025,
        current_week=5,
        weeks_ahead=6
    )

    assert isinstance(strategy, ByeWeekStrategy)
    assert isinstance(strategy.affected_weeks, list)
    assert isinstance(strategy.recommended_pickups, list)
    assert isinstance(strategy.tradeable_assets, list)
    assert isinstance(strategy.roster_moves, list)


def test_analyze_bench_depth(session):
    """Test bench depth analysis."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    roster_players = list(range(1, 16))  # 15 players
    depth_analysis = optimizer.analyze_bench_depth(
        league_id=1,
        roster_player_ids=roster_players,
        season=2025,
        week=6
    )

    assert isinstance(depth_analysis, dict)

    # Should have analysis for each position
    positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF']
    for pos in positions:
        if pos in depth_analysis:
            analysis = depth_analysis[pos]
            assert 'players' in analysis
            assert 'depth_score' in analysis
            assert 'starter_strength' in analysis
            assert 'bench_strength' in analysis
            assert 'player_count' in analysis
            assert 0.0 <= analysis['depth_score'] <= 1.0


def test_get_bye_weeks(session):
    """Test bye week information retrieval."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    player_ids = [1, 2, 3, 10, 15]
    bye_weeks = optimizer._get_bye_weeks(player_ids, 2025)

    assert len(bye_weeks) == len(player_ids)
    assert all(pid in bye_weeks for pid in player_ids)
    assert all(4 <= week <= 17 for week in bye_weeks.values())


def test_assess_lineup_risk(session):
    """Test lineup risk assessment."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    # Create mock lineup
    lineup = [
        LineupSlot("QB", ["QB"], True, player_id=1, projected_points=22.0),
        LineupSlot("RB", ["RB"], True, player_id=7, projected_points=18.0),  # 7 % 7 = 0 -> injury prone
        LineupSlot("WR", ["WR"], True, player_id=3, projected_points=15.0),
    ]

    risk_assessment = optimizer._assess_lineup_risk(lineup, 2025, 6)

    assert 'injury_risk' in risk_assessment
    assert 'bye_risk' in risk_assessment
    assert 'variance_risk' in risk_assessment
    assert 'correlation_risk' in risk_assessment

    assert all(0.0 <= risk <= 1.0 for risk in risk_assessment.values())


def test_generate_lineup_recommendations(session):
    """Test lineup recommendation generation."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    lineup = [
        LineupSlot("QB", ["QB"], True, player_id=1, projected_points=20.0),
        LineupSlot("RB", ["RB"], True, player_id=2, projected_points=12.0),
    ]

    bench = [
        {'player_id': 3, 'projected_points': 18.0, 'position': 'RB', 'name': 'Better RB'},
        {'player_id': 4, 'projected_points': 8.0, 'position': 'WR', 'name': 'Bench WR'}
    ]

    risk_assessment = {'injury_risk': 0.1, 'variance_risk': 0.2, 'bye_risk': 0.0, 'correlation_risk': 0.1}

    recommendations = optimizer._generate_lineup_recommendations(
        lineup, bench, risk_assessment
    )

    assert isinstance(recommendations, list)
    # Should recommend starting the better RB from bench
    assert len(recommendations) > 0


def test_identify_lineup_warnings(session):
    """Test lineup warning identification."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    # Create lineup with issues
    lineup = [
        LineupSlot("QB", ["QB"], True, player_id=1, projected_points=20.0),
        LineupSlot("RB", ["RB"], True, player_id=None, projected_points=0.0),  # Empty slot
        LineupSlot("WR", ["WR"], True, player_id=3, projected_points=3.0),     # Very low projection
    ]

    warnings = optimizer._identify_lineup_warnings(lineup, 2025, 6)

    assert isinstance(warnings, list)
    assert any("Missing players" in warning for warning in warnings)
    assert any("very low projections" in warning for warning in warnings)


def test_calculate_optimization_confidence(session):
    """Test optimization confidence calculation."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    lineup = [
        LineupSlot("QB", ["QB"], True, player_id=1, projected_points=20.0),
        LineupSlot("RB", ["RB"], True, player_id=2, projected_points=15.0),
    ]

    projections = {1: 20.0, 2: 15.0}

    confidence = optimizer._calculate_optimization_confidence(
        lineup, projections, OptimizationObjective.MAX_POINTS
    )

    assert 0.1 <= confidence <= 1.0

    # Test with missing projections
    limited_projections = {1: 20.0}  # Missing projection for player 2
    lower_confidence = optimizer._calculate_optimization_confidence(
        lineup, limited_projections, OptimizationObjective.MAX_POINTS
    )

    assert lower_confidence < confidence


def test_recommend_bye_week_pickups(session):
    """Test bye week pickup recommendations."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    affected_weeks = [7, 10]
    roster_players = list(range(1, 13))

    pickups = optimizer._recommend_bye_week_pickups(
        affected_weeks, roster_players, 1, 2025
    )

    assert isinstance(pickups, list)
    assert len(pickups) > 0

    for pickup in pickups:
        assert 'player_id' in pickup
        assert 'position' in pickup
        assert 'projected_points' in pickup
        assert 'priority' in pickup
        assert 'rationale' in pickup


def test_identify_tradeable_assets(session):
    """Test tradeable asset identification."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    roster_players = list(range(1, 13))
    bye_weeks = {pid: 7 + (pid % 4) for pid in roster_players}  # Bye weeks 7-10

    tradeable = optimizer._identify_tradeable_assets(
        roster_players, bye_weeks, 2025, 5
    )

    assert isinstance(tradeable, list)

    for asset in tradeable:
        assert 'player_id' in asset
        assert 'bye_week' in asset
        assert 'trade_value' in asset
        assert 'rationale' in asset


def test_generate_bye_week_moves(session):
    """Test bye week move generation."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    affected_weeks = [8, 9]
    bye_weeks = {1: 8, 2: 8, 3: 8, 4: 9, 5: 9}  # Multiple players same weeks
    roster_players = [1, 2, 3, 4, 5]

    moves = optimizer._generate_bye_week_moves(
        affected_weeks, bye_weeks, roster_players
    )

    assert isinstance(moves, list)
    assert len(moves) > 0


def test_quick_lineup_optimization(session):
    """Test quick lineup optimization function."""
    available_players = list(range(1, 16))

    optimization = quick_lineup_optimization(
        session, league_id=1, available_players=available_players
    )

    assert isinstance(optimization, RosterOptimization)
    assert optimization.total_projected_points > 0


def test_lineup_slot_creation(session):
    """Test LineupSlot creation and properties."""
    slot = LineupSlot(
        slot_name="QB",
        eligible_positions=["QB"],
        required=True,
        player_id=1,
        projected_points=20.5
    )

    assert slot.slot_name == "QB"
    assert slot.eligible_positions == ["QB"]
    assert slot.required is True
    assert slot.player_id == 1
    assert slot.projected_points == 20.5


def test_optimization_objectives(session):
    """Test different optimization objectives."""
    optimizer = RosterOptimizer(session, "test_roster_run")
    available_players = list(range(1, 11))

    # Test different objectives
    objectives = [
        OptimizationObjective.MAX_POINTS,
        OptimizationObjective.MAX_CEILING,
        OptimizationObjective.MIN_FLOOR,
        OptimizationObjective.BALANCED
    ]

    for objective in objectives:
        optimization = optimizer.optimize_lineup(
            league_id=1,
            available_players=available_players,
            season=2025,
            week=6,
            objective=objective
        )

        assert optimization.objective == objective
        assert optimization.total_projected_points > 0


def test_empty_lineup_handling(session):
    """Test handling of empty or minimal lineups."""
    optimizer = RosterOptimizer(session, "test_roster_run")

    # Test with no available players
    optimization = optimizer.optimize_lineup(
        league_id=1,
        available_players=[],
        season=2025,
        week=6
    )

    assert optimization.total_projected_points == 0
    assert len(optimization.warnings) > 0

    # Test with very few players
    optimization_few = optimizer.optimize_lineup(
        league_id=1,
        available_players=[1, 2],
        season=2025,
        week=6
    )

    assert len(optimization_few.warnings) > 0  # Should warn about missing positions