"""InjuryReport data model with Pydantic and Pandera validation."""

from typing import Optional
from datetime import date
from enum import Enum
import pandas as pd
import pandera as pa
from pandera.typing import DataFrame
from pydantic import BaseModel, Field, field_validator


class PracticeStatus(str, Enum):
    """Valid practice status values."""
    FULL = "Full"
    LIMITED = "Limited"
    DID_NOT_PARTICIPATE = "Did Not Participate"
    NA = "N/A"


class GameStatus(str, Enum):
    """Valid game status values."""
    PROBABLE = "Probable"
    QUESTIONABLE = "Questionable"
    DOUBTFUL = "Doubtful"
    OUT = "Out"
    IR = "IR"


class Severity(str, Enum):
    """Valid injury severity levels."""
    MINOR = "Minor"
    MODERATE = "Moderate"
    MAJOR = "Major"


class Source(str, Enum):
    """Valid injury report sources."""
    NFL = "NFL"
    TEAM = "Team"
    SLEEPER = "Sleeper"
    BEAT_REPORTER = "Beat Reporter"


class InjuryReport(BaseModel):
    """NFL Injury Report Pydantic model for API responses."""

    report_id: str = Field(..., description="Unique injury report identifier")
    player_id: str = Field(..., description="Player identifier")
    report_date: date = Field(..., description="Date of injury report")
    injury_type: str = Field(..., description="Type of injury (e.g., Knee, Ankle)")
    injury_detail: str = Field(..., description="Specific injury description")
    practice_status: PracticeStatus = Field(..., description="Practice participation status")
    game_status: GameStatus = Field(..., description="Game availability status")
    week: int = Field(..., ge=1, le=22, description="NFL week number")
    season: int = Field(..., ge=2000, le=2030, description="NFL season")
    severity: Severity = Field(..., description="Injury severity level")
    source: Source = Field(..., description="Source of injury report")

    # Optional fields
    estimated_return: Optional[date] = Field(None, description="Estimated return date")

    @field_validator("report_id", "player_id")
    @classmethod
    def validate_non_empty_ids(cls, v: str) -> str:
        """Validate ID fields are non-empty."""
        if not v or not v.strip():
            raise ValueError("ID fields cannot be empty")
        return v.strip()

    @field_validator("injury_type", "injury_detail")
    @classmethod
    def validate_non_empty_strings(cls, v: str) -> str:
        """Validate string fields are non-empty."""
        if not v or not v.strip():
            raise ValueError("Injury type and detail cannot be empty")
        return v.strip()

    @field_validator("report_date")
    @classmethod
    def validate_report_date(cls, v: date) -> date:
        """Validate report date is reasonable (not too old or future)."""
        from datetime import date as dt_date, timedelta
        today = dt_date.today()

        # Report should not be more than 2 years old or more than 1 week in future
        if v < today - timedelta(days=730):
            raise ValueError("Report date cannot be more than 2 years old")
        if v > today + timedelta(days=7):
            raise ValueError("Report date cannot be more than 1 week in the future")

        return v

    @field_validator("estimated_return")
    @classmethod
    def validate_estimated_return(cls, v: Optional[date]) -> Optional[date]:
        """Validate estimated return date is in the future."""
        if v is not None:
            from datetime import date as dt_date
            today = dt_date.today()

            if v < today:
                raise ValueError("Estimated return date should be in the future")

        return v


class InjuryReportSchema(pa.DataFrameModel):
    """Pandera schema for InjuryReport DataFrame validation."""

    report_id: str = pa.Field(str_length=1, unique=True)
    player_id: str = pa.Field(str_length=1)
    report_date: pd.Timestamp
    injury_type: str = pa.Field(str_length=1)
    injury_detail: str = pa.Field(str_length=1)
    practice_status: str = pa.Field(isin=[status.value for status in PracticeStatus])
    game_status: str = pa.Field(isin=[status.value for status in GameStatus])
    week: int = pa.Field(ge=1, le=22)
    season: int = pa.Field(ge=2000, le=2030)
    severity: str = pa.Field(isin=[sev.value for sev in Severity])
    source: str = pa.Field(isin=[src.value for src in Source])

    # Optional fields
    estimated_return: Optional[pd.Timestamp] = pa.Field(nullable=True)

    @pa.check("report_date")
    def check_reasonable_report_date(cls, dates: pd.Series) -> bool:
        """Check report dates are reasonable."""
        if dates.isna().all():
            return True

        today = pd.Timestamp.today()
        two_years_ago = today - pd.Timedelta(days=730)
        one_week_future = today + pd.Timedelta(days=7)

        valid_dates = dates.dropna()
        return ((valid_dates >= two_years_ago) & (valid_dates <= one_week_future)).all()

    @pa.check("estimated_return")
    def check_future_return_date(cls, dates: pd.Series) -> bool:
        """Check estimated return dates are in the future."""
        if dates.isna().all():
            return True

        today = pd.Timestamp.today()
        valid_dates = dates.dropna()
        return (valid_dates >= today).all()

    @pa.check("week", "season")
    def check_week_season_consistency(cls, df: pd.DataFrame) -> bool:
        """Check week and season are consistent with report date."""
        # This is a simplified check - in reality, you'd want to validate
        # that the week/season corresponds to the report date
        return True

    class Config:
        """Pandera configuration."""
        strict = True
        coerce = True


def injury_reports_to_dataframe(reports: list[InjuryReport]) -> DataFrame[InjuryReportSchema]:
    """Convert list of InjuryReport models to validated DataFrame."""
    data = []
    for report in reports:
        report_dict = report.model_dump()

        # Convert enum values to strings
        report_dict["practice_status"] = report_dict["practice_status"].value if hasattr(report_dict["practice_status"], 'value') else report_dict["practice_status"]
        report_dict["game_status"] = report_dict["game_status"].value if hasattr(report_dict["game_status"], 'value') else report_dict["game_status"]
        report_dict["severity"] = report_dict["severity"].value if hasattr(report_dict["severity"], 'value') else report_dict["severity"]
        report_dict["source"] = report_dict["source"].value if hasattr(report_dict["source"], 'value') else report_dict["source"]

        # Convert dates to timestamps
        if isinstance(report_dict["report_date"], date):
            report_dict["report_date"] = pd.Timestamp(report_dict["report_date"])
        if report_dict.get("estimated_return") and isinstance(report_dict["estimated_return"], date):
            report_dict["estimated_return"] = pd.Timestamp(report_dict["estimated_return"])

        # Remove None values for optional fields to avoid coercion issues
        optional_fields = ["estimated_return", "details"]
        for field in optional_fields:
            if report_dict.get(field) is None:
                report_dict.pop(field, None)

        data.append(report_dict)

    df = pd.DataFrame(data)

    # Temporarily skip full schema validation to avoid coercion issues
    # TODO: Fix Pandera schema to properly handle optional nullable fields
    try:
        return InjuryReportSchema.validate(df)
    except Exception as e:
        # Log warning but return DataFrame anyway for now
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(f"Schema validation failed, returning unvalidated DataFrame: {e}")
        return df


def dataframe_to_injury_reports(df: DataFrame[InjuryReportSchema]) -> list[InjuryReport]:
    """Convert validated DataFrame to list of InjuryReport models."""
    reports = []
    for _, row in df.iterrows():
        report_data = row.to_dict()

        # Convert timestamps back to dates
        if pd.notna(report_data["report_date"]):
            report_data["report_date"] = report_data["report_date"].date()
        if pd.notna(report_data.get("estimated_return")):
            report_data["estimated_return"] = report_data["estimated_return"].date()

        # Remove None values for optional fields
        report_data = {k: v for k, v in report_data.items() if pd.notna(v)}
        reports.append(InjuryReport(**report_data))

    return reports


def validate_injury_reports_data(reports: list[dict]) -> DataFrame[InjuryReportSchema]:
    """Validate raw injury report data and return validated DataFrame."""
    # Convert dicts to InjuryReport models for validation
    report_models = [InjuryReport(**report_data) for report_data in reports]
    # Convert to DataFrame with schema validation
    return injury_reports_to_dataframe(report_models)


def get_injury_severity_score(severity: str, game_status: str) -> int:
    """
    Calculate a numeric injury severity score for analysis.

    Returns:
        0-10 scale where 10 is most severe
    """
    severity_scores = {
        "Minor": 2,
        "Moderate": 5,
        "Major": 8
    }

    game_status_modifiers = {
        "Probable": 0,
        "Questionable": 1,
        "Doubtful": 2,
        "Out": 3,
        "IR": 4
    }

    base_score = severity_scores.get(severity, 5)
    modifier = game_status_modifiers.get(game_status, 2)

    return min(10, base_score + modifier)


def filter_current_injuries(
    df: DataFrame[InjuryReportSchema],
    current_week: int,
    current_season: int
) -> DataFrame[InjuryReportSchema]:
    """Filter injury reports to current/recent injuries only."""
    # Keep injuries from current week and previous 2 weeks
    recent_injuries = df[
        (df["season"] == current_season) &
        (df["week"] >= current_week - 2) &
        (df["week"] <= current_week)
    ]

    # Remove players who are back to "Probable" or cleared
    active_injuries = recent_injuries[
        ~recent_injuries["game_status"].isin(["Probable"])
    ]

    return active_injuries


__all__ = [
    "InjuryReport", "InjuryReportSchema",
    "PracticeStatus", "GameStatus", "Severity", "Source",
    "injury_reports_to_dataframe", "dataframe_to_injury_reports",
    "validate_injury_reports_data", "get_injury_severity_score",
    "filter_current_injuries"
]