"""Alembic baseline matches the models, and the round trip works on every engine (0008.45)."""

import asyncio

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from osint_bot.infrastructure.database.migrations import downgrade_to_base, upgrade_to_head
from osint_bot.infrastructure.database.models import Base

pytestmark = pytest.mark.db


async def _reset(url: str) -> None:
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await engine.dispose()


async def _columns(url: str) -> dict[str, set[str]]:
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        result = await conn.run_sync(_read_columns)
    await engine.dispose()
    return result


def _read_columns(sync_conn: object) -> dict[str, set[str]]:
    inspector = inspect(sync_conn)
    tables = {
        name: {column["name"] for column in inspector.get_columns(name)}
        for name in inspector.get_table_names()
        if name != "alembic_version"
    }
    return tables


def test_upgrade_creates_exactly_the_model_tables_and_columns(database_url: str) -> None:
    asyncio.run(_reset(database_url))
    upgrade_to_head(database_url)
    migrated = asyncio.run(_columns(database_url))
    expected = {
        table.name: {column.name for column in table.columns}
        for table in Base.metadata.sorted_tables
    }
    assert migrated == expected
    asyncio.run(_reset(database_url))


def test_downgrade_to_base_removes_every_table_and_upgrade_restores_them(
    database_url: str,
) -> None:
    asyncio.run(_reset(database_url))
    upgrade_to_head(database_url)
    downgrade_to_base(database_url)
    assert asyncio.run(_columns(database_url)) == {}
    upgrade_to_head(database_url)
    assert set(asyncio.run(_columns(database_url))) == set(Base.metadata.tables)
    asyncio.run(_reset(database_url))
