import asyncio
import os
from pathlib import Path

from pyrogram import Client
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.config import API_HASH, API_ID
from osint_bot.infrastructure.database.engine import transaction
from osint_bot.infrastructure.database.models import SessionRow

# Same folder as before the L3 move: <repo>/sessions/files.
_SESSION_DIR = os.path.join(Path(__file__).resolve().parents[4], "sessions", "files")


class SessionManager:
    def __init__(self) -> None:
        self._pool: list[object] = []
        self._current_index = 0
        self._lock = asyncio.Lock()

    async def add_session(self, phone_number: str, session_string: str) -> bool:
        """Yangi sessiya qo'shish"""
        try:
            async with transaction() as session:
                session.add(SessionRow(phone_number=phone_number, session_string=session_string))
        except IntegrityError:
            return False
        return True

    async def get_all_active_sessions(self) -> list[tuple[int, str]]:
        """Barcha faol sessiyalarni bazadan olish"""
        async with transaction() as session:
            rows = await session.execute(
                select(SessionRow.id, SessionRow.session_string).where(
                    SessionRow.is_active.is_(True), SessionRow.ban_status == "ok"
                )
            )
            return [(int(row[0]), str(row[1])) for row in rows.all()]

    async def get_next_client(self, name_prefix: str = "worker") -> tuple[Client, int]:
        """Round-robin usulida navbatdagi pyrogram clientni olish"""
        async with self._lock:
            sessions = await self.get_all_active_sessions()
            if not sessions:
                raise Exception("Bazada hech qanday faol sessiya yo'q!")

            # Round-robin
            self._current_index = (self._current_index + 1) % len(sessions)
            sess_id, session_string = sessions[self._current_index]

            async with transaction() as session:
                await session.execute(
                    update(SessionRow).where(SessionRow.id == sess_id).values(last_used=local_now())
                )

            # Create client with persistent session file for caching peers
            session_dir = _SESSION_DIR
            os.makedirs(session_dir, exist_ok=True)
            client = Client(
                f"{name_prefix}_{sess_id}",
                session_string=session_string,
                api_id=API_ID,
                api_hash=API_HASH,
                workdir=session_dir,
            )
            return client, sess_id

    async def mark_banned(self, session_id: int) -> None:
        """Agar sessiya block olsa, uni bazada belgilash"""
        async with transaction() as session:
            await session.execute(
                update(SessionRow)
                .where(SessionRow.id == session_id)
                .values(is_active=False, ban_status="banned")
            )
