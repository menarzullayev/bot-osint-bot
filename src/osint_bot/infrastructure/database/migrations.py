"""Run Alembic from code (the runtime upgrades the schema once before any process starts)."""

from pathlib import Path

from alembic import command
from alembic.config import Config

from osint_bot.infrastructure.config import DATABASE_URL
from osint_bot.infrastructure.database.engine import ensure_database_directory

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _target_url(url: str | None) -> str:
    return url or DATABASE_URL


def _config(url: str | None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", MIGRATIONS_DIR.as_posix())
    if url is not None:
        # env.py reads this before DATABASE_URL, so a caller can migrate a database it chose.
        cfg.attributes["url"] = url
    return cfg


def upgrade_to_head(url: str | None = None) -> None:
    ensure_database_directory(_target_url(url))
    command.upgrade(_config(url), "head")


def downgrade_to_base(url: str | None = None) -> None:
    command.downgrade(_config(url), "base")
