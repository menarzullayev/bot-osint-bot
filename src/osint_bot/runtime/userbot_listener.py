import asyncio
import logging
from collections.abc import Awaitable, Callable

from pyrogram import Client, filters, idle
from pyrogram.handlers import MessageHandler
from pyrogram.types import Message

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


def _format_list() -> str:
    targets = repo.list_active_targets()
    if not targets:
        return "📭 Faol targetlar yo'q."
    lines = ["📋 Faol targetlar:"]
    for item in targets:
        label = f"@{item['target_username']}" if item["target_username"] else str(item["target_id"])
        lines.append(f"• {label} ({item['target_key']})")
    return "\n".join(lines)


def _format_status(target_key: str) -> str:
    status = repo.get_target_status(target_key)
    if not status:
        return "❌ Target topilmadi."
    label = (
        f"@{status['target_username']}" if status["target_username"] else str(status["target_id"])
    )
    return (
        f"📊 {label}\n"
        f"Status: {status['status']}\n"
        f"Topic thread: {status['message_thread_id'] or '—'}\n"
        f"Last story id: {status['last_story_id']}"
    )


async def _ensure_monitor(client: Client) -> None:
    global _monitor_task
    if _monitor_task is None:
        _monitor_task = asyncio.create_task(story_monitor.run_listener_loop(client))
        logger.info("Story monitor loop listener client bilan ishga tushdi.")


async def _process_command(client: Client, message: Message, line: str) -> None:
    parsed = parse_command(line)
    if not parsed:
        return

    logger.info("Saved Messages buyruq: %s", line)

    error = validate_command(parsed)
    if error:
        await message.reply_text(f"❌ {error}")
        return

    if parsed.command == "list":
        await message.reply_text(_format_list())
        return

    # validate_command() above rejects add/remove/status without a target.
    raw_arg = parsed.raw_arg or ""

    if parsed.command == "add":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(f"❌ Target topilmadi: {e}")
            return
        ok, text = repo.add_target(
            target, added_by=message.from_user.id if message.from_user else None
        )
        await message.reply_text(text)
        if ok:
            request_sync()
        return

    if parsed.command == "remove":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(f"❌ Target topilmadi: {e}")
            return
        _, text = repo.remove_target_aliases(
            target_key=target.target_key,
            target_id=target.target_id,
            target_username=target.target_username,
        )
        await message.reply_text(text)
        return

    if parsed.command == "status":
        try:
            target = await resolve_target_ref(client, raw_arg)
        except Exception as e:
            await message.reply_text(f"❌ Target topilmadi: {e}")
            return
        await message.reply_text(_format_status(target.target_key))


async def handle_saved_message_command(client: Client, message: Message) -> None:
    await _ensure_monitor(client)
    try:
        lines = [ln.strip() for ln in (message.text or "").splitlines() if ln.strip()]
        for line in lines:
            if parse_command(line):
                await _process_command(client, message, line)
    except Exception as e:
        logger.exception("Buyruq handler xatosi")
        await message.reply_text(f"❌ Ichki xato: {e}")


# Same registration as the former @app.on_message(...) decorator (group 0).
app.add_handler(
    MessageHandler(
        handle_saved_message_command,
        filters.chat("me") & filters.text & ~filters.service,
    )
)


def start_listener() -> None:
    logging.basicConfig(level=logging.INFO)
    # pyrogram INFO toshqinini o'chiramiz — journal toza qoladi, faqat WARNING+ ko'rinadi
    logging.getLogger("pyrogram").setLevel(logging.WARNING)
    print("📨 Saved Messages listener ishga tushmoqda...")

    async def _main() -> None:
        await app.start()
        # Monitorni darhol yoqamiz — Saved Messages buyrug'iga bog'liq emas (restart-safe)
        await _ensure_monitor(app)
        logger.info("Listener ulandi va story monitor avtomatik ishga tushdi.")
        await _idle()
        await app.stop()

    # kurigram 2.2.28 has no Client.loop attribute, so app.loop.run_until_complete
    # raised AttributeError at startup; asyncio.run is the supported entry point.
    asyncio.run(_main())


if __name__ == "__main__":
    start_listener()
