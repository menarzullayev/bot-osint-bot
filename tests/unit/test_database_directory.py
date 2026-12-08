"""The SQLite file's folder is created on demand; other engines are left alone."""

from pathlib import Path

from osint_bot.infrastructure.database.engine import ensure_database_directory


def test_sqlite_parent_folder_is_created(tmp_path: Path) -> None:
    target = tmp_path / "fresh" / "database" / "osint.db"
    ensure_database_directory(f"sqlite+aiosqlite:///{target.as_posix()}")
    assert target.parent.is_dir()


def test_non_sqlite_urls_and_memory_databases_touch_nothing(tmp_path: Path) -> None:
    ensure_database_directory("postgresql+asyncpg://ci:ci@127.0.0.1:25432/ci_osint")
    ensure_database_directory("sqlite+aiosqlite:///:memory:")
    assert list(tmp_path.iterdir()) == []
