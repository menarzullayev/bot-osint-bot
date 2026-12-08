import sqlite3
import os
from pathlib import Path
import random
from datetime import datetime
import asyncio
from pyrogram import Client

from osint_bot.infrastructure.config import API_ID, API_HASH, DB_PATH

class SessionManager:
    def __init__(self):
        self._pool = []
        self._current_index = 0
        self._lock = asyncio.Lock()
        
    def _get_conn(self):
        return sqlite3.connect(DB_PATH)
        
    def add_session(self, phone_number: str, session_string: str):
        """Yangi sessiya qo'shish"""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO sessions (phone_number, session_string) VALUES (?, ?)",
                (phone_number, session_string)
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()
            
    def get_all_active_sessions(self):
        """Barcha faol sessiyalarni bazadan olish"""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT id, session_string FROM sessions WHERE is_active=1 AND ban_status='ok'")
        sessions = cursor.fetchall()
        conn.close()
        return sessions
        
    async def get_next_client(self, name_prefix="worker"):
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
            cursor.execute("UPDATE sessions SET last_used=? WHERE id=?", (datetime.now(), sess_id))
            conn.commit()
            conn.close()
            
            # Create client with persistent session file for caching peers
            session_dir = os.path.join(Path(__file__).resolve().parents[4], "sessions", "files")
            os.makedirs(session_dir, exist_ok=True)
            client = Client(
                f"{name_prefix}_{sess_id}",
                session_string=session_string,
                api_id=API_ID,
                api_hash=API_HASH,
                workdir=session_dir
            )
            return client, sess_id
            
    def mark_banned(self, session_id):
        """Agar sessiya block olsa, uni bazada belgilash"""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute("UPDATE sessions SET is_active=0, ban_status='banned' WHERE id=?", (session_id,))
        conn.commit()
        conn.close()


