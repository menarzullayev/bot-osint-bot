import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from osint_bot.i18n import normalize_lang, t
from osint_bot.infrastructure.config import (
    STORY_POLL_INTERVAL_SEC,
    STORY_UPLOAD_ENABLED,
    TOPIC_GROUP_CHAT_ID,
    require_telegram_credentials,
    settings,
)
from osint_bot.infrastructure.context_asgi import RequestLogContext
from osint_bot.infrastructure.database.engine import dispose_database
from osint_bot.infrastructure.heartbeat import API_SLUG, Readiness, start_heartbeat, stop_heartbeat
from osint_bot.infrastructure.observability import (
    SEARCH_REQUESTS,
    ProbeServer,
    configure_logging,
    init_sentry,
)
from osint_bot.infrastructure.sessions.manager import SessionManager
from osint_bot.infrastructure.startup_checks import StartupChecks
from osint_bot.modules.billing.application.pricing import PricingEngine
from osint_bot.modules.osint.application.extractor import OSINTExtractor
from osint_bot.modules.stories.application.story_monitor import story_monitor
from osint_bot.modules.stories.infrastructure.story_targets_repo import list_active_targets
from osint_bot.modules.stories.infrastructure.sync_queue import request_sync
from osint_bot.presentation.api.auth import VerifiedUserDep, require_init_data

logger = logging.getLogger(__name__)

session_manager = SessionManager()
pricing_engine = PricingEngine()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # The schema is migrated by run_all before this process starts (0008.45).
    require_telegram_credentials()
    configure_logging(settings.log_level, log_format=settings.log_format)
    init_sentry(settings.sentry_dsn, settings.environment)
    state = Readiness(needs_telegram=False)
    probes = ProbeServer(settings.probe_port_api, ready_check=lambda: state.ready)
    probes.start()
    key = settings.hc_ping_key.get_secret_value() if settings.hc_ping_key else ""
    heartbeat_task = start_heartbeat(key, API_SLUG, state=state)
    logger.info("API server tayyor (story sync userbot listenerda ishlaydi)")
    try:
        yield
    finally:
        await stop_heartbeat(heartbeat_task)
        probes.stop()
        await dispose_database()


app = FastAPI(title="OSINT Bot API", lifespan=lifespan)
app.add_middleware(RequestLogContext)
# Every /api route needs verified Mini App initData; /health stays public for the proxy.
api = APIRouter(prefix="/api", dependencies=[Depends(require_init_data)])


def miniapp_origin(web_app_url: str) -> list[str]:
    parts = urlsplit(web_app_url)
    return [f"{parts.scheme}://{parts.netloc}"] if parts.scheme and parts.netloc else []


app.add_middleware(
    CORSMiddleware,
    allow_origins=miniapp_origin(settings.web_app_url),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


async def search_target(target: str, user_id: int = 0, lang: str = "uz") -> dict[str, object]:
    try:
        lookup: str | int = int(target) if target.isdigit() else target

        if user_id > 0:
            state = await pricing_engine.get_user_state(user_id)
            if (
                state["free_searches_left"] == 0
                and state["stars_balance"] < pricing_engine.SEARCH_COST_STARS
            ):
                SEARCH_REQUESTS.labels(outcome="no_stars").inc()
                return {
                    "status": "error",
                    "message": t(
                        "api-search-no-stars",
                        normalize_lang(lang),
                        cost=pricing_engine.SEARCH_COST_STARS,
                    ),
                }
            await pricing_engine.charge_for_search(user_id)

        client, _sess_id = await session_manager.get_next_client()
        await client.start()

        extractor = OSINTExtractor(client)
        result = await extractor.get_user_raw_data(lookup)
        await client.stop()
        SEARCH_REQUESTS.labels(outcome=str(result.get("status", "unknown"))).inc()
        return result

    except Exception as e:
        logger.exception("Qidiruv xatosi")
        SEARCH_REQUESTS.labels(outcome="exception").inc()
        return {
            "status": "error",
            "message": t("api-search-error", normalize_lang(lang), error=str(e)),
        }


@api.get("/search")
async def search_route(target: str, user: VerifiedUserDep, lang: str = "uz") -> dict[str, object]:
    # identity comes from the verified initData only; no client-supplied user_id is trusted
    return await search_target(target, user_id=user.id, lang=lang)


@app.get("/health")
async def health() -> dict[str, str]:
    """Public liveness for the reverse proxy. /ready and /metrics stay on the loopback probe."""
    return {"status": "ok"}


@api.get("/story-monitor/status")
async def story_monitor_status() -> dict[str, object]:
    targets = await list_active_targets()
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


@api.post("/story-monitor/run-once")
async def story_monitor_run_once() -> dict[str, object]:
    sync_id = await request_sync()
    return {
        "status": "queued",
        "sync_request_id": sync_id,
        "message": "Sync userbot listener navbatiga qo'yildi.",
    }


@api.get("/story-monitor/startup-checks")
async def story_monitor_startup_checks() -> StartupChecks:
    from osint_bot.infrastructure.startup_checks import validate_startup_permissions

    return await validate_startup_permissions()


app.include_router(api)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "osint_bot.presentation.api.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
