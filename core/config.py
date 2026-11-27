import os
from dotenv import load_dotenv

# Env faylni yuklash
env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
load_dotenv(env_path)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))

# Ma'lumotlarni o'zgaruvchilarga olish
API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DUMP_CHANNEL_ID = int(os.getenv("DUMP_CHANNEL_ID", 0))
WEB_APP_URL = os.getenv("WEB_APP_URL", "https://example.com")
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "osint.db")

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
