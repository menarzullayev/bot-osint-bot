"""Process settings from the environment and the repository `.env` (pydantic-settings, 0007.8).

Real secrets reach the process through the environment (sops decrypts them at deploy time);
nothing here reads a secret from a file in git.
"""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root is three levels above this file's package directory (src/osint_bot/infrastructure).
REPO_ROOT = Path(__file__).resolve().parents[3]
PROJECT_ROOT = REPO_ROOT.parent
DEFAULT_DATABASE_PATH = (REPO_ROOT / "database" / "osint.db").as_posix()
DEFAULT_SESSION_PATH = (PROJECT_ROOT / "session.txt").as_posix()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    api_id: int = 0
    api_hash: str = ""
    bot_token: str = ""
    dump_channel_id: int = 0
    web_app_url: str = "https://example.com"

    # SQLAlchemy URL (0008.43): postgresql+asyncpg://, mysql+asyncmy://, sqlite+aiosqlite:///
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_DATABASE_PATH}"

    topic_group_chat_id: int = 0
    story_upload_enabled: bool = False
    story_poll_interval_sec: int = 900
    userbot_session_path: str = DEFAULT_SESSION_PATH

    # Observability (0008.22): probes and metrics bind to 127.0.0.1 only.
    sentry_dsn: str = ""
    environment: str = "development"
    log_level: str = "INFO"
    log_format: str = "json"  # "console" only for local runs (0008.78)
    probe_port_api: int = Field(default=9100, ge=1, le=65535)
    probe_port_listener: int = Field(default=9101, ge=1, le=65535)
    # Healthchecks.io ping key (0008.11b). Empty: the heartbeat loop runs but sends nothing.
    hc_ping_key: SecretStr | None = None

    # Mini App API auth (0008.60): initData max age and per-user request budget per minute.
    miniapp_init_data_max_age_sec: int = Field(default=3600, ge=60)
    api_requests_per_minute: int = Field(default=30, ge=1)


settings = Settings()


def require_telegram_credentials(cfg: Settings = settings) -> None:
    """Runtime entry points call this; migrations and tools do not need bot credentials."""
    if not all([cfg.api_id, cfg.api_hash, cfg.bot_token, cfg.dump_channel_id]):
        raise ValueError("Muhim o'zgaruvchilar (.env) to'liq kiritilmagan. Dastur to'xtatildi!")


# Module-level names kept for the existing call sites.
API_ID = settings.api_id
API_HASH = settings.api_hash
BOT_TOKEN = settings.bot_token
DUMP_CHANNEL_ID = settings.dump_channel_id
WEB_APP_URL = settings.web_app_url
DATABASE_URL = settings.database_url
TOPIC_GROUP_CHAT_ID = settings.topic_group_chat_id
STORY_UPLOAD_ENABLED = settings.story_upload_enabled
STORY_POLL_INTERVAL_SEC = settings.story_poll_interval_sec
USERBOT_SESSION_PATH = settings.userbot_session_path
