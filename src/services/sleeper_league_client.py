"""
Sleeper League API client for fantasy league data.

Extends Feature 003's SleeperEnhancedClient to add league-specific endpoints:
- League metadata
- Team rosters
- Weekly matchups
- User league discovery

Reuses rate limiting and error handling from Feature 003.
"""

import logging
from typing import Dict, List, Optional
import requests

from src.services.sleeper_enhanced_client import SleeperEnhancedClient


logger = logging.getLogger(__name__)


class LeagueNotFoundException(Exception):
    """Raised when a league is not found (404)."""
    pass


class SleeperLeagueClient(SleeperEnhancedClient):
    """
    Sleeper API client for league operations.

    Extends SleeperEnhancedClient (Feature 003) to add league-specific methods.
    Inherits rate limiting (900 req/min) and circuit breaker patterns.
    """

    def get_league_metadata(self, league_id: str) -> Dict:
        """
        Get league metadata.

        Args:
            league_id: Sleeper league ID

        Returns:
            Dict: League metadata including name, settings, roster positions

        Raises:
            LeagueNotFoundException: If league doesn't exist (404)
            requests.RequestException: For other API errors
        """
        url = f"{self.base_url}/league/{league_id}"
        
        try:
            response = self.session.get(url, timeout=10)
            
            if response.status_code == 404:
                raise LeagueNotFoundException(f"League {league_id} not found")
            
            response.raise_for_status()
            data = response.json()
            
            if data is None:
                raise LeagueNotFoundException(f"League {league_id} not found (null response)")
            
            logger.info(f"Fetched metadata for league {league_id}: {data.get('name', 'Unknown')}")
            return data
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching league {league_id} metadata")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching league {league_id} metadata: {e}")
            raise

    def get_league_rosters(self, league_id: str) -> List[Dict]:
        """
        Get all rosters for a league.

        Args:
            league_id: Sleeper league ID

        Returns:
            List[Dict]: List of roster objects with owner, players, settings

        Raises:
            requests.RequestException: For API errors
        """
        url = f"{self.base_url}/league/{league_id}/rosters"
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"Fetched {len(data)} rosters for league {league_id}")
            return data
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching rosters for league {league_id}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching rosters for league {league_id}: {e}")
            raise

    def get_league_matchups(self, league_id: str, week: int) -> List[Dict]:
        """
        Get matchups for a specific week.

        Args:
            league_id: Sleeper league ID
            week: NFL week number (1-18)

        Returns:
            List[Dict]: List of matchup objects with roster_id, points, starters

        Raises:
            requests.RequestException: For API errors
        """
        url = f"{self.base_url}/league/{league_id}/matchups/{week}"
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"Fetched {len(data)} matchups for league {league_id} week {week}")
            return data
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching matchups for league {league_id} week {week}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching matchups for league {league_id} week {week}: {e}")
            raise

    def get_league_transactions(self, league_id: str, week: int) -> List[Dict]:
        """
        Get transactions (adds/drops/trades) for a specific week.

        Args:
            league_id: Sleeper league ID
            week: NFL week number (1-18)

        Returns:
            List[Dict]: List of transaction objects

        Raises:
            requests.RequestException: For API errors
        """
        url = f"{self.base_url}/league/{league_id}/transactions/{week}"
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"Fetched {len(data)} transactions for league {league_id} week {week}")
            return data
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching transactions for league {league_id} week {week}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching transactions for league {league_id} week {week}: {e}")
            raise

    def get_user_leagues(self, user_id: str, season: str) -> List[str]:
        """
        Get all league IDs for a user in a specific season.

        Args:
            user_id: Sleeper user ID (numeric string)
            season: Season year (e.g., "2025")

        Returns:
            List[str]: List of league IDs user is in for this season

        Raises:
            requests.RequestException: For API errors
        """
        url = f"{self.base_url}/user/{user_id}/leagues/nfl/{season}"
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Extract league IDs from response
            league_ids = [league["league_id"] for league in data]
            
            logger.info(f"User {user_id} has {len(league_ids)} leagues in {season}")
            return league_ids
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching leagues for user {user_id} season {season}")
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching leagues for user {user_id} season {season}: {e}")
            raise
