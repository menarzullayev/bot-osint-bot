"""Repositories and services against the configured database (DATABASE_URL matrix, 0008.43)."""

import pytest
from sqlalchemy import select

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import (
    SearchHistoryRow,
    SessionRow,
    StoryEventRow,
)
from osint_bot.infrastructure.sessions.manager import SessionManager
from osint_bot.modules.billing.application.pricing import PricingEngine
from osint_bot.modules.stories.domain.story_commands import TargetRef
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo
from osint_bot.modules.stories.infrastructure.sync_queue import (
    has_pending_sync,
    mark_all_processed,
    request_sync,
)

pytestmark = pytest.mark.db

EXAMPLE_ID = 7046040536  # the owner's own test id (0008.21)


def _target(user_id: int = EXAMPLE_ID, username: str | None = "example_user") -> TargetRef:
    return TargetRef(
        target_key=f"id:{user_id}",
        target_id=user_id,
        target_username=username,
        lookup=user_id,
    )


async def test_pricing_charges_only_after_two_free_searches_and_refuses_without_stars(
    db: None,
) -> None:
    engine = PricingEngine()
    await engine.get_user_state(42)  # creates the user row
    assert await engine.charge_for_search(42) is True  # no history yet: free
    async with transaction() as session:
        # Two searches today use up the free allowance.
        session.add_all(
            [
                SearchHistoryRow(searcher_id=42, target_id=1, searched_at=local_now()),
                SearchHistoryRow(searcher_id=42, target_id=2, searched_at=local_now()),
            ]
        )
    # No free tries left and no stars, so the search is refused (negative case).
    assert await engine.charge_for_search(42) is False
    await engine.add_stars(42, 15)
    assert await engine.charge_for_search(42) is True  # exactly the price is enough
    assert (await engine.get_user_state(42))["stars_balance"] == 0


async def test_add_is_idempotent_and_reactivates_a_removed_target(db: None) -> None:
    ok, text = await repo.add_target(_target(), added_by=1)
    assert ok
    assert "example_user" in text
    await repo.add_target(_target(username=None), added_by=1)
    targets = await repo.list_active_targets()
    assert len(targets) == 1
    # A missing username on re-add keeps the stored one.
    assert targets[0]["target_username"] == "example_user"

    await repo.remove_target_aliases(
        target_key=f"id:{EXAMPLE_ID}", target_id=EXAMPLE_ID, target_username="example_user"
    )
    assert await repo.list_active_targets() == []
    await repo.add_target(_target(), added_by=1)
    assert len(await repo.list_active_targets()) == 1


async def test_removing_an_unknown_target_reports_not_found(db: None) -> None:
    ok, text = await repo.remove_target("id:999")
    assert ok is False
    assert "❌" in text


async def test_status_joins_monitor_state_and_keeps_thread_id(db: None) -> None:
    await repo.add_target(_target(), added_by=1)
    key = f"id:{EXAMPLE_ID}"
    await repo.upsert_monitor_state(key, 555, 10)
    await repo.upsert_monitor_state(key, None, 12)  # None keeps the topic thread

    status = await repo.get_target_status(key)
    assert status is not None
    assert status["message_thread_id"] == 555
    assert status["last_story_id"] == 12
    assert (await repo.get_monitor_state(key)) == (555, 12)
    assert await repo.get_target_status("id:missing") is None
    assert await repo.get_monitor_state("id:missing") == (None, 0)


async def test_story_events_are_recorded_once_and_marked_uploaded(db: None) -> None:
    key = f"id:{EXAMPLE_ID}"
    await repo.record_story_event(key, 7, uploaded=False)
    await repo.record_story_event(key, 7, uploaded=False)  # duplicate: ignored
    await repo.mark_story_uploaded(key, 7)
    async with transaction() as session:
        rows = (await session.scalars(select(StoryEventRow))).all()
    assert len(rows) == 1
    assert rows[0].uploaded is True


async def test_sync_queue_is_pending_until_processed(db: None) -> None:
    assert await has_pending_sync() is False
    first = await request_sync()
    second = await request_sync()
    assert second > first
    assert await has_pending_sync() is True
    await mark_all_processed()
    assert await has_pending_sync() is False


async def test_session_pool_refuses_duplicates_and_skips_banned_accounts(db: None) -> None:
    manager = SessionManager()
    assert await manager.add_session("+10000000001", "dummy-session-1") is True
    # Same phone number twice: refused, not an exception (negative case).
    assert await manager.add_session("+10000000001", "dummy-session-1") is False
    assert await manager.add_session("+10000000002", "dummy-session-2") is True

    sessions = await manager.get_all_active_sessions()
    assert len(sessions) == 2
    await manager.mark_banned(sessions[0][0])
    remaining = await manager.get_all_active_sessions()
    assert [sid for sid, _ in remaining] == [sessions[1][0]]

    async with transaction() as session:
        banned = (
            await session.scalars(select(SessionRow).where(SessionRow.is_active.is_(False)))
        ).all()
    assert len(banned) == 1
    assert banned[0].ban_status == "banned"
