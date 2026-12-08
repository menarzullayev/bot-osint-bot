import sqlite3
import os
from pathlib import Path

DB_PATH = os.path.join(Path(__file__).resolve().parents[4], "database", "osint.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Barcha mijozlarimiz (Botdan foydalanuvchilar)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        telegram_id INTEGER UNIQUE NOT NULL,
        username TEXT,
        first_name TEXT,
        stars_balance INTEGER DEFAULT 0,
        is_premium BOOLEAN DEFAULT 0,
        joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 2. Sessiyalar hovuzi (Userbot accounts)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone_number TEXT UNIQUE NOT NULL,
        session_string TEXT NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        ban_status TEXT DEFAULT 'ok',
        last_used TIMESTAMP
    )
    ''')
    
    # 3. Qidiruv tarixi (Tahlil qilingan profillar)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS search_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        searcher_id INTEGER,
        target_id INTEGER,
        target_username TEXT,
        found_data_json TEXT,
        searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(searcher_id) REFERENCES users(telegram_id)
    )
    ''')
    
    # 4. Saqlangan (Dump) qilingan fayllar
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS dumped_media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_id INTEGER NOT NULL,
        media_type TEXT NOT NULL, -- 'photo', 'video', 'story'
        file_id TEXT NOT NULL,
        message_id INTEGER, -- Dump kanaldagi message id
        captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 5. Doimiy Kuzatuv (Monitoring)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS monitoring_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL, -- Kim kuzatyapti
        target_id INTEGER NOT NULL, -- Kimni kuzatyapti
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(telegram_id)
    )
    ''')

    # 6. Story monitoring: kuzatiladigan targetlar (.add orqali)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS story_targets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_key TEXT UNIQUE NOT NULL,
        target_id INTEGER,
        target_username TEXT,
        status TEXT DEFAULT 'active',
        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        added_by INTEGER
    )
    ''')

    # 7. Story monitoring: har target uchun topic va oxirgi story
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS story_monitor_state (
        target_key TEXT PRIMARY KEY,
        message_thread_id INTEGER,
        last_story_id INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 8. Story monitoring: aniqlangan storylar logi
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS story_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_key TEXT NOT NULL,
        story_id INTEGER NOT NULL,
        detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        uploaded INTEGER DEFAULT 0,
        UNIQUE(target_key, story_id)
    )
    ''')

    conn.commit()
    conn.close()
    print("✅ Ma'lumotlar bazasi sxemasi muvaffaqiyatli yaratildi.")

if __name__ == "__main__":
    init_db()
