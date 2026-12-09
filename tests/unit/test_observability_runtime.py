"""Logging configuration, Sentry opt-in and the session pool client factory."""

import logging
from pathlib import Path
from typing import Any

import pytest
import sentry_sdk

from osint_bot.infrastructure import observability
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import SessionRow
from osint_bot.infrastructure.observability import configure_logging, init_sentry
from osint_bot.infrastructure.sessions import manager


@pytest.fixture
def restore_root_logging() -> Any:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers = handlers
    root.setLevel(level)


def test_logs_are_one_json_line_with_no_user_fields(
    restore_root_logging: None, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("INFO")
    logging.getLogger("osint.test").info("story synced")
    line = capsys.readouterr().out.strip().splitlines()[-1]
    assert '"event": "story synced"' in line or '"event":"story synced"' in line
    assert "user_id" not in line


def test_sentry_stays_off_without_a_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: calls.append(kw))
    init_sentry("", "production")
    assert calls == []  # negative: no DSN, nothing is sent anywhere


def test_sentry_is_enabled_without_user_information(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(observability.sentry_sdk, "init", lambda **kw: calls.append(kw))
    init_sentry("https://public@example.invalid/1", "production")
    # Replaces the old {"user_info": False}: no frame variables, cookies, URL params or queues.
    assert calls[0]["data_collection"]["user_info"] is False
    assert calls[0]["data_collection"]["stack_frame_variables"] is False
    assert calls[0]["max_breadcrumbs"] == 0
    assert calls[0]["auto_enabling_integrations"] is False
    assert calls[0]["environment"] == "production"


async def test_session_pool_hands_out_a_client_and_marks_last_use(
    db: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(manager, "_SESSION_DIR", str(tmp_path / "files"))
    created: list[dict[str, Any]] = []

    class FakeClient:
        def __init__(self, name: str, **kwargs: Any) -> None:
            created.append({"name": name, **kwargs})

    monkeypatch.setattr(manager, "Client", FakeClient)
    pool = manager.SessionManager()
    assert await pool.add_session("+10000000009", "dummy-string") is True

    client, session_id = await pool.get_next_client()
    assert isinstance(client, FakeClient)
    assert created[0]["session_string"] == "dummy-string"
    assert (tmp_path / "files").is_dir()
    async with transaction() as session:
        row = await session.get(SessionRow, session_id)
    assert row is not None
    assert row.last_used is not None


async def test_session_pool_without_sessions_raises(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(Exception, match="faol sessiya"):
        await manager.SessionManager().get_next_client()


async def test_mark_banned_hides_the_session(db: None) -> None:
    pool = manager.SessionManager()
    await pool.add_session("+10000000010", "dummy")
    ((sid, _),) = await pool.get_all_active_sessions()
    await pool.mark_banned(sid)
    assert await pool.get_all_active_sessions() == []
