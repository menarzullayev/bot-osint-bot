import logging
from typing import TypedDict

from osint_bot.infrastructure.config import TOPIC_GROUP_CHAT_ID
from osint_bot.infrastructure.userbot_client import create_userbot_client, load_session_string

logger = logging.getLogger(__name__)


class _RequiredChecks(TypedDict):
    session_file_ok: bool
    userbot_connected: bool
    topic_group_accessible: bool
    errors: list[str]
    warnings: list[str]


class StartupChecks(_RequiredChecks, total=False):
    userbot_id: int
    userbot_username: str | None
    topic_group_title: str | None


async def validate_startup_permissions() -> StartupChecks:
    """
    Userbot session va forum guruhga kirish huquqlarini tekshiradi.
    """
    checks: StartupChecks = {
        "session_file_ok": False,
        "userbot_connected": False,
        "topic_group_accessible": False,
        "errors": [],
        "warnings": [],
    }

    try:
        load_session_string()
        checks["session_file_ok"] = True
    except Exception as e:
        checks["errors"].append(f"Session fayli: {e}")
        return checks

    if not TOPIC_GROUP_CHAT_ID:
        checks["errors"].append("TOPIC_GROUP_CHAT_ID sozlanmagan.")
        return checks

    client = create_userbot_client("startup_check")
    try:
        await client.start()
        checks["userbot_connected"] = True

        me = await client.get_me()
        checks["userbot_id"] = me.id
        checks["userbot_username"] = me.username

        try:
            chat = await client.get_chat(TOPIC_GROUP_CHAT_ID)
            if chat is None:
                raise ValueError("guruh topilmadi")
            checks["topic_group_accessible"] = True
            checks["topic_group_title"] = chat.title
            if not getattr(chat, "is_forum", False):
                checks["warnings"].append(
                    "Guruh forum rejimida emas. Topic yaratish ishlamasligi mumkin."
                )
        except Exception as e:
            checks["errors"].append(f"Topic guruhga kirish: {e}")

    except Exception as e:
        checks["errors"].append(f"Userbot ulanishi: {e}")
    finally:
        if client.is_connected:
            await client.stop()

    return checks
