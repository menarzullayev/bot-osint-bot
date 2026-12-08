"""Telegram Mini App initData verification (0008.60): valid and negative cases."""

import hashlib
import hmac
import json
from urllib.parse import urlencode

import pytest

from osint_bot.modules.miniapp.application.init_data import InitDataError, verify_init_data
from osint_bot.modules.miniapp.application.rate_limit import SlidingWindowLimiter

TOKEN = "1:test-bot-token"  # dummy, not a real bot token
NOW = 1_800_000_000
MAX_AGE = 3600


def sign(fields: dict[str, str], token: str = TOKEN) -> str:
    """Build a correctly signed initData string, the way Telegram does."""
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def fields(auth_date: int = NOW, user_id: int = 42) -> dict[str, str]:
    user = json.dumps({"id": user_id, "first_name": "Ali", "username": "ali"})
    return {"auth_date": str(auth_date), "query_id": "AAH", "user": user}


def verify(init_data: str, token: str = TOKEN, max_age: int = MAX_AGE):
    return verify_init_data(init_data, token, max_age, now=NOW)


def reason_of(init_data: str, token: str = TOKEN, max_age: int = MAX_AGE) -> str:
    with pytest.raises(InitDataError) as exc:
        verify(init_data, token, max_age)
    return exc.value.reason


def test_valid_signature_returns_the_user():
    user = verify(sign(fields(user_id=42)))
    assert user.id == 42
    assert user.username == "ali"


def test_tampered_user_field_is_rejected():
    signed = sign(fields(user_id=42))
    tampered = signed.replace("%22id%22%3A+42", "%22id%22%3A+43")  # someone else's id
    assert tampered != signed
    assert reason_of(tampered) == "bad_signature"


def test_tampered_auth_date_is_rejected():
    signed = sign(fields())
    tampered = signed.replace(f"auth_date={NOW}", f"auth_date={NOW + 1}")
    assert reason_of(tampered) == "bad_signature"


def test_signature_from_another_bot_token_is_rejected():
    assert reason_of(sign(fields(), token="2:other-dummy-token")) == "bad_signature"


def test_missing_hash_is_malformed():
    unsigned = urlencode(fields())
    assert reason_of(unsigned) == "malformed"


def test_duplicate_field_is_never_trusted():
    signed = sign(fields(user_id=42))
    assert reason_of(signed + "&user=%7B%22id%22%3A1%7D") == "malformed"


def test_empty_init_data_or_token_is_missing():
    assert reason_of("") == "missing"
    assert reason_of(sign(fields()), token="") == "missing"


def test_stale_auth_date_is_rejected():
    stale = sign(fields(auth_date=NOW - MAX_AGE - 1))
    assert reason_of(stale) == "stale"


def test_auth_date_at_the_limit_is_still_accepted():
    assert verify(sign(fields(auth_date=NOW - MAX_AGE))).id == 42


def test_auth_date_far_in_the_future_is_rejected():
    assert reason_of(sign(fields(auth_date=NOW + 600))) == "future"


def test_user_without_numeric_id_is_rejected():
    no_user = sign({"auth_date": str(NOW), "user": json.dumps({"first_name": "x"})})
    assert reason_of(no_user) == "no_user"


def test_limiter_allows_up_to_limit_then_refuses_until_window_passes():
    now = [0.0]
    limiter = SlidingWindowLimiter(2, window_sec=60, clock=lambda: now[0])
    assert limiter.allow(7)
    assert limiter.allow(7)
    assert not limiter.allow(7)
    assert limiter.allow(8)  # other users have their own budget
    now[0] = 60.0
    assert limiter.allow(7)
