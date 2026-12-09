import asyncio
import logging
from collections.abc import Awaitable, Callable

from pyrogram import Client, filters, idle
from pyrogram.handlers import MessageHandler
from pyrogram.types import Message

from osint_bot.i18n import normalize_lang, t
from osint_bot.infrastructure.config import require_telegram_credentials, settings
from osint_bot.infrastructure.context_kurigram import log_context
from osint_bot.infrastructure.database.engine import dispose_database
from osint_bot.infrastructure.heartbeat import (
    LISTENER_SLUG,
    Readiness,
    start_heartbeat,
    stop_heartbeat,
)
from osint_bot.infrastructure.observability import (
    LAST_TELEGRAM_SUCCESS,
    ProbeServer,
    configure_logging,
    init_sentry,
)
from osint_bot.infrastructure.userbot_client import create_userbot_client
from osint_bot.modules.stories.application.story_monitor import story_monitor
from osint_bot.modules.stories.domain.story_commands import (
    parse_command,
    validate_command,
)
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo
from osint_bot.modules.stories.infrastructure.story_targets_repo import resolve_target_ref
from osint_bot.modules.stories.infrastructure.sync_queue import request_sync

logger = logging.getLogger(__name__)

# pyrogram.idle has no type annotations; this states the signature we rely on.
_idle: Callable[[], Awaitable[None]] = idle

app = create_userbot_client("saved_messages_listener")
_monitor_task: asyncio.Task[None] | None = None


PULSE_TIMEOUT_S = 10.0


async def telegram_pulse(client: Client) -> None:
    """get_me keeps the Telegram timestamp fresh; a hang must not stop the heartbeat loop."""
    async with asyncio.timeout(PULSE_TIMEOUT_S):
        await client.get_me()
    LAST_TELEGRAM_SUCCESS.set_to_current_time()


async def _format_list(lang: str) -> str:
    targets = await repo.list_active_targets()
    if not targets:
        return t("story-list-empty", lang)
    lines = [t("story-list-header", lang)]
    for item in targets:
        label = f"@{item['target_username']}" if item["target_username"] else str(item["target_id"])
        lines.append(t("story-list-item", lang, label=label, key=item["target_key"]))
    return "\n".join(lines)


async def _format_status(target_key: str, lang: str) -> str:
    status = await repo.get_target_status(target_key)
    if not status:
        return t("story-status-missing", lang)
    label = (
        f"@{status['target_username']}" if status["target_username"] else str(status["target_id"])
    )
    lines = [
        t("story-status-title", lang, label=label),
        t("story-status-line", lang, status=status["status"]),
        t("story-status-thread", lang, thread=status["message_thread_id"] or "—"),
        t("story-status-last", lang, last=status["last_story_id"]),
    ]
    return "\n".join(lines)


async def _ensure_monitor(client: Client) -> None:
    global _monitor_task
    if _monitor_task is None:
        _monitor_task = asyncio.create_task(story_monitor.run_listener_loop(client))
        logger.info("Story monitor loop listener client bilan ishga tushdi.")


async def _process_command(client: Client, message: Message, line: str, lang: str) -> None:
    parsed = parse_command(line)
    if not parsed:
        return

    logger.info("Saved Messages buyruq: %s", parsed.command)

    error = validate_command(parsed)
    if error:
        await message.reply_text(f"❌ {error}")
        return

    if parsed.command == "list":
        await message.reply_text(await _format_list(lang))
        return

    # validate_command() above rejects add/remove/status without a target.
    raw_arg = parsed.raw_arg or ""

    if parsed.command == "add":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(t("story-target-error", lang, error=str(e)))
            return
        ok, text = await repo.add_target(
            target,
            added_by=message.from_user.id if message.from_user else None,
            lang=lang,
        )
        await message.reply_text(text)
        if ok:
            await request_sync()
        return

    if parsed.command == "remove":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(t("story-target-error", lang, error=str(e)))
            return
        _, text = await repo.remove_target_aliases(
            target_key=target.target_key,
            target_id=target.target_id,
            target_username=target.target_username,
            lang=lang,
        )
        await message.reply_text(text)
        return

    if parsed.command == "status":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(t("story-target-error", lang, error=str(e)))
            return
        await message.reply_text(await _format_status(target.target_key, lang))


@log_context
async def handle_saved_message_command(client: Client, message: Message) -> None:
    await _ensure_monitor(client)
    lang = normalize_lang(message.from_user.language_code if message.from_user else None)
    try:
        lines = [ln.strip() for ln in (message.text or "").splitlines() if ln.strip()]
        for line in lines:
            if parse_command(line):
                await _process_command(client, message, line, lang)
    except Exception as e:
        logger.exception("Buyruq handler xatosi")
        await message.reply_text(t("story-internal-error", lang, error=str(e)))


# Same registration as the former @app.on_message(...) decorator (group 0).
app.add_handler(
    MessageHandler(
        handle_saved_message_command,
        filters.chat("me") & filters.text & ~filters.service,
    )
)


def start_listener() -> None:
    require_telegram_credentials()
    configure_logging(settings.log_level, log_format=settings.log_format)
    init_sentry(settings.sentry_dsn, settings.environment)
    logger.info("Saved Messages listener ishga tushmoqda")
    state = Readiness(needs_telegram=True)
    probes = ProbeServer(settings.probe_port_listener, ready_check=lambda: state.ready)
    probes.start()
    key = settings.hc_ping_key.get_secret_value() if settings.hc_ping_key else ""

    async def _main() -> None:
        await app.start()

        async def pulse() -> None:
            await telegram_pulse(app)

        heartbeat_task = start_heartbeat(key, LISTENER_SLUG, state=state, pulse=pulse)
        # Monitorni darhol yoqamiz — Saved Messages buyrug'iga bog'liq emas (restart-safe)
        await _ensure_monitor(app)
        logger.info("Listener ulandi va story monitor avtomatik ishga tushdi.")
        try:
            await _idle()
        finally:
            await stop_heartbeat(heartbeat_task)
            await app.stop()
            await dispose_database()
            probes.stop()

    # kurigram 2.2.28 has no Client.loop attribute, so app.loop.run_until_complete
    # raised AttributeError at startup; asyncio.run is the supported entry point.
    asyncio.run(_main())


if __name__ == "__main__":
    start_listener()
