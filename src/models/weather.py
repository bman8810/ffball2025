"""
Weather data models and utilities.

This module provides data models and utility functions for weather data.
"""

import pandas as pd
import pandera as pa
from typing import List, Dict, Any
from pydantic import BaseModel

from src.models.weather_condition import WeatherCondition


class WeatherConditionSchema(pa.DataFrameModel):
    """Schema for weather condition DataFrame validation."""

    game_id: pa.typing.Series[str] = pa.Field(description="Unique game identifier")
    temperature: pa.typing.Series[float] = pa.Field(ge=-50, le=150, description="Temperature in Fahrenheit")
    humidity: pa.typing.Series[float] = pa.Field(ge=0, le=100, description="Humidity percentage")
    wind_speed: pa.typing.Series[float] = pa.Field(ge=0, description="Wind speed in MPH")
    precipitation: pa.typing.Series[float] = pa.Field(ge=0, description="Precipitation in inches")
    conditions: pa.typing.Series[str] = pa.Field(description="Weather conditions description")


def weather_conditions_to_dataframe(weather_conditions: List[WeatherCondition]) -> pd.DataFrame:
    """
    Convert list of WeatherCondition objects to DataFrame.

    Args:
        weather_conditions: List of WeatherCondition objects

    Returns:
        DataFrame with weather data

    Raises:
        pa.errors.SchemaError: If data doesn't match expected schema
    """
    if not weather_conditions:
        return pd.DataFrame()

    # Convert to DataFrame
    data = []
    for condition in weather_conditions:
        data.append({
            "game_id": condition.game_id,
            "temperature": condition.temperature,
            "humidity": condition.humidity,
            "wind_speed": condition.wind_speed,
            "precipitation": condition.precipitation,
            "conditions": condition.conditions
        })

    df = pd.DataFrame(data)

    # Validate against schema
    validated_df = WeatherConditionSchema.validate(df)

    return validated_df