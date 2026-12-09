"""The log context must survive an error: the framework logs it after the wrapper returned.

Same rule as docs/standards/logging (decision 0008.76) for the ASGI and Kurigram wrappers.
"""

from typing import Any, cast

import pytest
import structlog

from osint_bot.infrastructure.context_asgi import RequestLogContext
from osint_bot.infrastructure.context_kurigram import log_context


@pytest.fixture(autouse=True)
def _clean_context() -> Any:
    structlog.contextvars.clear_contextvars()
    yield
    structlog.contextvars.clear_contextvars()


async def test_asgi_error_keeps_the_request_context() -> None:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        raise ValueError("boom")

    scope = {"type": "http", "method": "GET", "path": "/x", "headers": [(b"x-request-id", b"r1")]}
    with pytest.raises(ValueError, match="boom"):
        await RequestLogContext(app)(scope, cast(Any, None), cast(Any, None))
    assert structlog.contextvars.get_contextvars()["request_id"] == "r1"


async def test_kurigram_error_keeps_the_handler_context() -> None:
    @log_context
    async def fails(client: object, update: object) -> None:
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        await fails(None, None)
    assert "fails" in structlog.contextvars.get_contextvars()["handler"]
