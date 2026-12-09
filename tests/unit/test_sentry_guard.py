"""Sentry must not send local variables, user data or message text (decision 0008.76)."""

import uuid
from collections.abc import Iterator

import pytest
import sentry_sdk
from sentry_sdk import Transport
from sentry_sdk.envelope import Envelope

from osint_bot.infrastructure.observability import init_sentry

DSN = "https://public@o0.ingest.sentry.io/1"


class _Capture(Transport):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[bytes] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.sent.append(envelope.serialize())


def _handler(message_text: str, user_name: str, token: str) -> None:
    # The locals hold the private values; sentry-sdk 3 used to send them with the frame.
    if message_text and user_name and token:
        raise ValueError("handler failed")


@pytest.fixture
def capture() -> Iterator[_Capture]:
    transport = _Capture()
    init_sentry(DSN, "test", transport=transport)
    yield transport
    sentry_sdk.get_client().close()


def test_error_event_has_type_but_no_locals_or_private_values(capture: _Capture) -> None:
    # Values are built at run time so no secret-shaped literal sits in the source.
    text = f"private-message-{uuid.uuid4().hex}"
    name = f"user-name-{uuid.uuid4().hex}"
    token = f"{uuid.uuid4().int % 10**9}:{uuid.uuid4().hex}"

    try:
        _handler(text, name, token)
    except ValueError:
        sentry_sdk.capture_exception()
    sentry_sdk.flush(timeout=5)

    assert capture.sent, "the error event was not sent"
    data = b"".join(capture.sent).decode("utf-8", "replace")
    assert "ValueError" in data
    assert text not in data
    assert name not in data
    assert token not in data
