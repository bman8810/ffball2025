"""Tests for configuration management."""

import os
import sys
import tempfile
import pytest
from unittest.mock import patch, mock_open
import yaml
from pydantic import ValidationError

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.config import (
    Settings,
    LeagueConfig,
    ScoringRules,
    RosterSlots,
    ModelConfig,
    get_settings,
    load_config,
    get_scoring_rules_for_type,
    reset_settings
)


class TestScoringRules:
    """Test ScoringRules validation."""

    def test_valid_scoring_rules(self):
        """Test valid scoring rules creation."""
        rules = ScoringRules(
            pass_yards=0.04,
            pass_td=4,
            rush_yards=0.1,
            rush_td=6,
            rec_yards=0.1,
            rec_td=6,
            receptions=1.0,
            interceptions=-2,
            fumbles=-2
        )

        assert rules.pass_yards == 0.04
        assert rules.receptions == 1.0
        assert rules.interceptions == -2

    def test_invalid_yard_scoring(self):
        """Test validation of yard scoring values."""
        with pytest.raises(ValidationError, match="Yard scoring must be between 0 and 1"):
            ScoringRules(pass_yards=1.5)

        with pytest.raises(ValidationError, match="Yard scoring must be between 0 and 1"):
            ScoringRules(rush_yards=-0.1)

    def test_invalid_ppr_scoring(self):
        """Test validation of PPR values."""
        with pytest.raises(ValidationError, match="PPR scoring must be between 0 and 2"):
            ScoringRules(receptions=3.0)

        with pytest.raises(ValidationError, match="PPR scoring must be between 0 and 2"):
            ScoringRules(receptions=-0.5)

    def test_default_values(self):
        """Test default scoring rules."""
        rules = ScoringRules()

        assert rules.pass_yards == 0.04
        assert rules.pass_td == 4
        assert rules.receptions == 1.0  # Default PPR


class TestRosterSlots:
    """Test RosterSlots validation."""

    def test_valid_roster_slots(self):
        """Test valid roster configuration."""
        slots = RosterSlots(
            QB=1, RB=2, WR=3, TE=1,
            FLEX=1, DST=1, K=1, BENCH=6
        )

        assert slots.QB == 1
        assert slots.RB == 2
        assert slots.BENCH == 6

    def test_roster_slot_bounds(self):
        """Test roster slot validation bounds."""
        with pytest.raises(ValidationError):
            RosterSlots(QB=5)  # Too many QBs

        with pytest.raises(ValidationError):
            RosterSlots(BENCH=20)  # Too many bench spots

        with pytest.raises(ValidationError):
            RosterSlots(WR=-1)  # Negative slots


class TestLeagueConfig:
    """Test LeagueConfig validation."""

    def test_valid_league_config(self):
        """Test valid league configuration."""
        league = LeagueConfig(
            id=1,
            name="Test League",
            type="ppr"
        )

        assert league.id == 1
        assert league.name == "Test League"
        assert league.type == "ppr"
        assert isinstance(league.scoring_rules, ScoringRules)

    def test_empty_league_name(self):
        """Test validation of empty league name."""
        with pytest.raises(ValidationError, match="League name cannot be empty"):
            LeagueConfig(id=1, name="")

        with pytest.raises(ValidationError, match="League name cannot be empty"):
            LeagueConfig(id=1, name="   ")

    def test_invalid_league_type(self):
        """Test validation of league type."""
        with pytest.raises(ValidationError):
            LeagueConfig(id=1, name="Test", type="invalid_type")


class TestModelConfig:
    """Test ModelConfig validation."""

    def test_valid_model_config(self):
        """Test valid model configuration."""
        model = ModelConfig(
            recency_weights=[0.4, 0.3, 0.2, 0.1],
            variance_window=8,
            simulation_runs=1000,
            matchup_influence=0.3
        )

        assert model.recency_weights == [0.4, 0.3, 0.2, 0.1]
        assert model.variance_window == 8
        assert model.simulation_runs == 1000

    def test_invalid_recency_weights(self):
        """Test validation of recency weights."""
        # Weights don't sum to 1
        with pytest.raises(ValidationError, match="Recency weights must sum to 1.0"):
            ModelConfig(recency_weights=[0.5, 0.3, 0.1])

        # Negative weights
        with pytest.raises(ValidationError, match="All weights must be non-negative"):
            ModelConfig(recency_weights=[0.5, -0.2, 0.4, 0.3])

        # Too few weights
        with pytest.raises(ValidationError, match="Must provide 2-8 recency weights"):
            ModelConfig(recency_weights=[1.0])

    def test_invalid_bounds(self):
        """Test validation of numeric bounds."""
        with pytest.raises(ValidationError):
            ModelConfig(variance_window=2)  # Too small

        with pytest.raises(ValidationError):
            ModelConfig(simulation_runs=50)  # Too small

        with pytest.raises(ValidationError):
            ModelConfig(matchup_influence=1.5)  # Too large


class TestConfigurationLoader:
    """Test configuration loading functionality."""

    def setup_method(self):
        """Reset settings before each test."""
        reset_settings()

    def test_load_valid_config(self):
        """Test loading valid configuration from YAML."""
        config_content = """
league:
  id: 1
  name: "Test League"
  type: "ppr"
  scoring_rules:
    pass_yards: 0.04
    pass_td: 4
    receptions: 1.0
  roster_slots:
    QB: 1
    RB: 2

model:
  recency_weights: [0.4, 0.3, 0.2, 0.1]
  variance_window: 8

scheduling:
  timezone: "America/New_York"

data_sources:
  primary: "espn"

monitoring:
  log_level: "INFO"

database:
  url: "sqlite:///test.db"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            settings = load_config(config_path)

            assert settings.league.id == 1
            assert settings.league.name == "Test League"
            assert settings.league.type == "ppr"
            assert settings.model.variance_window == 8
            assert settings.scheduling.timezone == "America/New_York"
            assert settings.database.url == "sqlite:///test.db"
        finally:
            os.unlink(config_path)

    def test_load_missing_config(self):
        """Test error handling for missing config file."""
        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/config.yaml")

    def test_load_invalid_yaml(self):
        """Test error handling for invalid YAML."""
        config_content = """
league:
  id: 1
  name: "Test
  invalid: yaml: content
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            with pytest.raises(yaml.YAMLError):
                load_config(config_path)
        finally:
            os.unlink(config_path)

    def test_load_invalid_config_values(self):
        """Test error handling for invalid configuration values."""
        config_content = """
league:
  id: 1
  name: ""  # Invalid empty name
  type: "ppr"

database:
  url: "invalid-url"  # Invalid URL format
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            with pytest.raises(ValidationError):
                load_config(config_path)
        finally:
            os.unlink(config_path)

    def test_environment_variable_overrides(self):
        """Test environment variable overrides."""
        config_content = """
league:
  id: 1
  name: "Test League"
  type: "ppr"

database:
  url: "sqlite:///default.db"
  pool_size: 5

monitoring:
  log_level: "INFO"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            # Set environment variables
            with patch.dict(os.environ, {
                'FFBALL_DATABASE__URL': 'postgresql://test:test@localhost/test',
                'FFBALL_DATABASE__POOL_SIZE': '10',
                'FFBALL_MONITORING__LOG_LEVEL': 'DEBUG'
            }):
                settings = load_config(config_path)

                assert settings.database.url == 'postgresql://test:test@localhost/test'
                assert settings.database.pool_size == 10
                assert settings.monitoring.log_level == 'DEBUG'
        finally:
            os.unlink(config_path)

    def test_singleton_pattern(self):
        """Test that get_settings returns the same instance."""
        config_content = """
league:
  id: 1
  name: "Test League"
  type: "ppr"

database:
  url: "sqlite:///test.db"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            with patch('ffball2025.config.settings._find_config_file', return_value=config_path):
                settings1 = get_settings()
                settings2 = get_settings()

                # Should be the same instance
                assert settings1 is settings2

                # Force reload
                settings3 = get_settings(reload=True)
                assert settings3 is not settings1  # New instance after reload
        finally:
            os.unlink(config_path)


class TestScoringRulesHelper:
    """Test scoring rules helper functions."""

    def test_get_scoring_rules_ppr(self):
        """Test PPR scoring rules."""
        rules = get_scoring_rules_for_type('ppr')
        assert rules.receptions == 1.0
        assert rules.pass_yards == 0.04
        assert rules.rush_td == 6

    def test_get_scoring_rules_half_ppr(self):
        """Test half-PPR scoring rules."""
        rules = get_scoring_rules_for_type('half_ppr')
        assert rules.receptions == 0.5
        assert rules.pass_yards == 0.04

    def test_get_scoring_rules_standard(self):
        """Test standard scoring rules."""
        rules = get_scoring_rules_for_type('standard')
        assert rules.receptions == 0.0
        assert rules.rush_yards == 0.1

    def test_get_scoring_rules_invalid_type(self):
        """Test default behavior for invalid type."""
        rules = get_scoring_rules_for_type('invalid')
        assert rules.receptions == 1.0  # Defaults to PPR


class TestConfigurationIntegration:
    """Integration tests for configuration system."""

    def setup_method(self):
        """Reset settings before each test."""
        reset_settings()

    def test_full_config_roundtrip(self):
        """Test complete configuration loading and validation."""
        # Use the actual config.yaml structure from the project
        config_content = """
league:
  id: 1
  name: "Main League"
  type: "ppr"
  scoring_rules:
    pass_yards: 0.04
    pass_td: 4
    rush_yards: 0.1
    rush_td: 6
    rec_yards: 0.1
    rec_td: 6
    receptions: 1.0
    interceptions: -2
    fumbles: -2
  roster_slots:
    QB: 1
    RB: 2
    WR: 3
    TE: 1
    FLEX: 1
    DST: 1
    K: 1
    BENCH: 6

model:
  recency_weights: [0.4, 0.3, 0.2, 0.1]
  variance_window: 8
  simulation_runs: 1000
  matchup_influence: 0.3

scheduling:
  timezone: "America/New_York"
  weekly_run: "0 6 * * 2"
  sunday_refresh: "0 10 * * 0"

data_sources:
  primary: "espn"
  fallback: ["yahoo", "mock"]

monitoring:
  log_level: "INFO"
  alert_email: "admin@ffball2025.com"
  freshness_threshold_hours: 48
  null_rate_threshold: 0.1
  row_count_min_pct: 80

database:
  url: "postgresql://user:password@localhost:5432/ffball2025"
  echo: false
  pool_size: 5
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            settings = load_config(config_path)

            # Verify all sections loaded correctly
            assert settings.league.name == "Main League"
            assert settings.league.scoring_rules.receptions == 1.0
            assert settings.league.roster_slots.BENCH == 6

            assert settings.model.simulation_runs == 1000
            assert len(settings.model.recency_weights) == 4

            assert settings.scheduling.timezone == "America/New_York"

            assert settings.data_sources.primary == "espn"
            assert "yahoo" in settings.data_sources.fallback

            assert settings.monitoring.log_level == "INFO"
            assert settings.monitoring.freshness_threshold_hours == 48

            assert "postgresql://" in settings.database.url
            assert settings.database.pool_size == 5

        finally:
            os.unlink(config_path)