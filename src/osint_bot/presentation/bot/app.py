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

from osint_bot.i18n import normalize_lang, t
from osint_bot.infrastructure.config import (
    API_HASH,
    API_ID,
    BOT_TOKEN,
    WEB_APP_URL,
    require_telegram_credentials,
)
from osint_bot.infrastructure.context_kurigram import log_context

require_telegram_credentials()
app = Client("osint_main_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)


@log_context
async def start_command(client: Client, message: Message) -> None:
    # Foydalanuvchini bazaga qo'shish mantig'ini shu yerga ulaymiz (Database interaction)
    if message.from_user is None:
        raise ValueError("xabar muallifi noma'lum")
    lang = normalize_lang(message.from_user.language_code)

    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton(t("bot-start-button", lang), web_app=WebAppInfo(url=WEB_APP_URL))]],
        resize_keyboard=True,
    )

    text = "\n\n".join(
        [
            t("bot-start-greeting", lang, name=message.from_user.first_name or ""),
            t("bot-start-intro", lang),
            t("bot-start-cta", lang),
        ]
    )

    await message.reply_text(text, reply_markup=keyboard)


@log_context
async def buy_stars(client: Client, message: Message) -> None:
    """Foydalanuvchiga Telegram Stars sotib olish uchun invoice yuborish"""
    if message.from_user is None:
        raise ValueError("xabar muallifi noma'lum")
    lang = normalize_lang(message.from_user.language_code)
    payload = f"buy_50_stars_{message.from_user.id}"
    currency = "XTR"
    prices = [LabeledPrice(label=t("bot-invoice-item", lang), amount=50)]
    chat = message.chat
    if chat is None or chat.id is None:
        raise ValueError("xabar chat'i noma'lum")

    await client.send_invoice(
        chat_id=chat.id,
        title=t("bot-invoice-title", lang),
        description=t("bot-invoice-description", lang),
        payload=payload,
        provider_token="",  # Stars uchun bo'sh qoldiriladi
        currency=currency,
        prices=prices,
    )


@log_context
async def pre_checkout(client: Client, query: PreCheckoutQuery) -> None:
    """To'lov tasdiqlanishidan oldingi tekshiruv"""
    await client.answer_pre_checkout_query(query.id, ok=True)


@log_context
async def successful_payment(client: Client, message: Message) -> None:
    """To'lov amalga oshirilgandan keyin yulduzchalarni balansga qo'shish"""
    if message.successful_payment is None or message.from_user is None:
        raise ValueError("to'lov ma'lumoti yo'q")
    payload = message.successful_payment.invoice_payload or ""
    if payload.startswith("buy_50_stars"):
        from osint_bot.modules.billing.application.pricing import PricingEngine

        lang = normalize_lang(message.from_user.language_code)
        engine = PricingEngine()
        await engine.add_stars(message.from_user.id, 50)
        await message.reply_text(f"{t('bot-payment-ok', lang)}\n{t('bot-payment-next', lang)}")


# Same registrations as the former decorators, in the same order.
app.add_handler(MessageHandler(start_command, filters.command("start")))
app.add_handler(MessageHandler(buy_stars, filters.command("buy")))
app.add_handler(PreCheckoutQueryHandler(pre_checkout))
app.add_handler(MessageHandler(successful_payment, filters.successful_payment))


if __name__ == "__main__":
    print("🤖 Asosiy bot ishga tushmoqda...")
    app.run()
