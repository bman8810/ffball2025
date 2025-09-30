"""
ESPN League API Client (wrapper around espn-api library).

Provides a clean interface to ESPN fantasy league data with error handling
and league type validation.
"""

import os
import logging
from typing import Optional
from espn_api.football import League


logger = logging.getLogger(__name__)


class ESPNLeagueClient:
    """
    Client for ESPN Fantasy Football league data.

    Wraps the espn-api library with:
    - Authentication handling (SWID + ESPN_S2 cookies)
    - League type detection (redraft vs keeper/dynasty)
    - Error handling with clear messages
    """

    def __init__(self, espn_s2: Optional[str] = None, swid: Optional[str] = None):
        """
        Initialize ESPN League Client.

        Args:
            espn_s2: ESPN_S2 cookie value (defaults to environment variable)
            swid: SWID cookie value (defaults to environment variable)
        """
        self.espn_s2 = espn_s2 or os.getenv("ESPN_S2", "")
        self.swid = swid or os.getenv("ESPN_SWID", "")

        if not self.espn_s2 or not self.swid:
            logger.warning(
                "ESPN credentials not configured. "
                "Set ESPN_S2 and ESPN_SWID environment variables or pass explicitly."
            )

    def get_league(
        self,
        league_id: int,
        year: int,
        espn_s2: Optional[str] = None,
        swid: Optional[str] = None
    ) -> League:
        """
        Get ESPN League object.

        Args:
            league_id: ESPN league ID (numeric)
            year: Season year
            espn_s2: Optional ESPN_S2 cookie override
            swid: Optional SWID cookie override

        Returns:
            espn_api.football.League object

        Raises:
            Exception: If authentication fails or league not found
        """
        # Use provided credentials or fall back to instance defaults
        _espn_s2 = espn_s2 or self.espn_s2
        _swid = swid or self.swid

        try:
            league = League(
                league_id=league_id,
                year=year,
                espn_s2=_espn_s2,
                swid=_swid
            )

            logger.info(
                f"Successfully connected to ESPN league {league_id} ({year})"
            )

            return league

        except Exception as e:
            logger.error(
                f"Failed to connect to ESPN league {league_id} ({year}): {e}"
            )
            raise

    def is_regular_league(self, league: League) -> bool:
        """
        Check if league is regular (redraft) format.

        Args:
            league: ESPN League object

        Returns:
            True if league is redraft/regular, False if keeper/dynasty
        """
        try:
            # Check keeper count
            keeper_count = league.settings.keeper_count
            if keeper_count > 0:
                logger.info(
                    f"League {league.league_id} is keeper league "
                    f"(keeper_count={keeper_count})"
                )
                return False

            # Check dynasty flag (if available)
            if hasattr(league.settings, 'is_dynasty') and league.settings.is_dynasty:
                logger.info(f"League {league.league_id} is dynasty league")
                return False

            logger.info(f"League {league.league_id} is regular/redraft league")
            return True

        except Exception as e:
            logger.error(
                f"Error determining league type for {league.league_id}: {e}"
            )
            # Conservative: assume non-regular if we can't determine
            return False

    def validate_league_accessibility(self, league: League) -> bool:
        """
        Validate that league is accessible with current credentials.

        Args:
            league: ESPN League object

        Returns:
            True if league data is accessible, False otherwise
        """
        try:
            # Attempt to access league data
            _ = league.teams
            _ = league.settings

            logger.info(f"League {league.league_id} is accessible")
            return True

        except Exception as e:
            logger.error(
                f"League {league.league_id} is not accessible: {e}. "
                f"This may be a private league requiring authentication."
            )
            return False