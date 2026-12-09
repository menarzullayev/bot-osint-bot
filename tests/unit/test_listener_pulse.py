"""The listener's getMe pulse has a timeout: a hung call must not stop the heartbeat loop."""

import asyncio
import importlib
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest

from osint_bot.infrastructure import observability, userbot_client


@pytest.fixture
def userbot_listener(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    # The listener module checks for the userbot session file at import: give it a dummy one.
    session = tmp_path / "session.txt"
    session.write_text("dummy-session-string", encoding="utf-8")
    monkeypatch.setattr(userbot_client, "USERBOT_SESSION_PATH", str(session))
    return importlib.import_module("osint_bot.runtime.userbot_listener")


class _HungClient:
    async def get_me(self) -> None:
        await asyncio.sleep(3600)


class _OkClient:
    async def get_me(self) -> None:
        return None


async def test_a_hung_get_me_times_out_and_does_not_refresh_the_timestamp(
    userbot_listener: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(userbot_listener, "PULSE_TIMEOUT_S", 0.05)
    before = observability.LAST_TELEGRAM_SUCCESS._value.get()

    with pytest.raises(TimeoutError):
        await userbot_listener.telegram_pulse(cast(Any, _HungClient()))

    assert observability.LAST_TELEGRAM_SUCCESS._value.get() == before


async def test_a_successful_get_me_refreshes_the_timestamp(userbot_listener: ModuleType) -> None:
    before = observability.LAST_TELEGRAM_SUCCESS._value.get()

    await userbot_listener.telegram_pulse(cast(Any, _OkClient()))

    assert observability.LAST_TELEGRAM_SUCCESS._value.get() > before
