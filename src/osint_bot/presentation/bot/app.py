import os
import asyncio
from pyrogram import Client, filters
from pyrogram.types import ReplyKeyboardMarkup, KeyboardButton, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton

from osint_bot.infrastructure.config import API_ID, API_HASH, BOT_TOKEN, WEB_APP_URL

app = Client("osint_main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

@app.on_message(filters.command("start"))
async def start_command(client, message):
    # Foydalanuvchini bazaga qo'shish mantig'ini shu yerga ulaymiz (Database interaction)
    
    keyboard = ReplyKeyboardMarkup(
        [
            [KeyboardButton("🔍 Qidiruvni Boshlash (Web App)", web_app=WebAppInfo(url=WEB_APP_URL))]
        ],
        resize_keyboard=True
    )
    
    text = (
        f"Assalomu alaykum, {message.from_user.first_name}!\n\n"
        "Men **OSINT Analyzer Bot** man. Men orqali siz istalgan foydalanuvchining yashirin ma'lumotlarini, storylarini va guruhlardagi faolligini topishingiz mumkin.\n\n"
        "Boshlash uchun quyidagi Web App tugmasini bosing:"
    )
    
    await message.reply_text(text, reply_markup=keyboard)

@app.on_message(filters.command("buy"))
async def buy_stars(client, message):
    """Foydalanuvchiga Telegram Stars sotib olish uchun invoice yuborish"""
    invoice_title = "Qidiruv Yulduzchalari"
    invoice_description = "OSINT Bot da cheksiz qidiruv qilish uchun 50 ta yulduzcha sotib oling."
    payload = f"buy_50_stars_{message.from_user.id}"
    currency = "XTR"
    prices = [{"label": "50 Yulduzcha", "amount": 50}]
    
    await client.send_invoice(
        chat_id=message.chat.id,
        title=invoice_title,
        description=invoice_description,
        payload=payload,
        provider_token="", # Stars uchun bo'sh qoldiriladi
        currency=currency,
        prices=prices
    )

@app.on_pre_checkout_query()
async def pre_checkout(client, query):
    """To'lov tasdiqlanishidan oldingi tekshiruv"""
    await client.answer_pre_checkout_query(query.id, ok=True)

@app.on_message(filters.successful_payment)
async def successful_payment(client, message):
    """To'lov amalga oshirilgandan keyin yulduzchalarni balansga qo'shish"""
    payload = message.successful_payment.invoice_payload
    if payload.startswith("buy_50_stars"):
        from osint_bot.modules.billing.application.pricing import PricingEngine
        engine = PricingEngine()
        engine.add_stars(message.from_user.id, 50)
        await message.reply_text("✅ To'lov muvaffaqiyatli qabul qilindi! Hisobingizga 50 ta ⭐️ qo'shildi.\nEndi qidiruvlarni davom ettirishingiz mumkin.")

if __name__ == "__main__":
    print("🤖 Asosiy bot ishga tushmoqda...")
    app.run()
