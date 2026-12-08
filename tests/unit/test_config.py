"""Settings: required Telegram credentials, defaults and parsing."""

import pytest
from pydantic import ValidationError

from osint_bot.infrastructure.config import Settings, require_telegram_credentials

CREDENTIALS = ("API_ID", "API_HASH", "BOT_TOKEN", "DUMP_CHANNEL_ID")


def test_missing_credentials_stop_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in CREDENTIALS:
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValueError, match="to'liq kiritilmagan"):
        require_telegram_credentials(Settings(_env_file=None))  # type: ignore[call-arg]


def test_partial_credentials_stop_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ID", "1")
    monkeypatch.setenv("API_HASH", "")  # empty is not a credential
    monkeypatch.setenv("BOT_TOKEN", "1:dummy")
    monkeypatch.setenv("DUMP_CHANNEL_ID", "-1")
    with pytest.raises(ValueError, match="to'liq kiritilmagan"):
        require_telegram_credentials(Settings(_env_file=None))  # type: ignore[call-arg]


def test_settings_load_without_credentials_for_migrations(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in CREDENTIALS:
        monkeypatch.delenv(name, raising=False)
    assert Settings(_env_file=None).api_id == 0  # type: ignore[call-arg]


def test_booleans_and_ports_are_parsed_and_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_ID", "1")
    monkeypatch.setenv("API_HASH", "dummy-hash")
    monkeypatch.setenv("BOT_TOKEN", "1:dummy")
    monkeypatch.setenv("DUMP_CHANNEL_ID", "-1")
    monkeypatch.setenv("STORY_UPLOAD_ENABLED", "yes")
    cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.story_upload_enabled is True
    assert cfg.probe_port_api == 9100

    monkeypatch.setenv("PROBE_PORT_API", "70000")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_default_database_is_sqlite_file_in_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    # The CI matrix sets DATABASE_URL; the default is checked without it.
    monkeypatch.delenv("DATABASE_URL", raising=False)
    cfg = Settings(_env_file=None)  # type: ignore[call-arg]
    assert cfg.database_url.startswith("sqlite+aiosqlite:///")
