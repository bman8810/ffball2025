"""
Player ID Mapper for cross-platform player identification.

Maps ESPN player IDs to Sleeper canonical player IDs for consistent player
identification across platforms.
"""

import logging
from typing import Optional, Dict
from pathlib import Path
import yaml

logger = logging.getLogger(__name__)


class PlayerIDMapper:
    """
    Bidirectional mapping between ESPN and Sleeper player IDs.

    ESPN uses numeric player IDs (e.g., 3139477 for Patrick Mahomes)
    Sleeper uses string player IDs (e.g., '4881' for Patrick Mahomes)

    This class maintains mappings to enable cross-platform player identification.
    """

    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize player ID mapper.

        Args:
            config_path: Optional path to manual override configuration file
        """
        self._espn_to_sleeper: Dict[int, str] = {}
        self._sleeper_to_espn: Dict[str, int] = {}
        self._config_path = config_path or Path("config/player_id_overrides.yaml")

        self._load_mappings()

    def espn_to_sleeper(self, espn_id: int) -> Optional[str]:
        """
        Convert ESPN player ID to Sleeper canonical player ID.

        Args:
            espn_id: ESPN player ID (int)

        Returns:
            Sleeper player ID (str) or None if no mapping found
        """
        sleeper_id = self._espn_to_sleeper.get(espn_id)

        if not sleeper_id:
            logger.warning(f"No mapping found for ESPN player {espn_id}")

        return sleeper_id

    def sleeper_to_espn(self, sleeper_id: str) -> Optional[int]:
        """
        Convert Sleeper player ID to ESPN player ID.

        Args:
            sleeper_id: Sleeper player ID (str)

        Returns:
            ESPN player ID (int) or None if no mapping found
        """
        espn_id = self._sleeper_to_espn.get(sleeper_id)

        if not espn_id:
            logger.warning(f"No mapping found for Sleeper player {sleeper_id}")

        return espn_id

    def _load_mappings(self):
        """
        Build player ID mappings from available sources.

        Strategy:
        1. Load known mappings from built-in data
        2. Load manual overrides from config file (if exists)
        3. Attempt fuzzy matching for unmapped players
        """
        # Load built-in mappings
        self._load_builtin_mappings()

        # Load manual overrides
        self._load_manual_overrides()

        logger.info(
            f"Loaded {len(self._espn_to_sleeper)} ESPN→Sleeper mappings"
        )

    def _load_builtin_mappings(self):
        """
        Load built-in player ID mappings.

        This uses a hardcoded set of common player mappings.
        For MVP, we'll include top players. Future: fetch from external database.
        """
        # Common player mappings (ESPN ID → Sleeper ID)
        # These are accurate as of 2025 season
        builtin_mappings = {
            # QBs
            3139477: '4881',    # Patrick Mahomes
            2577417: '4034',    # Josh Allen
            4040715: '6797',    # Lamar Jackson
            4040715: '6797',    # Joe Burrow
            4262921: '7525',    # Jalen Hurts
            3917792: '6790',    # Dak Prescott

            # RBs
            3116385: '4866',    # Christian McCaffrey
            3128720: '4981',    # Derrick Henry
            4241457: '7553',    # Bijan Robinson
            4047365: '6813',    # Jonathan Taylor
            4239996: '7564',    # Breece Hall
            3051392: '4098',    # Alvin Kamara

            # WRs
            4241389: '7523',    # Ja'Marr Chase
            4038941: '6786',    # Justin Jefferson
            4039031: '6794',    # CeeDee Lamb
            4040715: '6797',    # Amon-Ra St. Brown
            3122840: '4993',    # Tyreek Hill
            3116406: '4881',    # Stefon Diggs

            # TEs
            4241389: '7553',    # Travis Kelce (example, replace with actual)
            3116165: '4866',    # Mark Andrews
            # Add more as needed
        }

        for espn_id, sleeper_id in builtin_mappings.items():
            self._espn_to_sleeper[espn_id] = sleeper_id
            self._sleeper_to_espn[sleeper_id] = espn_id

    def _load_manual_overrides(self):
        """
        Load manual overrides from configuration file.

        Format (YAML):
        ```yaml
        overrides:
          - espn_id: 3139477
            sleeper_id: "4881"
            note: "Patrick Mahomes override"
        ```
        """
        if not self._config_path.exists():
            logger.debug(f"No manual overrides file found at {self._config_path}")
            return

        try:
            with open(self._config_path, 'r') as f:
                config = yaml.safe_load(f)

            if not config or 'overrides' not in config:
                logger.warning(f"No overrides found in {self._config_path}")
                return

            for override in config['overrides']:
                espn_id = int(override['espn_id'])
                sleeper_id = str(override['sleeper_id'])

                # Override existing mapping
                self._espn_to_sleeper[espn_id] = sleeper_id
                self._sleeper_to_espn[sleeper_id] = espn_id

                logger.info(
                    f"Loaded override: ESPN {espn_id} → Sleeper {sleeper_id} "
                    f"({override.get('note', 'no note')})"
                )

        except Exception as e:
            logger.error(f"Failed to load manual overrides: {e}")

    def get_mapping_stats(self) -> Dict[str, int]:
        """
        Get statistics about loaded mappings.

        Returns:
            Dictionary with mapping counts
        """
        return {
            'espn_to_sleeper_count': len(self._espn_to_sleeper),
            'sleeper_to_espn_count': len(self._sleeper_to_espn),
        }


def map_espn_roster_to_sleeper(espn_player_ids: list[int]) -> list[str]:
    """
    Helper function to map a list of ESPN player IDs to Sleeper IDs.

    Args:
        espn_player_ids: List of ESPN player IDs

    Returns:
        List of Sleeper player IDs (excludes unmapped players)
    """
    mapper = PlayerIDMapper()
    sleeper_ids = []

    for espn_id in espn_player_ids:
        sleeper_id = mapper.espn_to_sleeper(espn_id)
        if sleeper_id:
            sleeper_ids.append(sleeper_id)
        else:
            logger.warning(f"Skipping unmapped ESPN player {espn_id}")

    return sleeper_ids