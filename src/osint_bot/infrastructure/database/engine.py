"""Async engine and session factory, created on first use from DATABASE_URL (0008.43)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from osint_bot.infrastructure.config import DATABASE_URL

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def configure_database(url: str) -> None:
    """Replace the process-wide engine (used by tests and by the matrix CI)."""
    global _engine, _sessionmaker
    ensure_database_directory(url)
    _engine = create_async_engine(url, pool_pre_ping=True)
    _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)


def _session_factory() -> async_sessionmaker[AsyncSession]:
    global _sessionmaker
    if _sessionmaker is None:
        configure_database(DATABASE_URL)
    if _sessionmaker is None:  # pragma: no cover - configure_database always sets it
        raise RuntimeError("database is not configured")
    return _sessionmaker


@asynccontextmanager
async def transaction() -> AsyncIterator[AsyncSession]:
    """One session in one transaction: commit on success, roll back on any exception."""
    async with _session_factory()() as session, session.begin():
        yield session


async def dispose_database() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None


SQLITE_PREFIX = "sqlite+aiosqlite:///"


def ensure_database_directory(url: str) -> None:
    """A fresh checkout has no database/ folder; SQLite cannot create the directory itself."""
    if url.startswith(SQLITE_PREFIX):
        path = url[len(SQLITE_PREFIX) :]
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
