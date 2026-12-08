import asyncio
import logging
from datetime import datetime

from pyrogram import Client

from osint_bot.infrastructure.clock import local_now
from osint_bot.infrastructure.config import (
    STORY_POLL_INTERVAL_SEC,
    STORY_UPLOAD_ENABLED,
    TOPIC_GROUP_CHAT_ID,
)
from osint_bot.infrastructure.observability import (
    LAST_TELEGRAM_SUCCESS,
    STORY_SYNC_RUNS,
)
from osint_bot.modules.stories.application.story_downloader import StoryDownloader
from osint_bot.modules.stories.infrastructure.story_targets_repo import (
    ActiveTarget,
    list_active_targets,
)
from osint_bot.modules.stories.infrastructure.sync_queue import (
    has_pending_sync,
    mark_all_processed,
)

logger = logging.getLogger(__name__)


class StoryMonitorService:
    def __init__(self) -> None:
        self.last_run_at: str | None = None
        self.last_run_result: dict[str, object] | None = None
        self._running = False

    async def sync_target(self, client: Client, target: ActiveTarget) -> dict[str, object]:
        # Peer resolg'i uchun ID afzal. Avval username ishlatilsa, downloader
        # state kalitini `username:...` qilib yasab, registr `id:...` kalitidan
        # ajralib ketardi (split-brain: dublikat topic + noto'g'ri .status).
        lookup = target["target_id"] or target["target_username"]
        if not lookup:
            return {
                "status": "error",
                "target_key": target["target_key"],
                "message": "Target lookup qiymati yo'q.",
            }

        downloader = StoryDownloader(client)
        return await downloader.sync_new_stories_to_forum_topic(
            lookup,
            TOPIC_GROUP_CHAT_ID,
            target_key=target["target_key"],
            topic_title=(
                f"@{target['target_username']}"
                if target["target_username"]
                else f"user_{target['target_id']}"
            ),
        )

    async def run_once_with_client(self, client: Client) -> dict[str, object]:
        if not TOPIC_GROUP_CHAT_ID:
            return {"status": "error", "message": "TOPIC_GROUP_CHAT_ID sozlanmagan."}

        targets = await list_active_targets()
        if not targets:
            result: dict[str, object] = {
                "status": "success",
                "message": "Faol targetlar yo'q.",
                "targets_processed": 0,
                "results": [],
            }
            STORY_SYNC_RUNS.labels(result="empty").inc()
            self.last_run_at = local_now().isoformat()
            self.last_run_result = result
            return result

        results: list[dict[str, object]] = []
        for target in targets:
            try:
                item = await self.sync_target(client, target)
                results.append(item)
            except Exception as e:
                logger.exception("Target sync xatosi: %s", target["target_key"])
                results.append(
                    {
                        "status": "error",
                        "target_key": target["target_key"],
                        "message": str(e),
                    }
                )

        total_sent = sum(_sent_count(item) for item in results)
        failed = sum(1 for item in results if item.get("status") == "error")
        STORY_SYNC_RUNS.labels(result="error" if failed else "success").inc()
        LAST_TELEGRAM_SUCCESS.set_to_current_time()
        result = {
            "status": "success",
            "targets_processed": len(targets),
            "upload_enabled": STORY_UPLOAD_ENABLED,
            "results": results,
        }
        logger.info(
            "Story sync yakunlandi: %d target tekshirildi, "
            "%d yangi story yuborildi (upload_enabled=%s)",
            len(targets),
            total_sent,
            STORY_UPLOAD_ENABLED,
        )
        self.last_run_at = local_now().isoformat()
        self.last_run_result = result
        return result

    async def run_listener_loop(self, client: Client, interval_sec: int | None = None) -> None:
        """Userbot listener client bilan sync — ikkinchi session ochilmaydi."""
        interval = interval_sec or STORY_POLL_INTERVAL_SEC
        self._running = True
        logger.info("Story monitor listener loop ishga tushdi (interval=%ss)", interval)
        while self._running:
            try:
                due_interval = True
                if self.last_run_at:
                    elapsed = (
                        local_now() - datetime.fromisoformat(self.last_run_at)
                    ).total_seconds()
                    due_interval = elapsed >= interval

                if await has_pending_sync() or due_interval:
                    await self.run_once_with_client(client)
                    await mark_all_processed()
            except Exception:
                logger.exception("Story monitor listener loop xatosi")
            await asyncio.sleep(5)

    def stop(self) -> None:
        self._running = False


def _sent_count(item: dict[str, object]) -> int:
    value = item.get("sent_count", 0)
    return value if isinstance(value, int) else 0


# Global holat (API status endpoint uchun)
story_monitor = StoryMonitorService()
