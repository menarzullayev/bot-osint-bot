"""Healthchecks.io heartbeat (decision 0008.11c) and the readiness state /ready serves.

/start at startup. Then once a minute: a pulse (the listener's get_me, which refreshes its Telegram
timestamp; the API has none), the database check (SELECT 1), and one ping: plain while ready, /fail
when not. /ready serves the same state, so the probe and the heartbeat always agree.

Without a ping key the loop still runs (the listener keeps its Telegram timestamp), but nothing is
sent and no HTTP session is opened. The ping URL holds the key: only the slug and the error type are
logged, never the URL.
"""

from __future__ import annotations

import asyncio
import contextlib
import http.client
import time
from collections.abc import Awaitable, Callable

import structlog
from sqlalchemy import text

from osint_bot.infrastructure.database.engine import transaction

logger = structlog.get_logger(__name__)

HC_BASE = "https://hc-ping.com"
INTERVAL_S = 60.0
STALE_AFTER_S = 300.0
DB_TIMEOUT_S = 2.0
API_SLUG = "osint-bot-api"
LISTENER_SLUG = "osint-bot-listener"

Pulse = Callable[[], Awaitable[None]]


class Readiness:
    """The process's readiness: the database answered at the last check, and (if the process talks
    to Telegram) a successful Telegram call is under STALE_AFTER_S seconds old."""

    def __init__(self, *, needs_telegram: bool) -> None:
        self._needs_telegram = needs_telegram
        self._db_ok = False
        self._telegram_at: float | None = None

    def set_db(self, ok: bool) -> None:
        self._db_ok = ok

    def mark_telegram(self) -> None:
        self._telegram_at = time.monotonic()

    def _telegram_fresh(self) -> bool:
        if not self._needs_telegram:
            return True
        if self._telegram_at is None:
            return False
        return time.monotonic() - self._telegram_at < STALE_AFTER_S

    @property
    def ready(self) -> bool:
        return self._db_ok and self._telegram_fresh()


async def db_ok() -> bool:
    try:
        async with asyncio.timeout(DB_TIMEOUT_S), transaction() as session:
            await session.execute(text("SELECT 1"))
    except Exception as error:  # a probe reports the failure, it does not raise
        logger.warning("readiness_db_failed", error_type=type(error).__name__)
        return False
    return True


HC_HOST = "hc-ping.com"


def _get(path: str) -> None:
    conn = http.client.HTTPSConnection(HC_HOST, timeout=10)
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        response.read()
        if response.status >= 400:
            raise OSError(f"healthchecks status {response.status}")
    finally:
        conn.close()


async def _send(key: str, slug: str, signal: str) -> None:
    """One ping on a worker thread. The path holds the key: log only the slug and the error."""
    path = f"/{key}/{slug}{signal}?create=1"
    try:
        await asyncio.to_thread(_get, path)
    except (OSError, ValueError, http.client.HTTPException) as error:
        logger.warning(
            "heartbeat_ping_failed",
            slug=slug,
            signal=signal or "ok",
            error_type=type(error).__name__,
        )


async def tick(
    key: str,
    slug: str,
    *,
    state: Readiness,
    pulse: Pulse | None,
    send: bool,
) -> bool:
    """One minute: pulse (if any), database check, then the ping if `send` (a key is set)."""
    if pulse is not None:
        try:
            await pulse()
            state.mark_telegram()
        except Exception as error:  # a failed pulse leaves the Telegram timestamp stale
            logger.warning("heartbeat_pulse_failed", slug=slug, error_type=type(error).__name__)
    state.set_db(await db_ok())
    ready = state.ready
    if send:
        await _send(key, slug, "" if ready else "/fail")
    return ready


async def _run(key: str, slug: str, state: Readiness, pulse: Pulse | None) -> None:
    send = bool(key)
    if send:
        await _send(key, slug, "/start")
    # Tick first, then sleep: the first check and pulse happen at once, not a minute later.
    while True:
        await tick(key, slug, state=state, pulse=pulse, send=send)
        await asyncio.sleep(INTERVAL_S)


def start_heartbeat(
    key: str, slug: str, *, state: Readiness, pulse: Pulse | None = None
) -> asyncio.Task[None]:
    """Start the minute loop. It always runs; the key only decides whether pings are sent."""
    return asyncio.create_task(_run(key, slug, state, pulse))


async def stop_heartbeat(task: asyncio.Task[None]) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
