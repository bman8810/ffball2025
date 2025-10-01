"""Scoring calculator for converting player stats to fantasy points."""

from typing import Dict, Literal


class ScoringCalculator:
    """
    Calculates fantasy points based on league-specific scoring rules.

    Supports PPR, Half-PPR, and Standard scoring formats.
    """

    def __init__(self, scoring_format: Literal["ppr", "half_ppr", "standard"] = "ppr"):
        """
        Initialize scoring calculator.

        Args:
            scoring_format: League scoring format (ppr/half_ppr/standard)
        """
        self.scoring_format = scoring_format
        self.scoring_rules = self._get_scoring_rules(scoring_format)

    def _get_scoring_rules(
        self, format: Literal["ppr", "half_ppr", "standard"]
    ) -> Dict[str, float]:
        """
        Get scoring rules for format.

        Returns dict of stat_key -> points_value.
        """
        # Base rules (standard scoring)
        rules = {
            # Passing
            "pass_yards": 0.04,  # 1 point per 25 yards
            "pass_td": 4.0,
            "pass_int": -2.0,
            "pass_2pt": 2.0,
            # Rushing
            "rush_yards": 0.1,  # 1 point per 10 yards
            "rush_td": 6.0,
            "rush_2pt": 2.0,
            # Receiving
            "rec_yards": 0.1,  # 1 point per 10 yards
            "rec_td": 6.0,
            "rec_2pt": 2.0,
            "receptions": 0.0,  # Varies by format
            # Fumbles
            "fumbles_lost": -2.0,
        }

        # Add reception points based on format
        if format == "ppr":
            rules["receptions"] = 1.0  # Full point per reception
        elif format == "half_ppr":
            rules["receptions"] = 0.5  # Half point per reception
        else:  # standard
            rules["receptions"] = 0.0  # No reception points

        return rules

    def calculate_points(self, player_stats: Dict[str, float]) -> float:
        """
        Calculate fantasy points for a player based on their stats.

        Args:
            player_stats: Dict of stat_key -> stat_value
                          (e.g., {"pass_yards": 300, "pass_td": 2})

        Returns:
            Total fantasy points
        """
        total_points = 0.0

        for stat_key, points_per in self.scoring_rules.items():
            stat_value = player_stats.get(stat_key, 0.0)
            total_points += stat_value * points_per

        return round(total_points, 2)

    def calculate_points_from_enhanced_stats(self, enhanced_stats: dict) -> float:
        """
        Calculate points from Feature 003 EnhancedPlayerStatistics format.

        Args:
            enhanced_stats: Dict from EnhancedPlayerStatistics model

        Returns:
            Total fantasy points
        """
        # Map Feature 003 field names to scoring calculator keys
        stats = {
            "pass_yards": enhanced_stats.get("passing_yards", 0.0),
            "pass_td": enhanced_stats.get("passing_tds", 0.0),
            "pass_int": enhanced_stats.get("passing_int", 0.0),
            "pass_2pt": enhanced_stats.get("passing_2pt_conversions", 0.0),
            "rush_yards": enhanced_stats.get("rushing_yards", 0.0),
            "rush_td": enhanced_stats.get("rushing_tds", 0.0),
            "rush_2pt": enhanced_stats.get("rushing_2pt_conversions", 0.0),
            "rec_yards": enhanced_stats.get("receiving_yards", 0.0),
            "rec_td": enhanced_stats.get("receiving_tds", 0.0),
            "rec_2pt": enhanced_stats.get("receiving_2pt_conversions", 0.0),
            "receptions": enhanced_stats.get("receptions", 0.0),
            "fumbles_lost": enhanced_stats.get("fumbles_lost", 0.0),
        }

        return self.calculate_points(stats)

    def convert_to_format(
        self, points: float, from_format: str, to_format: str
    ) -> float:
        """
        Convert fantasy points from one format to another.

        Useful for comparing players across different league formats.

        Args:
            points: Fantasy points in original format
            from_format: Original scoring format
            to_format: Target scoring format

        Returns:
            Converted fantasy points
        """
        if from_format == to_format:
            return points

        # Conversion is approximate - assumes typical reception rate
        # Average ~5-6 receptions per game for pass-catchers
        avg_receptions_per_game = 5.0

        if from_format == "ppr" and to_format == "standard":
            # Remove 1 point per reception
            return points - avg_receptions_per_game
        elif from_format == "ppr" and to_format == "half_ppr":
            # Remove 0.5 points per reception
            return points - (avg_receptions_per_game * 0.5)
        elif from_format == "standard" and to_format == "ppr":
            # Add 1 point per reception
            return points + avg_receptions_per_game
        elif from_format == "standard" and to_format == "half_ppr":
            # Add 0.5 points per reception
            return points + (avg_receptions_per_game * 0.5)
        elif from_format == "half_ppr" and to_format == "ppr":
            # Add 0.5 points per reception
            return points + (avg_receptions_per_game * 0.5)
        elif from_format == "half_ppr" and to_format == "standard":
            # Remove 0.5 points per reception
            return points - (avg_receptions_per_game * 0.5)

        return points

    def get_positional_baseline(
        self, position: str, scoring_format: str
    ) -> Dict[str, float]:
        """
        Get typical baseline stats for a position.

        Useful for comparing players against positional averages.

        Args:
            position: Player position (QB, RB, WR, TE)
            scoring_format: Scoring format

        Returns:
            Dict of baseline stats for position
        """
        baselines = {
            "QB": {
                "pass_yards": 250.0,
                "pass_td": 1.5,
                "pass_int": 1.0,
                "rush_yards": 10.0,
            },
            "RB": {
                "rush_yards": 60.0,
                "rush_td": 0.5,
                "rec_yards": 20.0,
                "receptions": 3.0,
            },
            "WR": {
                "rec_yards": 60.0,
                "receptions": 5.0,
                "rec_td": 0.5,
                "rush_yards": 2.0,
            },
            "TE": {
                "rec_yards": 45.0,
                "receptions": 4.0,
                "rec_td": 0.4,
            },
        }

        return baselines.get(position, {})

    def calculate_value_over_baseline(
        self, player_stats: Dict[str, float], position: str
    ) -> float:
        """
        Calculate value over replacement (VOR) for a player.

        Args:
            player_stats: Player's statistics
            position: Player's position

        Returns:
            Points above positional baseline
        """
        player_points = self.calculate_points(player_stats)
        baseline_stats = self.get_positional_baseline(position, self.scoring_format)
        baseline_points = self.calculate_points(baseline_stats)

        return player_points - baseline_points

    def get_scoring_breakdown(self, player_stats: Dict[str, float]) -> Dict[str, float]:
        """
        Get detailed breakdown of fantasy points by category.

        Args:
            player_stats: Player's statistics

        Returns:
            Dict of category -> points (e.g., {"passing": 15.2, "rushing": 8.5})
        """
        breakdown = {
            "passing": 0.0,
            "rushing": 0.0,
            "receiving": 0.0,
            "fumbles": 0.0,
        }

        # Passing points
        breakdown["passing"] += (
            player_stats.get("pass_yards", 0) * self.scoring_rules["pass_yards"]
        )
        breakdown["passing"] += (
            player_stats.get("pass_td", 0) * self.scoring_rules["pass_td"]
        )
        breakdown["passing"] += (
            player_stats.get("pass_int", 0) * self.scoring_rules["pass_int"]
        )
        breakdown["passing"] += (
            player_stats.get("pass_2pt", 0) * self.scoring_rules["pass_2pt"]
        )

        # Rushing points
        breakdown["rushing"] += (
            player_stats.get("rush_yards", 0) * self.scoring_rules["rush_yards"]
        )
        breakdown["rushing"] += (
            player_stats.get("rush_td", 0) * self.scoring_rules["rush_td"]
        )
        breakdown["rushing"] += (
            player_stats.get("rush_2pt", 0) * self.scoring_rules["rush_2pt"]
        )

        # Receiving points
        breakdown["receiving"] += (
            player_stats.get("rec_yards", 0) * self.scoring_rules["rec_yards"]
        )
        breakdown["receiving"] += (
            player_stats.get("rec_td", 0) * self.scoring_rules["rec_td"]
        )
        breakdown["receiving"] += (
            player_stats.get("rec_2pt", 0) * self.scoring_rules["rec_2pt"]
        )
        breakdown["receiving"] += (
            player_stats.get("receptions", 0) * self.scoring_rules["receptions"]
        )

        # Fumbles
        breakdown["fumbles"] += (
            player_stats.get("fumbles_lost", 0) * self.scoring_rules["fumbles_lost"]
        )

        # Round all values
        return {k: round(v, 2) for k, v in breakdown.items()}
