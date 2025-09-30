"""Weekly 2025 data validation asset.

This asset validates the quality and consistency of 2025 weekly statistics,
ensuring data meets standards for fantasy football analysis and historical compatibility.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import logging

from dagster import (
    asset, AssetExecutionContext, MetadataValue, AssetIn,
    StaticPartitionsDefinition
)

from ..models.weekly_2025_stats import (
    Weekly2025StatsSchema, HISTORICAL_COLUMN_ORDER, HISTORICAL_DTYPES,
    dataframe_to_weekly_2025_stats
)


logger = logging.getLogger(__name__)

# Use same partitions as main weekly asset
weekly_2025_partitions = StaticPartitionsDefinition([
    f"2025_W{week:02d}" for week in range(1, 23)
])


@asset(
    ins={"weekly_2025_data": AssetIn("weekly_2025_asset")},
    partitions_def=weekly_2025_partitions,
    group_name="weekly_2025_data",
    description="Data quality validation for 2025 weekly statistics",
    metadata={
        "validation_type": "data_quality",
        "depends_on": "weekly_2025_asset"
    }
)
def weekly_validation_2025_asset(
    context: AssetExecutionContext,
    weekly_2025_data: pd.DataFrame
) -> Dict[str, Any]:
    """Validate 2025 weekly statistics for data quality and consistency.

    This asset performs comprehensive validation including:
    1. Schema compliance checking
    2. Data quality metrics
    3. Historical compatibility validation
    4. Business rule validation
    5. Performance and completeness checks

    Args:
        context: Dagster asset execution context
        weekly_2025_data: DataFrame from weekly_2025_asset

    Returns:
        Dictionary with validation results and metrics
    """
    try:
        partition_key = context.partition_key
        week_str = partition_key.split("_W")[1]
        week_number = int(week_str)

        context.log.info(f"Validating 2025 Week {week_number} data quality")

        # Initialize validation results
        validation_results = {
            "week": week_number,
            "season": 2025,
            "total_records": len(weekly_2025_data),
            "validation_timestamp": datetime.now().isoformat(),
            "validation_status": "unknown",
            "errors": [],
            "warnings": [],
            "quality_metrics": {}
        }

        if weekly_2025_data.empty:
            context.log.warning("No data to validate - empty dataset")
            validation_results["validation_status"] = "no_data"
            validation_results["quality_metrics"]["data_availability"] = 0.0

            context.add_output_metadata({
                "validation_status": MetadataValue.text("no_data"),
                "total_records": MetadataValue.int(0),
                "error_count": MetadataValue.int(0),
                "warning_count": MetadataValue.int(0)
            })

            return validation_results

        # 1. Schema Compliance Validation
        context.log.info("Performing schema compliance validation")
        schema_results = _validate_schema_compliance(weekly_2025_data)
        validation_results["errors"].extend(schema_results["errors"])
        validation_results["warnings"].extend(schema_results["warnings"])
        validation_results["quality_metrics"]["schema_compliance"] = schema_results["compliance_score"]

        # 2. Data Quality Validation
        context.log.info("Performing data quality validation")
        quality_results = _validate_data_quality(weekly_2025_data, week_number)
        validation_results["errors"].extend(quality_results["errors"])
        validation_results["warnings"].extend(quality_results["warnings"])
        validation_results["quality_metrics"].update(quality_results["metrics"])

        # 3. Business Rules Validation
        context.log.info("Performing business rules validation")
        business_results = _validate_business_rules(weekly_2025_data)
        validation_results["errors"].extend(business_results["errors"])
        validation_results["warnings"].extend(business_results["warnings"])
        validation_results["quality_metrics"]["business_rules_compliance"] = business_results["compliance_score"]

        # 4. Historical Compatibility Validation
        context.log.info("Performing historical compatibility validation")
        compatibility_results = _validate_historical_compatibility(weekly_2025_data)
        validation_results["errors"].extend(compatibility_results["errors"])
        validation_results["warnings"].extend(compatibility_results["warnings"])
        validation_results["quality_metrics"]["historical_compatibility"] = compatibility_results["compatibility_score"]

        # 5. Performance and Completeness Validation
        context.log.info("Performing performance and completeness validation")
        performance_results = _validate_performance_completeness(weekly_2025_data)
        validation_results["warnings"].extend(performance_results["warnings"])
        validation_results["quality_metrics"].update(performance_results["metrics"])

        # Determine overall validation status
        error_count = len(validation_results["errors"])
        warning_count = len(validation_results["warnings"])

        if error_count == 0 and warning_count == 0:
            validation_results["validation_status"] = "pass"
        elif error_count == 0 and warning_count > 0:
            validation_results["validation_status"] = "pass_with_warnings"
        else:
            validation_results["validation_status"] = "fail"

        # Calculate overall quality score
        quality_scores = [
            validation_results["quality_metrics"].get("schema_compliance", 0.0),
            validation_results["quality_metrics"].get("data_completeness", 0.0),
            validation_results["quality_metrics"].get("business_rules_compliance", 0.0),
            validation_results["quality_metrics"].get("historical_compatibility", 0.0)
        ]
        overall_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0.0
        validation_results["quality_metrics"]["overall_quality_score"] = round(overall_quality, 2)

        # Log validation summary
        context.log.info(
            f"Validation completed: {validation_results['validation_status']} "
            f"({error_count} errors, {warning_count} warnings, "
            f"{overall_quality:.1f}% quality score)"
        )

        # Add Dagster metadata
        context.add_output_metadata({
            "validation_status": MetadataValue.text(validation_results["validation_status"]),
            "total_records": MetadataValue.int(validation_results["total_records"]),
            "error_count": MetadataValue.int(error_count),
            "warning_count": MetadataValue.int(warning_count),
            "overall_quality_score": MetadataValue.float(overall_quality),
            "schema_compliance": MetadataValue.float(validation_results["quality_metrics"].get("schema_compliance", 0.0)),
            "data_completeness": MetadataValue.float(validation_results["quality_metrics"].get("data_completeness", 0.0)),
            "validation_timestamp": MetadataValue.timestamp(datetime.now())
        })

        return validation_results

    except Exception as e:
        context.log.error(f"Validation failed for {partition_key}: {e}")
        context.add_output_metadata({
            "validation_status": MetadataValue.text("error"),
            "error_message": MetadataValue.text(str(e)),
            "validation_timestamp": MetadataValue.timestamp(datetime.now())
        })
        raise


def _validate_schema_compliance(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate that DataFrame complies with required schema."""
    errors = []
    warnings = []
    compliance_score = 0.0

    try:
        # Check column presence and order
        missing_columns = set(HISTORICAL_COLUMN_ORDER) - set(df.columns)
        if missing_columns:
            errors.append(f"Missing required columns: {missing_columns}")

        extra_columns = set(df.columns) - set(HISTORICAL_COLUMN_ORDER)
        if extra_columns:
            warnings.append(f"Extra columns present: {extra_columns}")

        # Check column order
        if list(df.columns) != HISTORICAL_COLUMN_ORDER:
            warnings.append("Column order does not match historical format")

        # Check data types
        type_mismatches = []
        for col, expected_dtype in HISTORICAL_DTYPES.items():
            if col in df.columns:
                actual_dtype = str(df[col].dtype)
                if not (actual_dtype == expected_dtype or actual_dtype.startswith(expected_dtype.split('[')[0])):
                    type_mismatches.append(f"{col}: expected {expected_dtype}, got {actual_dtype}")

        if type_mismatches:
            warnings.extend(type_mismatches)

        # Attempt Pandera schema validation
        try:
            Weekly2025StatsSchema.validate(df)
            schema_validation_passed = True
        except Exception as e:
            schema_validation_passed = False
            errors.append(f"Pandera schema validation failed: {str(e)}")

        # Calculate compliance score
        total_checks = 4  # columns, order, types, schema validation
        passed_checks = 0

        if not missing_columns:
            passed_checks += 1
        if list(df.columns) == HISTORICAL_COLUMN_ORDER:
            passed_checks += 1
        if not type_mismatches:
            passed_checks += 1
        if schema_validation_passed:
            passed_checks += 1

        compliance_score = (passed_checks / total_checks) * 100.0

    except Exception as e:
        errors.append(f"Schema validation error: {str(e)}")

    return {
        "errors": errors,
        "warnings": warnings,
        "compliance_score": round(compliance_score, 2)
    }


def _validate_data_quality(df: pd.DataFrame, week_number: int) -> Dict[str, Any]:
    """Validate data quality metrics and completeness."""
    errors = []
    warnings = []
    metrics = {}

    try:
        # Data completeness
        total_cells = len(df) * len(df.columns)
        null_cells = df.isnull().sum().sum()
        completeness = ((total_cells - null_cells) / total_cells) * 100.0 if total_cells > 0 else 0.0
        metrics["data_completeness"] = round(completeness, 2)

        if completeness < 90.0:
            warnings.append(f"Data completeness below 90%: {completeness:.1f}%")

        # Check for required field completeness
        required_fields = ['player_id', 'player_name', 'position', 'team_id', 'week', 'season']
        for field in required_fields:
            if field in df.columns:
                null_count = df[field].isnull().sum()
                if null_count > 0:
                    errors.append(f"Required field '{field}' has {null_count} null values")

        # Week consistency
        if 'week' in df.columns:
            unique_weeks = df['week'].unique()
            if len(unique_weeks) != 1 or unique_weeks[0] != week_number:
                errors.append(f"Week number inconsistency: expected {week_number}, found {unique_weeks}")

        # Season consistency
        if 'season' in df.columns:
            unique_seasons = df['season'].unique()
            if len(unique_seasons) != 1 or unique_seasons[0] != 2025:
                errors.append(f"Season inconsistency: expected 2025, found {unique_seasons}")

        # Player ID uniqueness
        if 'player_id' in df.columns:
            duplicate_players = df['player_id'].duplicated().sum()
            if duplicate_players > 0:
                errors.append(f"Duplicate player records found: {duplicate_players}")

        # Data range validation
        numeric_columns = df.select_dtypes(include=['int64', 'float64']).columns
        for col in numeric_columns:
            if col in ['fantasy_points', 'fantasy_points_ppr']:
                # Fantasy points can be negative but shouldn't be extreme
                extreme_negative = (df[col] < -20).sum()
                extreme_positive = (df[col] > 100).sum()
                if extreme_negative > 0:
                    warnings.append(f"{col} has {extreme_negative} extreme negative values (< -20)")
                if extreme_positive > 0:
                    warnings.append(f"{col} has {extreme_positive} extreme positive values (> 100)")
            elif 'yards' in col or 'attempts' in col or 'completions' in col or 'receptions' in col or 'targets' in col:
                # Stats should be non-negative
                negative_count = (df[col] < 0).sum()
                if negative_count > 0:
                    errors.append(f"{col} has {negative_count} negative values")

        # Player count validation
        player_count = len(df)
        metrics["player_count"] = player_count

        # Expected range for weekly player count (accounting for bye weeks)
        if player_count < 200:
            warnings.append(f"Low player count: {player_count} (expected 200-400)")
        elif player_count > 600:
            warnings.append(f"High player count: {player_count} (expected 200-400)")

    except Exception as e:
        errors.append(f"Data quality validation error: {str(e)}")

    return {
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics
    }


def _validate_business_rules(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate fantasy football business rules."""
    errors = []
    warnings = []
    compliance_score = 0.0

    try:
        passed_rules = 0
        total_rules = 0

        # Rule 1: PPR points >= Standard points
        if 'fantasy_points_ppr' in df.columns and 'fantasy_points' in df.columns:
            total_rules += 1
            invalid_ppr = (df['fantasy_points_ppr'] < df['fantasy_points']).sum()
            if invalid_ppr > 0:
                errors.append(f"PPR points less than standard points for {invalid_ppr} players")
            else:
                passed_rules += 1

        # Rule 2: Completions <= Attempts
        if 'passing_completions' in df.columns and 'passing_attempts' in df.columns:
            total_rules += 1
            valid_data = df.dropna(subset=['passing_completions', 'passing_attempts'])
            if not valid_data.empty:
                invalid_completions = (valid_data['passing_completions'] > valid_data['passing_attempts']).sum()
                if invalid_completions > 0:
                    errors.append(f"Completions exceed attempts for {invalid_completions} players")
                else:
                    passed_rules += 1

        # Rule 3: Receptions <= Targets
        if 'receptions' in df.columns and 'targets' in df.columns:
            total_rules += 1
            valid_data = df.dropna(subset=['receptions', 'targets'])
            if not valid_data.empty:
                invalid_receptions = (valid_data['receptions'] > valid_data['targets']).sum()
                if invalid_receptions > 0:
                    errors.append(f"Receptions exceed targets for {invalid_receptions} players")
                else:
                    passed_rules += 1

        # Rule 4: Games played should be 0 or 1
        if 'games_played' in df.columns:
            total_rules += 1
            invalid_games = ((df['games_played'] < 0) | (df['games_played'] > 1)).sum()
            if invalid_games > 0:
                errors.append(f"Invalid games_played values for {invalid_games} players")
            else:
                passed_rules += 1

        # Rule 5: Position validation
        if 'position' in df.columns:
            total_rules += 1
            valid_positions = {'QB', 'RB', 'WR', 'TE', 'K'}
            invalid_positions = (~df['position'].isin(valid_positions)).sum()
            if invalid_positions > 0:
                errors.append(f"Invalid positions for {invalid_positions} players")
            else:
                passed_rules += 1

        # Calculate compliance score
        compliance_score = (passed_rules / total_rules) * 100.0 if total_rules > 0 else 100.0

    except Exception as e:
        errors.append(f"Business rules validation error: {str(e)}")

    return {
        "errors": errors,
        "warnings": warnings,
        "compliance_score": round(compliance_score, 2)
    }


def _validate_historical_compatibility(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate compatibility with historical data format."""
    errors = []
    warnings = []
    compatibility_score = 0.0

    try:
        compatibility_checks = 0
        passed_checks = 0

        # Check 1: Column order matches historical
        compatibility_checks += 1
        if list(df.columns) == HISTORICAL_COLUMN_ORDER:
            passed_checks += 1
        else:
            warnings.append("Column order differs from historical format")

        # Check 2: Data types match historical
        compatibility_checks += 1
        type_matches = 0
        total_types = 0
        for col, expected_dtype in HISTORICAL_DTYPES.items():
            if col in df.columns:
                total_types += 1
                actual_dtype = str(df[col].dtype)
                if actual_dtype == expected_dtype or actual_dtype.startswith(expected_dtype.split('[')[0]):
                    type_matches += 1

        if total_types > 0 and type_matches == total_types:
            passed_checks += 1
        elif total_types > 0:
            warnings.append(f"Data type compatibility: {type_matches}/{total_types} columns match")

        # Check 3: Null handling matches historical pattern (0.0 instead of NaN)
        compatibility_checks += 1
        stat_columns = [col for col in df.columns if 'yards' in col or 'tds' in col or 'points' in col]
        if stat_columns:
            null_stats = df[stat_columns].isnull().sum().sum()
            if null_stats == 0:
                passed_checks += 1
            else:
                warnings.append(f"Found {null_stats} null values in stat columns (should be 0.0)")

        # Check 4: Fantasy points calculation consistency
        compatibility_checks += 1
        if 'fantasy_points' in df.columns and 'fantasy_points_ppr' in df.columns and 'receptions' in df.columns:
            # Sample a few records to check calculation
            sample_df = df.head(min(10, len(df)))
            calculation_errors = 0

            for _, row in sample_df.iterrows():
                if pd.notna(row['fantasy_points']) and pd.notna(row['fantasy_points_ppr']) and pd.notna(row['receptions']):
                    expected_diff = row['receptions'] * 1.0  # PPR bonus
                    actual_diff = row['fantasy_points_ppr'] - row['fantasy_points']
                    if abs(actual_diff - expected_diff) > 0.1:  # Allow small rounding differences
                        calculation_errors += 1

            if calculation_errors == 0:
                passed_checks += 1
            else:
                warnings.append(f"Fantasy points calculation inconsistencies in {calculation_errors} sample records")

        compatibility_score = (passed_checks / compatibility_checks) * 100.0 if compatibility_checks > 0 else 100.0

    except Exception as e:
        errors.append(f"Historical compatibility validation error: {str(e)}")

    return {
        "errors": errors,
        "warnings": warnings,
        "compatibility_score": round(compatibility_score, 2)
    }


def _validate_performance_completeness(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate performance metrics and data completeness."""
    warnings = []
    metrics = {}

    try:
        # File size estimation
        estimated_size_mb = df.memory_usage(deep=True).sum() / (1024 * 1024)
        metrics["estimated_file_size_mb"] = round(estimated_size_mb, 2)

        if estimated_size_mb > 50:  # Large file warning
            warnings.append(f"Large dataset size: {estimated_size_mb:.1f} MB")

        # Position distribution
        if 'position' in df.columns:
            position_counts = df['position'].value_counts().to_dict()
            metrics["position_distribution"] = position_counts

            # Check for reasonable position distribution
            total_players = len(df)
            if total_players > 50:  # Only check if we have reasonable sample size
                qb_pct = position_counts.get('QB', 0) / total_players * 100
                if qb_pct > 40:  # QBs shouldn't dominate
                    warnings.append(f"High QB percentage: {qb_pct:.1f}%")

        # Active vs bye week players
        if 'games_played' in df.columns:
            active_players = (df['games_played'] > 0).sum()
            bye_week_players = (df['games_played'] == 0).sum()
            metrics["active_players"] = active_players
            metrics["bye_week_players"] = bye_week_players

            if active_players == 0:
                warnings.append("No active players found (all on bye week)")

        # Fantasy points distribution
        if 'fantasy_points_ppr' in df.columns:
            points_stats = df['fantasy_points_ppr'].describe().to_dict()
            metrics["fantasy_points_stats"] = {k: round(v, 2) for k, v in points_stats.items()}

    except Exception as e:
        warnings.append(f"Performance validation error: {str(e)}")

    return {
        "warnings": warnings,
        "metrics": metrics
    }


# Export for use in other modules
__all__ = ["weekly_validation_2025_asset"]