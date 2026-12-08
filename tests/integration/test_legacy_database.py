"""A SQLite file from the pre-migration schema is adopted by the baseline; rows stay (0008.45)."""

import asyncio
import sqlite3
from pathlib import Path

from sqlalchemy import text

from osint_bot.infrastructure.database.engine import dispose_database, transaction
from osint_bot.infrastructure.database.migrations import upgrade_to_head

# The DDL the bot used before Alembic (the former infrastructure/database/schema.py).
LEGACY_DDL = """
CREATE TABLE users (id INTEGER PRIMARY KEY, telegram_id INTEGER UNIQUE NOT NULL, username TEXT,
    first_name TEXT, stars_balance INTEGER DEFAULT 0, is_premium BOOLEAN DEFAULT 0,
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE sessions (id INTEGER PRIMARY KEY AUTOINCREMENT, phone_number TEXT UNIQUE NOT NULL,
    session_string TEXT NOT NULL, is_active BOOLEAN DEFAULT 1, ban_status TEXT DEFAULT 'ok',
    last_used TIMESTAMP);
CREATE TABLE search_history (id INTEGER PRIMARY KEY AUTOINCREMENT, searcher_id INTEGER,
    target_id INTEGER, target_username TEXT, found_data_json TEXT,
    searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(searcher_id) REFERENCES users(telegram_id));
CREATE TABLE dumped_media (id INTEGER PRIMARY KEY AUTOINCREMENT, target_id INTEGER NOT NULL,
    media_type TEXT NOT NULL, file_id TEXT NOT NULL, message_id INTEGER,
    captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE monitoring_tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL, status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id) REFERENCES users(telegram_id));
CREATE TABLE story_targets (id INTEGER PRIMARY KEY AUTOINCREMENT, target_key TEXT UNIQUE NOT NULL,
    target_id INTEGER, target_username TEXT, status TEXT DEFAULT 'active',
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, added_by INTEGER);
CREATE TABLE story_monitor_state (target_key TEXT PRIMARY KEY, message_thread_id INTEGER,
    last_story_id INTEGER NOT NULL DEFAULT 0, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE story_events (id INTEGER PRIMARY KEY AUTOINCREMENT, target_key TEXT NOT NULL,
    story_id INTEGER NOT NULL, detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    uploaded INTEGER DEFAULT 0, UNIQUE(target_key, story_id));
"""


def _make_legacy_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(LEGACY_DDL)
    conn.execute("INSERT INTO users (telegram_id, stars_balance) VALUES (111, 40)")
    conn.execute(
        "INSERT INTO story_targets (target_key, target_id, target_username) "
        "VALUES ('id:111', 111, 'legacy_user')"
    )
    conn.commit()
    conn.close()


async def _read_back(url: str) -> tuple[int, str, str | None]:
    from osint_bot.infrastructure.database.engine import configure_database

    configure_database(url)
    try:
        async with transaction() as session:
            stars = (
                await session.execute(text("SELECT stars_balance FROM users WHERE telegram_id=111"))
            ).scalar_one()
            target = (
                await session.execute(
                    text("SELECT target_username FROM story_targets WHERE target_key='id:111'")
                )
            ).scalar_one()
            version = (
                await session.execute(text("SELECT version_num FROM alembic_version"))
            ).scalar_one()
        return int(stars), str(target), str(version)
    finally:
        await dispose_database()


def test_upgrade_head_keeps_rows_of_the_legacy_sqlite_file(tmp_path: Path) -> None:
    db_file = tmp_path / "database" / "osint.db"
    db_file.parent.mkdir()
    _make_legacy_db(db_file)
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    upgrade_to_head(url)

    stars, username, version = asyncio.run(_read_back(url))
    assert stars == 40
    assert username == "legacy_user"
    assert version == "0001_baseline"


def test_legacy_file_without_sync_requests_gets_the_new_table(tmp_path: Path) -> None:
    db_file = tmp_path / "osint.db"
    _make_legacy_db(db_file)
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    upgrade_to_head(url)
    conn = sqlite3.connect(db_file)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert "sync_requests" in tables
