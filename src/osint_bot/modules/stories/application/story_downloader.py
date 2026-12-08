import asyncio
import logging
import os
import secrets

from pyrogram import Client
from pyrogram.raw.functions.messages.create_forum_topic import CreateForumTopic
from pyrogram.raw.functions.stories.get_peer_stories import GetPeerStories
from pyrogram.types import User

from osint_bot.infrastructure.config import STORY_UPLOAD_ENABLED
from osint_bot.infrastructure.observability import STORIES_SENT
from osint_bot.modules.stories.domain.story_commands import filter_new_story_ids
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo

logger = logging.getLogger(__name__)


def _remove_temp_file(file_path: str | None) -> None:
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            logger.warning("Vaqtinchalik fayl o'chmadi: %s", file_path)


def _require_path(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("media fayl yuklab olinmadi")
    return value


class StoryDownloader:
    def __init__(self, client: Client, save_dir: str = "media/stories") -> None:
        self.client = client
        self.save_dir = save_dir
        os.makedirs(self.save_dir, exist_ok=True)

    async def get_active_stories(self, target: str | int) -> dict[str, object]:
        """
        Berilgan foydalanuvchining barcha faol hikoyalarini oladi va yuklab oladi.
        """
        try:
            peer = await self.client.resolve_peer(target)
            user = await self.client.get_users(target)
            if user is None:
                raise ValueError("foydalanuvchi topilmadi")

            active_stories = await self.client.invoke(GetPeerStories(peer=peer))

            downloaded_files: list[dict[str, object]] = []

            if (
                hasattr(active_stories, "stories")
                and active_stories.stories
                and active_stories.stories.stories
            ):
                story_ids = [s.id for s in active_stories.stories.stories]
                stories = await self.client.get_stories(user.id, story_ids)

                for story in stories:
                    file_name = f"{self.save_dir}/story_{user.id}_{story.id}"

                    if story.video:
                        file_name += ".mp4"
                        file_path = await self.client.download_media(
                            story.video.file_id, file_name=file_name
                        )
                    elif story.photo:
                        file_name += ".jpg"
                        file_path = await self.client.download_media(
                            story.photo.file_id, file_name=file_name
                        )
                    elif animation := getattr(story, "animation", None):
                        file_name += ".mp4"
                        file_path = await self.client.download_media(
                            animation.file_id, file_name=file_name
                        )
                    else:
                        continue

                    downloaded_files.append(
                        {
                            "story_id": story.id,
                            "file_path": file_path,
                            "type": "video"
                            if story.video or getattr(story, "animation", None)
                            else "photo",
                        }
                    )

            return {"status": "success", "count": len(downloaded_files), "files": downloaded_files}

        except Exception as e:
            return {"status": "error", "message": str(e)}

    def apply_watermark(self, file_path: str, watermark_text: str = "@OSINT_Bot") -> None:
        pass

    def _target_key_from_lookup(self, target: str | int) -> str:
        if isinstance(target, int) or (isinstance(target, str) and target.isdigit()):
            return f"id:{int(target)}"
        return f"username:{str(target).lstrip('@').lower()}"

    def _topic_title(self, target_key: str) -> str:
        if target_key.startswith("username:"):
            return "@" + target_key.split(":", 1)[1]
        return f"user_{target_key.split(':', 1)[1]}"

    async def _detect_new_story_ids(
        self, target: str | int, last_story_id: int, max_stories: int
    ) -> tuple[User, list[int]]:
        peer = await self.client.resolve_peer(target)
        user = await self.client.get_users(target)
        if user is None:
            raise ValueError("foydalanuvchi topilmadi")

        active_stories = await self.client.invoke(GetPeerStories(peer=peer))

        story_ids: list[int] = []
        if (
            hasattr(active_stories, "stories")
            and active_stories.stories
            and active_stories.stories.stories
        ):
            story_ids = [s.id for s in active_stories.stories.stories]

        new_story_ids = filter_new_story_ids(story_ids, last_story_id)[:max_stories]
        return user, new_story_ids

    async def _ensure_forum_topic(
        self,
        target_key: str,
        topic_chat_id: int,
        message_thread_id: int | None,
        topic_title: str | None,
    ) -> tuple[int | None, str | None]:
        if message_thread_id:
            return message_thread_id, None

        resolved_title = topic_title or self._topic_title(target_key)
        created_thread_id: object = None
        try:
            random_id = secrets.randbelow(2**63 - 1) + 1
            created = await self.client.invoke(
                CreateForumTopic(
                    peer=await self.client.resolve_peer(topic_chat_id),
                    title=resolved_title,
                    random_id=random_id,
                )
            )
            created_thread_id = (
                getattr(created, "topic_id", None)
                or getattr(created, "message_thread_id", None)
                or getattr(created, "id", None)
            )
            if hasattr(created, "updates"):
                for update in created.updates:
                    if hasattr(update, "message") and hasattr(update.message, "id"):
                        created_thread_id = update.message.id
                        break
        except Exception as e:
            logger.exception("Forum topic yaratilmadi: %s", target_key)
            return None, f"Forum topic yaratilmadi: {e}"

        if not created_thread_id:
            return None, "Forum topic javobidan thread_id aniqlanmadi."

        return int(str(created_thread_id)), None

    async def _record_story_events(
        self, target_key: str, story_ids: list[int], uploaded: bool
    ) -> None:
        for story_id in story_ids:
            await repo.record_story_event(target_key, story_id, uploaded=uploaded)

    async def _upload_stories_to_topic(
        self,
        user: User,
        new_story_ids: list[int],
        topic_chat_id: int,
        message_thread_id: int,
        target_key: str,
    ) -> tuple[int, int]:
        stories = await self.client.get_stories(user.id, new_story_ids)
        sent_count = 0
        last_story_id = (await repo.get_monitor_state(target_key))[1]

        for story in stories:
            caption = f"Story id: {story.id}"
            file_path: str | None = None
            try:
                # Story file_id'lari boshqa chatga to'g'ridan-to'g'ri yuborib bo'lmaydi
                # (FILE_REFERENCE_EXPIRED). Avval diskka yuklab olamiz, keyin upload qilamiz.
                base_name = f"{self.save_dir}/story_{user.id}_{story.id}"

                if getattr(story, "video", None) and story.video:
                    file_path = _require_path(
                        await self.client.download_media(
                            story.video.file_id, file_name=base_name + ".mp4"
                        )
                    )
                    await self.client.send_video(
                        chat_id=topic_chat_id,
                        video=file_path,
                        message_thread_id=message_thread_id,
                        caption=caption,
                    )
                elif getattr(story, "photo", None) and story.photo:
                    file_path = _require_path(
                        await self.client.download_media(
                            story.photo.file_id, file_name=base_name + ".jpg"
                        )
                    )
                    await self.client.send_photo(
                        chat_id=topic_chat_id,
                        photo=file_path,
                        message_thread_id=message_thread_id,
                        caption=caption,
                    )
                elif animation := getattr(story, "animation", None):
                    file_path = _require_path(
                        await self.client.download_media(
                            animation.file_id, file_name=base_name + ".mp4"
                        )
                    )
                    await self.client.send_video(
                        chat_id=topic_chat_id,
                        video=file_path,
                        message_thread_id=message_thread_id,
                        caption=caption,
                    )
                else:
                    continue

                sent_count += 1
                last_story_id = int(story.id)
                await repo.mark_story_uploaded(target_key, story.id)
                STORIES_SENT.inc()
            except Exception:
                logger.exception("Story yuborilmadi: %s story_id=%s", target_key, story.id)
                continue
            finally:
                await asyncio.to_thread(_remove_temp_file, file_path)

        return sent_count, last_story_id

    async def sync_new_stories_to_forum_topic(
        self,
        target: str | int,
        topic_chat_id: int,
        *,
        target_key: str | None = None,
        topic_title: str | None = None,
        max_stories_per_run: int = 10,
        upload_enabled: bool | None = None,
    ) -> dict[str, object]:
        """
        Yangi storylarni aniqlaydi, forum topic tayyorlaydi va flag bo'yicha yuboradi.
        upload_enabled=None bo'lsa STORY_UPLOAD_ENABLED config ishlatiladi.
        target_key berilsa — registr kaltini ishlatadi (split-brain bug oldini oladi);
        berilmasa lookup'dan yasaydi (eski xatti-harakat).
        """
        upload_enabled = STORY_UPLOAD_ENABLED if upload_enabled is None else upload_enabled
        target_key = target_key or self._target_key_from_lookup(target)

        message_thread_id, last_story_id = await repo.get_monitor_state(target_key)

        try:
            user, new_story_ids = await self._detect_new_story_ids(
                target, last_story_id, max_stories_per_run
            )
        except Exception as e:
            return {"status": "error", "message": str(e), "target_key": target_key}

        if not new_story_ids:
            return {
                "status": "success",
                "target_key": target_key,
                "sent_count": 0,
                "recorded_count": 0,
                "upload_enabled": upload_enabled,
                "last_story_id": last_story_id,
                "message_thread_id": message_thread_id,
            }

        message_thread_id, topic_error = await self._ensure_forum_topic(
            target_key, topic_chat_id, message_thread_id, topic_title
        )
        if topic_error or message_thread_id is None:
            return {
                "status": "error",
                "message": topic_error or "Forum topic aniqlanmadi.",
                "target_key": target_key,
            }

        await self._record_story_events(target_key, new_story_ids, uploaded=False)

        sent_count = 0
        if upload_enabled:
            sent_count, last_story_id = await self._upload_stories_to_topic(
                user, new_story_ids, topic_chat_id, message_thread_id, target_key
            )
        else:
            last_story_id = max(new_story_ids)

        await repo.upsert_monitor_state(target_key, message_thread_id, last_story_id)

        return {
            "status": "success",
            "target_key": target_key,
            "sent_count": sent_count,
            "recorded_count": len(new_story_ids),
            "upload_enabled": upload_enabled,
            "message_thread_id": message_thread_id,
            "last_story_id": last_story_id,
        }
