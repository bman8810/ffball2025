"""Tests for database utilities."""

import os
import sys
import tempfile
import pytest
from unittest.mock import patch, MagicMock

# Add src to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from ffball2025.utils.database import (
    DatabaseManager,
    get_database_manager,
    session_scope,
    test_connection,
    reset_database_manager
)


class TestDatabaseManager:
    """Test DatabaseManager class."""

    def setup_method(self):
        """Set up test fixtures."""
        # Reset global state
        reset_database_manager()

    def test_init_with_explicit_url(self):
        """Test DatabaseManager initialization with explicit URL."""
        test_url = "sqlite:///test.db"
        manager = DatabaseManager(database_url=test_url, echo=True)

        assert manager.database_url == test_url
        assert manager.echo is True

    def test_init_from_environment(self):
        """Test DatabaseManager initialization from environment variable."""
        test_url = "postgresql://test:test@localhost:5432/test"

        with patch.dict(os.environ, {"DATABASE_URL": test_url}):
            manager = DatabaseManager()
            assert manager.database_url == test_url

    def test_init_from_config_file(self):
        """Test DatabaseManager initialization from config file."""
        config_content = """
database:
  url: "postgresql://config:config@localhost:5432/config_db"
"""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            with patch('os.getcwd', return_value=os.path.dirname(config_path)):
                with patch('ffball2025.utils.database.os.path.join', return_value=config_path):
                    manager = DatabaseManager()
                    assert "postgresql://config:config@localhost:5432/config_db" in manager.database_url
        finally:
            os.unlink(config_path)

    def test_default_database_url(self):
        """Test fallback to default database URL."""
        with patch.dict(os.environ, {}, clear=True):
            with patch('builtins.open', side_effect=FileNotFoundError()):
                manager = DatabaseManager()
                assert "postgresql://postgres:password@localhost:5432/ffball2025" in manager.database_url

    def test_mask_url(self):
        """Test URL masking for logging."""
        manager = DatabaseManager()

        # Test PostgreSQL URL masking
        url = "postgresql://user:secret@localhost:5432/db"
        masked = manager._mask_url(url)
        assert "secret" not in masked
        assert "user:***" in masked

        # Test URL without credentials
        url = "postgresql://localhost:5432/db"
        masked = manager._mask_url(url)
        assert masked == url

        # Test malformed URL
        url = "not-a-url"
        masked = manager._mask_url(url)
        assert masked == url

    def test_sqlite_engine_creation(self):
        """Test SQLite engine creation."""
        manager = DatabaseManager(database_url="sqlite:///test.db")
        engine = manager.engine

        assert engine is not None
        assert str(engine.url).startswith("sqlite:")

    @patch('ffball2025.utils.database.create_engine')
    def test_postgresql_engine_creation(self, mock_create_engine):
        """Test PostgreSQL engine creation."""
        mock_engine = MagicMock()
        mock_create_engine.return_value = mock_engine

        manager = DatabaseManager(database_url="postgresql://user:pass@localhost:5432/db")
        engine = manager.engine

        assert engine == mock_engine
        mock_create_engine.assert_called_once()

        # Check that PostgreSQL-specific options were used
        call_args = mock_create_engine.call_args
        assert call_args[1]['pool_size'] == 5
        assert call_args[1]['max_overflow'] == 10
        assert call_args[1]['pool_pre_ping'] is True

    def test_session_creation(self):
        """Test session creation."""
        manager = DatabaseManager(database_url="sqlite:///test.db")
        session = manager.create_session()

        assert session is not None
        session.close()

    def test_session_scope_success(self):
        """Test successful session scope."""
        manager = DatabaseManager(database_url="sqlite:///test.db")

        with manager.session_scope() as session:
            # Session should be active
            assert session is not None
            assert session.is_active

    def test_session_scope_rollback(self):
        """Test session scope with exception (rollback)."""
        manager = DatabaseManager(database_url="sqlite:///test.db")

        with pytest.raises(ValueError):
            with manager.session_scope() as session:
                # Force an exception
                raise ValueError("Test exception")

    @patch('ffball2025.utils.database.DatabaseManager.engine')
    def test_connection_test_success(self, mock_engine):
        """Test successful connection test."""
        mock_connection = MagicMock()
        mock_result = MagicMock()
        mock_connection.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_connection

        manager = DatabaseManager(database_url="sqlite:///test.db")
        result = manager.test_connection()

        assert result is True

    @patch('ffball2025.utils.database.DatabaseManager.engine')
    def test_connection_test_failure(self, mock_engine):
        """Test failed connection test."""
        mock_engine.connect.side_effect = Exception("Connection failed")

        manager = DatabaseManager(database_url="sqlite:///test.db")
        result = manager.test_connection()

        assert result is False

    def test_close(self):
        """Test closing database connections."""
        manager = DatabaseManager(database_url="sqlite:///test.db")

        # Access engine to create it
        _ = manager.engine
        assert manager._engine is not None

        manager.close()
        assert manager._engine is None
        assert manager._session_factory is None


class TestGlobalFunctions:
    """Test global database functions."""

    def setup_method(self):
        """Set up test fixtures."""
        reset_database_manager()

    def test_get_database_manager_singleton(self):
        """Test that get_database_manager returns singleton."""
        manager1 = get_database_manager()
        manager2 = get_database_manager()

        assert manager1 is manager2

    def test_session_scope_global(self):
        """Test global session_scope function."""
        with patch('ffball2025.utils.database.get_database_manager') as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager

            with session_scope() as session:
                pass

            mock_manager.session_scope.assert_called_once()

    @patch('ffball2025.utils.database.get_database_manager')
    def test_test_connection_global(self, mock_get_manager):
        """Test global test_connection function."""
        mock_manager = MagicMock()
        mock_manager.test_connection.return_value = True
        mock_get_manager.return_value = mock_manager

        result = test_connection()

        assert result is True
        mock_manager.test_connection.assert_called_once()

    def test_reset_database_manager(self):
        """Test resetting global database manager."""
        # Create a manager
        manager1 = get_database_manager()

        # Reset and create new one
        reset_database_manager()
        manager2 = get_database_manager()

        # Should be different instances
        assert manager1 is not manager2