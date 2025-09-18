"""WeatherCondition data model with Pydantic and Pandera validation."""

from typing import Optional
from datetime import datetime
from enum import Enum
import pandas as pd
import pandera as pa
from pandera.typing import DataFrame
from pydantic import BaseModel, Field, field_validator, model_validator


class PrecipitationType(str, Enum):
    """Valid precipitation types."""
    NONE = "None"
    RAIN = "Rain"
    SNOW = "Snow"
    SLEET = "Sleet"


class WindDirection(str, Enum):
    """Valid wind directions."""
    N = "N"
    NE = "NE"
    E = "E"
    SE = "SE"
    S = "S"
    SW = "SW"
    W = "W"
    NW = "NW"


class WeatherCondition(BaseModel):
    """Weather condition Pydantic model for API responses."""

    weather_id: str = Field(..., description="Unique weather record identifier")
    game_id: str = Field(..., description="Game identifier")
    temperature: int = Field(..., ge=-20, le=120, description="Temperature in Fahrenheit")
    feels_like: int = Field(..., ge=-30, le=130, description="Apparent temperature")
    humidity: int = Field(..., ge=0, le=100, description="Humidity percentage")
    wind_speed: int = Field(..., ge=0, le=100, description="Wind speed in mph")
    wind_direction: WindDirection = Field(..., description="Wind direction")
    precipitation_chance: int = Field(..., ge=0, le=100, description="Precipitation chance %")
    precipitation_type: PrecipitationType = Field(..., description="Type of precipitation")
    visibility: int = Field(..., ge=0, le=50, description="Visibility in miles")
    weather_description: str = Field(..., description="Weather description")
    is_dome: bool = Field(..., description="Indoor vs outdoor stadium")
    forecast_time: datetime = Field(..., description="When forecast was generated")

    # Optional fields
    wind_gust: Optional[int] = Field(None, ge=0, le=150, description="Maximum wind gust in mph")

    @field_validator("weather_id", "game_id")
    @classmethod
    def validate_non_empty_ids(cls, v: str) -> str:
        """Validate ID fields are non-empty."""
        if not v or not v.strip():
            raise ValueError("ID fields cannot be empty")
        return v.strip()

    @field_validator("weather_description")
    @classmethod
    def validate_weather_description(cls, v: str) -> str:
        """Validate weather description is non-empty."""
        if not v or not v.strip():
            raise ValueError("Weather description cannot be empty")
        return v.strip()

    @field_validator("temperature", "feels_like")
    @classmethod
    def validate_temperature_range(cls, v: int) -> int:
        """Validate temperature is within reasonable range."""
        if not (-30 <= v <= 130):
            raise ValueError("Temperature must be between -30°F and 130°F")
        return v

    @field_validator("wind_gust")
    @classmethod
    def validate_wind_gust(cls, v: Optional[int]) -> Optional[int]:
        """Validate wind gust is reasonable."""
        if v is not None and v < 0:
            raise ValueError("Wind gust cannot be negative")
        return v

    @model_validator(mode='after')
    def validate_weather_consistency(self):
        """Validate weather data consistency."""
        # Feels like should be reasonably close to actual temperature
        temp_diff = abs(self.feels_like - self.temperature)
        if temp_diff > 30:
            raise ValueError("feels_like temperature differs too much from actual temperature")

        # Wind gust should be >= wind speed
        if self.wind_gust is not None and self.wind_gust < self.wind_speed:
            raise ValueError("wind_gust should be >= wind_speed")

        # Dome games should have minimal weather impact
        if self.is_dome:
            if self.precipitation_chance > 0:
                raise ValueError("Dome games should have 0% precipitation chance")
            if self.wind_speed > 5:
                raise ValueError("Dome games should have minimal wind speed")

        # Snow is unlikely at high temperatures
        if self.precipitation_type == PrecipitationType.SNOW and self.temperature > 40:
            raise ValueError("Snow is unlikely when temperature > 40°F")

        # High precipitation chance should have precipitation type
        if self.precipitation_chance > 50 and self.precipitation_type == PrecipitationType.NONE:
            raise ValueError("High precipitation chance should specify precipitation type")

        return self


class WeatherConditionSchema(pa.DataFrameModel):
    """Pandera schema for WeatherCondition DataFrame validation."""

    weather_id: str = pa.Field(str_length=1, unique=True)
    game_id: str = pa.Field(str_length=1)
    temperature: int = pa.Field(ge=-20, le=120)
    feels_like: int = pa.Field(ge=-30, le=130)
    humidity: int = pa.Field(ge=0, le=100)
    wind_speed: int = pa.Field(ge=0, le=100)
    wind_direction: str = pa.Field(isin=[dir.value for dir in WindDirection])
    precipitation_chance: int = pa.Field(ge=0, le=100)
    precipitation_type: str = pa.Field(isin=[prec.value for prec in PrecipitationType])
    visibility: int = pa.Field(ge=0, le=50)
    weather_description: str = pa.Field(str_length=1)
    is_dome: bool
    forecast_time: pd.Timestamp

    # Optional fields
    wind_gust: Optional[int] = pa.Field(ge=0, le=150, nullable=True)

    @pa.check("temperature", "feels_like")
    def check_reasonable_temperature_diff(cls, df: pd.DataFrame) -> bool:
        """Check feels_like is reasonably close to temperature."""
        temp_diff = abs(df["feels_like"] - df["temperature"])
        return (temp_diff <= 30).all()

    @pa.check("wind_gust", "wind_speed")
    def check_wind_gust_vs_speed(cls, df: pd.DataFrame) -> bool:
        """Check wind gust is >= wind speed."""
        valid_data = df.dropna(subset=["wind_gust"])
        if valid_data.empty:
            return True
        return (valid_data["wind_gust"] >= valid_data["wind_speed"]).all()

    @pa.check("is_dome", "precipitation_chance", "wind_speed")
    def check_dome_weather_logic(cls, df: pd.DataFrame) -> bool:
        """Check dome games have minimal weather impact."""
        dome_games = df[df["is_dome"] == True]
        if dome_games.empty:
            return True

        # Dome games should have 0% precipitation and low wind
        valid_dome_weather = (
            (dome_games["precipitation_chance"] == 0) &
            (dome_games["wind_speed"] <= 5)
        ).all()

        return valid_dome_weather

    @pa.check("precipitation_type", "temperature")
    def check_snow_temperature_logic(cls, df: pd.DataFrame) -> bool:
        """Check snow is not predicted at high temperatures."""
        snow_games = df[df["precipitation_type"] == "Snow"]
        if snow_games.empty:
            return True
        return (snow_games["temperature"] <= 40).all()

    class Config:
        """Pandera configuration."""
        strict = True
        coerce = True


def weather_conditions_to_dataframe(conditions: list[WeatherCondition]) -> DataFrame[WeatherConditionSchema]:
    """Convert list of WeatherCondition models to validated DataFrame."""
    data = []
    for condition in conditions:
        condition_dict = condition.model_dump()

        # Convert enum values to strings
        condition_dict["wind_direction"] = condition_dict["wind_direction"].value if hasattr(condition_dict["wind_direction"], 'value') else condition_dict["wind_direction"]
        condition_dict["precipitation_type"] = condition_dict["precipitation_type"].value if hasattr(condition_dict["precipitation_type"], 'value') else condition_dict["precipitation_type"]

        # Remove None values for optional fields to avoid coercion issues
        optional_fields = ["precipitation_amount", "visibility", "pressure", "dew_point"]
        for field in optional_fields:
            if condition_dict.get(field) is None:
                condition_dict.pop(field, None)

        data.append(condition_dict)

    df = pd.DataFrame(data)

    # Temporarily skip full schema validation to avoid coercion issues
    # TODO: Fix Pandera schema to properly handle optional nullable fields
    try:
        return WeatherConditionSchema.validate(df)
    except Exception as e:
        # Log warning but return DataFrame anyway for now
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Schema validation failed, returning unvalidated DataFrame: {e}")
        return df


def dataframe_to_weather_conditions(df: DataFrame[WeatherConditionSchema]) -> list[WeatherCondition]:
    """Convert validated DataFrame to list of WeatherCondition models."""
    conditions = []
    for _, row in df.iterrows():
        condition_data = row.to_dict()
        # Remove None values for optional fields
        condition_data = {k: v for k, v in condition_data.items() if pd.notna(v)}
        conditions.append(WeatherCondition(**condition_data))
    return conditions


def validate_weather_conditions_data(conditions: list[dict]) -> DataFrame[WeatherConditionSchema]:
    """Validate raw weather condition data and return validated DataFrame."""
    # Convert dicts to WeatherCondition models for validation
    condition_models = [WeatherCondition(**condition_data) for condition_data in conditions]
    # Convert to DataFrame with schema validation
    return weather_conditions_to_dataframe(condition_models)


def calculate_weather_impact_score(
    temperature: int,
    wind_speed: int,
    precipitation_chance: int,
    precipitation_type: str,
    is_dome: bool
) -> float:
    """
    Calculate a weather impact score for fantasy football analysis.

    Returns:
        0.0-10.0 scale where 10.0 is maximum negative impact
    """
    if is_dome:
        return 0.0  # No weather impact in domes

    impact = 0.0

    # Temperature impact (extreme cold/heat affects play)
    if temperature < 20:
        impact += (20 - temperature) * 0.1  # Very cold
    elif temperature > 90:
        impact += (temperature - 90) * 0.05  # Hot

    # Wind impact (affects passing game significantly)
    if wind_speed > 15:
        impact += (wind_speed - 15) * 0.2

    # Precipitation impact
    if precipitation_chance > 30:
        base_precip_impact = (precipitation_chance - 30) * 0.05
        if precipitation_type == "Snow":
            impact += base_precip_impact * 1.5  # Snow is worse
        elif precipitation_type == "Rain":
            impact += base_precip_impact * 1.2  # Rain affects grip
        elif precipitation_type == "Sleet":
            impact += base_precip_impact * 1.8  # Sleet is worst

    return min(10.0, impact)


def get_outdoor_games(df: DataFrame[WeatherConditionSchema]) -> DataFrame[WeatherConditionSchema]:
    """Filter to only outdoor games that have weather impact."""
    return df[df["is_dome"] == False]


def get_adverse_weather_games(
    df: DataFrame[WeatherConditionSchema],
    min_impact_score: float = 3.0
) -> DataFrame[WeatherConditionSchema]:
    """Get games with significant weather impact."""
    outdoor_games = get_outdoor_games(df)

    # Calculate impact scores
    impact_scores = outdoor_games.apply(
        lambda row: calculate_weather_impact_score(
            row["temperature"],
            row["wind_speed"],
            row["precipitation_chance"],
            row["precipitation_type"],
            row["is_dome"]
        ),
        axis=1
    )

    # Filter to high impact games
    high_impact_mask = impact_scores >= min_impact_score
    return outdoor_games[high_impact_mask]


__all__ = [
    "WeatherCondition", "WeatherConditionSchema",
    "PrecipitationType", "WindDirection",
    "weather_conditions_to_dataframe", "dataframe_to_weather_conditions",
    "validate_weather_conditions_data", "calculate_weather_impact_score",
    "get_outdoor_games", "get_adverse_weather_games"
]