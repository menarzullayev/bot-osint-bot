"""Shared test settings. Dummy Telegram credentials only; real values never belong in tests."""

import os
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import inspect, text

# The settings module refuses to import without these (infrastructure/config.py). Dummies only.
os.environ.setdefault("API_ID", "1")
os.environ.setdefault("API_HASH", "dummy-hash")
os.environ.setdefault("BOT_TOKEN", "1:dummy")
os.environ.setdefault("DUMP_CHANNEL_ID", "-1")

from hypothesis import HealthCheck
from hypothesis import settings as hypothesis_settings

from osint_bot.infrastructure.database.engine import (
    configure_database,
    dispose_database,
    transaction,
)
from osint_bot.infrastructure.database.models import Base


@pytest.fixture(scope="session")
def database_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    """DATABASE_URL of the CI matrix, else one temporary SQLite file per run."""
    return (
        os.environ.get("DATABASE_URL")
        or f"sqlite+aiosqlite:///{tmp_path_factory.mktemp('db').as_posix()}/test.db"
    )


#: Databases whose schema exists in this run (0008.111 B variant: built once, cleared per test).
_SCHEMA_READY: set[str] = set()


async def reset_schema(url: str) -> None:
    """Build the models once per database and run; later tests delete rows (0008.111)."""
    async with transaction() as session:
        present = await session.run_sync(
            lambda sync: set(inspect(sync.connection()).get_table_names())
        )
        if url in _SCHEMA_READY and set(Base.metadata.tables) <= present:
            for table in reversed(Base.metadata.sorted_tables):
                await session.execute(table.delete())
            return
        await session.run_sync(lambda sync: Base.metadata.drop_all(sync.connection()))
        await session.execute(text("DROP TABLE IF EXISTS alembic_version"))
        await session.run_sync(lambda sync: Base.metadata.create_all(sync.connection()))
    _SCHEMA_READY.add(url)


@pytest.fixture
async def db(database_url: str) -> AsyncIterator[None]:
    configure_database(database_url)
    await reset_schema(database_url)
    yield
    await dispose_database()


hypothesis_settings.register_profile(
    "ci",
    max_examples=50,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
hypothesis_settings.load_profile("ci")
