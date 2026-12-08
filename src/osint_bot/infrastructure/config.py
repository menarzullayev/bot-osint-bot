import os
from pathlib import Path

from dotenv import load_dotenv

# Env faylni yuklash
# Paths keep their pre-L3 locations: repo root is four levels up from this file.
_REPO_ROOT = Path(__file__).resolve().parents[3]
env_path = os.path.join(_REPO_ROOT, ".env")
load_dotenv(env_path)

_PROJECT_ROOT = str(_REPO_ROOT.parent)

# Ma'lumotlarni o'zgaruvchilarga olish
API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DUMP_CHANNEL_ID = int(os.getenv("DUMP_CHANNEL_ID", 0))
WEB_APP_URL = os.getenv("WEB_APP_URL", "https://example.com")
DB_PATH = os.path.join(_REPO_ROOT, "database", "osint.db")

# Story monitoring
TOPIC_GROUP_CHAT_ID = int(os.getenv("TOPIC_GROUP_CHAT_ID", 0))
STORY_UPLOAD_ENABLED = os.getenv("STORY_UPLOAD_ENABLED", "false").lower() in ("1", "true", "yes")
STORY_POLL_INTERVAL_SEC = int(os.getenv("STORY_POLL_INTERVAL_SEC", "900"))
USERBOT_SESSION_PATH = os.getenv(
    "USERBOT_SESSION_PATH",
    os.path.join(_PROJECT_ROOT, "session.txt"),
)

# Tekshiruvlar (Production)
if not all([API_ID, API_HASH, BOT_TOKEN, DUMP_CHANNEL_ID]):
    raise ValueError("❌ Muhim o'zgaruvchilar (.env) to'liq kiritilmagan. Dastur to'xtatildi!")
