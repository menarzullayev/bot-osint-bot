"""Kurigram bot handlers with fake messages and a fake client."""

from types import SimpleNamespace
from typing import Any

import pytest

from osint_bot.presentation.bot import app as bot

pytestmark = pytest.mark.db


class FakeMessage:
    def __init__(self, language_code: str | None = "ru", **extra: Any) -> None:
        self.from_user = SimpleNamespace(id=42, first_name="Ali", language_code=language_code)
        self.chat = SimpleNamespace(id=-100)
        self.replies: list[tuple[str, object]] = []
        self.successful_payment = extra.get("successful_payment")
        self.from_none = extra.get("from_none", False)

    async def reply_text(self, text: str, reply_markup: object = None) -> None:
        self.replies.append((text, reply_markup))


class FakeClient:
    def __init__(self) -> None:
        self.invoices: list[dict[str, Any]] = []
        self.answered: list[tuple[str, bool]] = []

    async def send_invoice(self, **kwargs: Any) -> None:
        self.invoices.append(kwargs)

    async def answer_pre_checkout_query(self, query_id: str, ok: bool) -> None:
        self.answered.append((query_id, ok))


async def test_start_greets_in_the_users_language() -> None:
    message = FakeMessage("ru")
    await bot.start_command(FakeClient(), message)  # type: ignore[arg-type]
    text, markup = message.replies[0]
    assert text.startswith("Здравствуйте, Ali!")
    assert markup is not None


async def test_start_falls_back_to_uzbek_for_unknown_language() -> None:
    message = FakeMessage("fr")
    await bot.start_command(FakeClient(), message)  # type: ignore[arg-type]
    assert message.replies[0][0].startswith("Assalomu alaykum, Ali!")


async def test_start_without_sender_is_rejected() -> None:
    message = FakeMessage()
    message.from_user = None
    with pytest.raises(ValueError, match="noma'lum"):
        await bot.start_command(FakeClient(), message)  # type: ignore[arg-type]


async def test_buy_sends_a_stars_invoice_with_the_localized_title() -> None:
    client = FakeClient()
    await bot.buy_stars(client, FakeMessage("en"))  # type: ignore[arg-type]
    invoice = client.invoices[0]
    assert invoice["title"] == "Search Stars"
    assert invoice["currency"] == "XTR"
    assert invoice["prices"][0].amount == 50


async def test_pre_checkout_is_always_approved() -> None:
    client = FakeClient()
    await bot.pre_checkout(client, SimpleNamespace(id="q1"))  # type: ignore[arg-type]
    assert client.answered == [("q1", True)]


async def test_successful_payment_adds_stars_and_confirms(db: None) -> None:
    from osint_bot.modules.billing.application.pricing import PricingEngine

    payment = SimpleNamespace(invoice_payload="buy_50_stars_42")
    message = FakeMessage("ru", successful_payment=payment)
    await bot.successful_payment(FakeClient(), message)  # type: ignore[arg-type]
    assert "⭐️" in message.replies[0][0]
    assert (await PricingEngine().get_user_state(42))["stars_balance"] == 50


async def test_unknown_payload_is_ignored(db: None) -> None:
    message = FakeMessage("ru", successful_payment=SimpleNamespace(invoice_payload="other"))
    await bot.successful_payment(FakeClient(), message)  # type: ignore[arg-type]
    assert message.replies == []  # negative: no stars, no reply
