import os

from pyrogram import Client

from osint_bot.infrastructure.config import API_ID, API_HASH, USERBOT_SESSION_PATH


def load_session_string() -> str:
    if not os.path.isfile(USERBOT_SESSION_PATH):
        raise FileNotFoundError(f"Userbot session fayli topilmadi: {USERBOT_SESSION_PATH}")
    with open(USERBOT_SESSION_PATH, "r", encoding="utf-8") as f:
        session_string = f.read().strip()
    if not session_string:
        raise ValueError(f"Userbot session fayli bo'sh: {USERBOT_SESSION_PATH}")
    return session_string


def create_userbot_client(name: str = "story_userbot") -> Client:
    session_string = load_session_string()
    return Client(
        name,
        session_string=session_string,
        api_id=API_ID,
        api_hash=API_HASH,
        in_memory=True,
    )
