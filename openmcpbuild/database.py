"""
Database initialization and session management for OpenMCPBuild.

Uses SQLAlchemy 2.0 async with SQLite (aiosqlite) for zero-config deployment.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
    AsyncEngine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from .config import settings
from .models import Base


class DatabaseManager:
    """Manages database engine and sessions."""

    def __init__(self, database_url: str = None):
        self.database_url = database_url or settings.DATABASE_URL
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

    @property
    def engine(self) -> AsyncEngine:
        if self._engine is None:
            url = make_url(self.database_url)
            if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
                path = Path(url.database).expanduser()
                path.parent.mkdir(parents=True, exist_ok=True)
                self.database_url = url.set(database=str(path)).render_as_string(hide_password=False)
            self._engine = create_async_engine(
                self.database_url,
                echo=settings.DEBUG,
                pool_pre_ping=True,
                connect_args={"check_same_thread": False} if "sqlite" in self.database_url else {},
            )
            if url.get_backend_name() == "sqlite":
                @event.listens_for(self._engine.sync_engine, "connect")
                def configure_sqlite(connection, _):
                    cursor = connection.cursor()
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.execute("PRAGMA busy_timeout=5000")
                    cursor.close()
        return self._engine

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        if self._session_factory is None:
            self._session_factory = async_sessionmaker(
                self.engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            )
        return self._session_factory

    @asynccontextmanager
    async def session(self) -> AsyncSession:
        """Provide a transactional scope as a context manager."""
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def init_db(self) -> None:
        """Initialize database tables."""
        async with self.engine.begin() as conn:
            # Enable WAL mode for SQLite for better concurrency
            if "sqlite" in self.database_url:
                await conn.execute(text("PRAGMA journal_mode=WAL;"))
                await conn.execute(text("PRAGMA busy_timeout=5000;"))
                await conn.execute(text("PRAGMA foreign_keys=ON;"))
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        """Close the database engine."""
        if self._engine:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    async def check_connection(self) -> bool:
        """Check if database is accessible."""
        try:
            async with self.session() as session:
                await session.execute(text("SELECT 1"))
            return True
        except Exception:
            return False


# Global database manager instance
db_manager = DatabaseManager()


async def get_db() -> AsyncSession:
    """FastAPI dependency for database sessions."""
    async with db_manager.session() as session:
        yield session


async def init_database() -> None:
    """Initialize database on startup."""
    await db_manager.init_db()


async def close_database() -> None:
    """Close database on shutdown."""
    await db_manager.close()
