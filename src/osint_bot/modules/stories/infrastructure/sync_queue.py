import sqlite3
from datetime import datetime

from osint_bot.infrastructure.config import DB_PATH


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, timeout=30)


def ensure_table() -> None:
    conn = _conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sync_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                processed_at TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def request_sync() -> int:
    ensure_table()
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO sync_requests DEFAULT VALUES")
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def has_pending_sync() -> bool:
    ensure_table()
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM sync_requests WHERE processed_at IS NULL")
        return cur.fetchone()[0] > 0
    finally:
        conn.close()


def mark_all_processed() -> None:
    ensure_table()
    conn = _conn()
    try:
        conn.execute(
            "UPDATE sync_requests SET processed_at=? WHERE processed_at IS NULL",
            (datetime.now().isoformat(),),
        )
        conn.commit()
    finally:
        conn.close()
