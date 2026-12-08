#!/usr/bin/env python3
"""
OSINT Bot: API server + Saved Messages userbot listener birga ishga tushadi.

Order: migrate the database once, then start the userbot listener (the only Telegram session),
then the API. Each child process serves its own loopback probes (0008.22).
"""

import logging
import multiprocessing
import os
import sys
import time

# Systemd and start.sh run this file by path (see deploy/), so the src/ layout is put on the path
# before the package imports. Repo root is four levels above this file.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from osint_bot.infrastructure.config import require_telegram_credentials, settings  # noqa: E402
from osint_bot.infrastructure.database.migrations import upgrade_to_head  # noqa: E402
from osint_bot.infrastructure.observability import configure_logging, init_sentry  # noqa: E402

logger = logging.getLogger(__name__)


def run_api() -> None:
    import uvicorn

    configure_logging(settings.log_level)
    # The API serves the Web App on all interfaces (as before); its probes stay on loopback.
    uvicorn.run("osint_bot.presentation.api.server:app", host="0.0.0.0", port=8000, reload=False)


def run_userbot_listener() -> None:
    from osint_bot.runtime.userbot_listener import start_listener

    start_listener()


def main() -> None:
    require_telegram_credentials()
    configure_logging(settings.log_level)
    init_sentry(settings.sentry_dsn, settings.environment)
    logger.info("run_all: migratsiyalar bajarilmoqda")
    upgrade_to_head()

    # Avval userbot (yagona Telegram session), keyin API
    userbot_proc = multiprocessing.Process(target=run_userbot_listener, name="userbot-listener")
    api_proc = multiprocessing.Process(target=run_api, name="api-server")

    userbot_proc.start()
    time.sleep(3)
    api_proc.start()

    logger.info("API server (port 8000) va userbot listener ishga tushdi")

    try:
        api_proc.join()
        userbot_proc.join()
    except KeyboardInterrupt:
        logger.info("To'xtatilmoqda")
        api_proc.terminate()
        userbot_proc.terminate()
        api_proc.join()
        userbot_proc.join()


if __name__ == "__main__":
    main()
