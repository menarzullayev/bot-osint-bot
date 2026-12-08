from datetime import datetime, time, timedelta
from typing import Any, TypedDict, cast

from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import SearchHistoryRow, UserRow


class UserState(TypedDict):
    stars_balance: int
    is_premium: bool
    free_searches_left: int
    cost_next_search: int


class PricingEngine:
    def __init__(self) -> None:
        self.DAILY_FREE_LIMIT = 2
        self.SEARCH_COST_STARS = 15  # Har bir qo'shimcha qidiruv narxi

    async def get_user_state(self, user_id: int) -> UserState:
        """Foydalanuvchining bugungi qidiruvlari va balansi haqida ma'lumot olish"""
        today = local_now().date()
        day_start = datetime.combine(today, time.min)
        day_end = day_start + timedelta(days=1)

        async with transaction() as session:
            user = await session.scalar(select(UserRow).where(UserRow.telegram_id == user_id))
            if user is None:
                session.add(UserRow(telegram_id=user_id, stars_balance=0, is_premium=False))
                stars_balance = 0
                is_premium = False
            else:
                stars_balance = int(user.stars_balance)
                is_premium = bool(user.is_premium)

            searches_today = (
                await session.scalar(
                    select(func.count())
                    .select_from(SearchHistoryRow)
                    .where(
                        SearchHistoryRow.searcher_id == user_id,
                        SearchHistoryRow.searched_at >= day_start,
                        SearchHistoryRow.searched_at < day_end,
                    )
                )
                or 0
            )

        free_searches_left = max(0, self.DAILY_FREE_LIMIT - int(searches_today))

        return {
            "stars_balance": stars_balance,
            "is_premium": is_premium,
            "free_searches_left": free_searches_left,
            "cost_next_search": 0 if free_searches_left > 0 else self.SEARCH_COST_STARS,
        }

    async def charge_for_search(self, user_id: int) -> bool:
        """Qidiruv uchun haq yechib olish (Agar bepul limit tugagan bo'lsa)"""
        state = await self.get_user_state(user_id)

        if state["free_searches_left"] > 0:
            return True  # Bepul qidiruv

        # One conditional UPDATE: the balance check and the debit cannot race apart.
        async with transaction() as session:
            result = await session.execute(
                update(UserRow)
                .where(
                    UserRow.telegram_id == user_id,
                    UserRow.stars_balance >= self.SEARCH_COST_STARS,
                )
                .values(stars_balance=UserRow.stars_balance - self.SEARCH_COST_STARS)
            )
            return cast(CursorResult[Any], result).rowcount == 1

    async def add_stars(self, user_id: int, amount: int) -> None:
        """Foydalanuvchi hisobiga yulduzcha qo'shish"""
        # A user who pays before any search has no row yet: create it, or the credit is lost.
        await self.get_user_state(user_id)
        async with transaction() as session:
            await session.execute(
                update(UserRow)
                .where(UserRow.telegram_id == user_id)
                .values(stars_balance=UserRow.stars_balance + amount)
            )
