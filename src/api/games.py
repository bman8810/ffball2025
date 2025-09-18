"""
NFL Games API endpoints.

This module provides REST API endpoints for NFL game data.
"""

from typing import List, Optional
from fastapi import HTTPException

from src.models.game import Game


def get_games(season: int = 2024, week: Optional[int] = None) -> List[Game]:
    """
    Get list of NFL games.

    Args:
        season: NFL season year
        week: Optional week number

    Returns:
        List of Game objects

    Raises:
        HTTPException: If data retrieval fails
    """
    # TODO: Implement game data retrieval
    raise HTTPException(status_code=501, detail="Not implemented yet")


def get_game_by_id(game_id: str) -> Game:
    """
    Get specific game by ID.

    Args:
        game_id: Unique game identifier

    Returns:
        Game object

    Raises:
        HTTPException: If game not found or retrieval fails
    """
    # TODO: Implement game lookup by ID
    raise HTTPException(status_code=501, detail="Not implemented yet")