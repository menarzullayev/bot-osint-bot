import sqlite3
from datetime import datetime, date

from osint_bot.infrastructure.config import DB_PATH

class PricingEngine:
    def __init__(self):
        self.db_path = DB_PATH
        self.DAILY_FREE_LIMIT = 2
        self.SEARCH_COST_STARS = 15 # Har bir qo'shimcha qidiruv narxi

    def _get_conn(self):
        return sqlite3.connect(self.db_path)

    def get_user_state(self, user_id: int):
        """Foydalanuvchining bugungi qidiruvlari va balansi haqida ma'lumot olish"""
        conn = self._get_conn()
        cursor = conn.cursor()
        
        # Foydalanuvchini bazaga qo'shish yoki olish
        cursor.execute("SELECT stars_balance, is_premium FROM users WHERE telegram_id=?", (user_id,))
        user = cursor.fetchone()
        
        if not user:
            cursor.execute("INSERT INTO users (telegram_id) VALUES (?)", (user_id,))
            conn.commit()
            stars_balance = 0
            is_premium = 0
        else:
            stars_balance = user[0]
            is_premium = user[1]

        # Bugungi qidiruvlar sonini hisoblash
        today_str = date.today().isoformat()
        cursor.execute("SELECT COUNT(*) FROM search_history WHERE searcher_id=? AND DATE(searched_at)=?", (user_id, today_str))
        searches_today = cursor.fetchone()[0]
        
        conn.close()
        
        free_searches_left = max(0, self.DAILY_FREE_LIMIT - searches_today)
        
        return {
            "stars_balance": stars_balance,
            "is_premium": bool(is_premium),
            "free_searches_left": free_searches_left,
            "cost_next_search": 0 if free_searches_left > 0 else self.SEARCH_COST_STARS
        }

    def charge_for_search(self, user_id: int) -> bool:
        """Qidiruv uchun haq yechib olish (Agar bepul limit tugagan bo'lsa)"""
        state = self.get_user_state(user_id)
        
        if state["free_searches_left"] > 0:
            return True # Bepul qidiruv
            
        if state["stars_balance"] >= self.SEARCH_COST_STARS:
            conn = self._get_conn()
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET stars_balance = stars_balance - ? WHERE telegram_id=?", 
                           (self.SEARCH_COST_STARS, user_id))
            conn.commit()
            conn.close()
            return True
            
        return False # Mablag' yetarli emas
        
    def add_stars(self, user_id: int, amount: int):
        """Foydalanuvchi hisobiga yulduzcha qo'shish"""
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET stars_balance = stars_balance + ? WHERE telegram_id=?", (amount, user_id))
        conn.commit()
        conn.close()
