"""
Data Consistency Validator for validating consistency between traditional and enhanced sources.
Provides statistical analysis, correlation checking, and outlier detection capabilities.
"""
import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Any, Optional, Union
from scipy.stats import pearsonr, spearmanr
from scipy import stats
import warnings

from src.lib.field_mapper import FieldMapper, TRADITIONAL_TO_SLEEPER
from src.models.enhanced_player_statistics import EnhancedPlayerStatistics


logger = logging.getLogger(__name__)


class DataConsistencyValidator:
    """
    Service for validating data consistency between traditional and enhanced sources.

    Features:
    - Field mapping consistency validation (>95% correlation)
    - Statistical comparison capabilities
    - Outlier detection and reporting
    - Configurable tolerance thresholds
    - Comprehensive validation reports
    """

    def __init__(self,
                 correlation_threshold: float = 0.95,
                 outlier_std_threshold: float = 3.0,
                 missing_data_threshold: float = 0.05):
        """
        Initialize the data consistency validator.

        Args:
            correlation_threshold: Minimum correlation coefficient (0.0-1.0)
            outlier_std_threshold: Standard deviations for outlier detection
            missing_data_threshold: Maximum allowed missing data rate (0.0-1.0)
        """
        self.correlation_threshold = correlation_threshold
        self.outlier_std_threshold = outlier_std_threshold
        self.missing_data_threshold = missing_data_threshold

        # Initialize field mapper
        self.field_mapper = FieldMapper()

        # Result schema definition
        self.RESULT_SCHEMA = {
            'overall_score': float,
            'correlation_results': dict,
            'outlier_results': dict,
            'missing_data_results': dict,
            'data_type_results': dict,
            'recommendations': list
        }

        self.logger = logger

    def validate_field_mappings(self, traditional_data: pd.DataFrame, enhanced_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate consistency of field mappings between traditional and enhanced data.

        Args:
            traditional_data: DataFrame with traditional field names
            enhanced_data: DataFrame with enhanced field names

        Returns:
            Dictionary with validation results
        """
        results = {
            'overall_score': 0.0,
            'correlation_results': {},
            'outlier_results': {},
            'missing_data_results': {},
            'data_type_results': {},
            'recommendations': []
        }

        try:
            # Ensure both DataFrames have same players
            traditional_aligned, enhanced_aligned = self._align_dataframes(traditional_data, enhanced_data)

            if len(traditional_aligned) == 0:
                self.logger.warning("No overlapping records found between datasets")
                return results

            # Validate each mapped field
            correlation_scores = []

            for traditional_field, sleeper_field in TRADITIONAL_TO_SLEEPER.items():
                if traditional_field in traditional_aligned.columns and sleeper_field in enhanced_aligned.columns:
                    correlation_result = self._validate_field_correlation(
                        traditional_aligned[traditional_field],
                        enhanced_aligned[sleeper_field],
                        traditional_field,
                        sleeper_field
                    )

                    results['correlation_results'][f"{traditional_field}_{sleeper_field}"] = correlation_result
                    correlation_scores.append(correlation_result['correlation'])

            # Calculate overall score
            if correlation_scores:
                results['overall_score'] = np.mean([score for score in correlation_scores if not np.isnan(score)])

            # Generate recommendations
            results['recommendations'] = self._generate_recommendations(results)

            self.logger.info(f"Field mapping validation completed. Overall score: {results['overall_score']:.3f}")
            return results

        except Exception as e:
            self.logger.error(f"Field mapping validation failed: {e}")
            self.handle_validation_error(e, "field_mapping_validation")
            raise

    def _align_dataframes(self, df1: pd.DataFrame, df2: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Align DataFrames by player_id"""
        # Ensure both have player_id
        if 'player_id' not in df1.columns or 'player_id' not in df2.columns:
            raise ValueError("Both DataFrames must have 'player_id' column")

        # Find common player IDs
        common_ids = set(df1['player_id']) & set(df2['player_id'])

        if not common_ids:
            return pd.DataFrame(), pd.DataFrame()

        # Filter to common players and sort
        df1_aligned = df1[df1['player_id'].isin(common_ids)].sort_values('player_id').reset_index(drop=True)
        df2_aligned = df2[df2['player_id'].isin(common_ids)].sort_values('player_id').reset_index(drop=True)

        return df1_aligned, df2_aligned

    def _validate_field_correlation(self, series1: pd.Series, series2: pd.Series,
                                  field1_name: str, field2_name: str) -> Dict[str, Any]:
        """Validate correlation between two mapped fields"""
        result = {
            'field1': field1_name,
            'field2': field2_name,
            'correlation': np.nan,
            'p_value': np.nan,
            'passes_threshold': False,
            'outliers_detected': [],
            'missing_data_rate': 0.0
        }

        try:
            # Remove NaN values
            valid_mask = pd.notna(series1) & pd.notna(series2)
            if valid_mask.sum() < 2:
                self.logger.warning(f"Insufficient valid data for correlation: {field1_name} vs {field2_name}")
                return result

            s1_clean = series1[valid_mask]
            s2_clean = series2[valid_mask]

            # Calculate correlation
            if len(s1_clean) > 1 and s1_clean.std() > 0 and s2_clean.std() > 0:
                correlation, p_value = pearsonr(s1_clean, s2_clean)
                result['correlation'] = correlation
                result['p_value'] = p_value
                result['passes_threshold'] = correlation >= self.correlation_threshold

            # Detect outliers
            result['outliers_detected'] = self._detect_correlation_outliers(s1_clean, s2_clean)

            # Calculate missing data rate
            result['missing_data_rate'] = 1.0 - (valid_mask.sum() / len(series1))

        except Exception as e:
            self.logger.warning(f"Correlation calculation failed for {field1_name} vs {field2_name}: {e}")

        return result

    def _detect_correlation_outliers(self, s1: pd.Series, s2: pd.Series) -> List[int]:
        """Detect outliers in correlation analysis"""
        if len(s1) < 3:
            return []

        try:
            # Calculate residuals from linear fit
            if s1.std() == 0:
                return []

            coeffs = np.polyfit(s1, s2, 1)
            predicted = np.polyval(coeffs, s1)
            residuals = s2 - predicted

            # Detect outliers using z-score
            z_scores = np.abs(stats.zscore(residuals))
            outliers = np.where(z_scores > self.outlier_std_threshold)[0].tolist()

            return outliers

        except Exception:
            return []

    def compare_statistical_distributions(self, data1: pd.DataFrame, data2: pd.DataFrame) -> Dict[str, Any]:
        """Compare statistical distributions between two datasets"""
        results = {
            'distribution_tests': {},
            'summary_statistics': {},
            'distribution_similarity_score': 0.0
        }

        try:
            aligned_1, aligned_2 = self._align_dataframes(data1, data2)

            # Compare distributions for each comparable field
            comparable_fields = self._get_comparable_fields(aligned_1, aligned_2)

            similarity_scores = []
            for field1, field2 in comparable_fields:
                if field1 in aligned_1.columns and field2 in aligned_2.columns:
                    dist_result = self._compare_field_distributions(
                        aligned_1[field1], aligned_2[field2], field1, field2
                    )
                    results['distribution_tests'][f"{field1}_{field2}"] = dist_result
                    similarity_scores.append(dist_result['similarity_score'])

            # Calculate overall similarity
            if similarity_scores:
                results['distribution_similarity_score'] = np.mean(similarity_scores)

            return results

        except Exception as e:
            self.logger.error(f"Statistical distribution comparison failed: {e}")
            raise

    def _get_comparable_fields(self, df1: pd.DataFrame, df2: pd.DataFrame) -> List[Tuple[str, str]]:
        """Get list of comparable field pairs"""
        comparable = []

        # Add mapped fields
        for trad_field, sleeper_field in TRADITIONAL_TO_SLEEPER.items():
            if trad_field in df1.columns and sleeper_field in df2.columns:
                comparable.append((trad_field, sleeper_field))

        return comparable

    def _compare_field_distributions(self, s1: pd.Series, s2: pd.Series,
                                   field1: str, field2: str) -> Dict[str, Any]:
        """Compare distributions of two fields"""
        result = {
            'field1': field1,
            'field2': field2,
            'similarity_score': 0.0,
            'ks_statistic': np.nan,
            'ks_p_value': np.nan,
            'mean_difference': np.nan,
            'std_difference': np.nan
        }

        try:
            # Clean data
            s1_clean = s1.dropna()
            s2_clean = s2.dropna()

            if len(s1_clean) < 2 or len(s2_clean) < 2:
                return result

            # Kolmogorov-Smirnov test
            ks_stat, ks_p = stats.ks_2samp(s1_clean, s2_clean)
            result['ks_statistic'] = ks_stat
            result['ks_p_value'] = ks_p

            # Summary statistics comparison
            result['mean_difference'] = abs(s1_clean.mean() - s2_clean.mean())
            result['std_difference'] = abs(s1_clean.std() - s2_clean.std())

            # Calculate similarity score (inverse of KS statistic)
            result['similarity_score'] = max(0.0, 1.0 - ks_stat)

        except Exception as e:
            self.logger.warning(f"Distribution comparison failed for {field1} vs {field2}: {e}")

        return result

    def calculate_field_correlations(self, series1: pd.Series, series2: pd.Series) -> float:
        """Calculate correlation coefficient between two series"""
        try:
            # Remove NaN values
            valid_mask = pd.notna(series1) & pd.notna(series2)
            if valid_mask.sum() < 2:
                return np.nan

            s1_clean = series1[valid_mask]
            s2_clean = series2[valid_mask]

            if s1_clean.std() == 0 or s2_clean.std() == 0:
                return np.nan

            correlation, _ = pearsonr(s1_clean, s2_clean)
            return correlation

        except Exception as e:
            self.logger.warning(f"Correlation calculation failed: {e}")
            return np.nan

    def detect_outliers(self, data: pd.Series) -> List[int]:
        """Detect outliers in a data series using z-score method"""
        try:
            clean_data = data.dropna()
            if len(clean_data) < 3:
                return []

            z_scores = np.abs(stats.zscore(clean_data))
            outlier_indices = np.where(z_scores > self.outlier_std_threshold)[0]

            # Map back to original indices
            original_indices = clean_data.index[outlier_indices].tolist()
            return original_indices

        except Exception as e:
            self.logger.warning(f"Outlier detection failed: {e}")
            return []

    def generate_outlier_report(self, outliers: List[int], data: pd.Series, field_name: str) -> Dict[str, Any]:
        """Generate detailed outlier report"""
        report = {
            'field_name': field_name,
            'total_outliers': len(outliers),
            'outlier_percentage': 0.0,
            'outlier_values': [],
            'outlier_indices': outliers,
            'severity': 'low'
        }

        try:
            if len(data) > 0:
                report['outlier_percentage'] = (len(outliers) / len(data)) * 100.0

                # Get outlier values
                outlier_values = data.iloc[outliers].tolist() if outliers else []
                report['outlier_values'] = outlier_values

                # Determine severity
                if report['outlier_percentage'] > 10.0:
                    report['severity'] = 'high'
                elif report['outlier_percentage'] > 5.0:
                    report['severity'] = 'medium'

        except Exception as e:
            self.logger.warning(f"Outlier report generation failed for {field_name}: {e}")

        return report

    def validate_missing_data_rates(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Validate missing data rates against thresholds"""
        report = {
            'total_fields': len(data.columns),
            'fields_exceeding_threshold': [],
            'missing_data_rates': {},
            'overall_missing_rate': 0.0,
            'passes_validation': True
        }

        try:
            total_missing = 0
            total_values = 0

            for column in data.columns:
                missing_count = data[column].isna().sum()
                missing_rate = missing_count / len(data) if len(data) > 0 else 0.0

                report['missing_data_rates'][column] = missing_rate

                if missing_rate > self.missing_data_threshold:
                    report['fields_exceeding_threshold'].append({
                        'field': column,
                        'missing_rate': missing_rate,
                        'threshold': self.missing_data_threshold
                    })
                    report['passes_validation'] = False

                total_missing += missing_count
                total_values += len(data)

            report['overall_missing_rate'] = total_missing / total_values if total_values > 0 else 0.0

        except Exception as e:
            self.logger.error(f"Missing data validation failed: {e}")
            report['passes_validation'] = False

        return report

    def validate_data_types(self, data1: pd.DataFrame, data2: pd.DataFrame) -> Dict[str, Any]:
        """Validate data type consistency between datasets"""
        report = {
            'type_mismatches': [],
            'compatible_types': [],
            'total_comparisons': 0,
            'compatibility_rate': 0.0
        }

        try:
            comparable_fields = self._get_comparable_fields(data1, data2)
            report['total_comparisons'] = len(comparable_fields)

            compatible_count = 0

            for field1, field2 in comparable_fields:
                if field1 in data1.columns and field2 in data2.columns:
                    type1 = data1[field1].dtype
                    type2 = data2[field2].dtype

                    is_compatible = self._are_types_compatible(type1, type2)

                    comparison = {
                        'field1': field1,
                        'field2': field2,
                        'type1': str(type1),
                        'type2': str(type2),
                        'compatible': is_compatible
                    }

                    if is_compatible:
                        report['compatible_types'].append(comparison)
                        compatible_count += 1
                    else:
                        report['type_mismatches'].append(comparison)

            if report['total_comparisons'] > 0:
                report['compatibility_rate'] = compatible_count / report['total_comparisons']

        except Exception as e:
            self.logger.error(f"Data type validation failed: {e}")

        return report

    def _are_types_compatible(self, type1, type2) -> bool:
        """Check if two data types are compatible"""
        # Convert to string for comparison
        t1_str = str(type1).lower()
        t2_str = str(type2).lower()

        # Define compatible type groups
        numeric_types = ['int', 'float', 'number']
        string_types = ['object', 'string', 'str']

        # Check if both are numeric
        is_numeric_1 = any(nt in t1_str for nt in numeric_types)
        is_numeric_2 = any(nt in t2_str for nt in numeric_types)

        if is_numeric_1 and is_numeric_2:
            return True

        # Check if both are strings
        is_string_1 = any(st in t1_str for st in string_types)
        is_string_2 = any(st in t2_str for st in string_types)

        if is_string_1 and is_string_2:
            return True

        return False

    def validate_data_ranges(self, data: pd.DataFrame, field_constraints: Dict[str, Dict] = None) -> Dict[str, Any]:
        """Validate data value ranges against constraints"""
        report = {
            'range_violations': [],
            'fields_validated': 0,
            'passes_validation': True
        }

        if not field_constraints:
            # Use default constraints for known fields
            field_constraints = self._get_default_constraints()

        try:
            for field, constraints in field_constraints.items():
                if field in data.columns:
                    violations = self._check_field_constraints(data[field], field, constraints)
                    if violations:
                        report['range_violations'].extend(violations)
                        report['passes_validation'] = False

                    report['fields_validated'] += 1

        except Exception as e:
            self.logger.error(f"Data range validation failed: {e}")
            report['passes_validation'] = False

        return report

    def _get_default_constraints(self) -> Dict[str, Dict]:
        """Get default field constraints"""
        return {
            'fantasy_points': {'min': 0.0, 'max': 100.0},
            'passing_yards': {'min': -10.0, 'max': 600.0},
            'rushing_yards': {'min': -20.0, 'max': 300.0},
            'receiving_yards': {'min': 0.0, 'max': 400.0},
            'week': {'min': 1, 'max': 22},
            'season': {'min': 2020, 'max': 2030}
        }

    def _check_field_constraints(self, series: pd.Series, field_name: str, constraints: Dict) -> List[Dict]:
        """Check field values against constraints"""
        violations = []

        try:
            clean_data = series.dropna()

            if 'min' in constraints:
                min_violations = clean_data[clean_data < constraints['min']]
                for idx, value in min_violations.items():
                    violations.append({
                        'field': field_name,
                        'index': idx,
                        'value': value,
                        'constraint': 'minimum',
                        'expected': constraints['min']
                    })

            if 'max' in constraints:
                max_violations = clean_data[clean_data > constraints['max']]
                for idx, value in max_violations.items():
                    violations.append({
                        'field': field_name,
                        'index': idx,
                        'value': value,
                        'constraint': 'maximum',
                        'expected': constraints['max']
                    })

        except Exception as e:
            self.logger.warning(f"Constraint checking failed for {field_name}: {e}")

        return violations

    def validate_business_rules(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Validate business rules and logical constraints"""
        report = {
            'rule_violations': [],
            'rules_validated': 0,
            'passes_validation': True
        }

        try:
            # Rule: Fantasy points should be non-negative
            if 'fantasy_points' in data.columns:
                negative_points = data[data['fantasy_points'] < 0]
                if len(negative_points) > 0:
                    report['rule_violations'].append({
                        'rule': 'fantasy_points_non_negative',
                        'violations': len(negative_points),
                        'description': 'Fantasy points cannot be negative'
                    })
                    report['passes_validation'] = False
                report['rules_validated'] += 1

            # Rule: Attempts should be >= completions (for passing)
            if 'passing_attempts' in data.columns and 'passing_completions' in data.columns:
                invalid_completions = data[data['passing_completions'] > data['passing_attempts']]
                if len(invalid_completions) > 0:
                    report['rule_violations'].append({
                        'rule': 'completions_not_exceed_attempts',
                        'violations': len(invalid_completions),
                        'description': 'Completions cannot exceed attempts'
                    })
                    report['passes_validation'] = False
                report['rules_validated'] += 1

            # Rule: Week should be valid for season
            if 'week' in data.columns and 'season' in data.columns:
                invalid_weeks = data[(data['week'] < 1) | (data['week'] > 22)]
                if len(invalid_weeks) > 0:
                    report['rule_violations'].append({
                        'rule': 'valid_week_range',
                        'violations': len(invalid_weeks),
                        'description': 'Week must be between 1 and 22'
                    })
                    report['passes_validation'] = False
                report['rules_validated'] += 1

        except Exception as e:
            self.logger.error(f"Business rule validation failed: {e}")
            report['passes_validation'] = False

        return report

    def validate_large_dataset(self, data: pd.DataFrame, chunk_size: int = 10000) -> Dict[str, Any]:
        """Efficiently validate large datasets using chunking"""
        report = {
            'total_records': len(data),
            'chunks_processed': 0,
            'validation_summary': {
                'missing_data': {},
                'outliers': {},
                'data_quality_score': 0.0
            }
        }

        try:
            chunk_results = []

            for chunk_start in range(0, len(data), chunk_size):
                chunk_end = min(chunk_start + chunk_size, len(data))
                chunk = data.iloc[chunk_start:chunk_end]

                # Process chunk
                chunk_result = self._process_data_chunk(chunk)
                chunk_results.append(chunk_result)

                report['chunks_processed'] += 1

            # Aggregate results
            report['validation_summary'] = self._aggregate_chunk_results(chunk_results)

        except Exception as e:
            self.logger.error(f"Large dataset validation failed: {e}")

        return report

    def _process_data_chunk(self, chunk: pd.DataFrame) -> Dict[str, Any]:
        """Process a single data chunk"""
        result = {
            'size': len(chunk),
            'missing_rates': {},
            'outlier_counts': {},
            'quality_score': 0.0
        }

        try:
            # Missing data analysis
            for col in chunk.columns:
                if chunk[col].dtype in ['int64', 'float64']:
                    missing_rate = chunk[col].isna().sum() / len(chunk)
                    result['missing_rates'][col] = missing_rate

                    # Outlier detection
                    outliers = self.detect_outliers(chunk[col])
                    result['outlier_counts'][col] = len(outliers)

            # Calculate quality score
            avg_missing = np.mean(list(result['missing_rates'].values())) if result['missing_rates'] else 0.0
            result['quality_score'] = max(0.0, 1.0 - avg_missing)

        except Exception as e:
            self.logger.warning(f"Chunk processing failed: {e}")

        return result

    def _aggregate_chunk_results(self, chunk_results: List[Dict]) -> Dict[str, Any]:
        """Aggregate results from multiple chunks"""
        aggregated = {
            'missing_data': {},
            'outliers': {},
            'data_quality_score': 0.0
        }

        if not chunk_results:
            return aggregated

        try:
            # Aggregate missing data rates
            all_fields = set()
            for result in chunk_results:
                all_fields.update(result['missing_rates'].keys())

            for field in all_fields:
                field_rates = [r['missing_rates'].get(field, 0.0) for r in chunk_results if 'missing_rates' in r]
                aggregated['missing_data'][field] = np.mean(field_rates) if field_rates else 0.0

            # Aggregate outlier counts
            for field in all_fields:
                field_outliers = [r['outlier_counts'].get(field, 0) for r in chunk_results if 'outlier_counts' in r]
                aggregated['outliers'][field] = sum(field_outliers)

            # Aggregate quality scores
            quality_scores = [r['quality_score'] for r in chunk_results if 'quality_score' in r]
            aggregated['data_quality_score'] = np.mean(quality_scores) if quality_scores else 0.0

        except Exception as e:
            self.logger.warning(f"Result aggregation failed: {e}")

        return aggregated

    def batch_validate(self, datasets: List[pd.DataFrame]) -> Dict[str, Any]:
        """Perform batch validation on multiple datasets"""
        report = {
            'datasets_processed': 0,
            'total_datasets': len(datasets),
            'batch_results': [],
            'summary': {
                'average_quality_score': 0.0,
                'datasets_passing': 0,
                'common_issues': []
            }
        }

        try:
            quality_scores = []
            issue_counts = {}

            for i, dataset in enumerate(datasets):
                try:
                    # Validate individual dataset
                    dataset_result = self._validate_single_dataset(dataset, f"dataset_{i}")
                    report['batch_results'].append(dataset_result)

                    quality_scores.append(dataset_result.get('quality_score', 0.0))

                    if dataset_result.get('passes_validation', False):
                        report['summary']['datasets_passing'] += 1

                    # Track common issues
                    for issue in dataset_result.get('issues', []):
                        issue_counts[issue] = issue_counts.get(issue, 0) + 1

                    report['datasets_processed'] += 1

                except Exception as e:
                    self.logger.warning(f"Validation failed for dataset {i}: {e}")

            # Calculate summary statistics
            if quality_scores:
                report['summary']['average_quality_score'] = np.mean(quality_scores)

            # Identify common issues (appearing in >25% of datasets)
            min_occurrences = max(1, len(datasets) * 0.25)
            common_issues = [issue for issue, count in issue_counts.items() if count >= min_occurrences]
            report['summary']['common_issues'] = common_issues

        except Exception as e:
            self.logger.error(f"Batch validation failed: {e}")

        return report

    def _validate_single_dataset(self, data: pd.DataFrame, dataset_name: str) -> Dict[str, Any]:
        """Validate a single dataset comprehensively"""
        result = {
            'dataset_name': dataset_name,
            'size': len(data),
            'quality_score': 0.0,
            'passes_validation': True,
            'issues': []
        }

        try:
            # Missing data validation
            missing_report = self.validate_missing_data_rates(data)
            if not missing_report['passes_validation']:
                result['passes_validation'] = False
                result['issues'].append('excessive_missing_data')

            # Business rules validation
            rules_report = self.validate_business_rules(data)
            if not rules_report['passes_validation']:
                result['passes_validation'] = False
                result['issues'].append('business_rule_violations')

            # Calculate quality score
            missing_score = 1.0 - missing_report.get('overall_missing_rate', 0.0)
            rules_score = 1.0 if rules_report['passes_validation'] else 0.5
            result['quality_score'] = (missing_score + rules_score) / 2.0

        except Exception as e:
            self.logger.warning(f"Single dataset validation failed for {dataset_name}: {e}")
            result['passes_validation'] = False
            result['issues'].append('validation_error')

        return result

    def generate_validation_report(self, validation_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive validation report"""
        report = {
            'executive_summary': {},
            'detailed_findings': validation_results,
            'recommendations': [],
            'action_items': [],
            'report_metadata': {
                'generated_at': pd.Timestamp.now(),
                'validator_version': '1.0.0'
            }
        }

        try:
            # Generate executive summary
            report['executive_summary'] = self._generate_executive_summary(validation_results)

            # Generate recommendations
            report['recommendations'] = self._generate_recommendations(validation_results)

            # Generate action items
            report['action_items'] = self._generate_action_items(validation_results)

        except Exception as e:
            self.logger.error(f"Report generation failed: {e}")

        return report

    def _generate_executive_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate executive summary of validation results"""
        summary = {
            'overall_score': results.get('overall_score', 0.0),
            'validation_status': 'unknown',
            'key_findings': [],
            'critical_issues': 0,
            'recommendations_count': 0
        }

        try:
            score = summary['overall_score']
            if score >= 0.95:
                summary['validation_status'] = 'excellent'
            elif score >= 0.90:
                summary['validation_status'] = 'good'
            elif score >= 0.80:
                summary['validation_status'] = 'fair'
            else:
                summary['validation_status'] = 'poor'

            # Count critical issues
            correlation_results = results.get('correlation_results', {})
            for field_pair, result in correlation_results.items():
                if not result.get('passes_threshold', True):
                    summary['critical_issues'] += 1
                    summary['key_findings'].append(f"Low correlation in {field_pair}")

            summary['recommendations_count'] = len(results.get('recommendations', []))

        except Exception as e:
            self.logger.warning(f"Executive summary generation failed: {e}")

        return summary

    def _generate_recommendations(self, results: Dict[str, Any]) -> List[str]:
        """Generate actionable recommendations based on validation results"""
        recommendations = []

        try:
            overall_score = results.get('overall_score', 0.0)

            if overall_score < 0.95:
                recommendations.append("Overall validation score below threshold. Review data mapping and quality.")

            correlation_results = results.get('correlation_results', {})
            failed_correlations = [
                field_pair for field_pair, result in correlation_results.items()
                if not result.get('passes_threshold', True)
            ]

            if failed_correlations:
                recommendations.append(f"Review field mappings for: {', '.join(failed_correlations)}")

            missing_data = results.get('missing_data_results', {})
            if missing_data.get('fields_exceeding_threshold'):
                recommendations.append("Address excessive missing data in flagged fields")

            outlier_results = results.get('outlier_results', {})
            if outlier_results:
                recommendations.append("Investigate detected outliers for data quality issues")

            if not recommendations:
                recommendations.append("Validation passed. Continue monitoring data quality.")

        except Exception as e:
            self.logger.warning(f"Recommendation generation failed: {e}")

        return recommendations

    def _generate_action_items(self, results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate specific action items from validation results"""
        actions = []

        try:
            # Action items for correlation issues
            correlation_results = results.get('correlation_results', {})
            for field_pair, result in correlation_results.items():
                if not result.get('passes_threshold', True):
                    actions.append({
                        'priority': 'high',
                        'category': 'data_mapping',
                        'description': f"Investigate low correlation in {field_pair}",
                        'correlation': result.get('correlation', 0.0)
                    })

            # Action items for missing data
            missing_data = results.get('missing_data_results', {})
            for field_info in missing_data.get('fields_exceeding_threshold', []):
                actions.append({
                    'priority': 'medium',
                    'category': 'data_quality',
                    'description': f"Address missing data in {field_info['field']}",
                    'missing_rate': field_info['missing_rate']
                })

        except Exception as e:
            self.logger.warning(f"Action item generation failed: {e}")

        return actions

    def generate_correlation_summary(self, correlation_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of correlation analysis"""
        summary = {
            'total_correlations': len(correlation_results),
            'passing_correlations': 0,
            'failing_correlations': 0,
            'average_correlation': 0.0,
            'strongest_correlation': {'field_pair': '', 'correlation': 0.0},
            'weakest_correlation': {'field_pair': '', 'correlation': 1.0}
        }

        try:
            correlations = []

            for field_pair, result in correlation_results.items():
                correlation = result.get('correlation', 0.0)
                if not np.isnan(correlation):
                    correlations.append(correlation)

                    if result.get('passes_threshold', False):
                        summary['passing_correlations'] += 1
                    else:
                        summary['failing_correlations'] += 1

                    # Track strongest/weakest
                    if correlation > summary['strongest_correlation']['correlation']:
                        summary['strongest_correlation'] = {
                            'field_pair': field_pair,
                            'correlation': correlation
                        }

                    if correlation < summary['weakest_correlation']['correlation']:
                        summary['weakest_correlation'] = {
                            'field_pair': field_pair,
                            'correlation': correlation
                        }

            if correlations:
                summary['average_correlation'] = np.mean(correlations)

        except Exception as e:
            self.logger.warning(f"Correlation summary generation failed: {e}")

        return summary

    def generate_data_quality_summary(self, validation_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of data quality metrics"""
        summary = {
            'overall_quality_score': 0.0,
            'missing_data_score': 0.0,
            'outlier_score': 0.0,
            'consistency_score': 0.0,
            'data_volume': 0,
            'quality_grade': 'F'
        }

        try:
            # Missing data score
            missing_results = validation_results.get('missing_data_results', {})
            overall_missing = missing_results.get('overall_missing_rate', 0.0)
            summary['missing_data_score'] = max(0.0, 1.0 - overall_missing)

            # Consistency score (from correlations)
            correlation_results = validation_results.get('correlation_results', {})
            correlations = [
                result.get('correlation', 0.0) for result in correlation_results.values()
                if not np.isnan(result.get('correlation', np.nan))
            ]
            summary['consistency_score'] = np.mean(correlations) if correlations else 0.0

            # Overall quality score
            scores = [summary['missing_data_score'], summary['consistency_score']]
            summary['overall_quality_score'] = np.mean([s for s in scores if s > 0])

            # Quality grade
            score = summary['overall_quality_score']
            if score >= 0.95:
                summary['quality_grade'] = 'A'
            elif score >= 0.90:
                summary['quality_grade'] = 'B'
            elif score >= 0.80:
                summary['quality_grade'] = 'C'
            elif score >= 0.70:
                summary['quality_grade'] = 'D'
            else:
                summary['quality_grade'] = 'F'

        except Exception as e:
            self.logger.warning(f"Data quality summary generation failed: {e}")

        return summary

    def validate_enhanced_model_consistency(self, enhanced_data: List[EnhancedPlayerStatistics]) -> Dict[str, Any]:
        """Validate consistency of enhanced model instances"""
        report = {
            'total_records': len(enhanced_data),
            'validation_errors': [],
            'field_completeness': {},
            'consistency_score': 0.0
        }

        try:
            if not enhanced_data:
                return report

            # Check field completeness
            all_fields = enhanced_data[0].model_fields.keys()
            for field in all_fields:
                non_null_count = sum(1 for record in enhanced_data if getattr(record, field, None) is not None)
                completeness = non_null_count / len(enhanced_data)
                report['field_completeness'][field] = completeness

            # Calculate overall consistency score
            completeness_scores = list(report['field_completeness'].values())
            report['consistency_score'] = np.mean(completeness_scores) if completeness_scores else 0.0

        except Exception as e:
            self.logger.error(f"Enhanced model consistency validation failed: {e}")
            report['validation_errors'].append(str(e))

        return report

    def use_field_mapper(self, field_mapper: FieldMapper):
        """Set custom field mapper for validation"""
        self.field_mapper = field_mapper

    def get_result_schema(self) -> Dict[str, type]:
        """Get the schema for validation results"""
        return self.RESULT_SCHEMA

    def handle_validation_error(self, error: Exception, context: str):
        """Handle validation errors with appropriate logging"""
        error_msg = f"Validation error in {context}: {str(error)}"
        self.logger.error(error_msg)

        # Could implement error reporting, alerting, etc.
        # For now, just log the error

    @property
    def log(self):
        """Alias for logger property"""
        return self.logger


# Export the main class
__all__ = ['DataConsistencyValidator']