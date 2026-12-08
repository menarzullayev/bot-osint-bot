from datetime import datetime
from typing import Any, TypedDict, cast

from pyrogram import Client
from sqlalchemy import or_, select, update
from sqlalchemy.engine import CursorResult

from osint_bot.i18n import DEFAULT_LANG, t
from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import (
    StoryEventRow,
    StoryMonitorStateRow,
    StoryTargetRow,
)
from osint_bot.modules.stories.domain.story_commands import TargetRef


class ActiveTarget(TypedDict):
    target_key: str
    target_id: int | None
    target_username: str | None
    added_at: str | None


class TargetStatus(TypedDict):
    target_key: str
    target_id: int | None
    target_username: str | None
    status: str
    message_thread_id: int | None
    last_story_id: int
    updated_at: str | None


async def resolve_target_ref(client: Client, raw_arg: str) -> TargetRef:
    """Telegram orqali ID/username ni birlashtirib, kanonik target qaytaradi."""
    from osint_bot.modules.stories.domain.story_commands import parse_target_arg

    parsed = parse_target_arg(raw_arg)
    user = await client.get_users(parsed.lookup)
    if user is None:
        raise ValueError("Telegram foydalanuvchi topilmadi")
    username = (user.username or "").lower() or None
    return TargetRef(
        target_key=f"id:{user.id}",
        target_id=user.id,
        target_username=username,
        lookup=user.id,
    )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat(sep=" ") if value is not None else None


async def add_target(
    target: TargetRef, added_by: int | None = None, lang: str = DEFAULT_LANG
) -> tuple[bool, str]:
    async with transaction() as session:
        row = await session.scalar(
            select(StoryTargetRow).where(StoryTargetRow.target_key == target.target_key)
        )
        if row is None:
            session.add(
                StoryTargetRow(
                    target_key=target.target_key,
                    target_id=target.target_id,
                    target_username=target.target_username,
                    status="active",
                    added_by=added_by,
                )
            )
        else:
            # Re-adding reactivates the row; a missing id or username keeps the stored one.
            row.status = "active"
            if target.target_id is not None:
                row.target_id = target.target_id
            if target.target_username is not None:
                row.target_username = target.target_username
    label = f"@{target.target_username}" if target.target_username else str(target.target_id)
    return True, t("story-added", lang, label=label)


async def remove_target(target_key: str, lang: str = DEFAULT_LANG) -> tuple[bool, str]:
    async with transaction() as session:
        result = await session.execute(
            update(StoryTargetRow)
            .where(StoryTargetRow.target_key == target_key, StoryTargetRow.status == "active")
            .values(status="inactive")
        )
        if cast(CursorResult[Any], result).rowcount == 0:
            return False, t("story-not-found", lang)
    return True, t("story-removed-key", lang, target=target_key)


async def remove_target_aliases(
    *,
    target_key: str,
    target_id: int | None = None,
    target_username: str | None = None,
    lang: str = DEFAULT_LANG,
) -> tuple[bool, str]:
    """Bir xil odamning ID va username dublikatlarini ham o'chiradi."""
    conditions = [StoryTargetRow.target_key == target_key]
    if target_id is not None:
        conditions.append(StoryTargetRow.target_id == target_id)
        conditions.append(StoryTargetRow.target_key == f"id:{target_id}")
    if target_username:
        uname = target_username.lower()
        conditions.append(StoryTargetRow.target_username == uname)
        conditions.append(StoryTargetRow.target_key == f"username:{uname}")

    async with transaction() as session:
        result = await session.execute(
            update(StoryTargetRow)
            .where(StoryTargetRow.status == "active", or_(*conditions))
            .values(status="inactive")
        )
        count = cast(CursorResult[Any], result).rowcount
    if count == 0:
        return False, t("story-not-found", lang)
    label = f"@{target_username}" if target_username else str(target_id or target_key)
    return True, t("story-removed", lang, label=label, count=count)


async def list_active_targets() -> list[ActiveTarget]:
    async with transaction() as session:
        rows = await session.scalars(
            select(StoryTargetRow)
            .where(StoryTargetRow.status == "active")
            .order_by(StoryTargetRow.added_at.asc())
        )
        return [
            {
                "target_key": row.target_key,
                "target_id": row.target_id,
                "target_username": row.target_username,
                "added_at": _iso(row.added_at),
            }
            for row in rows.all()
        ]


async def get_target_status(target_key: str) -> TargetStatus | None:
    async with transaction() as session:
        row = (
            await session.execute(
                select(StoryTargetRow, StoryMonitorStateRow)
                .outerjoin(
                    StoryMonitorStateRow,
                    StoryMonitorStateRow.target_key == StoryTargetRow.target_key,
                )
                .where(StoryTargetRow.target_key == target_key)
            )
        ).first()
    if row is None:
        return None
    target, state = row[0], row[1]
    status: TargetStatus = {
        "target_key": target.target_key,
        "target_id": target.target_id,
        "target_username": target.target_username,
        "status": target.status,
        "message_thread_id": state.message_thread_id if state else None,
        "last_story_id": int(state.last_story_id or 0) if state else 0,
        "updated_at": _iso(state.updated_at) if state else None,
    }
    return status


async def get_monitor_state(target_key: str) -> tuple[int | None, int]:
    async with transaction() as session:
        state = await session.get(StoryMonitorStateRow, target_key)
    if state is None:
        return None, 0
    return state.message_thread_id, int(state.last_story_id or 0)


async def upsert_monitor_state(
    target_key: str, message_thread_id: int | None, last_story_id: int
) -> None:
    now = local_now()
    async with transaction() as session:
        state = await session.get(StoryMonitorStateRow, target_key)
        if state is None:
            session.add(
                StoryMonitorStateRow(
                    target_key=target_key,
                    message_thread_id=message_thread_id,
                    last_story_id=last_story_id,
                    updated_at=now,
                )
            )
        else:
            # A missing thread id keeps the stored one; the last story id always moves forward.
            if message_thread_id is not None:
                state.message_thread_id = message_thread_id
            state.last_story_id = last_story_id
            state.updated_at = now


async def record_story_event(target_key: str, story_id: int, uploaded: bool) -> None:
    async with transaction() as session:
        exists = await session.scalar(
            select(StoryEventRow.id).where(
                StoryEventRow.target_key == target_key, StoryEventRow.story_id == story_id
            )
        )
        if exists is None:
            session.add(StoryEventRow(target_key=target_key, story_id=story_id, uploaded=uploaded))


async def mark_story_uploaded(target_key: str, story_id: int) -> None:
    async with transaction() as session:
        await session.execute(
            update(StoryEventRow)
            .where(StoryEventRow.target_key == target_key, StoryEventRow.story_id == story_id)
            .values(uploaded=True)
        )
