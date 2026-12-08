import asyncio
import os
import sqlite3
from pathlib import Path

from pyrogram import Client

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.config import API_HASH, API_ID, DB_PATH

# Same folder as before the L3 move: <repo>/sessions/files.
_SESSION_DIR = os.path.join(Path(__file__).resolve().parents[4], "sessions", "files")


class SessionManager:
    def __init__(self) -> None:
        self._pool: list[object] = []
        self._current_index = 0
        self._lock = asyncio.Lock()

    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(DB_PATH)

    def add_session(self, phone_number: str, session_string: str) -> bool:
        """Yangi sessiya qo'shish"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO sessions (phone_number, session_string) VALUES (?, ?)",
                (phone_number, session_string),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def get_all_active_sessions(self) -> list[tuple[int, str]]:
        """Barcha faol sessiyalarni bazadan olish"""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, session_string FROM sessions WHERE is_active=1 AND ban_status='ok'"
        )
        sessions: list[tuple[int, str]] = cursor.fetchall()
        conn.close()
        return sessions

    async def get_next_client(self, name_prefix: str = "worker") -> tuple[Client, int]:
        """Round-robin usulida navbatdagi pyrogram clientni olish"""
        async with self._lock:
            sessions = self.get_all_active_sessions()
            if not sessions:
                raise Exception("Bazada hech qanday faol sessiya yo'q!")

            # Round-robin
            self._current_index = (self._current_index + 1) % len(sessions)
            sess_id, session_string = sessions[self._current_index]

            # Update last_used
            conn = self._get_conn()
            cursor = conn.cursor()
            cursor.execute("UPDATE sessions SET last_used=? WHERE id=?", (local_now(), sess_id))
            conn.commit()
            conn.close()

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

    def mark_banned(self, session_id: int) -> None:
        """Agar sessiya block olsa, uni bazada belgilash"""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE sessions SET is_active=0, ban_status='banned' WHERE id=?", (session_id,)
        )
        conn.commit()
        conn.close()
