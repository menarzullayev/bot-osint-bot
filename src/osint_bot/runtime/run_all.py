#!/usr/bin/env python3
"""
OSINT Bot: API server + Saved Messages userbot listener ni birga ishga tushiradi.
"""

import logging
import multiprocessing
import os
import sys
import time

# Repo root is four levels above this file; src/ holds the osint_bot package.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)


def run_api() -> None:
    import uvicorn

    uvicorn.run("osint_bot.presentation.api.server:app", host="0.0.0.0", port=8000, reload=False)


def run_userbot_listener() -> None:
    from osint_bot.runtime.userbot_listener import start_listener

    start_listener()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("pyrogram").setLevel(logging.WARNING)
    print("🚀 run_all: DB init...")
    from osint_bot.infrastructure.database.schema import init_db

    init_db()

    # Avval userbot (yagona Telegram session), keyin API
    userbot_proc = multiprocessing.Process(target=run_userbot_listener, name="userbot-listener")
    api_proc = multiprocessing.Process(target=run_api, name="api-server")

    userbot_proc.start()
    time.sleep(3)
    api_proc.start()

    print("✅ API server (port 8000) va userbot listener ishga tushdi.")
    print("   To'xtatish: Ctrl+C")

    try:
        api_proc.join()
        userbot_proc.join()
    except KeyboardInterrupt:
        print("\n⏹ To'xtatilmoqda...")
        api_proc.terminate()
        userbot_proc.terminate()
        api_proc.join()
        userbot_proc.join()


if __name__ == "__main__":
    main()
