"""Public API auth (0008.60): initData on every /api call, identity, CORS, rate limit."""

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlencode

import httpx
import pytest

from osint_bot.infrastructure.config import settings
from osint_bot.modules.miniapp.application.rate_limit import SlidingWindowLimiter
from osint_bot.presentation.api import auth, server

GOOD_ORIGIN = "https://example.com"  # default WEB_APP_URL in config
EVIL_ORIGIN = "https://evil.example"


def signed_init_data(user_id: int = 42, auth_date: int | None = None) -> str:
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "user": json.dumps({"id": user_id, "first_name": "Ali"}),
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", settings.bot_token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def bearer(init_data: str) -> dict[str, str]:
    return {"Authorization": f"tma {init_data}"}


@pytest.fixture
def client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=server.app)
    return httpx.AsyncClient(transport=transport, base_url="http://api.test")


@pytest.fixture
def search_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    async def fake_search(target: str, user_id: int = 0, lang: str = "uz") -> dict[str, object]:
        calls.append({"target": target, "user_id": user_id, "lang": lang})
        return {"status": "success"}

    monkeypatch.setattr(server, "search_target", fake_search)
    return calls


async def test_health_stays_public(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200


async def test_api_call_without_initdata_is_refused(
    client: httpx.AsyncClient, search_calls: list[dict[str, Any]]
) -> None:
    response = await client.get("/api/search", params={"target": "x"})
    assert response.status_code == 401
    assert response.json()["detail"] == "missing initData"
    assert search_calls == []


async def test_tampered_initdata_is_refused(
    client: httpx.AsyncClient, search_calls: list[dict[str, Any]]
) -> None:
    signed = signed_init_data(user_id=42)
    tampered = signed.replace("%22id%22%3A+42", "%22id%22%3A+1")
    response = await client.get("/api/search", params={"target": "x"}, headers=bearer(tampered))
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid initData: bad_signature"
    assert search_calls == []


async def test_stale_initdata_is_refused(
    client: httpx.AsyncClient, search_calls: list[dict[str, Any]]
) -> None:
    stale = signed_init_data(
        auth_date=int(time.time()) - settings.miniapp_init_data_max_age_sec - 5
    )
    response = await client.get("/api/search", params={"target": "x"}, headers=bearer(stale))
    assert response.status_code == 401
    assert response.json()["detail"] == "invalid initData: stale"


async def test_other_scheme_is_refused(
    client: httpx.AsyncClient, search_calls: list[dict[str, Any]]
) -> None:
    response = await client.get(
        "/api/search",
        params={"target": "x"},
        headers={"Authorization": f"Bearer {signed_init_data()}"},
    )
    assert response.status_code == 401


async def test_story_monitor_status_needs_initdata(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/story-monitor/status")
    assert response.status_code == 401


async def test_identity_comes_from_initdata_not_the_query(
    client: httpx.AsyncClient, search_calls: list[dict[str, Any]]
) -> None:
    response = await client.get(
        "/api/search",
        params={"target": "someone", "user_id": "999", "lang": "ru"},
        headers=bearer(signed_init_data(user_id=42)),
    )
    assert response.status_code == 200
    assert search_calls == [{"target": "someone", "user_id": 42, "lang": "ru"}]


async def test_per_user_rate_limit_returns_429(
    client: httpx.AsyncClient,
    search_calls: list[dict[str, Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "request_limiter", SlidingWindowLimiter(1))
    headers = bearer(signed_init_data(user_id=77))
    first = await client.get("/api/search", params={"target": "a"}, headers=headers)
    second = await client.get("/api/search", params={"target": "b"}, headers=headers)
    assert first.status_code == 200
    assert second.status_code == 429
    assert len(search_calls) == 1


async def test_cors_allows_only_the_miniapp_origin(client: httpx.AsyncClient) -> None:
    allowed = await client.options(
        "/api/search",
        headers={
            "Origin": GOOD_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    refused = await client.options(
        "/api/search",
        headers={
            "Origin": EVIL_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == GOOD_ORIGIN
    assert "access-control-allow-origin" not in refused.headers


def test_miniapp_origin_is_scheme_and_host_only() -> None:
    assert server.miniapp_origin("https://app.example.uz/path?x=1") == ["https://app.example.uz"]
    assert server.miniapp_origin("") == []
