"""NFL Data Python client with rate limiting and data model integration."""

import logging
import requests
from typing import List, Optional, Dict, Any
import pandas as pd
from datetime import datetime

from .enhanced_base_client import EnhancedBaseAPIClient, APIError, DataNotFoundError
from ..models.team import Team, teams_to_dataframe
from ..models.player import Player, players_to_dataframe
from ..models.game import Game, games_to_dataframe
from ..models.player_statistics import PlayerStatistics, player_statistics_to_dataframe
from ..lib.error_handling.retry_config import RetryConfig


class NFLDataClient(EnhancedBaseAPIClient):
    """Client for NFL Data Python library with rate limiting and caching."""

    def __init__(self):
        """Initialize NFL Data client.

        Note: nfl-data-py doesn't use HTTP requests but we inherit BaseAPIClient
        for consistent interface and logging.
        """
        # NFL Data Python has local caching, allow generous limits
        # Use optimized retry configuration for local cached data
        retry_config = RetryConfig.for_nfl_data()

        # Initialize with dummy URL since nfl-data-py doesn't use HTTP
        super().__init__(
            base_url="https://nfl-data-py.local",
            rate_limit_requests=60,  # Conservative rate limit
            rate_limit_period=60,    # 1 request per second on average
            retry_config=retry_config,
            enable_circuit_breaker=True,
            enable_rate_limiting=True,
            enable_health_monitoring=True,
            enable_error_tracking=True,
            validate_responses=True,
        )

        # Import nfl_data_py here to handle missing dependency gracefully
        try:
            import nfl_data_py as nfl
            self.nfl = nfl
        except ImportError:
            raise APIError(
                "nfl-data-py package not installed. Install with: pip install nfl-data-py"
            )

    def health_check(self) -> bool:
        """Check if NFL Data Python is accessible."""
        try:
            # Try to import and call a simple function
            test_data = self.nfl.import_team_desc()
            return len(test_data) > 0
        except Exception as e:
            self.logger.error(f"NFL Data health check failed: {e}")
            return False

    def get_teams(self, season: Optional[int] = None) -> pd.DataFrame:
        """Get NFL teams data.

        Args:
            season: NFL season year (optional, defaults to current)

        Returns:
            DataFrame with Team model data
        """
        try:
            self.logger.info(f"Fetching teams data for season {season}")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Get teams data from nfl-data-py
            teams_df = self.nfl.import_team_desc()

            # Handle empty data response
            if teams_df.empty:
                self.logger.warning("Received empty teams data from nfl-data-py")
                return pd.DataFrame()

            # Convert to our Team model format
            teams_data = []
            for _, row in teams_df.iterrows():
                try:
                    # Parse division correctly (e.g., "NFC West" -> "West")
                    division_full = row.get("team_division", "")
                    division = division_full.split()[-1] if division_full else ""

                    # Parse city correctly
                    team_name_short = row.get("team_name_short", "")
                    team_nick = row.get("team_nick", "")
                    city = team_name_short.replace(team_nick, "").strip() if team_name_short and team_nick else team_name_short

                    # Handle legacy team abbreviations
                    team_abbr = row.get("team_abbr", "")
                    team_abbr = self._normalize_team_id(team_abbr)

                    team_data = {
                        "team_id": team_abbr,
                        "full_name": row.get("team_name", ""),
                        "short_name": row.get("team_nick", ""),
                        "conference": row.get("team_conf", ""),
                        "division": division,
                        "city": city or "Unknown City",  # Ensure city is not empty
                        "stadium": "Unknown Stadium",  # nfl-data-py doesn't have stadium info
                        "bye_week": 10,  # Default bye week, would need separate lookup
                    }

                    # Only add if we have required data
                    if team_data["team_id"] and team_data["full_name"]:
                        teams_data.append(team_data)

                except Exception as e:
                    # Skip malformed row and log warning
                    self.logger.warning(f"Skipping malformed team row: {e}")
                    continue

            # Convert to Team models and then to DataFrame
            if not teams_data:
                self.logger.warning("No valid team data found after processing")
                return pd.DataFrame()

            team_models = [Team(**team_data) for team_data in teams_data]
            return teams_to_dataframe(team_models)

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            # Re-raise network errors as-is for proper handling
            self.logger.error(f"Network error fetching teams data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch teams data: {e}")
            raise APIError(f"Failed to fetch teams data: {str(e)}")

    def get_players(
        self,
        season: Optional[int] = None,
        team_id: Optional[str] = None,
        position: Optional[str] = None
    ) -> pd.DataFrame:
        """Get NFL players data.

        Args:
            season: NFL season year
            team_id: Filter by team
            position: Filter by position

        Returns:
            DataFrame with Player model data
        """
        try:
            if season is None:
                season = datetime.now().year

            self.logger.info(f"Fetching players data for season {season}")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Get roster data from nfl-data-py
            roster_df = self.nfl.import_seasonal_rosters([season])

            # Handle empty data response
            if roster_df.empty:
                self.logger.warning(f"Received empty players data for season {season}")
                return pd.DataFrame()

            # Filter by team if specified
            if team_id:
                roster_df = roster_df[roster_df['team'] == team_id.upper()]

            # Filter by position if specified
            if position:
                roster_df = roster_df[roster_df['position'] == position.upper()]

            # Convert to our Player model format
            players_data = []
            for _, row in roster_df.iterrows():
                try:
                    player_data = {
                        "player_id": row.get("player_id", ""),
                        "gsis_id": row.get("gsis_id", None),
                        "full_name": row.get("player_name", ""),
                        "first_name": row.get("first_name", ""),
                        "last_name": row.get("last_name", ""),
                        "position": row.get("position", ""),
                        "position_group": self._get_position_group(row.get("position", "")),
                        "team_id": self._normalize_team_id(row.get("team", "")),
                        "jersey_number": row.get("jersey_number", None),
                        "height": row.get("height", None),
                        "weight": row.get("weight", None),
                        "age": row.get("age", None),
                        "years_exp": row.get("years_exp", None),
                        "college": row.get("college", None),
                        "status": "Active",  # Default status
                        "rookie_year": row.get("rookie_year", None),
                        "updated_at": datetime.now(),
                    }

                    # Only add if we have required data
                    if player_data["player_id"] and player_data["full_name"]:
                        players_data.append(player_data)

                except Exception as e:
                    # Skip malformed row and log warning
                    self.logger.warning(f"Skipping malformed player row: {e}")
                    continue

            # Convert to Player models and then to DataFrame
            if not players_data:
                self.logger.warning("No valid player data found after processing")
                return pd.DataFrame()

            player_models = [Player(**player_data) for player_data in players_data]
            return players_to_dataframe(player_models)

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            # Re-raise network errors as-is for proper handling
            self.logger.error(f"Network error fetching players data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch players data: {e}")
            raise APIError(f"Failed to fetch players data: {str(e)}")

    def get_schedule(self, season: int, week: Optional[int] = None) -> pd.DataFrame:
        """Get NFL schedule/games data.

        Args:
            season: NFL season year
            week: Specific week (optional)

        Returns:
            DataFrame with Game model data
        """
        try:
            self.logger.info(f"Fetching schedule for season {season}, week {week}")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Get schedule data from nfl-data-py
            schedule_df = self.nfl.import_schedules([season])

            # Handle empty data response
            if schedule_df.empty:
                self.logger.warning(f"Received empty schedule data for season {season}")
                return pd.DataFrame()

            # Filter by week if specified
            if week is not None:
                schedule_df = schedule_df[schedule_df['week'] == week]

            # Convert to our Game model format
            games_data = []
            for _, row in schedule_df.iterrows():
                game_data = {
                    "game_id": row.get("game_id", ""),
                    "season": row.get("season", season),
                    "week": row.get("week", 1),
                    "game_date": pd.to_datetime(row.get("gameday", "")).date(),
                    "game_time": pd.to_datetime(row.get("gametime", "1:00"), format="%H:%M").time(),
                    "home_team_id": row.get("home_team", ""),
                    "away_team_id": row.get("away_team", ""),
                    "stadium": "Unknown Stadium",  # Would need separate lookup
                    "is_playoff": row.get("game_type", "REG") != "REG",
                    "game_status": "Scheduled" if pd.isna(row.get("result")) else "Final",
                    "home_score": row.get("home_score", None),
                    "away_score": row.get("away_score", None),
                    "winner_id": self._determine_winner(
                        row.get("home_score"),
                        row.get("away_score"),
                        row.get("home_team"),
                        row.get("away_team")
                    ),
                }

                # Only add if we have required data
                if game_data["game_id"] and game_data["home_team_id"]:
                    games_data.append(game_data)

            # Convert to Game models and then to DataFrame
            game_models = [Game(**game_data) for game_data in games_data]
            return games_to_dataframe(game_models)

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            # Re-raise network errors as-is for proper handling
            self.logger.error(f"Network error fetching schedule data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch schedule data: {e}")
            raise APIError(f"Failed to fetch schedule data: {str(e)}")

    def get_stats(
        self,
        season: int,
        week: Optional[int] = None,
        player_id: Optional[str] = None,
        position: Optional[str] = None
    ) -> pd.DataFrame:
        """Get NFL player statistics.

        Args:
            season: NFL season year
            week: Specific week (optional)
            player_id: Specific player (optional)
            position: Filter by position (optional)

        Returns:
            DataFrame with PlayerStatistics model data
        """
        try:
            self.logger.info(f"Fetching stats for season {season}, week {week}")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Get weekly stats from nfl-data-py
            if week is not None:
                stats_df = self.nfl.import_weekly_data([season], columns=None)
                stats_df = stats_df[stats_df['week'] == week]
            else:
                stats_df = self.nfl.import_weekly_data([season], columns=None)

            # Handle empty data response
            if stats_df.empty:
                self.logger.warning(f"Received empty stats data for season {season}, week {week}")
                return pd.DataFrame()

            # Filter by player if specified
            if player_id:
                stats_df = stats_df[stats_df['player_id'] == player_id]

            # Filter by position if specified
            if position:
                stats_df = stats_df[stats_df['position'] == position.upper()]

            # Convert to our PlayerStatistics model format
            stats_data = []
            for _, row in stats_df.iterrows():
                stat_data = {
                    "stat_id": f"{row.get('player_id', '')}_{row.get('season', '')}_{row.get('week', '')}",
                    "player_id": row.get("player_id", ""),
                    "game_id": row.get("game_id", ""),
                    "season": row.get("season", season),
                    "week": row.get("week", 1),
                    "position": row.get("position", ""),
                    "team_id": row.get("recent_team", ""),

                    # Passing stats
                    "passing_attempts": row.get("attempts", None),
                    "passing_completions": row.get("completions", None),
                    "passing_yards": row.get("passing_yards", None),
                    "passing_touchdowns": row.get("passing_tds", None),
                    "interceptions": row.get("interceptions", None),
                    "sacks_taken": row.get("sacks", None),
                    "sack_yards_lost": row.get("sack_fumbles_lost", None),

                    # Rushing stats
                    "rushing_attempts": row.get("carries", None),
                    "rushing_yards": row.get("rushing_yards", None),
                    "rushing_touchdowns": row.get("rushing_tds", None),

                    # Receiving stats
                    "targets": row.get("targets", None),
                    "receptions": row.get("receptions", None),
                    "receiving_yards": row.get("receiving_yards", None),
                    "receiving_touchdowns": row.get("receiving_tds", None),

                    # Fantasy points
                    "fantasy_points_ppr": row.get("fantasy_points_ppr", None),
                    "fantasy_points_standard": row.get("fantasy_points", None),
                    "fantasy_points_half_ppr": row.get("fantasy_points_half_ppr", None),
                }

                # Only add if we have required data
                if stat_data["stat_id"] and stat_data["player_id"]:
                    stats_data.append(stat_data)

            # Convert to PlayerStatistics models and then to DataFrame
            stat_models = [PlayerStatistics(**stat_data) for stat_data in stats_data]
            return player_statistics_to_dataframe(stat_models)

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            # Re-raise network errors as-is for proper handling
            self.logger.error(f"Network error fetching stats data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch stats data: {e}")
            raise APIError(f"Failed to fetch stats data: {str(e)}")

    def get_game_results(self, season: int, week: Optional[int] = None) -> pd.DataFrame:
        """Get completed game results.

        Args:
            season: NFL season year
            week: Specific week (optional)

        Returns:
            DataFrame with completed Game data
        """
        # Use get_schedule but filter for completed games
        schedule_df = self.get_schedule(season, week)
        return schedule_df[schedule_df['game_status'] == 'Final']

    def _get_position_group(self, position: str) -> str:
        """Map NFL position to fantasy position group."""
        position = position.upper()
        if position == "QB":
            return "QB"
        elif position in ["RB", "FB"]:
            return "RB"
        elif position in ["WR"]:
            return "WR"
        elif position in ["TE"]:
            return "TE"
        elif position in ["K"]:
            return "K"
        elif position in ["DEF", "D/ST"]:
            return "DEF"
        else:
            return "DEF"  # Default for defensive players

    def _normalize_team_id(self, team_id: str) -> str:
        """Normalize team ID to handle legacy abbreviations."""
        # Handle legacy Los Angeles teams
        legacy_mapping = {
            "LA": "LAR",  # Los Angeles Rams
            "STL": "LAR",  # St. Louis Rams -> Los Angeles Rams
            "SD": "LAC",   # San Diego Chargers -> Los Angeles Chargers
            "OAK": "LV",   # Oakland Raiders -> Las Vegas Raiders
        }

        return legacy_mapping.get(team_id.upper(), team_id.upper())

    def _determine_winner(
        self,
        home_score: Optional[float],
        away_score: Optional[float],
        home_team: Optional[str],
        away_team: Optional[str]
    ) -> Optional[str]:
        """Determine the winning team from scores."""
        if home_score is None or away_score is None:
            return None

        if home_score > away_score:
            return home_team
        elif away_score > home_score:
            return away_team
        else:
            return None  # Tie


__all__ = ["NFLDataClient"]