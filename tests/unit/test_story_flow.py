"""Story monitor and downloader: the sync path with fake Telegram clients."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from osint_bot.infrastructure import config as cfg
from osint_bot.modules.stories.application import story_monitor as monitor_module
from osint_bot.modules.stories.application.story_downloader import StoryDownloader
from osint_bot.modules.stories.application.story_monitor import StoryMonitorService
from osint_bot.modules.stories.domain.story_commands import TargetRef
from osint_bot.modules.stories.infrastructure import story_targets_repo as repo

pytestmark = pytest.mark.db


class FakeClient:
    def __init__(self, stories: list[object] | None = None) -> None:
        self.stories = stories or []
        self.sent: list[dict[str, Any]] = []
        self.downloads: list[str] = []

    async def get_stories(self, user_id: int, ids: list[int]) -> list[object]:
        return self.stories

    async def download_media(self, file_id: str, file_name: str) -> str:
        await asyncio.to_thread(Path(file_name).write_bytes, b"x")
        self.downloads.append(file_name)
        return file_name

    async def send_video(self, **kwargs: Any) -> None:
        self.sent.append(kwargs)

    async def send_photo(self, **kwargs: Any) -> None:
        self.sent.append(kwargs)


async def test_record_events_and_monitor_state_move_forward(db: None) -> None:
    downloader = StoryDownloader(FakeClient())
    await downloader._record_story_events("id:5", [3, 4], uploaded=False)
    assert await repo.get_monitor_state("id:5") == (None, 0)  # events do not move the cursor
    await repo.upsert_monitor_state("id:5", 9, 4)
    assert await repo.get_monitor_state("id:5") == (9, 4)


async def test_upload_sends_videos_and_marks_them_uploaded(db: None, tmp_path: Path) -> None:
    video = SimpleNamespace(file_id="vid-1")
    stories = [
        SimpleNamespace(id=10, video=video, photo=None, animation=None),
        SimpleNamespace(id=11, video=None, photo=None, animation=None),  # nothing to send
    ]
    client = FakeClient(stories)
    downloader = StoryDownloader(client, save_dir=str(tmp_path))  # type: ignore[arg-type]
    await downloader._record_story_events("id:5", [10, 11], uploaded=False)
    user = SimpleNamespace(id=5)
    sent, last = await downloader._upload_stories_to_topic(
        user,  # type: ignore[arg-type]
        [10, 11],
        -100,
        7,
        "id:5",
    )
    assert sent == 1
    assert last == 10
    assert client.sent[0]["message_thread_id"] == 7
    assert client.sent[0]["caption"] == "Story id: 10"
    assert not Path(client.downloads[0]).exists()  # noqa: ASYNC240 - checks the cleanup


async def test_full_sync_without_upload_records_the_newest_story(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    downloader = StoryDownloader(FakeClient())

    async def detect(target: object, last: int, limit: int) -> tuple[object, list[int]]:
        return SimpleNamespace(id=5), [6, 8]

    async def topic(key: str, chat: int, thread: int | None, title: str | None) -> tuple[int, None]:
        return 77, None

    monkeypatch.setattr(downloader, "_detect_new_story_ids", detect)
    monkeypatch.setattr(downloader, "_ensure_forum_topic", topic)
    result = await downloader.sync_new_stories_to_forum_topic(
        5, -100, target_key="id:5", upload_enabled=False
    )
    assert result["status"] == "success"
    assert result["last_story_id"] == 8
    assert await repo.get_monitor_state("id:5") == (77, 8)


async def test_full_sync_reports_a_topic_failure_without_moving_state(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    downloader = StoryDownloader(FakeClient())

    async def detect(target: object, last: int, limit: int) -> tuple[object, list[int]]:
        return SimpleNamespace(id=5), [6]

    async def topic(key: str, chat: int, thread: int | None, title: str | None) -> tuple[None, str]:
        return None, "no topic"

    monkeypatch.setattr(downloader, "_detect_new_story_ids", detect)
    monkeypatch.setattr(downloader, "_ensure_forum_topic", topic)
    result = await downloader.sync_new_stories_to_forum_topic(5, -100, target_key="id:5")
    assert result["status"] == "error"
    assert await repo.get_monitor_state("id:5") == (None, 0)  # negative: cursor unchanged


async def test_monitor_run_counts_sent_stories_and_isolates_target_errors(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cfg, "TOPIC_GROUP_CHAT_ID", -100)
    monkeypatch.setattr(monitor_module, "TOPIC_GROUP_CHAT_ID", -100)
    await repo.add_target(
        TargetRef(target_key="id:1", target_id=1, target_username=None, lookup=1), added_by=1
    )
    await repo.add_target(
        TargetRef(target_key="id:2", target_id=2, target_username=None, lookup=2), added_by=1
    )
    service = StoryMonitorService()

    async def sync(client: object, target: dict[str, object]) -> dict[str, object]:
        if target["target_key"] == "id:2":
            raise RuntimeError("flood wait")
        return {"status": "success", "sent_count": 3, "target_key": target["target_key"]}

    monkeypatch.setattr(service, "sync_target", sync)
    result = await service.run_once_with_client(object())  # type: ignore[arg-type]
    assert result["targets_processed"] == 2
    statuses = [item["status"] for item in result["results"]]  # type: ignore[index, union-attr]
    assert statuses == ["success", "error"]
    assert service.last_run_at is not None


async def test_monitor_with_no_targets_reports_empty(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_module, "TOPIC_GROUP_CHAT_ID", -100)
    result = await StoryMonitorService().run_once_with_client(object())  # type: ignore[arg-type]
    assert result["targets_processed"] == 0


async def test_listener_loop_drains_pending_sync_then_stops(
    db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from osint_bot.modules.stories.infrastructure.sync_queue import (
        has_pending_sync,
        request_sync,
    )

    await request_sync()
    service = StoryMonitorService()
    ran: list[str] = []

    async def fake_run(client: object) -> dict[str, object]:
        ran.append("run")
        return {}

    async def stop_after_one(_seconds: float) -> None:
        service.stop()

    monkeypatch.setattr(service, "run_once_with_client", fake_run)
    monkeypatch.setattr(monitor_module.asyncio, "sleep", stop_after_one)
    await service.run_listener_loop(object(), interval_sec=3600)  # type: ignore[arg-type]
    assert ran == ["run"]
    assert await has_pending_sync() is False
