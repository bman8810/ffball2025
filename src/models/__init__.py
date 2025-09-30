"""Data models package for NFL data ingestion system."""

# from .team import Team, TeamSchema  # Temporarily disabled - conflicts with fantasy_team.py
from .player import Player, PlayerSchema
from .game import Game, GameSchema
from .player_statistics import PlayerStatistics, PlayerStatisticsSchema
from .vegas_line import VegasLine, VegasLineSchema, Sportsbook, LineType
from .injury_report import InjuryReport, InjuryReportSchema, PracticeStatus, GameStatus, Severity, Source
from .weather_condition import WeatherCondition, WeatherConditionSchema, PrecipitationType, WindDirection

__all__ = [
    # Team models
    "Team",
    "TeamSchema",

    # Player models
    "Player",
    "PlayerSchema",

    # Game models
    "Game",
    "GameSchema",

    # Player statistics models
    "PlayerStatistics",
    "PlayerStatisticsSchema",

    # Vegas line models
    "VegasLine",
    "VegasLineSchema",
    "Sportsbook",
    "LineType",

    # Injury report models
    "InjuryReport",
    "InjuryReportSchema",
    "PracticeStatus",
    "GameStatus",
    "Severity",
    "Source",

    # Weather condition models
    "WeatherCondition",
    "WeatherConditionSchema",
    "PrecipitationType",
    "WindDirection",
]