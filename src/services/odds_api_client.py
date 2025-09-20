"""The Odds API client with rate limiting and Vegas lines integration."""

import os
import logging
import requests
from typing import List, Optional, Dict, Any
import pandas as pd
from datetime import datetime, date

from .enhanced_base_client import EnhancedBaseAPIClient, APIError, DataNotFoundError
from ..models.vegas_line import VegasLine, vegas_lines_to_dataframe, Sportsbook, LineType
from ..lib.error_handling.retry_config import RetryConfig


class OddsAPIClient(EnhancedBaseAPIClient):
    """Client for The Odds API with rate limiting."""

    def __init__(self, api_key: Optional[str] = None, allow_missing_key: bool = False):
        """Initialize Odds API client.

        Args:
            api_key: The Odds API key (gets from environment if not provided)
            allow_missing_key: If True, allows initialization without an API key (for testing)
        """
        if api_key is None:
            api_key = os.getenv("THE_ODDS_API_KEY")

        if not api_key and not allow_missing_key:
            raise APIError(
                "The Odds API key not found. Set THE_ODDS_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self._api_key_available = bool(api_key)

        # The Odds API has a 500 requests/month limit on free tier
        # Use conservative retry configuration due to low quota
        retry_config = RetryConfig.for_odds_api()

        super().__init__(
            base_url="https://api.the-odds-api.com/v4",
            api_key=api_key,
            rate_limit_requests=500,   # 500 requests per month
            rate_limit_period=2629746,  # 30.44 days in seconds (average month)
            timeout=30,
            retry_config=retry_config,
            enable_circuit_breaker=True,
            enable_rate_limiting=True,
            enable_health_monitoring=True,
            enable_error_tracking=True,
            validate_responses=True,
        )

        # Override auth headers for The Odds API
        self.session.headers.update({
            "User-Agent": "NFL-Data-Ingestion-System/1.0",
        })

    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for The Odds API."""
        return {}  # The Odds API uses query parameter for auth

    def _validate_sport_parameter(self, sport_key: str) -> None:
        """Validate that the sport parameter is valid."""
        valid_sports = {
            "americanfootball_nfl",
            "americanfootball_ncaaf",
            "basketball_nba",
            "basketball_ncaab",
            "baseball_mlb",
            "icehockey_nhl",
            "soccer_epl",
            "soccer_uefa_champs_league"
        }

        if sport_key not in valid_sports:
            raise ValueError(f"Invalid sport parameter: {sport_key}. Valid options: {', '.join(valid_sports)}")

    def _make_odds_request(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Make request to The Odds API with API key as query parameter."""
        # Add API key as query parameter
        params = params or {}
        params["apiKey"] = self.api_key

        # Use _make_request_with_retry for robust error handling
        return self._make_request_with_retry("GET", endpoint, params=params, validate_response=False)

    def health_check(self) -> bool:
        """Check if The Odds API is accessible."""
        try:
            # Try to get sports list (this should be a lightweight request)
            response = self._make_odds_request("sports", {"all": "false"})
            return isinstance(response, list) and len(response) > 0
        except Exception as e:
            self.logger.error(f"The Odds API health check failed: {e}")
            return False

    def get_odds(
        self,
        sport_key: str = "americanfootball_nfl",
        sport: Optional[str] = None,  # Alias for sport_key for test compatibility
        regions: str = "us",
        markets: str = "h2h,spreads,totals",
        odds_format: str = "american",
        date_format: str = "iso"
    ) -> pd.DataFrame:
        """Get current odds for NFL games.

        Args:
            sport_key: Sport identifier (default: americanfootball_nfl)
            regions: Regions for odds (default: us)
            markets: Markets to include (default: h2h,spreads,totals)
            odds_format: Format for odds (default: american)
            date_format: Date format (default: iso)

        Returns:
            DataFrame with VegasLine model data
        """
        try:
            # Handle sport parameter alias
            if sport is not None:
                sport_key = sport

            # Validate sport parameter
            self._validate_sport_parameter(sport_key)

            self.logger.info(f"Fetching odds for {sport_key}")

            # Rate limiting and circuit breaker checks are handled automatically by EnhancedBaseAPIClient

            response = self._make_odds_request(
                f"sports/{sport_key}/odds",
                {
                    "regions": regions,
                    "markets": markets,
                    "oddsFormat": odds_format,
                    "dateFormat": date_format,
                }
            )

            if not isinstance(response, list):
                raise APIError("Expected list response from The Odds API")

            # Convert to VegasLine models
            vegas_lines = []
            for game in response:
                game_id = self._generate_game_id(game)

                for bookmaker in game.get("bookmakers", []):
                    sportsbook_name = bookmaker.get("title", "Unknown")

                    for market in bookmaker.get("markets", []):
                        market_key = market.get("key", "")

                        # Process different market types
                        if market_key == "h2h":  # Moneyline
                            lines = self._process_moneyline_market(
                                game_id, sportsbook_name, market, game
                            )
                            vegas_lines.extend(lines)
                        elif market_key == "spreads":  # Point spreads
                            lines = self._process_spread_market(
                                game_id, sportsbook_name, market, game
                            )
                            vegas_lines.extend(lines)
                        elif market_key == "totals":  # Over/under
                            lines = self._process_totals_market(
                                game_id, sportsbook_name, market, game
                            )
                            vegas_lines.extend(lines)

            if not vegas_lines:
                self.logger.warning("No vegas lines data found")
                return pd.DataFrame()

            return vegas_lines_to_dataframe(vegas_lines)

        except (requests.exceptions.HTTPError, requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            # Re-raise HTTP and network errors as-is for proper handling
            self.logger.error(f"Network/HTTP error fetching odds data: {e}")
            raise
        except (ValueError, TypeError) as e:
            # Re-raise validation and parsing errors as-is
            self.logger.error(f"Validation/parsing error fetching odds data: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Failed to fetch odds data: {e}")
            raise APIError(f"Failed to fetch odds data: {str(e)}")

    def get_game_lines(self, game_id: str) -> pd.DataFrame:
        """Get odds for a specific game.

        Args:
            game_id: Specific game identifier

        Returns:
            DataFrame with VegasLine model data for the game
        """
        # Get all odds and filter by game_id
        all_odds = self.get_odds()
        return all_odds[all_odds['game_id'] == game_id]

    def get_historical_odds(
        self,
        sport_key: str = "americanfootball_nfl",
        start_date: Optional[date] = None,
        end_date: Optional[date] = None
    ) -> pd.DataFrame:
        """Get historical odds data.

        Note: Historical odds require a paid plan on The Odds API.

        Args:
            sport_key: Sport identifier
            start_date: Start date for historical data
            end_date: End date for historical data

        Returns:
            DataFrame with historical VegasLine data
        """
        try:
            self.logger.info(f"Fetching historical odds for {sport_key}")

            params = {}
            if start_date:
                params["date"] = start_date.isoformat()

            response = self._make_odds_request(
                f"sports/{sport_key}/odds-history",
                params
            )

            # This would need to be implemented based on The Odds API historical format
            # For now, return empty DataFrame since historical data requires paid plan
            self.logger.warning("Historical odds require paid plan")
            return pd.DataFrame()

        except Exception as e:
            self.logger.error(f"Failed to fetch historical odds: {e}")
            raise APIError(f"Failed to fetch historical odds: {str(e)}")

    def _generate_game_id(self, game_data: Dict[str, Any]) -> str:
        """Generate a consistent game ID from The Odds API game data."""
        # Use The Odds API game ID or generate from teams
        api_game_id = game_data.get("id", "")
        if api_game_id:
            return f"odds_{api_game_id}"

        # Fallback to team-based ID
        home_team = game_data.get("home_team", "UNK")
        away_team = game_data.get("away_team", "UNK")
        commence_time = game_data.get("commence_time", "")
        return f"odds_{away_team}_{home_team}_{commence_time}"

    def _process_moneyline_market(
        self,
        game_id: str,
        sportsbook: str,
        market: Dict[str, Any],
        game: Dict[str, Any]
    ) -> List[VegasLine]:
        """Process moneyline market data."""
        outcomes = market.get("outcomes", [])
        if len(outcomes) != 2:
            return []

        # Find home and away outcomes
        home_team = game.get("home_team", "")
        home_outcome = next((o for o in outcomes if o.get("name") == home_team), None)
        away_outcome = next((o for o in outcomes if o.get("name") != home_team), None)

        if not home_outcome or not away_outcome:
            return []

        line = VegasLine(
            line_id=f"{game_id}_{sportsbook}_moneyline",
            game_id=game_id,
            sportsbook=sportsbook,
            line_type=LineType.MONEYLINE,
            home_odds=int(home_outcome.get("price", 0)),
            away_odds=int(away_outcome.get("price", 0)),
            timestamp=datetime.fromisoformat(
                game.get("commence_time", "").replace("Z", "+00:00")
            ),
            is_live=False,
        )

        return [line]

    def _process_spread_market(
        self,
        game_id: str,
        sportsbook: str,
        market: Dict[str, Any],
        game: Dict[str, Any]
    ) -> List[VegasLine]:
        """Process point spread market data."""
        outcomes = market.get("outcomes", [])
        if len(outcomes) != 2:
            return []

        # Find home and away outcomes
        home_team = game.get("home_team", "")
        home_outcome = next((o for o in outcomes if o.get("name") == home_team), None)
        away_outcome = next((o for o in outcomes if o.get("name") != home_team), None)

        if not home_outcome or not away_outcome:
            return []

        line = VegasLine(
            line_id=f"{game_id}_{sportsbook}_spread",
            game_id=game_id,
            sportsbook=sportsbook,
            line_type=LineType.SPREAD,
            home_line=float(home_outcome.get("point", 0)),
            away_line=float(away_outcome.get("point", 0)),
            home_odds=int(home_outcome.get("price", 0)),
            away_odds=int(away_outcome.get("price", 0)),
            timestamp=datetime.fromisoformat(
                game.get("commence_time", "").replace("Z", "+00:00")
            ),
            is_live=False,
        )

        return [line]

    def _process_totals_market(
        self,
        game_id: str,
        sportsbook: str,
        market: Dict[str, Any],
        game: Dict[str, Any]
    ) -> List[VegasLine]:
        """Process totals (over/under) market data."""
        outcomes = market.get("outcomes", [])
        if len(outcomes) != 2:
            return []

        # Find over and under outcomes
        over_outcome = next((o for o in outcomes if o.get("name") == "Over"), None)
        under_outcome = next((o for o in outcomes if o.get("name") == "Under"), None)

        if not over_outcome or not under_outcome:
            return []

        line = VegasLine(
            line_id=f"{game_id}_{sportsbook}_total",
            game_id=game_id,
            sportsbook=sportsbook,
            line_type=LineType.TOTAL,
            total_points=float(over_outcome.get("point", 0)),
            over_odds=int(over_outcome.get("price", 0)),
            under_odds=int(under_outcome.get("price", 0)),
            timestamp=datetime.fromisoformat(
                game.get("commence_time", "").replace("Z", "+00:00")
            ),
            is_live=False,
        )

        return [line]


__all__ = ["OddsAPIClient"]