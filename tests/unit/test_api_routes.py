"""FastAPI routes and lifespan, called directly (no HTTP client dependency)."""

from typing import Any

import pytest

from osint_bot.infrastructure import startup_checks
from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.config import settings
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import SearchHistoryRow, UserRow
from osint_bot.infrastructure.startup_checks import StartupChecks
from osint_bot.modules.stories.domain.story_commands import TargetRef
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo
from osint_bot.presentation.api import server

pytestmark = pytest.mark.db


class FakeClient:
    def __init__(self) -> None:
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


class FakeSessions:
    def __init__(self, client: FakeClient | None) -> None:
        self.client = client

    async def get_next_client(self) -> tuple[Any, int]:
        if self.client is None:
            raise RuntimeError("no session")
        return self.client, 1


class FakeExtractor:
    def __init__(self, client: object) -> None:
        self.client = client

    async def get_user_raw_data(self, target: str | int) -> dict[str, object]:
        return {"status": "success", "data": {"lookup": str(target)}}


async def test_health_is_public_and_plain() -> None:
    assert await server.health() == {"status": "ok"}


async def test_search_without_user_skips_billing(monkeypatch: pytest.MonkeyPatch) -> None:
    client = FakeClient()
    monkeypatch.setattr(server, "session_manager", FakeSessions(client))
    monkeypatch.setattr(server, "OSINTExtractor", FakeExtractor)
    result = await server.search_target("12345")
    assert result == {"status": "success", "data": {"lookup": "12345"}}
    assert client.started
    assert client.stopped


async def test_search_refuses_user_without_free_searches_or_stars(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "session_manager", FakeSessions(FakeClient()))
    monkeypatch.setattr(server, "OSINTExtractor", FakeExtractor)
    async with transaction() as session:
        session.add(UserRow(telegram_id=77, stars_balance=0, is_premium=False))
        await session.flush()  # the user row must exist before its search history rows
        session.add_all(
            [SearchHistoryRow(searcher_id=77, target_id=i, searched_at=local_now()) for i in (1, 2)]
        )
    result = await server.search_target("someone", user_id=77, lang="ru")
    assert result["status"] == "error"
    assert "звёзд" in str(result["message"])  # Russian text chosen from the language code


async def test_search_charges_a_paid_search_when_stars_are_enough(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "session_manager", FakeSessions(FakeClient()))
    monkeypatch.setattr(server, "OSINTExtractor", FakeExtractor)
    await server.pricing_engine.get_user_state(78)
    await server.pricing_engine.add_stars(78, 20)
    async with transaction() as session:
        session.add_all(
            [SearchHistoryRow(searcher_id=78, target_id=i, searched_at=local_now()) for i in (1, 2)]
        )  # the two free searches of today are used up
    result = await server.search_target("someone", user_id=78)
    assert result["status"] == "success"
    assert (await server.pricing_engine.get_user_state(78))["stars_balance"] == 5


async def test_search_reports_exceptions_as_error_messages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "session_manager", FakeSessions(None))
    result = await server.search_target("someone")
    assert result["status"] == "error"
    assert "Server xatosi" in str(result["message"])


async def test_story_status_run_once_and_startup_checks(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    await repo.add_target(
        TargetRef(target_key="id:5", target_id=5, target_username=None, lookup=5), added_by=1
    )
    status = await server.story_monitor_status()
    assert status["active_targets"] == 1
    queued = await server.story_monitor_run_once()
    assert queued["status"] == "queued"

    async def fake_checks() -> StartupChecks:
        return StartupChecks(
            session_file_ok=True,
            userbot_connected=False,
            topic_group_accessible=False,
            errors=[],
            warnings=[],
        )

    monkeypatch.setattr(startup_checks, "validate_startup_permissions", fake_checks)
    assert (await server.story_monitor_startup_checks())["session_file_ok"] is True


async def test_lifespan_starts_and_stops_loopback_probes(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "probe_port_api", 0)
    async with server.lifespan(server.app):
        pass  # probes start, become ready, and stop on exit
