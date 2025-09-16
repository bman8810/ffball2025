"""Scoring engine with proper stat mappings and league-specific rules."""

import logging
from typing import Dict, List, Optional, Union
from dataclasses import dataclass

from ..config import get_settings, ScoringRules

logger = logging.getLogger(__name__)


@dataclass
class FantasyScoreBreakdown:
    """Breakdown of fantasy score by category."""
    passing_points: float = 0.0
    rushing_points: float = 0.0
    receiving_points: float = 0.0
    penalty_points: float = 0.0  # Negative points (INTs, fumbles)
    total_points: float = 0.0

    # Individual stat contributions
    stat_contributions: Dict[str, float] = None

    def __post_init__(self):
        if self.stat_contributions is None:
            self.stat_contributions = {}


class ScoringEngine:
    """Handle league-specific scoring calculations with proper stat mappings."""

    def __init__(self, scoring_rules: Optional[Union[Dict, ScoringRules]] = None):
        """Initialize scoring engine.

        Args:
            scoring_rules: League scoring rules. If None, uses default from settings.
        """
        if scoring_rules is None:
            settings = get_settings()
            self.scoring_rules = settings.league.scoring_rules
        elif isinstance(scoring_rules, dict):
            # Convert dict to ScoringRules for validation
            self.scoring_rules = ScoringRules(**scoring_rules)
        else:
            self.scoring_rules = scoring_rules

    def calculate_points(self, player_stats: Dict, league_rules: Optional[Dict] = None) -> float:
        """Calculate fantasy points based on player stats and league rules.

        Args:
            player_stats: Dictionary of player statistics with proper stat names
            league_rules: Optional league-specific rules override

        Returns:
            Total fantasy points
        """
        if league_rules:
            # Use provided league rules for this calculation
            scoring_rules = ScoringRules(**league_rules) if isinstance(league_rules, dict) else league_rules
        else:
            scoring_rules = self.scoring_rules

        return self._calculate_points_with_rules(player_stats, scoring_rules)

    def calculate_points_with_breakdown(self,
                                       player_stats: Dict,
                                       league_rules: Optional[Dict] = None) -> FantasyScoreBreakdown:
        """Calculate fantasy points with detailed breakdown.

        Args:
            player_stats: Dictionary of player statistics
            league_rules: Optional league-specific rules override

        Returns:
            FantasyScoreBreakdown with detailed point allocation
        """
        if league_rules:
            scoring_rules = ScoringRules(**league_rules) if isinstance(league_rules, dict) else league_rules
        else:
            scoring_rules = self.scoring_rules

        breakdown = FantasyScoreBreakdown()

        # Calculate each category with individual stat tracking
        breakdown.passing_points, passing_stats = self._calculate_passing_points(player_stats, scoring_rules)
        breakdown.rushing_points, rushing_stats = self._calculate_rushing_points(player_stats, scoring_rules)
        breakdown.receiving_points, receiving_stats = self._calculate_receiving_points(player_stats, scoring_rules)
        breakdown.penalty_points, penalty_stats = self._calculate_penalty_points(player_stats, scoring_rules)

        # Combine all stat contributions
        breakdown.stat_contributions.update(passing_stats)
        breakdown.stat_contributions.update(rushing_stats)
        breakdown.stat_contributions.update(receiving_stats)
        breakdown.stat_contributions.update(penalty_stats)

        breakdown.total_points = (
            breakdown.passing_points +
            breakdown.rushing_points +
            breakdown.receiving_points +
            breakdown.penalty_points
        )

        return breakdown

    def _calculate_points_with_rules(self, player_stats: Dict, scoring_rules: ScoringRules) -> float:
        """Internal method to calculate points with specific rules."""
        points = 0.0

        # Standard scoring mappings - stats already properly named from ingestion/projection
        stat_mappings = {
            # Passing stats - exact field names from WeeklyStats/Projection models
            'pass_yards': player_stats.get('pass_yards', 0.0),
            'pass_td': player_stats.get('pass_touchdowns', 0.0),  # Map to touchdown scoring

            # Rushing stats - exact field names from models
            'rush_yards': player_stats.get('rush_yards', 0.0),
            'rush_td': player_stats.get('rush_touchdowns', 0.0),

            # Receiving stats - exact field names from models
            'rec_yards': player_stats.get('rec_yards', 0.0),
            'rec_td': player_stats.get('rec_touchdowns', 0.0),
            'receptions': player_stats.get('receptions', 0.0),

            # Penalty stats - exact field names from models
            'interceptions': player_stats.get('interceptions', 0.0),
            'fumbles': player_stats.get('fumbles', 0.0),
        }

        # Apply scoring rules - convert scoring_rules to dict for easier access
        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        for stat, value in stat_mappings.items():
            if stat in rules_dict and value:
                stat_points = value * rules_dict[stat]
                points += stat_points
                logger.debug(f"  {stat}: {value} * {rules_dict[stat]} = {stat_points}")

        return round(points, 2)

    def _calculate_passing_points(self, player_stats: Dict, scoring_rules: ScoringRules) -> tuple:
        """Calculate passing points and return breakdown."""
        points = 0.0
        stat_contributions = {}

        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        # Passing yards
        pass_yards = player_stats.get('pass_yards', 0.0)
        if pass_yards and 'pass_yards' in rules_dict:
            yard_points = pass_yards * rules_dict['pass_yards']
            points += yard_points
            stat_contributions['pass_yards'] = yard_points

        # Passing touchdowns
        pass_tds = player_stats.get('pass_touchdowns', 0.0)
        if pass_tds and 'pass_td' in rules_dict:
            td_points = pass_tds * rules_dict['pass_td']
            points += td_points
            stat_contributions['pass_touchdowns'] = td_points

        return points, stat_contributions

    def _calculate_rushing_points(self, player_stats: Dict, scoring_rules: ScoringRules) -> tuple:
        """Calculate rushing points and return breakdown."""
        points = 0.0
        stat_contributions = {}

        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        # Rushing yards
        rush_yards = player_stats.get('rush_yards', 0.0)
        if rush_yards and 'rush_yards' in rules_dict:
            yard_points = rush_yards * rules_dict['rush_yards']
            points += yard_points
            stat_contributions['rush_yards'] = yard_points

        # Rushing touchdowns
        rush_tds = player_stats.get('rush_touchdowns', 0.0)
        if rush_tds and 'rush_td' in rules_dict:
            td_points = rush_tds * rules_dict['rush_td']
            points += td_points
            stat_contributions['rush_touchdowns'] = td_points

        return points, stat_contributions

    def _calculate_receiving_points(self, player_stats: Dict, scoring_rules: ScoringRules) -> tuple:
        """Calculate receiving points and return breakdown."""
        points = 0.0
        stat_contributions = {}

        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        # Receiving yards
        rec_yards = player_stats.get('rec_yards', 0.0)
        if rec_yards and 'rec_yards' in rules_dict:
            yard_points = rec_yards * rules_dict['rec_yards']
            points += yard_points
            stat_contributions['rec_yards'] = yard_points

        # Receiving touchdowns
        rec_tds = player_stats.get('rec_touchdowns', 0.0)
        if rec_tds and 'rec_td' in rules_dict:
            td_points = rec_tds * rules_dict['rec_td']
            points += td_points
            stat_contributions['rec_touchdowns'] = td_points

        # Receptions (PPR)
        receptions = player_stats.get('receptions', 0.0)
        if receptions and 'receptions' in rules_dict:
            reception_points = receptions * rules_dict['receptions']
            points += reception_points
            stat_contributions['receptions'] = reception_points

        return points, stat_contributions

    def _calculate_penalty_points(self, player_stats: Dict, scoring_rules: ScoringRules) -> tuple:
        """Calculate penalty points (negative) and return breakdown."""
        points = 0.0
        stat_contributions = {}

        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        # Interceptions (negative points)
        interceptions = player_stats.get('interceptions', 0.0)
        if interceptions and 'interceptions' in rules_dict:
            int_points = interceptions * rules_dict['interceptions']  # Should be negative
            points += int_points
            stat_contributions['interceptions'] = int_points

        # Fumbles (negative points)
        fumbles = player_stats.get('fumbles', 0.0)
        if fumbles and 'fumbles' in rules_dict:
            fumble_points = fumbles * rules_dict['fumbles']  # Should be negative
            points += fumble_points
            stat_contributions['fumbles'] = fumble_points

        return points, stat_contributions

    def get_default_scoring(self, league_type: str = 'ppr') -> ScoringRules:
        """Return default scoring rules for common league types.

        Args:
            league_type: League type ('ppr', 'half_ppr', 'standard', 'custom')

        Returns:
            ScoringRules object with appropriate defaults
        """
        base_rules = {
            'pass_yards': 0.04,   # 1 point per 25 yards
            'pass_td': 4,
            'rush_yards': 0.1,    # 1 point per 10 yards
            'rush_td': 6,
            'rec_yards': 0.1,     # 1 point per 10 yards
            'rec_td': 6,
            'interceptions': -2,
            'fumbles': -2
        }

        if league_type == 'ppr':
            base_rules['receptions'] = 1.0    # Full PPR
        elif league_type == 'half_ppr':
            base_rules['receptions'] = 0.5    # Half PPR
        elif league_type == 'standard':
            base_rules['receptions'] = 0.0    # No PPR
        else:
            # Default to PPR for unknown types
            base_rules['receptions'] = 1.0

        return ScoringRules(**base_rules)

    def validate_stat_mapping(self, player_stats: Dict) -> List[str]:
        """Validate that player stats contain expected fields for scoring.

        Args:
            player_stats: Dictionary of player statistics

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        # Expected stat fields that the scoring engine looks for
        expected_fields = [
            'pass_yards', 'pass_touchdowns',
            'rush_yards', 'rush_touchdowns',
            'rec_yards', 'rec_touchdowns', 'receptions',
            'interceptions', 'fumbles'
        ]

        for field in expected_fields:
            if field in player_stats:
                value = player_stats[field]
                if value is not None and not isinstance(value, (int, float)):
                    errors.append(f"Field '{field}' must be numeric, got {type(value)}")
            # Note: Missing fields are OK (default to 0), only invalid types are errors

        return errors

    def calculate_points_for_multiple_players(self,
                                            players_stats: List[Dict],
                                            league_rules: Optional[Dict] = None) -> List[float]:
        """Calculate points for multiple players efficiently.

        Args:
            players_stats: List of player stat dictionaries
            league_rules: Optional league-specific rules

        Returns:
            List of fantasy points for each player
        """
        if league_rules:
            scoring_rules = ScoringRules(**league_rules) if isinstance(league_rules, dict) else league_rules
        else:
            scoring_rules = self.scoring_rules

        results = []
        for player_stats in players_stats:
            points = self._calculate_points_with_rules(player_stats, scoring_rules)
            results.append(points)

        return results

    def get_position_scoring_summary(self, position: str, league_rules: Optional[Dict] = None) -> Dict:
        """Get scoring summary relevant for a specific position.

        Args:
            position: Player position (QB, RB, WR, TE)
            league_rules: Optional league-specific rules

        Returns:
            Dictionary with position-relevant scoring rules
        """
        if league_rules:
            scoring_rules = ScoringRules(**league_rules) if isinstance(league_rules, dict) else league_rules
        else:
            scoring_rules = self.scoring_rules

        rules_dict = scoring_rules.model_dump() if hasattr(scoring_rules, 'model_dump') else scoring_rules.__dict__

        if position == 'QB':
            return {
                'pass_yards': rules_dict.get('pass_yards', 0),
                'pass_td': rules_dict.get('pass_td', 0),
                'rush_yards': rules_dict.get('rush_yards', 0),
                'rush_td': rules_dict.get('rush_td', 0),
                'interceptions': rules_dict.get('interceptions', 0),
                'fumbles': rules_dict.get('fumbles', 0)
            }
        elif position == 'RB':
            return {
                'rush_yards': rules_dict.get('rush_yards', 0),
                'rush_td': rules_dict.get('rush_td', 0),
                'rec_yards': rules_dict.get('rec_yards', 0),
                'rec_td': rules_dict.get('rec_td', 0),
                'receptions': rules_dict.get('receptions', 0),
                'fumbles': rules_dict.get('fumbles', 0)
            }
        elif position in ['WR', 'TE']:
            return {
                'rec_yards': rules_dict.get('rec_yards', 0),
                'rec_td': rules_dict.get('rec_td', 0),
                'receptions': rules_dict.get('receptions', 0),
                'rush_yards': rules_dict.get('rush_yards', 0),  # Some WRs get rushes
                'rush_td': rules_dict.get('rush_td', 0),
                'fumbles': rules_dict.get('fumbles', 0)
            }
        else:
            # Return all rules for unknown positions
            return rules_dict

    def compare_scoring_systems(self, player_stats: Dict, scoring_systems: List[str]) -> Dict:
        """Compare how a player would score under different scoring systems.

        Args:
            player_stats: Player statistics
            scoring_systems: List of system types to compare

        Returns:
            Dictionary mapping system names to fantasy points
        """
        results = {}

        for system in scoring_systems:
            system_rules = self.get_default_scoring(system)
            points = self._calculate_points_with_rules(player_stats, system_rules)
            results[system] = points

        return results


# Utility functions for common scoring operations

def quick_calculate_points(player_stats: Dict, league_type: str = 'ppr') -> float:
    """Quick utility to calculate points with standard scoring.

    Args:
        player_stats: Player statistics dictionary
        league_type: League scoring type

    Returns:
        Fantasy points
    """
    engine = ScoringEngine()
    scoring_rules = engine.get_default_scoring(league_type)
    return engine._calculate_points_with_rules(player_stats, scoring_rules)


def validate_player_stats(player_stats: Dict) -> bool:
    """Quick validation of player stats format.

    Args:
        player_stats: Player statistics dictionary

    Returns:
        True if valid, False otherwise
    """
    engine = ScoringEngine()
    errors = engine.validate_stat_mapping(player_stats)
    return len(errors) == 0