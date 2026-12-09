"""Heartbeat and readiness (0008.11c): quiet nights, database down, getMe failing, no key."""

import asyncio

import pytest

from osint_bot.infrastructure import heartbeat as hb

pytestmark = pytest.mark.asyncio


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr("time.monotonic", lambda: now[0])
    return now


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    signals: list[str] = []

    async def fake_send(key: str, slug: str, signal: str) -> None:
        signals.append(signal)

    monkeypatch.setattr(hb, "_send", fake_send)
    return signals


@pytest.fixture
def db_up(monkeypatch: pytest.MonkeyPatch) -> None:
    async def up() -> bool:
        return True

    monkeypatch.setattr(hb, "db_ok", up)


async def test_quiet_night_with_a_working_get_me_stays_ready(
    clock: list[float], sent: list[str], db_up: None
) -> None:
    state = hb.Readiness(needs_telegram=True)

    async def get_me() -> None:
        return None

    for _ in range(10):
        clock[0] += 60
        await hb.tick("KEY", "slug", state=state, pulse=get_me, send=True)

    assert sent == [""] * 10


async def test_get_me_failing_for_five_minutes_sends_fail(
    clock: list[float], sent: list[str], db_up: None
) -> None:
    state = hb.Readiness(needs_telegram=True)
    state.mark_telegram()

    async def get_me() -> None:
        raise OSError("telegram unreachable")

    for _ in range(5):
        clock[0] += 60
        await hb.tick("KEY", "slug", state=state, pulse=get_me, send=True)

    assert sent[:4] == [""] * 4  # still inside the five-minute window
    assert sent[-1] == "/fail"


async def test_database_down_sends_fail(
    clock: list[float], sent: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def db_down() -> bool:
        return False

    monkeypatch.setattr(hb, "db_ok", db_down)
    state = hb.Readiness(needs_telegram=False)

    await hb.tick("KEY", "slug", state=state, pulse=None, send=True)

    assert sent == ["/fail"]


async def test_without_a_key_the_loop_runs_and_nothing_is_sent(
    sent: list[str], db_up: None
) -> None:
    pulses: list[int] = []

    async def get_me() -> None:
        pulses.append(1)

    state = hb.Readiness(needs_telegram=True)
    task = hb.start_heartbeat("", "slug", state=state, pulse=get_me)
    await asyncio.sleep(0.05)
    await hb.stop_heartbeat(task)

    assert pulses  # the first pulse ran at once, without a key
    assert sent == []  # and nothing was sent


async def test_with_a_key_start_then_the_first_check_at_once(sent: list[str], db_up: None) -> None:
    state = hb.Readiness(needs_telegram=False)
    task = hb.start_heartbeat("KEY", "slug", state=state)
    await asyncio.sleep(0.05)
    await hb.stop_heartbeat(task)

    assert sent[:2] == ["/start", ""]


def test_api_readiness_needs_only_the_database() -> None:
    state = hb.Readiness(needs_telegram=False)
    assert state.ready is False
    state.set_db(True)
    assert state.ready is True


def test_listener_readiness_needs_a_fresh_telegram_call(
    clock: list[float],
) -> None:
    state = hb.Readiness(needs_telegram=True)
    state.set_db(True)
    assert state.ready is False
    state.mark_telegram()
    assert state.ready is True
    clock[0] += hb.STALE_AFTER_S
    assert state.ready is False
