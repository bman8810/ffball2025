"""Integration test for schedule analysis with defensive rankings."""

import pytest
from src.services.schedule_analyzer import ScheduleAnalyzer
from src.models.defensive_ranking import DefensiveRanking
from src.models.schedule import Schedule, ScheduleMatchup


class TestScheduleAnalysisIntegration:
    """Integration tests for end-to-end schedule analysis."""

    @pytest.fixture
    def analyzer(self):
        """Fixture providing ScheduleAnalyzer instance."""
        return ScheduleAnalyzer()

    @pytest.fixture
    def sample_defensive_rankings(self):
        """Fixture providing sample defensive rankings for testing."""
        rankings = []
        teams = ["SF", "BUF", "DAL", "KC", "PHI"]

        for position in ["QB", "RB", "WR", "TE"]:
            for rank, team in enumerate(teams, start=1):
                # Determine matchup label based on rank
                if rank <= 9:
                    label = "Tough"
                elif rank <= 19:
                    label = "Average"
                else:
                    label = "Favorable"

                rankings.append(
                    DefensiveRanking(
                        defense_team=team,
                        position=position,
                        season=2025,
                        week_end=4,
                        rank=rank,
                        points_allowed_avg=10.0 + (rank * 2),  # Tougher defenses allow fewer points
                        games_analyzed=4,
                        matchup_label=label
                    )
                )

        return rankings

    def test_get_defensive_rankings_with_data(self, analyzer):
        """
        Test defensive ranking calculation with data.

        Scenario: Calculate rankings for 2025 Week 4
        Expected: 128 rankings (32 teams × 4 positions)
        """
        rankings = analyzer.get_defensive_rankings(
            season=2025,
            week_end=4,
            stats_data=None  # Uses estimated rankings
        )

        assert len(rankings) == 128, f"Expected 128 rankings, got {len(rankings)}"

        # Verify each position has 32 teams
        positions = ["QB", "RB", "WR", "TE"]
        for position in positions:
            position_rankings = [r for r in rankings if r.position == position]
            assert len(position_rankings) == 32, f"{position} should have 32 rankings"

    def test_defensive_rankings_structure(self, analyzer):
        """
        Test defensive ranking structure and validation.

        Scenario: Rankings have proper rank order and matchup labels
        Expected: Ranks 1-32, labels match rank ranges
        """
        rankings = analyzer.get_defensive_rankings(
            season=2025,
            week_end=4,
            stats_data=None
        )

        # Check QB rankings
        qb_rankings = [r for r in rankings if r.position == "QB"]
        qb_rankings_sorted = sorted(qb_rankings, key=lambda x: x.rank)

        # Verify rank sequence
        ranks = [r.rank for r in qb_rankings_sorted]
        assert ranks == list(range(1, 33)), "Ranks should be 1-32"

        # Verify matchup labels
        assert qb_rankings_sorted[0].matchup_label == "Tough"  # Rank 1
        assert qb_rankings_sorted[8].matchup_label == "Tough"  # Rank 9
        assert qb_rankings_sorted[9].matchup_label == "Average"  # Rank 10
        assert qb_rankings_sorted[18].matchup_label == "Average"  # Rank 19
        assert qb_rankings_sorted[19].matchup_label == "Favorable"  # Rank 20

    def test_calculate_matchup_favorability(self, analyzer):
        """
        Test matchup favorability score calculation.

        Scenarios: Toughest defense (rank 1), easiest defense (rank 32), middle (rank 16)
        Expected: Linear scale from 0 to 100
        """
        # Rank 1 (toughest) = 0 favorability
        assert analyzer.calculate_matchup_favorability(1) == 0.0

        # Rank 32 (easiest) = 100 favorability
        assert analyzer.calculate_matchup_favorability(32) == 100.0

        # Rank 16 (middle) = ~48.4 favorability
        mid_score = analyzer.calculate_matchup_favorability(16)
        assert 48.0 < mid_score < 49.0, f"Mid-range score should be ~48, got {mid_score}"

    def test_get_player_schedule_with_rankings(self, analyzer, sample_defensive_rankings):
        """
        Test player schedule generation with defensive rankings.

        Scenario: Get 4-week schedule for DAL player (position: WR)
        Expected: Schedule with matchups and defensive rankings
        """
        schedule = analyzer.get_player_schedule(
            player_team="DAL",
            current_week=4,
            season=2025,
            weeks_ahead=4,
            defensive_rankings=sample_defensive_rankings,
            position="WR"
        )

        assert isinstance(schedule, Schedule)
        assert schedule.player_team == "DAL"
        assert schedule.position == "WR"
        assert len(schedule.matchups) <= 4, "Should have up to 4 matchups"

        # Check matchups have defensive rankings
        for matchup in schedule.matchups:
            if not matchup.is_bye_week:
                assert matchup.opponent_team is not None
                # Rankings should be from sample data (1-5 range)
                if matchup.defensive_ranking:
                    assert 1 <= matchup.defensive_ranking <= 5

    def test_get_player_schedule_bye_week(self, analyzer):
        """
        Test schedule with bye week detection.

        Scenario: Week 9 is simulated as bye week in _get_opponent
        Expected: Matchup with is_bye_week=True, null opponent
        """
        schedule = analyzer.get_player_schedule(
            player_team="SF",
            current_week=8,
            season=2025,
            weeks_ahead=1,  # Week 9 (bye week by placeholder logic)
            position="RB"
        )

        assert len(schedule.matchups) == 1
        bye_matchup = schedule.matchups[0]

        # Week 9 should be bye (week % 9 == 0 in placeholder logic)
        assert bye_matchup.week == 9
        assert bye_matchup.is_bye_week is True
        assert bye_matchup.opponent_team is None
        assert bye_matchup.defensive_ranking is None

    def test_calculate_schedule_strength_favorable(self, analyzer):
        """
        Test schedule strength calculation with favorable matchups.

        Scenario: Matchups against ranks 25, 28, 30 (all easy)
        Expected: High schedule strength score (>75)
        """
        matchups = [
            ScheduleMatchup(
                week=5,
                opponent_team="ATL",
                is_bye_week=False,
                defensive_ranking=25,
                matchup_label="Favorable",
                is_estimated=False
            ),
            ScheduleMatchup(
                week=6,
                opponent_team="CAR",
                is_bye_week=False,
                defensive_ranking=28,
                matchup_label="Favorable",
                is_estimated=False
            ),
            ScheduleMatchup(
                week=7,
                opponent_team="NYG",
                is_bye_week=False,
                defensive_ranking=30,
                matchup_label="Favorable",
                is_estimated=False
            ),
        ]

        strength = analyzer.calculate_schedule_strength(matchups)

        # Rank 25: (25-1)/31*100 = 77.4
        # Rank 28: (28-1)/31*100 = 87.1
        # Rank 30: (30-1)/31*100 = 93.5
        # Average: ~86
        assert strength > 75, f"Favorable schedule should score >75, got {strength}"

    def test_calculate_schedule_strength_tough(self, analyzer):
        """
        Test schedule strength calculation with tough matchups.

        Scenario: Matchups against ranks 2, 5, 7 (all tough)
        Expected: Low schedule strength score (<20)
        """
        matchups = [
            ScheduleMatchup(
                week=5,
                opponent_team="SF",
                is_bye_week=False,
                defensive_ranking=2,
                matchup_label="Tough",
                is_estimated=False
            ),
            ScheduleMatchup(
                week=6,
                opponent_team="BUF",
                is_bye_week=False,
                defensive_ranking=5,
                matchup_label="Tough",
                is_estimated=False
            ),
            ScheduleMatchup(
                week=7,
                opponent_team="DAL",
                is_bye_week=False,
                defensive_ranking=7,
                matchup_label="Tough",
                is_estimated=False
            ),
        ]

        strength = analyzer.calculate_schedule_strength(matchups)

        # Rank 2: (2-1)/31*100 = 3.2
        # Rank 5: (5-1)/31*100 = 12.9
        # Rank 7: (7-1)/31*100 = 19.4
        # Average: ~12
        assert strength < 20, f"Tough schedule should score <20, got {strength}"

    def test_calculate_schedule_strength_with_bye(self, analyzer):
        """
        Test schedule strength calculation excluding bye weeks.

        Scenario: 2 matchups + 1 bye week
        Expected: Bye week ignored, strength based on 2 games only
        """
        matchups = [
            ScheduleMatchup(
                week=5,
                opponent_team="KC",
                is_bye_week=False,
                defensive_ranking=15,
                matchup_label="Average",
                is_estimated=False
            ),
            ScheduleMatchup(
                week=6,
                opponent_team=None,
                is_bye_week=True,
                defensive_ranking=None,
                matchup_label=None,
                is_estimated=False
            ),
            ScheduleMatchup(
                week=7,
                opponent_team="MIA",
                is_bye_week=False,
                defensive_ranking=18,
                matchup_label="Average",
                is_estimated=False
            ),
        ]

        strength = analyzer.calculate_schedule_strength(matchups)

        # Rank 15: (15-1)/31*100 = 45.2
        # Rank 18: (18-1)/31*100 = 54.8
        # Average: ~50
        assert 45 < strength < 55, f"Average schedule should be ~50, got {strength}"

    def test_calculate_schedule_strength_no_data(self, analyzer):
        """
        Test schedule strength with no ranking data.

        Scenario: All matchups have null defensive_ranking
        Expected: Neutral score (50.0)
        """
        matchups = [
            ScheduleMatchup(
                week=5,
                opponent_team="KC",
                is_bye_week=False,
                defensive_ranking=None,
                matchup_label=None,
                is_estimated=True
            ),
        ]

        strength = analyzer.calculate_schedule_strength(matchups)

        assert strength == 50.0, "No data should return neutral 50.0"

    def test_matchup_label_logic(self, analyzer):
        """
        Test matchup label assignment logic.

        Scenarios: Ranks 1-9 (Tough), 10-19 (Average), 20-32 (Favorable)
        Expected: Correct labels for boundary cases
        """
        assert analyzer._get_matchup_label(1) == "Tough"
        assert analyzer._get_matchup_label(9) == "Tough"
        assert analyzer._get_matchup_label(10) == "Average"
        assert analyzer._get_matchup_label(19) == "Average"
        assert analyzer._get_matchup_label(20) == "Favorable"
        assert analyzer._get_matchup_label(32) == "Favorable"

    def test_get_player_schedule_end_of_season(self, analyzer):
        """
        Test schedule generation near end of season.

        Scenario: Current week 16, request 4 weeks ahead (goes past week 18)
        Expected: Only weeks 17-18 returned (stops at season end)
        """
        schedule = analyzer.get_player_schedule(
            player_team="PHI",
            current_week=16,
            season=2025,
            weeks_ahead=4,
            position="QB"
        )

        # Should only get weeks 17-18 (week 18 % 9 == 0, so it's a bye)
        assert len(schedule.matchups) == 2, f"Should get 2 matchups, got {len(schedule.matchups)}"

        # Verify weeks are 17 and 18
        weeks = [m.week for m in schedule.matchups]
        assert weeks == [17, 18], f"Expected weeks [17, 18], got {weeks}"

        # Week 18 should be a bye week (18 % 9 == 0)
        assert schedule.matchups[1].is_bye_week is True, "Week 18 should be bye week"
