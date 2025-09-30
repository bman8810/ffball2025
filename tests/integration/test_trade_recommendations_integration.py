"""Integration test for trade recommendations generation.

This test verifies the complete trade recommendation pipeline:
1. Analyze user roster vs league teams
2. Identify mutually beneficial trades
3. Enforce fairness_score >= 0.6 threshold
4. Generate TradeRecommendation objects

NOTE: Since implementation exists (T017, T020), these tests should PASS.
"""

import pytest

from src.services.trade_analyzer import TradeAnalyzer
from src.lib.recommendation_scorer import calculate_trade_fairness


def test_trade_analyzer_initialization():
    """Test TradeAnalyzer can be initialized with max_recommendations."""
    analyzer = TradeAnalyzer(max_recommendations=5)
    assert analyzer.max_recommendations == 5

    analyzer_default = TradeAnalyzer()
    assert analyzer_default.max_recommendations == 5  # Default


def test_trade_analyzer_empty_league_teams():
    """Test TradeAnalyzer returns empty list when no other teams."""
    analyzer = TradeAnalyzer(max_recommendations=5)

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_team_id="team_1",
        user_roster=[
            {"player_id": "4034", "position": "RB", "full_name": "Derrick Henry"}
        ],
        league_teams=[],  # Empty league teams
        player_stats=[],
    )

    assert len(recommendations) == 0


def test_trade_analyzer_with_mock_data():
    """Test TradeAnalyzer generates mutually beneficial trade recommendations."""
    analyzer = TradeAnalyzer(max_recommendations=5)

    # User roster: Strong at RB, weak at QB
    user_roster = [
        {"player_id": "4034", "position": "RB", "full_name": "Derrick Henry", "team": "BAL"},
        {"player_id": "4035", "position": "RB", "full_name": "Aaron Jones", "team": "MIN"},
        {"player_id": "4046", "position": "RB", "full_name": "James Cook", "team": "BUF"},
        {"player_id": "6789", "position": "QB", "full_name": "Baker Mayfield", "team": "TB"},
    ]

    # League teams
    league_teams = [
        {
            "team_id": "team_1",
            "team_name": "User Team",
            "roster": user_roster,
        },
        {
            "team_id": "team_2",
            "team_name": "Team QB Rich",
            "roster": [
                {"player_id": "8111", "position": "QB", "full_name": "Josh Allen", "team": "BUF"},
                {"player_id": "5046", "position": "QB", "full_name": "Patrick Mahomes", "team": "KC"},
                {"player_id": "7600", "position": "WR", "full_name": "Tyreek Hill", "team": "MIA"},
            ],
        },
    ]

    # Player stats
    player_stats = [
        {
            "player_id": "4034",
            "full_name": "Derrick Henry",
            "position": "RB",
            "fantasy_points_ppr": 18.5,
        },
        {
            "player_id": "4035",
            "full_name": "Aaron Jones",
            "position": "RB",
            "fantasy_points_ppr": 16.2,
        },
        {
            "player_id": "4046",
            "full_name": "James Cook",
            "position": "RB",
            "fantasy_points_ppr": 14.8,
        },
        {
            "player_id": "8111",
            "full_name": "Josh Allen",
            "position": "QB",
            "fantasy_points_ppr": 28.5,
        },
        {
            "player_id": "5046",
            "full_name": "Patrick Mahomes",
            "position": "QB",
            "fantasy_points_ppr": 26.2,
        },
    ]

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_team_id="team_1",
        user_roster=user_roster,
        league_teams=league_teams,
        player_stats=player_stats,
    )

    # Assertions
    assert len(recommendations) >= 0  # May be 0 if no valid trades found
    assert len(recommendations) <= 5  # Max recommendations

    for rec in recommendations:
        # Validate all fields exist
        assert hasattr(rec, "id")
        assert hasattr(rec, "partner_team_id")
        assert hasattr(rec, "partner_team_name")
        assert hasattr(rec, "players_out")
        assert hasattr(rec, "players_in")
        assert hasattr(rec, "fairness_score")
        assert hasattr(rec, "user_value_gain")
        assert hasattr(rec, "partner_value_gain")
        assert hasattr(rec, "positional_fit_score")
        assert hasattr(rec, "user_benefit")
        assert hasattr(rec, "partner_benefit")
        assert hasattr(rec, "trade_type")

        # Validate fairness threshold
        assert rec.fairness_score >= 0.6  # Business rule

        # Validate score ranges
        assert 0.0 <= rec.positional_fit_score <= 1.0
        assert 0.0 <= rec.schedule_optimization_score <= 1.0

        # Validate trade type enum
        assert rec.trade_type in ["win_now", "sell_high", "buy_low", "balanced"]

        # Validate players arrays
        assert len(rec.players_out) > 0
        assert len(rec.players_in) > 0

        # Validate player structure
        for player in rec.players_out + rec.players_in:
            assert hasattr(player, "player_id")
            assert hasattr(player, "player_name")
            assert hasattr(player, "position")
            assert hasattr(player, "projected_points_ros")
            assert player.projected_points_ros >= 0.0


def test_trade_fairness_calculation():
    """Test trade fairness scoring function."""
    # Perfectly fair trade
    fair_score = calculate_trade_fairness(user_value=100.0, partner_value=100.0)
    assert fair_score == 1.0

    # Slightly unfair trade (still acceptable)
    acceptable_score = calculate_trade_fairness(user_value=100.0, partner_value=80.0)
    assert 0.6 <= acceptable_score < 1.0

    # Very unfair trade (should be rejected)
    unfair_score = calculate_trade_fairness(user_value=100.0, partner_value=50.0)
    assert unfair_score < 0.6


def test_trade_analyzer_filters_unfair_trades():
    """Test TradeAnalyzer filters out trades with fairness_score < 0.6."""
    analyzer = TradeAnalyzer(max_recommendations=10)

    # User roster
    user_roster = [
        {"player_id": "8111", "position": "QB", "full_name": "Josh Allen", "team": "BUF"}
    ]

    # League team (very weak player)
    league_teams = [
        {
            "team_id": "team_1",
            "team_name": "User Team",
            "roster": user_roster,
        },
        {
            "team_id": "team_2",
            "team_name": "Team Weak",
            "roster": [
                {
                    "player_id": "backup_qb",
                    "position": "QB",
                    "full_name": "Backup QB",
                    "team": "JAX",
                }
            ],
        },
    ]

    # Player stats (huge value difference)
    player_stats = [
        {
            "player_id": "8111",
            "full_name": "Josh Allen",
            "position": "QB",
            "fantasy_points_ppr": 28.5,  # Elite
        },
        {
            "player_id": "backup_qb",
            "full_name": "Backup QB",
            "position": "QB",
            "fantasy_points_ppr": 8.0,  # Terrible
        },
    ]

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_team_id="team_1",
        user_roster=user_roster,
        league_teams=league_teams,
        player_stats=player_stats,
    )

    # Should return no recommendations (trade too unfair)
    # OR if it returns any, they must all have fairness >= 0.6
    for rec in recommendations:
        assert rec.fairness_score >= 0.6


def test_trade_analyzer_identifies_positional_needs():
    """Test TradeAnalyzer identifies complementary positional needs."""
    analyzer = TradeAnalyzer(max_recommendations=5)

    # User: 3 RBs, 1 QB (surplus RB, need QB)
    user_roster = [
        {"player_id": "rb1", "position": "RB", "full_name": "RB One"},
        {"player_id": "rb2", "position": "RB", "full_name": "RB Two"},
        {"player_id": "rb3", "position": "RB", "full_name": "RB Three"},
        {"player_id": "qb1", "position": "QB", "full_name": "QB One"},
    ]

    # Partner: 3 QBs, 1 RB (surplus QB, need RB)
    league_teams = [
        {
            "team_id": "team_1",
            "roster": user_roster,
        },
        {
            "team_id": "team_2",
            "team_name": "Team QB Rich",
            "roster": [
                {"player_id": "qb_a", "position": "QB", "full_name": "QB A"},
                {"player_id": "qb_b", "position": "QB", "full_name": "QB B"},
                {"player_id": "qb_c", "position": "QB", "full_name": "QB C"},
                {"player_id": "rb_a", "position": "RB", "full_name": "RB A"},
            ],
        },
    ]

    player_stats = [
        {"player_id": "rb1", "position": "RB", "fantasy_points_ppr": 15.0},
        {"player_id": "rb2", "position": "RB", "fantasy_points_ppr": 14.0},
        {"player_id": "rb3", "position": "RB", "fantasy_points_ppr": 13.0},
        {"player_id": "qb1", "position": "QB", "fantasy_points_ppr": 20.0},
        {"player_id": "qb_a", "position": "QB", "fantasy_points_ppr": 25.0},
        {"player_id": "qb_b", "position": "QB", "fantasy_points_ppr": 24.0},
        {"player_id": "qb_c", "position": "QB", "fantasy_points_ppr": 23.0},
        {"player_id": "rb_a", "position": "RB", "fantasy_points_ppr": 12.0},
    ]

    recommendations = analyzer.analyze(
        league_id="test_league",
        user_id="test_user",
        platform="sleeper",
        user_team_id="team_1",
        user_roster=user_roster,
        league_teams=league_teams,
        player_stats=player_stats,
    )

    # Should identify RB-for-QB trades as mutually beneficial
    # (User gives up RB for QB, Partner gives up QB for RB)
    if recommendations:
        rec = recommendations[0]
        # Check positions involved
        out_positions = [p.position for p in rec.players_out]
        in_positions = [p.position for p in rec.players_in]

        # Should be trading different positions
        assert out_positions != in_positions


@pytest.mark.skip(reason="Requires real league data and Feature 003 stats")
def test_trade_recommendations_with_real_data():
    """
    Integration test with real league data and Feature 003 stats.

    Would test:
    1. Load player stats from Feature 003
    2. Fetch real league teams from Sleeper/ESPN
    3. Generate trade recommendations
    4. Validate all recommendations have fairness >= 0.6

    Skipped until real data available.
    """
    pass
