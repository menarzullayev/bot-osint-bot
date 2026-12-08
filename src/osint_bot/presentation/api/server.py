import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from osint_bot.infrastructure.config import (
    STORY_POLL_INTERVAL_SEC,
    STORY_UPLOAD_ENABLED,
    TOPIC_GROUP_CHAT_ID,
)
from osint_bot.infrastructure.database.schema import init_db
from osint_bot.infrastructure.sessions.manager import SessionManager
from osint_bot.infrastructure.startup_checks import StartupChecks
from osint_bot.modules.billing.application.pricing import PricingEngine
from osint_bot.modules.osint.application.extractor import OSINTExtractor
from osint_bot.modules.stories.application.story_monitor import story_monitor
from osint_bot.modules.stories.infrastructure.story_targets_repo import list_active_targets
from osint_bot.modules.stories.infrastructure.sync_queue import request_sync

logger = logging.getLogger(__name__)

session_manager = SessionManager()
pricing_engine = PricingEngine()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("pyrogram").setLevel(logging.WARNING)
    init_db()
    logger.info("API server tayyor (story sync userbot listenerda ishlaydi)")
    yield


app = FastAPI(title="OSINT Bot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/search")
async def search_target(target: str, user_id: int = 0) -> dict[str, object]:
    try:
        lookup: str | int = int(target) if target.isdigit() else target

        if user_id > 0:
            state = pricing_engine.get_user_state(user_id)
            if (
                state["free_searches_left"] == 0
                and state["stars_balance"] < pricing_engine.SEARCH_COST_STARS
            ):
                return {
                    "status": "error",
                    "message": (
                        "Kechirasiz, sizda yulduzchalar yetarli emas. "
                        f"Narxi: {pricing_engine.SEARCH_COST_STARS} ⭐️"
                    ),
                }
            pricing_engine.charge_for_search(user_id)

        client, _sess_id = await session_manager.get_next_client()
        await client.start()

        extractor = OSINTExtractor(client)
        result = await extractor.get_user_raw_data(lookup)
        await client.stop()
        return result

    except Exception as e:
        return {"status": "error", "message": f"Server xatosi: {e}"}


@app.get("/api/story-monitor/status")
async def story_monitor_status() -> dict[str, object]:
    targets = list_active_targets()
    return {
        "status": "ok",
        "active_targets": len(targets),
        "targets": targets,
        "upload_enabled": STORY_UPLOAD_ENABLED,
        "topic_group_chat_id": TOPIC_GROUP_CHAT_ID,
        "poll_interval_sec": STORY_POLL_INTERVAL_SEC,
        "last_run_at": story_monitor.last_run_at,
        "last_run_result": story_monitor.last_run_result,
    }


@app.post("/api/story-monitor/run-once")
async def story_monitor_run_once() -> dict[str, object]:
    sync_id = request_sync()
    return {
        "status": "queued",
        "sync_request_id": sync_id,
        "message": "Sync userbot listener navbatiga qo'yildi.",
    }


@app.get("/api/story-monitor/startup-checks")
async def story_monitor_startup_checks() -> StartupChecks:
    from osint_bot.infrastructure.startup_checks import validate_startup_permissions

    return await validate_startup_permissions()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "osint_bot.presentation.api.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
