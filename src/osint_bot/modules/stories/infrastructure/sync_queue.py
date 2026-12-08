from sqlalchemy import func, select, update

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import SyncRequestRow


async def request_sync() -> int:
    async with transaction() as session:
        row = SyncRequestRow()
        session.add(row)
        await session.flush()
        return int(row.id)


async def has_pending_sync() -> bool:
    async with transaction() as session:
        pending = await session.scalar(
            select(func.count())
            .select_from(SyncRequestRow)
            .where(SyncRequestRow.processed_at.is_(None))
        )
        return int(pending or 0) > 0


async def mark_all_processed() -> None:
    async with transaction() as session:
        await session.execute(
            update(SyncRequestRow)
            .where(SyncRequestRow.processed_at.is_(None))
            .values(processed_at=local_now())
        )
