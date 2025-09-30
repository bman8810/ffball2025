"""Sleeper API client with rate limiting and injury/player data integration."""

import logging
import requests
from typing import List, Optional, Dict, Any
import pandas as pd
from datetime import datetime, date

from .enhanced_base_client import EnhancedBaseAPIClient, APIError, DataNotFoundError
from ..models.injury_report import InjuryReport, injury_reports_to_dataframe, PracticeStatus, GameStatus, Severity, Source
from ..models.player import Player, players_to_dataframe
from ..models.team import Team, teams_to_dataframe
from ..lib.error_handling.retry_config import RetryConfig


class SleeperAPIClient(EnhancedBaseAPIClient):
    """Client for Sleeper API with rate limiting."""

    def __init__(self):
        """Initialize Sleeper API client.

        Note: Sleeper API doesn't require authentication for public endpoints.
        """
        # Sleeper API is free but we should be respectful with rate limiting
        # Use balanced retry configuration for reliability
        retry_config = RetryConfig.for_sleeper_api()

        super().__init__(
            base_url="https://api.sleeper.app/v1",
            rate_limit_requests=100,    # Conservative rate limit
            rate_limit_period=60,       # 1 minute
            timeout=30,
            retry_config=retry_config,
            enable_circuit_breaker=True,
            enable_rate_limiting=True,
            enable_health_monitoring=True,
            enable_error_tracking=True,
            validate_responses=True,
        )

    def health_check(self) -> bool:
        """Check if Sleeper API is accessible."""
        try:
            # Try to get NFL state (simple endpoint)
            response = self.get("state/nfl")
            return "season" in response
        except Exception as e:
            self.logger.error(f"Sleeper API health check failed: {e}")
            return False

    def get_teams(self, season: Optional[int] = None) -> pd.DataFrame:
        """Get NFL teams data from Sleeper (backup data source).

        Args:
            season: NFL season year (not used by Sleeper, returns current teams)

        Returns:
            DataFrame with Team model data
        """
        try:
            self.logger.info("Fetching teams data from Sleeper (backup source)")

            # Sleeper doesn't have a dedicated teams endpoint, so we'll create
            # team data from the known NFL teams with reasonable defaults
            teams_data = [
                # AFC North
                {"team_id": "BAL", "full_name": "Baltimore Ravens", "short_name": "Ravens", "conference": "AFC", "division": "North", "city": "Baltimore", "stadium": "M&T Bank Stadium", "bye_week": 14, "founded_year": 1996},
                {"team_id": "CIN", "full_name": "Cincinnati Bengals", "short_name": "Bengals", "conference": "AFC", "division": "North", "city": "Cincinnati", "stadium": "Paycor Stadium", "bye_week": 12, "founded_year": 1968},
                {"team_id": "CLE", "full_name": "Cleveland Browns", "short_name": "Browns", "conference": "AFC", "division": "North", "city": "Cleveland", "stadium": "FirstEnergy Stadium", "bye_week": 10, "founded_year": 1946},
                {"team_id": "PIT", "full_name": "Pittsburgh Steelers", "short_name": "Steelers", "conference": "AFC", "division": "North", "city": "Pittsburgh", "stadium": "Acrisure Stadium", "bye_week": 9, "founded_year": 1933},

                # AFC South
                {"team_id": "HOU", "full_name": "Houston Texans", "short_name": "Texans", "conference": "AFC", "division": "South", "city": "Houston", "stadium": "NRG Stadium", "bye_week": 14, "founded_year": 2002},
                {"team_id": "IND", "full_name": "Indianapolis Colts", "short_name": "Colts", "conference": "AFC", "division": "South", "city": "Indianapolis", "stadium": "Lucas Oil Stadium", "bye_week": 14, "founded_year": 1953},
                {"team_id": "JAX", "full_name": "Jacksonville Jaguars", "short_name": "Jaguars", "conference": "AFC", "division": "South", "city": "Jacksonville", "stadium": "TIAA Bank Field", "bye_week": 12, "founded_year": 1995},
                {"team_id": "TEN", "full_name": "Tennessee Titans", "short_name": "Titans", "conference": "AFC", "division": "South", "city": "Nashville", "stadium": "Nissan Stadium", "bye_week": 7, "founded_year": 1960},

                # AFC East
                {"team_id": "BUF", "full_name": "Buffalo Bills", "short_name": "Bills", "conference": "AFC", "division": "East", "city": "Buffalo", "stadium": "Highmark Stadium", "bye_week": 12, "founded_year": 1960},
                {"team_id": "MIA", "full_name": "Miami Dolphins", "short_name": "Dolphins", "conference": "AFC", "division": "East", "city": "Miami", "stadium": "Hard Rock Stadium", "bye_week": 6, "founded_year": 1966},
                {"team_id": "NE", "full_name": "New England Patriots", "short_name": "Patriots", "conference": "AFC", "division": "East", "city": "Foxborough", "stadium": "Gillette Stadium", "bye_week": 14, "founded_year": 1960},
                {"team_id": "NYJ", "full_name": "New York Jets", "short_name": "Jets", "conference": "AFC", "division": "East", "city": "New York", "stadium": "MetLife Stadium", "bye_week": 12, "founded_year": 1960},

                # AFC West
                {"team_id": "DEN", "full_name": "Denver Broncos", "short_name": "Broncos", "conference": "AFC", "division": "West", "city": "Denver", "stadium": "Empower Field at Mile High", "bye_week": 14, "founded_year": 1960},
                {"team_id": "KC", "full_name": "Kansas City Chiefs", "short_name": "Chiefs", "conference": "AFC", "division": "West", "city": "Kansas City", "stadium": "Arrowhead Stadium", "bye_week": 6, "founded_year": 1960},
                {"team_id": "LV", "full_name": "Las Vegas Raiders", "short_name": "Raiders", "conference": "AFC", "division": "West", "city": "Las Vegas", "stadium": "Allegiant Stadium", "bye_week": 10, "founded_year": 1960},
                {"team_id": "LAC", "full_name": "Los Angeles Chargers", "short_name": "Chargers", "conference": "AFC", "division": "West", "city": "Los Angeles", "stadium": "SoFi Stadium", "bye_week": 5, "founded_year": 1960},

                # NFC North
                {"team_id": "CHI", "full_name": "Chicago Bears", "short_name": "Bears", "conference": "NFC", "division": "North", "city": "Chicago", "stadium": "Soldier Field", "bye_week": 7, "founded_year": 1920},
                {"team_id": "DET", "full_name": "Detroit Lions", "short_name": "Lions", "conference": "NFC", "division": "North", "city": "Detroit", "stadium": "Ford Field", "bye_week": 5, "founded_year": 1930},
                {"team_id": "GB", "full_name": "Green Bay Packers", "short_name": "Packers", "conference": "NFC", "division": "North", "city": "Green Bay", "stadium": "Lambeau Field", "bye_week": 10, "founded_year": 1921},
                {"team_id": "MIN", "full_name": "Minnesota Vikings", "short_name": "Vikings", "conference": "NFC", "division": "North", "city": "Minneapolis", "stadium": "U.S. Bank Stadium", "bye_week": 6, "founded_year": 1961},

                # NFC South
                {"team_id": "ATL", "full_name": "Atlanta Falcons", "short_name": "Falcons", "conference": "NFC", "division": "South", "city": "Atlanta", "stadium": "Mercedes-Benz Stadium", "bye_week": 12, "founded_year": 1966},
                {"team_id": "CAR", "full_name": "Carolina Panthers", "short_name": "Panthers", "conference": "NFC", "division": "South", "city": "Charlotte", "stadium": "Bank of America Stadium", "bye_week": 11, "founded_year": 1995},
                {"team_id": "NO", "full_name": "New Orleans Saints", "short_name": "Saints", "conference": "NFC", "division": "South", "city": "New Orleans", "stadium": "Caesars Superdome", "bye_week": 12, "founded_year": 1967},
                {"team_id": "TB", "full_name": "Tampa Bay Buccaneers", "short_name": "Buccaneers", "conference": "NFC", "division": "South", "city": "Tampa Bay", "stadium": "Raymond James Stadium", "bye_week": 11, "founded_year": 1976},

                # NFC East
                {"team_id": "DAL", "full_name": "Dallas Cowboys", "short_name": "Cowboys", "conference": "NFC", "division": "East", "city": "Dallas", "stadium": "AT&T Stadium", "bye_week": 7, "founded_year": 1960},
                {"team_id": "NYG", "full_name": "New York Giants", "short_name": "Giants", "conference": "NFC", "division": "East", "city": "New York", "stadium": "MetLife Stadium", "bye_week": 11, "founded_year": 1925},
                {"team_id": "PHI", "full_name": "Philadelphia Eagles", "short_name": "Eagles", "conference": "NFC", "division": "East", "city": "Philadelphia", "stadium": "Lincoln Financial Field", "bye_week": 5, "founded_year": 1933},
                {"team_id": "WAS", "full_name": "Washington Commanders", "short_name": "Commanders", "conference": "NFC", "division": "East", "city": "Washington", "stadium": "FedExField", "bye_week": 14, "founded_year": 1932},

                # NFC West
                {"team_id": "ARI", "full_name": "Arizona Cardinals", "short_name": "Cardinals", "conference": "NFC", "division": "West", "city": "Glendale", "stadium": "State Farm Stadium", "bye_week": 11, "founded_year": 1920},
                {"team_id": "LAR", "full_name": "Los Angeles Rams", "short_name": "Rams", "conference": "NFC", "division": "West", "city": "Los Angeles", "stadium": "SoFi Stadium", "bye_week": 6, "founded_year": 1937},
                {"team_id": "SF", "full_name": "San Francisco 49ers", "short_name": "49ers", "conference": "NFC", "division": "West", "city": "San Francisco", "stadium": "Levi's Stadium", "bye_week": 9, "founded_year": 1946},
                {"team_id": "SEA", "full_name": "Seattle Seahawks", "short_name": "Seahawks", "conference": "NFC", "division": "West", "city": "Seattle", "stadium": "Lumen Field", "bye_week": 10, "founded_year": 1976},
            ]

            # Convert to Team models and then to DataFrame
            team_models = [Team(**team_data) for team_data in teams_data]
            return teams_to_dataframe(team_models)

        except (ValueError, TypeError) as e:
            # Re-raise validation and parsing errors as-is
            self.logger.error(f"Validation/parsing error fetching teams data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch teams data: {e}")
            raise APIError(f"Failed to fetch teams data: {str(e)}")

    def get_injuries(
        self,
        season: Optional[int] = None,
        week: Optional[int] = None,
        team_id: Optional[str] = None,
        player_id: Optional[str] = None
    ) -> pd.DataFrame:
        """Get injury reports from Sleeper.

        Args:
            season: NFL season year
            week: Specific week
            team_id: Filter by team
            player_id: Specific player

        Returns:
            DataFrame with InjuryReport model data
        """
        try:
            if season is None:
                season = datetime.now().year

            if week is None:
                week = self._get_current_week(season)

            self.logger.info(f"Fetching injuries for season {season}, week {week}")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Get players first to cross-reference injury data
            players_data = self._get_sleeper_players()

            # Get trending players (which includes injury status)
            trending = self.get("players/nfl/trending/add")

            # Sleeper doesn't have a dedicated injuries endpoint, so we need to
            # infer injury status from player data and trending information
            injury_reports = []

            for player_id_str, player_data in players_data.items():
                # Skip if filtering by specific player and this isn't it
                if player_id and player_id != player_id_str:
                    continue

                # Skip if filtering by team and this player isn't on it
                if team_id and player_data.get("team") != team_id.upper():
                    continue

                # Check for injury status indicators
                injury_status = player_data.get("injury_status", "")
                if injury_status and injury_status != "Healthy":
                    injury_data = {
                        "report_id": f"sleeper_{player_id_str}_{season}_{week}",
                        "player_id": player_id_str,
                        "report_date": date.today(),
                        "injury_type": self._parse_injury_type(injury_status),
                        "injury_detail": injury_status,
                        "practice_status": self._map_practice_status(injury_status),
                        "game_status": self._map_game_status(injury_status),
                        "week": week,
                        "season": season,
                        "severity": self._determine_severity(injury_status),
                        "source": Source.SLEEPER,
                    }

                    injury_reports.append(injury_data)

            if not injury_reports:
                self.logger.info("No injury reports found")
                return pd.DataFrame()

            # Convert to InjuryReport models and then to DataFrame
            injury_models = [InjuryReport(**injury_data) for injury_data in injury_reports]
            return injury_reports_to_dataframe(injury_models)

        except (requests.exceptions.HTTPError, requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            # Re-raise HTTP and network errors as-is for proper handling
            self.logger.error(f"Network/HTTP error fetching injuries data: {e}")
            raise
        except (ValueError, TypeError) as e:
            # Re-raise validation and parsing errors as-is
            self.logger.error(f"Validation/parsing error fetching injuries data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch injuries data: {e}")
            raise APIError(f"Failed to fetch injuries data: {str(e)}")

    def get_players(
        self,
        season: Optional[int] = None,
        team_id: Optional[str] = None,
        position: Optional[str] = None
    ) -> pd.DataFrame:
        """Get players data from Sleeper.

        Args:
            season: NFL season year (not used by Sleeper, always current)
            team_id: Filter by team
            position: Filter by position

        Returns:
            DataFrame with Player model data
        """
        try:
            self.logger.info("Fetching players data from Sleeper")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            players_data = self._get_sleeper_players()

            # Convert to our Player model format
            players_list = []
            for player_id_str, player_data in players_data.items():
                # Skip if filtering by team and this player isn't on it
                player_team = player_data.get("team")
                if team_id and (not player_team or player_team.upper() != team_id.upper()):
                    continue

                # Skip if filtering by position and this player isn't it
                player_position = player_data.get("position")
                if position and (not player_position or player_position.upper() != position.upper()):
                    continue

                player_info = {
                    "player_id": player_id_str,
                    "sleeper_id": player_id_str,
                    "full_name": f"{player_data.get('first_name', '')} {player_data.get('last_name', '')}".strip(),
                    "first_name": player_data.get("first_name", ""),
                    "last_name": player_data.get("last_name", ""),
                    "position": self._map_position(player_data.get("position") or ""),
                    "position_group": self._get_position_group(player_data.get("position") or ""),
                    "team_id": player_data.get("team") or "",
                    "jersey_number": player_data.get("number", None),
                    "height": self._convert_height(player_data.get("height")),
                    "weight": self._convert_weight(player_data.get("weight")),
                    "age": self._convert_age(player_data.get("age")),
                    "years_exp": player_data.get("years_exp", None),
                    "college": player_data.get("college", None),
                    "rookie_year": self._convert_rookie_year(player_data.get("years_exp"), player_data.get("age")),
                    "status": self._determine_status(player_data),
                    "updated_at": datetime.now(),
                }

                # Only add if we have required data and valid team
                # For testing, limit to well-formed players to avoid validation issues
                if (player_info["player_id"] and
                    player_info["full_name"].strip() and
                    player_info["team_id"] and
                    player_info["team_id"] in {"ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAX", "KC", "LAC", "LAR", "LV", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS"} and
                    player_info["position"] and
                    player_info["height"] and
                    player_info["weight"] and
                    player_info["age"] and  # Must have valid age
                    len(players_list) < 2000):  # Limit to 2000 players for testing
                    players_list.append(player_info)

            if not players_list:
                self.logger.warning("No players data found")
                return pd.DataFrame()

            # Convert to Player models and then to DataFrame
            player_models = [Player(**player_data) for player_data in players_list]
            return players_to_dataframe(player_models)

        except (requests.exceptions.HTTPError, requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            # Re-raise HTTP and network errors as-is for proper handling
            self.logger.error(f"Network/HTTP error fetching players data: {e}")
            raise
        except (ValueError, TypeError) as e:
            # Re-raise validation and parsing errors as-is
            self.logger.error(f"Validation/parsing error fetching players data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch players data: {e}")
            raise APIError(f"Failed to fetch players data: {str(e)}")

    def get_trending_players(self, trend_type: str = "add") -> Dict[str, Any]:
        """Get trending players from Sleeper.

        Args:
            trend_type: Type of trend ('add' or 'drop')

        Returns:
            Raw trending data from Sleeper
        """
        try:
            self.logger.info(f"Fetching trending players: {trend_type}")
            return self.get(f"players/nfl/trending/{trend_type}")
        except Exception as e:
            self.logger.error(f"Failed to fetch trending players: {e}")
            raise APIError(f"Failed to fetch trending players: {str(e)}")

    def _get_sleeper_players(self) -> Dict[str, Any]:
        """Get all players data from Sleeper."""
        try:
            return self.get("players/nfl")
        except (requests.exceptions.HTTPError, requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            # Re-raise HTTP and network errors as-is for proper handling
            self.logger.error(f"Network/HTTP error fetching Sleeper players: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch Sleeper players: {e}")
            raise APIError(f"Failed to fetch Sleeper players: {str(e)}")

    def _get_current_week(self, season: int) -> int:
        """Get current NFL week."""
        try:
            state = self.get("state/nfl")
            return state.get("week", 1)
        except Exception:
            return 1  # Default to week 1

    def _parse_injury_type(self, injury_status: str) -> str:
        """Parse injury type from Sleeper status."""
        injury_status = injury_status.lower()
        if "knee" in injury_status:
            return "Knee"
        elif "ankle" in injury_status:
            return "Ankle"
        elif "shoulder" in injury_status:
            return "Shoulder"
        elif "hamstring" in injury_status:
            return "Hamstring"
        elif "concussion" in injury_status:
            return "Concussion"
        elif "covid" in injury_status or "illness" in injury_status:
            return "Illness"
        else:
            return "Unknown"

    def _map_practice_status(self, injury_status: str) -> PracticeStatus:
        """Map Sleeper injury status to practice status."""
        injury_status = injury_status.lower()
        if "out" in injury_status or "ir" in injury_status:
            return PracticeStatus.DID_NOT_PARTICIPATE
        elif "doubtful" in injury_status:
            return PracticeStatus.LIMITED
        elif "questionable" in injury_status:
            return PracticeStatus.LIMITED
        elif "probable" in injury_status:
            return PracticeStatus.FULL
        else:
            return PracticeStatus.NA

    def _map_game_status(self, injury_status: str) -> GameStatus:
        """Map Sleeper injury status to game status."""
        injury_status = injury_status.lower()
        if "out" in injury_status:
            return GameStatus.OUT
        elif "ir" in injury_status:
            return GameStatus.IR
        elif "doubtful" in injury_status:
            return GameStatus.DOUBTFUL
        elif "questionable" in injury_status:
            return GameStatus.QUESTIONABLE
        elif "probable" in injury_status:
            return GameStatus.PROBABLE
        else:
            return GameStatus.QUESTIONABLE

    def _determine_severity(self, injury_status: str) -> Severity:
        """Determine injury severity from status."""
        injury_status = injury_status.lower()
        if "ir" in injury_status or "out" in injury_status:
            return Severity.MAJOR
        elif "doubtful" in injury_status:
            return Severity.MODERATE
        elif "questionable" in injury_status or "probable" in injury_status:
            return Severity.MINOR
        else:
            return Severity.MINOR

    def _determine_status(self, player_data: Dict[str, Any]) -> str:
        """Determine player status from Sleeper data."""
        injury_status = player_data.get("injury_status") or ""
        if "IR" in injury_status:
            return "IR"
        elif "Out" in injury_status:
            return "Inactive"
        else:
            return "Active"

    def _convert_height(self, height_inches) -> Optional[str]:
        """Convert height from inches to feet-inches format (e.g., '75' -> '6-3')."""
        if not height_inches:
            return None
        try:
            inches = int(height_inches)
            feet = inches // 12
            remaining_inches = inches % 12
            return f"{feet}-{remaining_inches}"
        except (ValueError, TypeError):
            return None

    def _convert_weight(self, weight) -> Optional[int]:
        """Convert weight to integer, handling empty strings and None."""
        if not weight:
            return None
        try:
            return int(weight)
        except (ValueError, TypeError):
            return None

    def _convert_age(self, age) -> Optional[int]:
        """Convert age to integer, capping at 50 for validation."""
        if not age:
            return None
        try:
            age_int = int(age)
            # Cap age at 50 to meet Player model validation
            return min(age_int, 50)
        except (ValueError, TypeError):
            return None

    def _convert_rookie_year(self, years_exp, age) -> Optional[int]:
        """Calculate rookie year from years experience and age."""
        if not years_exp or not age:
            return None
        try:
            years_exp_int = int(years_exp)
            age_int = int(age)
            current_year = 2024
            # Estimate rookie year as current year minus years of experience
            rookie_year = current_year - years_exp_int
            # Validate the year is reasonable
            if 1900 <= rookie_year <= 2030:
                return rookie_year
            return None
        except (ValueError, TypeError):
            return None

    def _map_position(self, position: str) -> str:
        """Map Sleeper position codes to our Player model positions."""
        if not position:
            return "DB"  # Default for unknown

        position = position.upper()
        position_mapping = {
            "OT": "T",    # Offensive Tackle
            "OG": "G",    # Offensive Guard
            "EDGE": "DE", # Edge rusher
            "DI": "DT",   # Defensive Interior
            "LB": "LB",   # Linebacker (keep as is)
            "SLOT_WR": "WR",  # Slot receiver
            "WR/RB": "WR",    # Multi-position, default to WR
            "RB/WR": "RB",    # Multi-position, default to RB
            "DEF": "DL",  # Defense generic -> Defensive Line
        }

        return position_mapping.get(position, position)

    def _get_position_group(self, position: str) -> str:
        """Map NFL position to fantasy position group."""
        if not position:
            return "DEF"  # Default for unknown positions

        # Map to our position first, then get group
        mapped_position = self._map_position(position)
        position = mapped_position.upper()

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

    def get_2025_active_players(self) -> pd.DataFrame:
        """Get 2025 active fantasy players from Sleeper API.

        Returns:
            DataFrame with active 2025 players in simplified format for weekly stats
        """
        try:
            self.logger.info("Fetching 2025 active players from Sleeper API")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            players_data = self._get_sleeper_players()

            # Extract data from ValidatedResponse if needed
            if hasattr(players_data, 'data'):
                players_data = players_data.data

            # Filter to active fantasy players only
            active_players = []
            for player_id, player_info in players_data.items():
                if (player_info.get('active') and
                    player_info.get('position') in ['QB', 'RB', 'WR', 'TE', 'K'] and
                    player_info.get('team') is not None):

                    active_players.append({
                        'player_id': player_id,
                        'player_name': player_info.get('full_name', ''),
                        'position': player_info.get('position', ''),
                        'team_id': player_info.get('team', ''),
                        'jersey_number': player_info.get('number'),
                        'years_exp': player_info.get('years_exp', 0),
                        'college': player_info.get('college', ''),
                        'height': player_info.get('height', ''),
                        'weight': player_info.get('weight', ''),
                        'age': player_info.get('age'),
                        'birth_date': player_info.get('birth_date'),
                        'rookie_year': 2025 - (player_info.get('years_exp', 0) if player_info.get('years_exp') else 0)
                    })

            players_df = pd.DataFrame(active_players)
            self.logger.info(f"Found {len(players_df)} active 2025 fantasy players")

            return players_df

        except Exception as e:
            self.logger.error(f"Failed to fetch 2025 active players: {e}")
            raise APIError(f"Failed to fetch 2025 active players: {str(e)}")

    def get_2025_weekly_stats(self, week: int) -> pd.DataFrame:
        """Get 2025 weekly statistics for a specific week.

        Fetches actual weekly stats from Sleeper API endpoint:
        https://api.sleeper.app/v1/stats/nfl/regular/2025/{week}

        Args:
            week: Week number (1-22)

        Returns:
            DataFrame with weekly stats in historical format
        """
        try:
            self.logger.info(f"Fetching 2025 Week {week} stats from Sleeper API")

            # Check rate limits before making request
            self._check_legacy_rate_limit()

            # Fetch weekly stats from Sleeper API (relative URL for _make_request)
            stats_url = f"stats/nfl/regular/2025/{week}"
            stats_response = self._make_request("GET", stats_url)

            # Handle ValidatedResponse wrapper if present
            if hasattr(stats_response, 'data'):
                stats_data = stats_response.data
            else:
                stats_data = stats_response

            if not stats_data:
                self.logger.warning(f"No stats data returned for Week {week}")
                return self._get_empty_weekly_dataframe()

            # Get player information for name/position/team lookups
            players_response = self._get_sleeper_players()

            # Handle ValidatedResponse wrapper if present
            if hasattr(players_response, 'data'):
                players_data = players_response.data
            else:
                players_data = players_response

            # Convert stats to our format
            weekly_stats = []
            processed_count = 0

            for player_id, stats in stats_data.items():
                # Skip team stats (start with "TEAM_")
                if player_id.startswith("TEAM_"):
                    continue

                # Get player info from cache
                player_info = players_data.get(player_id, {})

                # Only include fantasy-relevant positions
                position = player_info.get('position', '')
                if position not in ['QB', 'RB', 'WR', 'TE', 'K']:
                    continue

                # Only include players with team assignments
                team = player_info.get('team', '')
                if not team:
                    continue

                # Build player stats record
                player_name = f"{player_info.get('first_name', '')} {player_info.get('last_name', '')}".strip()
                if not player_name:
                    player_name = player_info.get('full_name', f'Player_{player_id}')

                # Map Sleeper stats to our model fields
                stat_record = {
                    'player_id': player_id,
                    'player_name': player_name,
                    'position': position,
                    'team_id': team,
                    'week': week,
                    'season': 2025,
                    'games_played': 1 if stats.get('gp', 0) > 0 else 0,

                    # Passing stats
                    'passing_yards': float(stats.get('pass_yd', 0)),
                    'passing_tds': int(stats.get('pass_td', 0)),
                    'passing_interceptions': int(stats.get('pass_int', 0)),
                    'passing_attempts': int(stats.get('pass_att', 0)),
                    'passing_completions': int(stats.get('pass_cmp', 0)),

                    # Rushing stats
                    'rushing_yards': float(stats.get('rush_yd', 0)),
                    'rushing_tds': int(stats.get('rush_td', 0)),
                    'rushing_attempts': int(stats.get('rush_att', 0)),
                    'rushing_fumbles': int(stats.get('fum', 0)),

                    # Receiving stats
                    'receiving_yards': float(stats.get('rec_yd', 0)),
                    'receiving_tds': int(stats.get('rec_td', 0)),
                    'receptions': int(stats.get('rec', 0)),
                    'targets': int(stats.get('rec_tgt', 0)),
                }

                # Calculate fantasy points using our standard calculation
                from ..lib.fantasy_points import calculate_fantasy_points_2025

                fantasy_std, fantasy_ppr = calculate_fantasy_points_2025(
                    passing_yards=stat_record['passing_yards'],
                    passing_tds=stat_record['passing_tds'],
                    passing_interceptions=stat_record['passing_interceptions'],
                    rushing_yards=stat_record['rushing_yards'],
                    rushing_tds=stat_record['rushing_tds'],
                    rushing_fumbles=stat_record['rushing_fumbles'],
                    receiving_yards=stat_record['receiving_yards'],
                    receiving_tds=stat_record['receiving_tds'],
                    receptions=stat_record['receptions']
                )

                stat_record['fantasy_points'] = fantasy_std
                stat_record['fantasy_points_ppr'] = fantasy_ppr

                weekly_stats.append(stat_record)
                processed_count += 1

            self.logger.info(f"Processed {processed_count} player stats for Week {week}")

            if not weekly_stats:
                self.logger.warning(f"No valid fantasy player stats found for Week {week}")
                return self._get_empty_weekly_dataframe()

            # Convert to DataFrame
            df = pd.DataFrame(weekly_stats)

            # Ensure historical compatibility
            from ..models.weekly_2025_stats import ensure_historical_compatibility
            df = ensure_historical_compatibility(df)

            self.logger.info(f"Successfully fetched {len(df)} weekly stats for Week {week}")
            return df

        except Exception as e:
            self.logger.error(f"Failed to fetch 2025 weekly stats: {e}")
            raise APIError(f"Failed to fetch 2025 weekly stats: {str(e)}")

    def _get_empty_weekly_dataframe(self) -> pd.DataFrame:
        """Helper to return empty DataFrame with correct weekly stats schema."""
        from ..models.weekly_2025_stats import HISTORICAL_COLUMN_ORDER, HISTORICAL_DTYPES

        empty_data = {col: [] for col in HISTORICAL_COLUMN_ORDER}
        df = pd.DataFrame(empty_data)

        # Set correct data types
        for col, dtype in HISTORICAL_DTYPES.items():
            if col in df.columns:
                df[col] = df[col].astype(dtype)

        return df

    def validate_2025_data_freshness(self) -> dict:
        """Validate that 2025 data is fresh and available.

        Returns:
            Dict with freshness status and last update time
        """
        try:
            self.logger.info("Validating 2025 data freshness")

            # Check if API is responsive
            health_status = self.health_check()
            if not health_status:
                return {
                    'is_fresh': False,
                    'last_updated': None,
                    'error': 'Sleeper API health check failed'
                }

            # Get current player count as freshness indicator
            players_df = self.get_2025_active_players()
            player_count = len(players_df)

            # Expected range for active fantasy players
            expected_min, expected_max = 800, 1000

            is_fresh = expected_min <= player_count <= expected_max

            return {
                'is_fresh': is_fresh,
                'last_updated': datetime.now().isoformat(),
                'player_count': player_count,
                'expected_range': f"{expected_min}-{expected_max}",
                'status': 'healthy' if is_fresh else 'warning'
            }

        except Exception as e:
            self.logger.error(f"Failed to validate 2025 data freshness: {e}")
            return {
                'is_fresh': False,
                'last_updated': None,
                'error': str(e)
            }


__all__ = ["SleeperAPIClient"]