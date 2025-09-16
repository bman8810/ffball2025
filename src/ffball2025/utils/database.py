"""Database connection utilities and session management."""

import os
import logging
from typing import Generator, Optional
from contextlib import contextmanager

from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
import yaml

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and sessions."""

    def __init__(self, database_url: Optional[str] = None, echo: bool = False):
        """Initialize database manager.

        Args:
            database_url: Database connection URL. If None, loads from config or env.
            echo: Whether to echo SQL queries for debugging.
        """
        self.database_url = database_url or self._get_database_url()
        self.echo = echo
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker] = None

    def _get_database_url(self) -> str:
        """Get database URL from environment or config file."""
        # First try environment variable
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            return database_url

        # Fall back to config file
        try:
            config_path = os.path.join(os.getcwd(), "config.yaml")
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            return config.get("database", {}).get("url", "")
        except (FileNotFoundError, yaml.YAMLError, KeyError):
            pass

        # Default for development
        return "postgresql://postgres:password@localhost:5432/ffball2025"

    @property
    def engine(self) -> Engine:
        """Get or create database engine."""
        if self._engine is None:
            self._engine = self._create_engine()
        return self._engine

    def _create_engine(self) -> Engine:
        """Create database engine with appropriate configuration."""
        logger.info(f"Creating database engine for URL: {self._mask_url(self.database_url)}")

        # Special handling for different database types
        if self.database_url.startswith("sqlite"):
            # SQLite-specific configuration
            engine = create_engine(
                self.database_url,
                echo=self.echo,
                poolclass=StaticPool,
                connect_args={
                    "check_same_thread": False,
                    "timeout": 20
                }
            )
        elif self.database_url.startswith("postgresql"):
            # PostgreSQL-specific configuration
            engine = create_engine(
                self.database_url,
                echo=self.echo,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,
                pool_recycle=3600,
                connect_args={
                    "connect_timeout": 10,
                }
            )
        else:
            # Generic configuration
            engine = create_engine(
                self.database_url,
                echo=self.echo,
                pool_pre_ping=True
            )

        return engine

    @property
    def session_factory(self) -> sessionmaker:
        """Get or create session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                autoflush=True,
                autocommit=False,
                expire_on_commit=False
            )
        return self._session_factory

    def create_session(self) -> Session:
        """Create a new database session."""
        return self.session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations."""
        session = self.create_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def test_connection(self) -> bool:
        """Test database connection."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute("SELECT 1")
                result.fetchone()
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False

    def create_tables(self, base_class) -> bool:
        """Create all tables defined in the base class.

        Args:
            base_class: SQLAlchemy declarative base class

        Returns:
            True if successful, False otherwise
        """
        try:
            base_class.metadata.create_all(self.engine)
            logger.info("Database tables created successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            return False

    def drop_tables(self, base_class) -> bool:
        """Drop all tables defined in the base class.

        Args:
            base_class: SQLAlchemy declarative base class

        Returns:
            True if successful, False otherwise
        """
        try:
            base_class.metadata.drop_all(self.engine)
            logger.info("Database tables dropped successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to drop database tables: {e}")
            return False

    def close(self) -> None:
        """Close database connections."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.info("Database connections closed")

    def _mask_url(self, url: str) -> str:
        """Mask sensitive information in database URL for logging."""
        if "://" not in url:
            return url

        try:
            protocol, rest = url.split("://", 1)
            if "@" in rest:
                credentials, host_and_db = rest.split("@", 1)
                # Mask password
                if ":" in credentials:
                    username, _ = credentials.split(":", 1)
                    masked_credentials = f"{username}:***"
                else:
                    masked_credentials = "***"
                return f"{protocol}://{masked_credentials}@{host_and_db}"
            else:
                return url
        except ValueError:
            return url


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_database_manager(database_url: Optional[str] = None, echo: bool = False) -> DatabaseManager:
    """Get the global database manager instance.

    Args:
        database_url: Database connection URL. Only used on first call.
        echo: Whether to echo SQL queries. Only used on first call.

    Returns:
        DatabaseManager instance
    """
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(database_url=database_url, echo=echo)
    return _db_manager


def get_engine() -> Engine:
    """Get database engine."""
    return get_database_manager().engine


def get_session() -> Session:
    """Create a new database session."""
    return get_database_manager().create_session()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations."""
    with get_database_manager().session_scope() as session:
        yield session


def test_connection() -> bool:
    """Test database connection."""
    return get_database_manager().test_connection()


def create_tables(base_class) -> bool:
    """Create all tables defined in the base class."""
    return get_database_manager().create_tables(base_class)


def drop_tables(base_class) -> bool:
    """Drop all tables defined in the base class."""
    return get_database_manager().drop_tables(base_class)


def reset_database_manager() -> None:
    """Reset the global database manager instance (useful for testing)."""
    global _db_manager
    if _db_manager:
        _db_manager.close()
        _db_manager = None