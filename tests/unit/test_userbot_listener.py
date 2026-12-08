"""Saved Messages commands and the listener entry point, with fake messages and clients."""

import importlib
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from osint_bot.infrastructure import userbot_client
from osint_bot.infrastructure.config import settings
from osint_bot.modules.stories.domain.story_commands import TargetRef
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo

pytestmark = pytest.mark.db


@pytest.fixture
def listener(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    session = tmp_path / "session.txt"
    session.write_text("dummy-session-string", encoding="utf-8")
    monkeypatch.setattr(userbot_client, "USERBOT_SESSION_PATH", str(session))
    module = importlib.import_module("osint_bot.runtime.userbot_listener")

    async def no_monitor(client: object) -> None:
        return None

    monkeypatch.setattr(module, "_ensure_monitor", no_monitor)
    return module


class FakeMessage:
    def __init__(self, text: str, language_code: str | None = "en", user_id: int = 9) -> None:
        self.text = text
        self.from_user = SimpleNamespace(id=user_id, language_code=language_code)
        self.replies: list[str] = []

    async def reply_text(self, text: str, **_: object) -> None:
        self.replies.append(text)


def _target(user_id: int = 555, username: str | None = "watched") -> TargetRef:
    return TargetRef(
        target_key=f"id:{user_id}", target_id=user_id, target_username=username, lookup=user_id
    )


async def test_list_is_empty_then_shows_active_targets(listener: ModuleType, db: None) -> None:
    message = FakeMessage(".list", language_code="ru")
    await listener.handle_saved_message_command(None, message)
    assert message.replies == ["📭 Активных целей нет."]

    await repo.add_target(_target(), added_by=9)
    message = FakeMessage(".list")
    await listener.handle_saved_message_command(None, message)
    assert "@watched (id:555)" in message.replies[0]


async def test_add_resolves_the_target_and_queues_a_sync(
    listener: ModuleType, db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fake_resolve(client: object, raw: str) -> TargetRef:
        return _target()

    monkeypatch.setattr(listener, "resolve_target_ref", fake_resolve)
    message = FakeMessage(".add @watched")
    await listener.handle_saved_message_command(None, message)
    assert message.replies == ["✅ @watched added to the watch list."]
    assert len(await repo.list_active_targets()) == 1


async def test_add_reports_a_resolve_failure(
    listener: ModuleType, db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failing_resolve(client: object, raw: str) -> TargetRef:
        raise ValueError("no such user")

    monkeypatch.setattr(listener, "resolve_target_ref", failing_resolve)
    message = FakeMessage(".add @nobody")
    await listener.handle_saved_message_command(None, message)
    assert "no such user" in message.replies[0]
    assert await repo.list_active_targets() == []  # negative: nothing was stored


async def test_invalid_command_is_rejected_before_any_lookup(
    listener: ModuleType, db: None
) -> None:
    message = FakeMessage(".add invalid-name")
    await listener.handle_saved_message_command(None, message)
    assert len(message.replies) == 1
    assert message.replies[0].startswith("❌")


async def test_status_for_known_and_unknown_targets(
    listener: ModuleType, db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repo.add_target(_target(), added_by=9)
    await repo.upsert_monitor_state("id:555", 42, 7)

    async def fake_resolve(client: object, raw: str) -> TargetRef:
        return _target()

    monkeypatch.setattr(listener, "resolve_target_ref", fake_resolve)
    message = FakeMessage(".status @watched")
    await listener.handle_saved_message_command(None, message)
    assert "Topic thread: 42" in message.replies[0]
    assert "Last story id: 7" in message.replies[0]

    async def other(client: object, raw: str) -> TargetRef:
        return _target(user_id=1, username=None)

    monkeypatch.setattr(listener, "resolve_target_ref", other)
    message = FakeMessage(".status 1")
    await listener.handle_saved_message_command(None, message)
    assert message.replies == ["❌ Target not found."]


async def test_remove_reports_removed_count(
    listener: ModuleType, db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repo.add_target(_target(), added_by=9)

    async def fake_resolve(client: object, raw: str) -> TargetRef:
        return _target()

    monkeypatch.setattr(listener, "resolve_target_ref", fake_resolve)
    message = FakeMessage(".remove @watched")
    await listener.handle_saved_message_command(None, message)
    assert message.replies == ["✅ @watched removed from the watch list (1 records)."]
    assert await repo.list_active_targets() == []


async def test_internal_error_is_reported_in_the_users_language(
    listener: ModuleType, db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken() -> list[object]:
        raise RuntimeError("db down")

    monkeypatch.setattr(listener.repo, "list_active_targets", broken)
    message = FakeMessage(".list", language_code="uz-UZ")
    await listener.handle_saved_message_command(None, message)
    assert message.replies == ["❌ Ichki xato: db down"]


def test_start_listener_runs_until_idle_and_cleans_up(
    listener: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    class FakeApp:
        async def start(self) -> None:
            calls.append("start")

        async def stop(self) -> None:
            calls.append("stop")

    async def idle() -> None:
        calls.append("idle")

    monkeypatch.setattr(listener, "app", FakeApp())
    monkeypatch.setattr(listener, "_idle", idle)
    monkeypatch.setattr(settings, "probe_port_listener", 0)
    listener.start_listener()
    assert calls == ["start", "idle", "stop"]
