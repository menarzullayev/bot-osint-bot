import sqlite3
from typing import TypedDict

from pyrogram import Client

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.config import DB_PATH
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


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH, timeout=30)


def add_target(target: TargetRef, added_by: int | None = None) -> tuple[bool, str]:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO story_targets (target_key, target_id, target_username, status, added_by)
            VALUES (?, ?, ?, 'active', ?)
            ON CONFLICT(target_key) DO UPDATE SET
                status='active',
                target_id=COALESCE(excluded.target_id, story_targets.target_id),
                target_username=COALESCE(excluded.target_username, story_targets.target_username)
            """,
            (target.target_key, target.target_id, target.target_username, added_by),
        )
        conn.commit()
        label = f"@{target.target_username}" if target.target_username else str(target.target_id)
        return True, f"✅ {label} kuzatuv ro'yxatiga qo'shildi."
    finally:
        conn.close()


def remove_target(target_key: str) -> tuple[bool, str]:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE story_targets SET status='inactive' WHERE target_key=? AND status='active'",
            (target_key,),
        )
        conn.commit()
        if cur.rowcount == 0:
            return False, "❌ Target topilmadi yoki allaqachon o'chirilgan."
        return True, f"✅ {target_key} kuzatuvdan olib tashlandi."
    finally:
        conn.close()


def remove_target_aliases(
    *,
    target_key: str,
    target_id: int | None = None,
    target_username: str | None = None,
) -> tuple[bool, str]:
    """Bir xil odamning ID va username dublikatlarini ham o'chiradi."""
    conn = _conn()
    try:
        cur = conn.cursor()
        conditions = ["target_key = ?"]
        params: list[object] = [target_key]

        if target_id is not None:
            conditions.append("target_id = ?")
            params.append(target_id)
            conditions.append("target_key = ?")
            params.append(f"id:{target_id}")

        if target_username:
            uname = target_username.lower()
            conditions.append("target_username = ?")
            params.append(uname)
            conditions.append("target_key = ?")
            params.append(f"username:{uname}")

        sql = (
            "UPDATE story_targets SET status='inactive' "
            f"WHERE status='active' AND ({' OR '.join(conditions)})"
        )
        cur.execute(sql, params)
        conn.commit()
        if cur.rowcount == 0:
            return False, "❌ Target topilmadi yoki allaqachon o'chirilgan."
        label = f"@{target_username}" if target_username else str(target_id or target_key)
        return True, f"✅ {label} kuzatuvdan olib tashlandi ({cur.rowcount} ta yozuv)."
    finally:
        conn.close()


def list_active_targets() -> list[ActiveTarget]:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT target_key, target_id, target_username, added_at
            FROM story_targets
            WHERE status='active'
            ORDER BY added_at ASC
            """
        )
        rows = cur.fetchall()
        return [
            {
                "target_key": r[0],
                "target_id": r[1],
                "target_username": r[2],
                "added_at": r[3],
            }
            for r in rows
        ]
    finally:
        conn.close()


def get_target_status(target_key: str) -> TargetStatus | None:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT t.target_key, t.target_id, t.target_username, t.status,
                   s.message_thread_id, s.last_story_id, s.updated_at
            FROM story_targets t
            LEFT JOIN story_monitor_state s ON s.target_key = t.target_key
            WHERE t.target_key=?
            """,
            (target_key,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {
            "target_key": row[0],
            "target_id": row[1],
            "target_username": row[2],
            "status": row[3],
            "message_thread_id": row[4],
            "last_story_id": row[5] or 0,
            "updated_at": row[6],
        }
    finally:
        conn.close()


def get_monitor_state(target_key: str) -> tuple[int | None, int]:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT message_thread_id, last_story_id FROM story_monitor_state WHERE target_key=?",
            (target_key,),
        )
        row = cur.fetchone()
        if not row:
            return None, 0
        return row[0], int(row[1] or 0)
    finally:
        conn.close()


def upsert_monitor_state(
    target_key: str, message_thread_id: int | None, last_story_id: int
) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO story_monitor_state
                (target_key, message_thread_id, last_story_id, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(target_key) DO UPDATE SET
                message_thread_id=COALESCE(
                    excluded.message_thread_id, story_monitor_state.message_thread_id
                ),
                last_story_id=excluded.last_story_id,
                updated_at=excluded.updated_at
            """,
            (target_key, message_thread_id, last_story_id, local_now().isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def record_story_event(target_key: str, story_id: int, uploaded: bool) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT OR IGNORE INTO story_events (target_key, story_id, uploaded)
            VALUES (?, ?, ?)
            """,
            (target_key, story_id, 1 if uploaded else 0),
        )
        conn.commit()
    finally:
        conn.close()


def mark_story_uploaded(target_key: str, story_id: int) -> None:
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE story_events SET uploaded=1 WHERE target_key=? AND story_id=?",
            (target_key, story_id),
        )
        conn.commit()
    finally:
        conn.close()
