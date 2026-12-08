# Story Monitor Integration Test (Manual)

## Oldindan tayyorlash

1. Dependencies: `uv sync --frozen` (kurigram 2.2.23+ kerak — stories API uchun)
2. `.env` da quyidagilar to'g'ri bo'lsin:
   - `TOPIC_GROUP_CHAT_ID=-1005374352430`
   - `STORY_UPLOAD_ENABLED=false`
   - `USERBOT_SESSION_PATH` → `session.txt`
2. Userbot account forum guruhida admin bo'lsin (topic yaratish huquqi).
3. DB migrate: `uv run alembic upgrade head` (or let `run_all` do it; see docs/runbooks/operations.md)
4. Tizimni ishga tushiring: `python3 run_all.py` yoki `./start.sh`

## Test 1: `.add` → DB

1. Telegram Saved Messages ga yozing: `.add @example_user` yoki `.add 7046040536`
2. Javob: `✅ ... kuzatuv ro'yxatiga qo'shildi.`
3. Tekshirish:
   ```bash
   sqlite3 database/osint.db "SELECT * FROM story_targets WHERE status='active';"
   ```

**Kutilgan:** `story_targets` jadvalida yangi qator.

## Test 2: Worker `run_once` → topic yaratish

1. API orqali:
   ```bash
   curl -X POST http://127.0.0.1:8000/api/story-monitor/run-once
   ```
2. Yoki `.add` dan keyin avtomatik `run_once` ishlashi kerak.

**Kutilgan (`STORY_UPLOAD_ENABLED=false`):**
- `story_monitor_state` da `message_thread_id` paydo bo'ladi (agar story bor bo'lsa)
- `story_events` da yangi `story_id` yoziladi
- Guruhga media yuborilmaydi (`sent_count: 0`)

## Test 3: Upload flag `true`

1. `.env` da `STORY_UPLOAD_ENABLED=true` qiling
2. Serverni qayta ishga tushiring
3. Target yangi story qo'ysa yoki `run_once` chaqiring

**Kutilgan:**
- Topic thread ichida foto/video paydo bo'ladi
- `story_events.uploaded = 1`

## Test 4: `.remove`

1. Saved Messages: `.remove @example_user`
2. `curl http://127.0.0.1:8000/api/story-monitor/status`

**Kutilgan:** target `inactive`, worker uni o'tkazib yuboradi.

## Test 5: `.list` va `.status`

- `.list` → faol targetlar ro'yxati
- `.status @example_user` → `last_story_id`, `message_thread_id`

## Debug endpointlar

- `GET /api/story-monitor/status`
- `POST /api/story-monitor/run-once`
- `GET /api/story-monitor/startup-checks`
