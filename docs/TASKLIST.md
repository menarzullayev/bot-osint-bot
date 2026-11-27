# JIRA Agile Board - OSINT Bot Project

Ushbu hujjat loyiha uchun amalga oshirilgan va hali bajarilishi kerak bo'lgan barcha vazifalarni ko'rsatib turuvchi JIRA uslubidagi rasmiy TODO varaqasi hisoblanadi.

---

## ✅ YAKUNLANGAN EPIC'LAR (DONE)

### Epic 1: Tizim Poydevori va Session Pool (Core Engine)
- [x] **[TASK-101]** Loyiha strukturasini yaratish va kerakli kutubxonalarni (Pyrogram, SQLite/Aiosqlite, Asyncio) o'rnatish.
- [x] **[TASK-102]** SQLite ma'lumotlar bazasi sxemasini (Schema) ishlab chiqish.
- [x] **[TASK-103]** `Session Manager` yozish: Navbatma-navbat (Round-Robin) ishlaydigan userbot akkauntlar mexanizmi.
- [x] **[TASK-104]** Asosiy rasmiy Botni (`@bot`) sozlash va `/start` hamda Web App'ga kirish tugmasini yaratish.

### Epic 2: Data Extraction & Dump Tizimi
- [x] **[TASK-201]** Foydalanuvchi ID/Username orqali uning barcha ochiq ma'lumotlarini va RAW JSON formatidagi profilini olish funksiyasi.
- [x] **[TASK-202]** Faol storylarni yuklab olish va rasmga/videoga logotip (Watermark) o'rnatish xizmati.
- [x] **[TASK-203]** Barcha yuklangan fayllarni `Master Dump Channel`ga yuborish va bazaga `file_id` sini saqlash.
- [x] **[TASK-204]** Yopiq guruhlar tahlili: Invite link orqali guruhga kirish va u yerdagi target odamni axtarish.

---

## 🚧 BAJARILAYOTGAN EPIC'LAR (IN PROGRESS)

### Epic 3: Telegram Mini App (Web App UI)
- [x] **[TASK-301]** Next.js va Tailwind CSS (Shadcn UI) loyihasini yaratish. 
- [x] **[TASK-302]** Asosiy Qidiruv oynasi (Search Bar) va natijalarni ko'rsatish interfeysini (Carousel, Profile Cards) dizaynini chizish va animatsiyalar qoshish.
- [x] **[TASK-303]** Telegram Web App API'sini ulab, foydalanuvchining avtorizatsiyasini (kim kirganligini) aniqlash va botga yuborish.
- [x] **[TASK-304]** Python backend (Aiohttp/FastAPI) orqali Web App bilan Pyrogram bot o'rtasida API ko'prigi o'rnatish va backenddan RAW JSON larni Front-end ga chiqarib berish.

---

## 📋 HALI BAJARMAGAN EPIC'LAR (TODO)

### Epic 4: Monetizatsiya (Telegram Stars) va Admin Panel
- [x] **[TASK-401]** Bepul kunlik limitlar tizimini joriy qilish va qidiruv narxlarini hisoblash (Pricing Engine).
- [x] **[TASK-402]** Telegram Stars API integratsiyasi: Maxsus va yashirin ma'lumotlarni ochish uchun yulduzchalar yechib olish invoyslarini (Invoices) generatsiya qilish.
- [ ] **[TASK-403]** Admin Panel yaratish (Web App ichida yoki Bot menyusida): Sessiyalarni boshqarish va daromad statistikasini ko'rish.

### Epic 5: Advanced Features & Monitoring
- [ ] **[TASK-502]** Eski qidiruvlarni (Arxiv) saqlash mexanizmi: Telegramdan o'chib ketgan (Deleted Account) shaxslarni oldin tortib olingan malumotini arxivdan chiqarib berish.
- [ ] **[TASK-503]** OSINT integratsiyalari: Truecaller/GetContact kabi tashqi bazalar bilan biriktirib, ID orqali nomer topish API lariga tayyorgarlik.

---

## Epic 6: Story Monitoring System

### Epic 6.1: Konfiguratsiya va DB (Foundation) — DONE
- [x] **[TASK-601]** Env o'zgaruvchilari: `TOPIC_GROUP_CHAT_ID`, `STORY_UPLOAD_ENABLED`, `STORY_POLL_INTERVAL_SEC`, `USERBOT_SESSION_PATH`
- [x] **[TASK-602]** DB sxemasi: `story_targets`, `story_monitor_state`, `story_events`
- [x] **[TASK-603]** FastAPI startup da `init_db()` chaqirish

### Epic 6.2: Saved Messages Command Handler — DONE
- [x] **[TASK-604]** `story_commands.py`: `.add` / `.remove` / `.list` / `.status` parser
- [x] **[TASK-605]** `userbot_listener.py`: Saved Messages handler + DB ga yozish

### Epic 6.3: Story Sync Engine — DONE
- [x] **[TASK-606]** `story_downloader.py`: `STORY_UPLOAD_ENABLED` feature flag bilan refactor
- [x] **[TASK-607]** `story_monitor.py`: `run_once` / `run_loop` / `sync_target` service
- [x] **[TASK-608]** `server.py`: 15 min background worker + debug endpoints

### Epic 6.4: Integratsiya — DONE
- [x] **[TASK-609]** `run_all.py`: API + userbot listener birgalikda ishga tushirish
- [x] **[TASK-610]** `startup_checks.py`: session va forum guruh validatsiyasi

### Epic 6.5: Test va QA — DONE
- [x] **[TASK-611]** Unit testlar: `tests/test_story_commands.py`
- [x] **[TASK-612]** Integration test qo'llanmasi: `tests/test_story_monitor_manual.md`
- [x] **[TASK-613]** TASKLIST.md yangilandi (Epic 6)

### Epic 6 — Keyingi qadamlar (TODO)
- [ ] **[TASK-614]** `STORY_UPLOAD_ENABLED=true` bilan production test (forum admin huquqlari bilan)
- [ ] **[TASK-615]** Admin panel: faol targetlar va `story_events` statistikasi
