"""Shared test settings. Dummy Telegram credentials only; real values never belong in tests."""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import text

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


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """DATABASE_URL of the CI matrix (PostgreSQL, MySQL, SQLite), else a temporary SQLite file."""
    return os.environ.get("DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path.as_posix()}/test.db"


async def reset_schema() -> None:
    """Drop every table the bot owns (and Alembic's version table), then create the models."""
    async with transaction() as session:
        await session.run_sync(lambda sync: Base.metadata.drop_all(sync.connection()))
        await session.execute(text("DROP TABLE IF EXISTS alembic_version"))
        await session.run_sync(lambda sync: Base.metadata.create_all(sync.connection()))


@pytest.fixture
async def db(database_url: str) -> AsyncIterator[None]:
    configure_database(database_url)
    await reset_schema()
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
