"""Alembic environment: async engine, DATABASE_URL (or the caller's URL), batch mode for SQLite."""

import asyncio

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import create_async_engine

from osint_bot.infrastructure.config import DATABASE_URL
from osint_bot.infrastructure.database.engine import ensure_database_directory
from osint_bot.infrastructure.database.models import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    url = config.attributes.get("url") or DATABASE_URL
    return str(url)


def _render_as_batch(url: str) -> bool:
    # SQLite cannot ALTER most things in place; batch mode rebuilds the table (0007.9 condition).
    return url.startswith("sqlite")


def run_migrations_offline() -> None:
    url = _url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=_render_as_batch(url),
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection, url: str) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=_render_as_batch(url),
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations(url: str) -> None:
    engine = create_async_engine(url, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(lambda sync_conn: _do_run_migrations(sync_conn, url))
    await engine.dispose()


def run_migrations_online() -> None:
    url = _url()
    ensure_database_directory(url)
    asyncio.run(run_async_migrations(url))


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
