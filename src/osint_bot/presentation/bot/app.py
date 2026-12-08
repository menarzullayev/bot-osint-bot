from pyrogram import Client, filters
from pyrogram.handlers import MessageHandler, PreCheckoutQueryHandler
from pyrogram.types import (
    KeyboardButton,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from osint_bot.infrastructure.config import API_HASH, API_ID, BOT_TOKEN, WEB_APP_URL

app = Client("osint_main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)


async def start_command(client: Client, message: Message) -> None:
    # Foydalanuvchini bazaga qo'shish mantig'ini shu yerga ulaymiz (Database interaction)
    if message.from_user is None:
        raise ValueError("xabar muallifi noma'lum")

    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("🔍 Qidiruvni Boshlash (Web App)", web_app=WebAppInfo(url=WEB_APP_URL))]],
        resize_keyboard=True,
    )

    text = (
        f"Assalomu alaykum, {message.from_user.first_name}!\n\n"
        "Men **OSINT Analyzer Bot** man. Men orqali siz istalgan foydalanuvchining "
        "yashirin ma'lumotlarini, storylarini va guruhlardagi faolligini topishingiz mumkin.\n\n"
        "Boshlash uchun quyidagi Web App tugmasini bosing:"
    )

    await message.reply_text(text, reply_markup=keyboard)


async def buy_stars(client: Client, message: Message) -> None:
    """Foydalanuvchiga Telegram Stars sotib olish uchun invoice yuborish"""
    if message.from_user is None:
        raise ValueError("xabar muallifi noma'lum")
    invoice_title = "Qidiruv Yulduzchalari"
    invoice_description = "OSINT Bot da cheksiz qidiruv qilish uchun 50 ta yulduzcha sotib oling."
    payload = f"buy_50_stars_{message.from_user.id}"
    currency = "XTR"
    prices = [LabeledPrice(label="50 Yulduzcha", amount=50)]
    chat = message.chat
    if chat is None or chat.id is None:
        raise ValueError("xabar chat'i noma'lum")

    await client.send_invoice(
        chat_id=chat.id,
        title=invoice_title,
        description=invoice_description,
        payload=payload,
        provider_token="",  # Stars uchun bo'sh qoldiriladi
        currency=currency,
        prices=prices,
    )


async def pre_checkout(client: Client, query: PreCheckoutQuery) -> None:
    """To'lov tasdiqlanishidan oldingi tekshiruv"""
    await client.answer_pre_checkout_query(query.id, ok=True)


async def successful_payment(client: Client, message: Message) -> None:
    """To'lov amalga oshirilgandan keyin yulduzchalarni balansga qo'shish"""
    if message.successful_payment is None or message.from_user is None:
        raise ValueError("to'lov ma'lumoti yo'q")
    payload = message.successful_payment.invoice_payload or ""
    if payload.startswith("buy_50_stars"):
        from osint_bot.modules.billing.application.pricing import PricingEngine

        engine = PricingEngine()
        engine.add_stars(message.from_user.id, 50)
        await message.reply_text(
            "✅ To'lov muvaffaqiyatli qabul qilindi! Hisobingizga 50 ta ⭐️ qo'shildi.\n"
            "Endi qidiruvlarni davom ettirishingiz mumkin."
        )


# Same registrations as the former decorators, in the same order.
app.add_handler(MessageHandler(start_command, filters.command("start")))
app.add_handler(MessageHandler(buy_stars, filters.command("buy")))
app.add_handler(PreCheckoutQueryHandler(pre_checkout))
app.add_handler(MessageHandler(successful_payment, filters.successful_payment))


if __name__ == "__main__":
    print("🤖 Asosiy bot ishga tushmoqda...")
    app.run()
